# @author Vajihe Ansari
# @version 1.0.0
"""Serve unmodified iART classifier plugins from an external pinned checkout."""

import argparse
import base64
import binascii
import hashlib
import importlib
import io
import json
import logging
import math
from pathlib import Path, PurePosixPath
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# The upstream source and all large runtime files live outside this repository.
sys.dont_write_bytecode = True

import imageio.v2 as imageio
import torch

from torchscript_runtime import TorchScriptRegistry, install_runtime_modules
from iconclass_cpu import ICON, import_classes, load_iconclass, prepare_backend


REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
CLASSIFIER_MODULES = {
    "IconclassCLIPClassifier": "iconclass_clip",
    "IconclassLSTMClassifier": "iconclass_lstm",
    "KaggleResnetClassifier": "kaggle_classifier",
    "IMet2020ResnetClassifier": "imet2020_resnet",
    "ImageNetResnetClassifier": "imagenet_resnet",
}
MAX_REQUEST_BYTES = 64 * 1024 * 1024
DATA_URL = re.compile(r"^data:image/[a-zA-Z0-9.+-]+;base64,(.*)$", re.DOTALL)


def verify_source(source_root):
    fingerprint_path = Path(__file__).with_name("source-sha256.json")
    fingerprints = json.loads(fingerprint_path.read_text(encoding="utf-8"))
    if fingerprints["revision"] != REVISION:
        raise RuntimeError("Unexpected source fingerprint revision")
    for relative, expected in fingerprints["files"].items():
        path = source_root / relative
        content = path.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != expected:
            raise RuntimeError(f"The original pinned source has changed: {path}")


def original_configurations(source_root, models_root):
    deployment = json.loads((source_root / "config.json").read_text(encoding="utf-8"))
    configurations = {}
    for entry in deployment["classifiers"]:
        name = entry["type"]
        if name not in CLASSIFIER_MODULES:
            continue
        parameters = dict(entry["params"])
        if parameters.get("model_device") != "cpu":
            raise ValueError(f"The pinned CPU deployment configuration is required for {name}")
        for key, value in parameters.items():
            if key.endswith("_file") and value is not None:
                original_path = PurePosixPath(value)
                relative = original_path.relative_to("/data/models")
                local_path = models_root.joinpath(*relative.parts).resolve()
                if not local_path.is_relative_to(models_root):
                    raise ValueError(f"Model asset escapes models-root: {local_path}")
                if not local_path.is_file() or local_path.stat().st_size == 0:
                    raise FileNotFoundError(f"Missing original {name} asset ({key}): {local_path}")
                parameters[key] = str(local_path)
        configurations[name] = parameters
    missing = set(CLASSIFIER_MODULES) - set(configurations)
    if missing:
        raise ValueError(f"Pinned deployment is missing classifier configuration: {sorted(missing)}")
    return configurations


# @author Vajihe Ansari
# @version 1.0.0
class OriginalClassifiers:
    def __init__(self, source_root, models_root, *, iconclass_container=None, client_dir=None):
        self.source_root = source_root.resolve(strict=True)
        self.models_root = models_root.resolve(strict=True)
        verify_source(self.source_root)
        self.configurations = original_configurations(self.source_root, self.models_root)
        self.registry = TorchScriptRegistry()
        self.iconclass_backend, clients = None, None
        if iconclass_container:
            self.iconclass_backend, clients = prepare_backend(iconclass_container, client_dir)
        sys.path.insert(0, str(self.source_root / "src"))
        self.classes = import_classes(CLASSIFIER_MODULES, lambda: install_runtime_modules(self.registry), clients)
        self.utils = importlib.import_module("iart_indexer.utils")
        self.plugins = {}
        if self.iconclass_backend:
            self.plugins[ICON] = load_iconclass(self.classes[ICON], self.configurations[ICON], self.iconclass_backend)
        self.lock = threading.Lock()

    def describe(self):
        return {
            "indexer_revision": REVISION,
            "runtime": "torchscript-cpu+redisai-iconclass" if self.iconclass_backend else "torchscript-cpu",
            **({"iconclass_backend": self.iconclass_backend} if self.iconclass_backend else {}),
            "classifiers": [
                {
                    "classifier": name,
                    "plugin": self.utils.convert_name(name),
                    "version": self.classes[name].default_version,
                    "threshold": configuration["threshold"],
                    "k": configuration.get("k"),
                    "loaded": name in self.plugins,
                }
                for name, configuration in self.configurations.items()
            ],
        }

    def classify(self, classifier, encoded):
        if classifier not in self.classes:
            raise ValueError(f"Unknown original classifier: {classifier}")
        if not isinstance(encoded, str):
            raise ValueError("image must be an encoded image data URL")
        match = DATA_URL.fullmatch(encoded)
        if match is None:
            raise ValueError("image must be a base64 image data URL")
        try:
            payload = base64.b64decode(match.group(1), validate=True)
        except (binascii.Error, ValueError) as error:
            raise ValueError("Invalid image base64") from error
        if not payload:
            raise ValueError("The image is empty")
        image = self.utils.image_normalize(imageio.imread(io.BytesIO(payload)))
        # The original plugins use transient tensor names and are run sequentially.
        with self.lock:
            try:
                if classifier not in self.plugins:
                    self.plugins[classifier] = self.classes[classifier](
                        config=dict(self.configurations[classifier])
                    )
                plugin = self.plugins[classifier]
                result = plugin([image])
                annotation = result._annotations[0][0]
                concepts = [
                    {"label": concept.concept, "type": concept.type, "score": float(concept.prob)}
                    for concept in annotation.classifier.concepts
                ]
                if any(not math.isfinite(concept["score"]) for concept in concepts):
                    raise RuntimeError("The original classifier returned a non-finite score")
                return {
                    "classifier": classifier,
                    "plugin": annotation.plugin,
                    "version": annotation.version,
                    "indexer_revision": REVISION,
                    "concepts": concepts,
                    "count": len(concepts),
                }
            finally:
                self.registry.clear_tensors()


# @author Vajihe Ansari
# @version 1.0.0
class ClassifierHandler(BaseHTTPRequestHandler):
    def write_json(self, status, payload):
        encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        if self.path == "/health":
            self.write_json(200, {"status": "ok", "models": "lazy", "indexer_revision": REVISION})
        elif self.path == "/classifiers":
            self.write_json(200, self.server.classifiers.describe())
        else:
            self.write_json(404, {"error": "Unknown endpoint"})

    def do_POST(self):
        if self.path != "/classify":
            self.write_json(404, {"error": "Unknown endpoint"})
            return
        classifier = None
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_REQUEST_BYTES:
                self.write_json(413, {"error": "Request size must be between 1 byte and 64 MiB"})
                return
            request = json.loads(self.rfile.read(length))
            if not isinstance(request, dict) or not isinstance(request.get("classifier"), str):
                raise ValueError("A classifier name is required")
            classifier = request["classifier"]
            start = time.monotonic()
            result = self.server.classifiers.classify(classifier, request.get("image"))
            logging.info("%s returned %d concepts in %.3fs", classifier, result["count"], time.monotonic() - start)
            self.write_json(200, result)
        except (ValueError, TypeError, UnicodeDecodeError) as error:
            self.write_json(400, {"classifier": classifier, "error": str(error)})
        except Exception as error:
            logging.exception("Original classifier failed: %s", classifier)
            self.write_json(500, {"classifier": classifier, "error": f"{type(error).__name__}: {error}"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--models-root", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5006)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--iconclass-redisai-container", help="Dedicated, fresh RedisAI CPU container for IconclassCLIP only")
    parser.add_argument("--redisai-client-dir", type=Path, help="Optional site-packages directory for redisai and ml2rt")
    arguments = parser.parse_args()
    if arguments.redisai_client_dir and not arguments.iconclass_redisai_container:
        parser.error("--redisai-client-dir requires --iconclass-redisai-container")
    if arguments.threads < 1:
        parser.error("threads must be positive")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    torch.set_num_threads(arguments.threads)
    classifiers = OriginalClassifiers(arguments.source_root, arguments.models_root,
                                      iconclass_container=arguments.iconclass_redisai_container,
                                      client_dir=arguments.redisai_client_dir)
    server = ThreadingHTTPServer((arguments.host, arguments.port), ClassifierHandler)
    server.classifiers = classifiers
    logging.info("Original iART classifiers serving at http://%s:%d", arguments.host, arguments.port)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
