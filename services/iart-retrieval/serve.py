# @author Vajihe Ansari
# @version 1.0.0
"""Serve the original matched iART CLIP pair through vitrivr's existing CLIP API."""

import argparse
import base64
import binascii
import importlib
import importlib.util
import io
import json
import logging
import math
from pathlib import Path, PurePosixPath
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import redisai

from prepare_assets import digest


REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
DIMENSION = 512
MAX_REQUEST = 64 * 1024 * 1024


def decode_data_url(value, kind):
    """Decode existing ImageContent and the legacy TextContent base64 format."""
    if not isinstance(value, str) or "," not in value:
        raise ValueError("Expected a content data URL")
    header, content = value.split(",", 1)
    if kind == "text":
        if header not in ("data:text/plain;charset=utf-8", "data:text/plain;charset=utf-8;base64", "data:text/plain;base64"):
            raise ValueError("Expected vitrivr UTF-8 text content")
    elif not header.startswith("data:image/") or not header.endswith(";base64"):
        raise ValueError("Expected base64 image content")
    try:
        payload = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("Invalid content base64") from error
    if kind == "text":
        text = payload.decode("utf-8")
        if not text.strip():
            raise ValueError("Text query must not be empty")
        return text
    if not payload:
        raise ValueError("Image content must not be empty")
    return payload


def source_helpers():
    # Reuse source/container verification, never its classifier execution path.
    path = Path(__file__).parents[1] / "iart-comparison" / "reference.py"
    spec = importlib.util.spec_from_file_location("iart_runtime_verification", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# @author Vajihe Ansari
# @version 1.0.0
class OriginalClip:
    def __init__(self, root, host, port, container):
        root = root.resolve(strict=True)
        self.lock = threading.Lock()
        source = root / "sources/indexer" / ("iart-indexer-" + REVISION)
        helpers = source_helpers()
        verified = helpers.verify_checkout(source, root / "sources/indexer.zip")
        client = redisai.Client(host=host, port=port, socket_timeout=600)
        runtime = helpers.inspect_runtime(container, host, port, client)
        inventory = json.loads((root / "retrieval-assets.json").read_text(encoding="utf-8"))
        for name, details in inventory["assets"].items():
            if digest(root / "models" / name) != details["sha256"]:
                raise ValueError("Original retrieval asset changed: " + name)
        deployment = json.loads((source / "config.json").read_text(encoding="utf-8"))
        image = next(item for item in deployment["features"] if item["type"] == "ClipEmbeddingFeature")
        text = next(item for item in deployment["image_text"] if item["type"] == "ClipEmbeddingFeature")
        configurations = {}
        for kind, item in (("image", image), ("text", text)):
            config = dict(item["params"])
            if config["model_device"] != "cpu":
                raise ValueError("The pinned original CPU configuration is required")
            config.update(host=host, port=port)
            for key, value in list(config.items()):
                if key.endswith("_file") and value is not None:
                    relative = PurePosixPath(value).relative_to("/data/models").as_posix()
                    if relative not in inventory["assets"]:
                        raise ValueError("Unverified original asset: " + relative)
                    config[key] = str(root / "models" / relative)
            configurations[kind] = config
        expected_keys = {item["model_name"] for item in configurations.values()}
        current_keys = {helpers.jsonable(item[0]) for item in client.modelscan()}
        state_path = root / "retrieval/embedding-runtime.json"
        if current_keys & expected_keys:
            if not state_path.is_file():
                raise ValueError("Unverified cached retrieval models; use a fresh dedicated container")
            prior = json.loads(state_path.read_text(encoding="utf-8"))
            if prior["runtime"]["redis_run_id"] != runtime["redis_run_id"] or prior["assets"] != inventory["assets"]:
                raise ValueError("Cached retrieval models do not match the verified runtime/assets")
            if not expected_keys.issubset(current_keys):
                raise ValueError("Incomplete cached retrieval model pair")
        sys.path.insert(0, str(source / "src"))
        image_module = importlib.import_module("iart_indexer.plugins.feature.clip_image")
        text_module = importlib.import_module("iart_indexer.plugins.image_text.clip_text")
        self.utils = importlib.import_module("iart_indexer.utils")
        self.plugins = {
            "image": image_module.ClipEmbeddingFeature(config=configurations["image"]),
            "text": text_module.ClipEmbeddingFeature(config=configurations["text"]),
        }
        loaded = {helpers.jsonable(item[0]) for item in client.modelscan()}
        if not expected_keys.issubset(loaded):
            raise RuntimeError("The original CLIP graphs did not load successfully")
        self.metadata = {
            "indexer_revision": REVISION, "dimension": DIMENSION,
            "model_identity": "Original iART archived matched ViT-B/32 pair; 305 shared state tensors verified identical",
            "assets": inventory["assets"], "runtime": runtime,
            "source_files_verified": verified, "configuration": configurations,
            "descriptor": "FloatVectorDescriptor(512)", "distance": "COSINE",
            "normalization": "Original plugin L2 normalization, unchanged",
        }
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(self.metadata, indent=2) + "\n", encoding="utf-8")

    def embed(self, kind, encoded):
        value = decode_data_url(encoded, kind)
        if kind == "image":
            value = self.utils.image_normalize(imageio.imread(io.BytesIO(value)))
        with self.lock:
            annotation = self.plugins[kind]([value])._annotations[0][0]
            feature = list(annotation.feature.feature)
        if len(feature) != DIMENSION or not all(math.isfinite(item) for item in feature):
            raise RuntimeError("Invalid original CLIP feature")
        logging.info("Original iART CLIP %s emitted %d dimensions", kind, len(feature))
        return feature


# @author Vajihe Ansari
# @version 1.0.0
class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, value):
        payload = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path in ("/health", "/provenance"):
            return self.send_json(200, {"status": "ok", **self.server.encoder.metadata})
        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        kind = {"/extract/clip_image": "image", "/extract/clip_text": "text"}.get(self.path)
        if kind is None:
            return self.send_json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_REQUEST:
                return self.send_json(413, {"error": "Invalid request size"})
            form = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True)
            if len(form.get("data", [])) != 1:
                raise ValueError("Exactly one data form field is required")
            # Existing CLIP/ExternalAnalyser expects a bare JSON float array.
            return self.send_json(200, self.server.encoder.embed(kind, form["data"][0]))
        except (ValueError, TypeError, UnicodeError) as error:
            self.send_json(400, {"error": str(error)})
        except Exception as error:
            logging.exception("Original CLIP failed")
            self.send_json(500, {"error": str(error)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("D:/vitrivr-iart"))
    parser.add_argument("--port", type=int, default=5007)
    parser.add_argument("--redis-host", default="127.0.0.1")
    parser.add_argument("--redis-port", type=int, default=6381)
    parser.add_argument("--container", default="iart-original-redisai-retrieval")
    args = parser.parse_args()
    if args.root.resolve().drive.upper() != "D:":
        parser.error("Large assets, caches and generated state must stay on drive D:")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    encoder = OriginalClip(args.root, args.redis_host, args.redis_port, args.container)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.encoder = encoder
    logging.info("Original iART CLIP pair serving existing vitrivr CLIP API at http://127.0.0.1:%d", args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
