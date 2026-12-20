# @author Vajihe Ansari
# @version 1.0.0
"""Independent original iART CLIP embeddings and cosine mapping, using RedisAI."""

import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib
import importlib.metadata
import importlib.util
import json
import math
from pathlib import Path, PurePosixPath
import platform
import sys
import threading
import time

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
import redisai


REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
DEFAULT_ROOT = Path("D:/vitrivr-iart")


def provenance_helpers():
    # Reuse only existing source/container verification helpers. This module
    # imports genuine redisai/ml2rt, never the implementation embedding service.
    path = Path(__file__).resolve().parents[1] / "iart-comparison/reference.py"
    specification = importlib.util.spec_from_file_location("_original_iart_reference_provenance", path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def save(path, value):
    if path.resolve().drive.upper() != "D:":
        raise ValueError("Reference results must remain on drive D:")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def validate_vector(value):
    vector = np.asarray(value, dtype=np.float64)
    if vector.shape != (512,) or not np.isfinite(vector).all():
        raise ValueError("Original CLIP output must be a finite 512-dimensional vector")
    if not np.isclose(np.linalg.norm(vector), 1.0, atol=1e-6, rtol=1e-5):
        raise ValueError("Original CLIP plugin output is not unit-normalized")
    return vector.tolist()


# @author Vajihe Ansari
# @version 1.0.0
class OriginalRetrieval:
    def __init__(self, args):
        if "torch" in sys.modules or "torchscript_runtime" in sys.modules:
            raise RuntimeError("Independent reference must not import torch or the new adapter")
        self.helpers = provenance_helpers()
        self.source_root = args.source_root.resolve(strict=True)
        self.models_root = args.models_root.resolve(strict=True)
        checked = self.helpers.verify_checkout(self.source_root, args.source_archive)
        self.client = redisai.Client(host=args.host, port=args.port, socket_timeout=600)
        if not self.client.ping():
            raise RuntimeError("Independent retrieval RedisAI server is unavailable")
        runtime = self.helpers.inspect_runtime(args.container, args.host, args.port, self.client)
        deployment = json.loads((self.source_root / "config.json").read_text(encoding="utf-8"))
        configs = {
            "image": next(dict(item["params"]) for item in deployment["features"] if item["type"] == "ClipEmbeddingFeature"),
            "text": next(dict(item["params"]) for item in deployment["image_text"] if item["type"] == "ClipEmbeddingFeature"),
        }
        self.assets = {}
        expected = json.loads(args.inventory.read_text(encoding="utf-8"))
        for config in configs.values():
            if config["model_device"] != "cpu":
                raise RuntimeError("Original CPU deployment configuration is required")
            config["host"], config["port"] = args.host, args.port
            for key, value in list(config.items()):
                if key.endswith("_file") and value is not None:
                    relative = PurePosixPath(value).relative_to("/data/models").as_posix()
                    asset = self.models_root.joinpath(*PurePosixPath(relative).parts).resolve(strict=True)
                    if not asset.is_relative_to(self.models_root):
                        raise RuntimeError("Original retrieval asset escaped models-root")
                    checksum = self.helpers.digest(asset)
                    if expected["assets"][relative]["sha256"] != checksum:
                        raise RuntimeError("Original retrieval asset hash mismatch: " + relative)
                    self.assets[relative] = checksum
                    config[key] = str(asset)
        if len(self.assets) != 3:
            raise RuntimeError("Expected exactly three original retrieval assets")
        existing = {self.helpers.jsonable(item[0]) for item in self.client.modelscan()}
        names = {config["model_name"] for config in configs.values()}
        if existing & names:
            raise RuntimeError("Reference refuses stale preloaded retrieval model keys; use a fresh dedicated reference container")
        sys.path.insert(0, str(self.source_root / "src"))
        self.utils = importlib.import_module("iart_indexer.utils")
        image_module = importlib.import_module("iart_indexer.plugins.feature.clip_image")
        self.text_module = importlib.import_module("iart_indexer.plugins.image_text.clip_text")
        mapping_module = importlib.import_module("iart_indexer.plugins.mapping.feature_cosine")
        self.image_plugin = image_module.ClipEmbeddingFeature(config=configs["image"])
        self.text_plugin = self.text_module.ClipEmbeddingFeature(config=configs["text"])
        self.mapping = mapping_module.FeatureCosineMapping(config={})
        modules = self.helpers.jsonable(self.client.execute_command("MODULE", "LIST"))
        module_versions = [dict(zip(entry[::2], entry[1::2])) for entry in modules]
        runtime.update({
            "kind": "redisai", "redisai_version": str(next(item["ver"] for item in module_versions if item.get("name") == "ai")),
            "redis_version": self.client.info()["redis_version"], "source_files_verified": checked,
            "python": platform.python_version(), "input_decoder": "imageio of the manifest input_path",
            "packages": {name: importlib.metadata.version(name) for name in ("redisai", "redis", "ml2rt", "numpy", "Pillow", "imageio", "protobuf", "ftfy", "regex")},
            "execution": "Unmodified original image/text ClipEmbeddingFeature and FeatureCosineMapping; no implementation service or vectors consumed",
        })
        self.runtime = runtime
        self.configs = configs
        self.images, self.entries = [], []
        self.lock = threading.Lock()

    def index(self, manifest):
        if manifest.get("indexer_revision") != REVISION or not 1 <= len(manifest["images"]) <= 12:
            raise ValueError("Use the pinned bounded collection of at most twelve images")
        ids = set()
        for ordinal, item in enumerate(manifest["images"], start=1):
            path = Path(item["path"]).resolve(strict=True)
            checksum = self.helpers.digest(path)
            if checksum != item["sha256"]:
                raise RuntimeError("Source image differs from the common collection manifest")
            source = Path(item.get("input_path", path)).resolve(strict=True)
            input_hash = self.helpers.digest(source)
            if item.get("input_sha256", input_hash) != input_hash:
                raise RuntimeError("Inference input hash differs from the common manifest")
            image_id = str(item.get("id", f"{ordinal:02d}"))
            if image_id in ids:
                raise ValueError("Duplicate image ID in bounded manifest")
            ids.add(image_id)
            pixels = self.utils.image_normalize(imageio.imread(source))
            annotation = self.image_plugin([pixels])._annotations[0][0]
            vector = validate_vector(list(annotation.feature.feature))
            self.images.append({
                "id": image_id, "filename": item.get("filename", path.name), "path": str(path),
                "source_sha256": checksum, "input_path": str(source), "input_sha256": input_hash,
                "feature": vector, "plugin": annotation.plugin, "version": annotation.version,
                "type": annotation.feature.type,
            })
            self.entries.append({"id": image_id, "feature": [{"plugin": annotation.plugin, "annotations": [{"value": vector}]}]})
            print(f"Original RedisAI image {ordinal}/{len(manifest['images'])}: {path.name} (512 dimensions)", flush=True)

    def search(self, query, limit=None):
        if not isinstance(query, str) or not query.strip():
            raise ValueError("A nonempty natural-language query is required")
        if limit is None:
            limit = len(self.entries)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= len(self.entries):
            raise ValueError("limit must be within the bounded collection size")
        with self.lock:
            annotation = self.text_plugin([query])._annotations[0][0]
            vector = validate_vector(list(annotation.feature.feature))
            token_ids = self.text_module.tokenize(self.text_plugin.tokenizer, query)[0].tolist()
            result = self.mapping(self.entries, [{"plugin": annotation.plugin, "type": annotation.feature.type, "value": vector, "weight": 1.0}])
        return {
            "query": query, "feature": vector, "tokens": token_ids,
            "plugin": annotation.plugin, "version": annotation.version, "type": annotation.feature.type,
            "measure": "cosine_similarity", "indexer_revision": REVISION,
            "results": [{"id": entry["id"], "score": float(entry["coordinates"][0]), "rank": rank}
                        for rank, entry in enumerate(result[:limit], start=1)],
        }

    def info(self):
        return {"status": "ok", "indexer_revision": REVISION, "runtime": self.runtime,
                "assets": self.assets, "dimension": 512, "image_count": len(self.images),
                "measure": "cosine_similarity"}

    def execution_info(self):
        return {kind: self.helpers.jsonable(self.client.execute_command("AI.INFO", config["model_name"]))
                for kind, config in self.configs.items()}


# @author Vajihe Ansari
# @version 1.0.0
class Handler(BaseHTTPRequestHandler):
    def json(self, status, value):
        payload = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.json(200, self.server.reference.info()) if self.path == "/health" else self.json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/search":
            return self.json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024 * 1024:
                raise ValueError("Query request must be between 1 byte and 1 MiB")
            request = json.loads(self.rfile.read(length))
            if not isinstance(request, dict):
                raise ValueError("Query request must be a JSON object")
            result = self.server.reference.search(request.get("query"), request.get("limit"))
            self.json(200, result)
        except (ValueError, TypeError) as error:
            self.json(400, {"error": str(error)})
        except Exception as error:
            self.json(500, {"error": f"Original reference failed: {type(error).__name__}: {error}"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_ROOT / ("sources/indexer/iart-indexer-" + REVISION))
    parser.add_argument("--source-archive", type=Path, default=DEFAULT_ROOT / "sources/indexer.zip")
    parser.add_argument("--models-root", type=Path, default=DEFAULT_ROOT / "models")
    parser.add_argument("--inventory", type=Path, default=DEFAULT_ROOT / "retrieval-assets.json")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_ROOT / "retrieval/reference.json")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=6382)
    parser.add_argument("--container", default="iart-original-redisai-retrievalref")
    parser.add_argument("--serve-port", type=int)
    args = parser.parse_args()
    if args.output.resolve().drive.upper() != "D:":
        raise RuntimeError("Reference outputs must remain on drive D:")
    if args.output.exists():
        raise RuntimeError("Existing completed reference is preserved; choose a new output path")
    reference = OriginalRetrieval(args)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    reference.index(manifest)
    result = {"complete": False, "indexer_revision": REVISION, "runtime": reference.runtime,
              "assets": reference.assets, "images": reference.images, "queries": []}
    save(args.output, result)
    for query in manifest.get("queries", []):
        result["queries"].append(reference.search(query))
        save(args.output, result)
        print("Original RedisAI sentence: " + query, flush=True)
    result["complete"] = True
    result["runtime"]["model_info"] = reference.execution_info()
    save(args.output, result)
    print("Independent retrieval reference complete: " + str(args.output), flush=True)
    if args.serve_port:
        server = ThreadingHTTPServer(("127.0.0.1", args.serve_port), Handler)
        server.reference = reference
        print(f"Original reference search: http://127.0.0.1:{args.serve_port}/search", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
