# @author Vajihe Ansari
# @version 1.0.0
"""Bounded public-image reference using the preserved original iART retrieval code.

Only orchestration differs from the successful twelve-image reference: a new
public collection of at most 24 images is validated and passed to its unchanged
single-image index path in chunks no larger than the preserved validation bound.
Model execution, image/text preprocessing and final cosine ordering stay in the
original iART modules. The previous run and reference server remain untouched.
"""

import argparse
import hashlib
from http.server import ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path, PurePosixPath
import sys
from urllib.parse import urlparse
from urllib.request import urlopen

sys.dont_write_bytecode = True


ROOT = Path("D:/vitrivr-iart")
MAX_IMAGES = 24


def preserved_reference():
    path = Path(__file__).resolve().parents[1] / "iart-retrieval/reference.py"
    specification = importlib.util.spec_from_file_location("preserved_original_retrieval_reference", path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def validate_manifest(manifest, revision):
    if manifest.get("indexer_revision") != revision:
        raise ValueError("Public reference must use the original pinned iART revision")
    images = manifest.get("images")
    if not isinstance(images, list) or not 1 <= len(images) <= MAX_IMAGES:
        raise ValueError("Authorized public reference collection must contain between 1 and 24 images")
    ids = [image.get("id") for image in images]
    if any(not isinstance(value, str) or not value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("Every public reference image needs an explicit unique public image ID")
    if len({str(Path(image["path"]).resolve()) for image in images}) != len(images):
        raise ValueError("Public reference manifest contains duplicate source paths")
    queries = manifest.get("queries", [])
    if not isinstance(queries, list) or any(not isinstance(query, str) or not query.strip() for query in queries):
        raise ValueError("Reference queries must be complete nonempty text strings")


def index_manifest(reference, manifest):
    # The preserved validator bounds a run to twelve images. Each plugin already
    # executes one image at a time, so these ordered chunks do not change model
    # batching, scoring or the final search candidate order.
    for first in range(0, len(manifest["images"]), 12):
        reference.index({**manifest, "images": manifest["images"][first:first + 12]})
    if [image["id"] for image in reference.images] != [image["id"] for image in manifest["images"]]:
        raise AssertionError("Public reference image identities or manifest order changed")


def verified_reused_reference(original, args):
    """Reuse only models proven to belong to the completed independent run.

    This is separate initialization, not a bypass of the preserved fresh-run
    guard. The original plugins explicitly support already registered models.
    Collection vectors and rankings are computed anew in this process.
    """
    # @author Vajihe Ansari
    # @version 1.0.0
    class VerifiedReusedReference(original.OriginalRetrieval):
        def __init__(self):
            if "torch" in sys.modules or "torchscript_runtime" in sys.modules:
                raise RuntimeError("Independent reference cannot import an implementation adapter")
            address = urlparse(args.reuse_reference_url)
            if address.scheme != "http" or address.hostname not in ("127.0.0.1", "localhost") or address.username or address.password:
                raise ValueError("Verified reuse requires the existing loopback original reference URL")
            self.helpers = original.provenance_helpers()
            self.source_root = args.source_root.resolve(strict=True)
            self.models_root = args.models_root.resolve(strict=True)
            checked = self.helpers.verify_checkout(self.source_root, args.source_archive)
            proof_bytes = args.reuse_proof.read_bytes()
            proof = json.loads(proof_bytes.decode("utf-8-sig"))
            if not proof.get("complete") or proof.get("indexer_revision") != original.REVISION or proof.get("runtime", {}).get("kind") != "redisai":
                raise RuntimeError("Reuse requires the completed pinned original RedisAI reference evidence")
            with urlopen(args.reuse_reference_url.rstrip("/") + "/health", timeout=20) as response:
                live = json.load(response)
            if live.get("status") != "ok" or live.get("indexer_revision") != original.REVISION or live.get("image_count") != len(proof["images"]):
                raise RuntimeError("Existing original reference server does not match its saved evidence")
            self.client = original.redisai.Client(host=args.host, port=args.port, socket_timeout=600)
            if not self.client.ping():
                raise RuntimeError("Independent original RedisAI server is unavailable")
            runtime = self.helpers.inspect_runtime(args.container, args.host, args.port, self.client)
            identity = ("container_id", "container_image_id", "image_digest", "redis_run_id")
            for key in identity:
                if not runtime.get(key) or runtime[key] != proof["runtime"].get(key) or runtime[key] != live["runtime"].get(key):
                    raise RuntimeError("Original runtime continuity could not be verified: " + key)
            deployment = json.loads((self.source_root / "config.json").read_text(encoding="utf-8"))
            configs = {
                "image": next(dict(item["params"]) for item in deployment["features"] if item["type"] == "ClipEmbeddingFeature"),
                "text": next(dict(item["params"]) for item in deployment["image_text"] if item["type"] == "ClipEmbeddingFeature"),
            }
            expected = json.loads(args.inventory.read_text(encoding="utf-8"))
            self.assets = {}
            for config in configs.values():
                if config["model_device"] != "cpu":
                    raise RuntimeError("Original CPU configuration required")
                config["host"], config["port"] = args.host, args.port
                for key, value in list(config.items()):
                    if key.endswith("_file") and value is not None:
                        relative = PurePosixPath(value).relative_to("/data/models").as_posix()
                        asset = self.models_root.joinpath(*PurePosixPath(relative).parts).resolve(strict=True)
                        if not asset.is_relative_to(self.models_root):
                            raise RuntimeError("Original model path escaped models-root")
                        checksum = self.helpers.digest(asset)
                        if checksum != expected["assets"][relative]["sha256"]:
                            raise RuntimeError("Original model asset hash differs: " + relative)
                        self.assets[relative] = checksum
                        config[key] = str(asset)
            if len(self.assets) != 3 or self.assets != proof.get("assets") or self.assets != live.get("assets"):
                raise RuntimeError("Current asset hashes, saved proof and live original reference disagree")
            names = {config["model_name"] for config in configs.values()}
            existing = {self.helpers.jsonable(item[0]) for item in self.client.modelscan()}
            if not names <= existing:
                raise RuntimeError("Both original retrieval model keys must already be registered")
            before = {}
            for kind, config in configs.items():
                flat = self.helpers.jsonable(self.client.execute_command("AI.INFO", config["model_name"]))
                info = dict(zip(flat[::2], flat[1::2]))
                if info.get("key") != config["model_name"] or info.get("type") != "MODEL" or info.get("backend") != "TORCH" or str(info.get("device")).lower() != "cpu" or info.get("errors") != 0:
                    raise RuntimeError("Existing original model has incompatible AI.INFO: " + kind)
                before[kind] = info
            sys.path.insert(0, str(self.source_root / "src"))
            self.utils = original.importlib.import_module("iart_indexer.utils")
            image_module = original.importlib.import_module("iart_indexer.plugins.feature.clip_image")
            self.text_module = original.importlib.import_module("iart_indexer.plugins.image_text.clip_text")
            mapping_module = original.importlib.import_module("iart_indexer.plugins.mapping.feature_cosine")
            self.image_plugin = image_module.ClipEmbeddingFeature(config=configs["image"])
            self.text_plugin = self.text_module.ClipEmbeddingFeature(config=configs["text"])
            self.mapping = mapping_module.FeatureCosineMapping(config={})
            modules = self.helpers.jsonable(self.client.execute_command("MODULE", "LIST"))
            versions = [dict(zip(entry[::2], entry[1::2])) for entry in modules]
            runtime.update({
                "kind": "redisai", "redisai_version": str(next(item["ver"] for item in versions if item.get("name") == "ai")),
                "redis_version": self.client.info()["redis_version"], "source_files_verified": checked,
                "python": original.platform.python_version(), "input_decoder": "imageio of the manifest input_path",
                "packages": {name: original.importlib.metadata.version(name) for name in ("redisai", "redis", "ml2rt", "numpy", "Pillow", "imageio", "protobuf", "ftfy", "regex")},
                "execution": "Unmodified original image/text ClipEmbeddingFeature and FeatureCosineMapping; no implementation service or vectors consumed",
                "verified_model_reuse": {
                    "reference_url": args.reuse_reference_url, "proof_path": str(args.reuse_proof.resolve()),
                    "proof_sha256": hashlib.sha256(proof_bytes).hexdigest(),
                    "identity_fields": list(identity), "model_info_before": before,
                    "method": "Same live original reference container and Redis run, original source archive and three asset hashes verified; original plugins reuse loaded keys through their unchanged check_rai methods",
                    "scope": "Only model execution is shared with the completed original reference; this process has its own new image vectors, entries, queries and results",
                    "limitation": "Runtime continuity and asset provenance are verified; loaded graph blobs are not exported and rehashed",
                },
            })
            self.runtime, self.configs = runtime, configs
            self.images, self.entries = [], []
            self.lock = original.threading.Lock()
    return VerifiedReusedReference()


def main():
    original = preserved_reference()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT / ("sources/indexer/iart-indexer-" + original.REVISION))
    parser.add_argument("--source-archive", type=Path, default=ROOT / "sources/indexer.zip")
    parser.add_argument("--models-root", type=Path, default=ROOT / "models")
    parser.add_argument("--inventory", type=Path, default=ROOT / "retrieval-assets.json")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=6383)
    parser.add_argument("--container", default="iart-original-redisai-publicref")
    parser.add_argument("--serve-port", type=int, default=5009)
    parser.add_argument("--reuse-reference-url", help="Verified live original reference whose models may be reused without reloading")
    parser.add_argument("--reuse-proof", type=Path, default=ROOT / "retrieval/runs/20261113_210829_633622/reference.json")
    args = parser.parse_args()
    if args.output.resolve().drive.upper() != "D:":
        raise ValueError("All generated public reference artifacts must stay on drive D:")
    if args.output.exists():
        raise RuntimeError("Existing reference output is preserved; choose a new output path")
    manifest_bytes = args.manifest.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    validate_manifest(manifest, original.REVISION)
    reference = verified_reused_reference(original, args) if args.reuse_reference_url else original.OriginalRetrieval(args)
    index_manifest(reference, manifest)
    reference.runtime["public_reference_wrapper"] = {
        "maximum_images": MAX_IMAGES,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "indexing": "Ordered single-image original plugin calls in validator-sized chunks; no scoring or ranking changes",
        "scope": "Authorized bounded shared subset, not the complete public iART collection",
    }
    result = {
        "complete": False, "indexer_revision": original.REVISION,
        "runtime": reference.runtime, "assets": reference.assets,
        "collection_id": manifest.get("collection_id"),
        "selection_rule": manifest.get("selection_rule"),
        "public_capture": manifest.get("public_capture"),
        "images": reference.images, "queries": [],
    }
    original.save(args.output, result)
    for query in manifest.get("queries", []):
        result["queries"].append(reference.search(query))
        original.save(args.output, result)
        print("Original RedisAI public-subset sentence: " + query, flush=True)
    result["runtime"]["model_info"] = reference.execution_info()
    result["complete"] = True
    original.save(args.output, result)
    print("Independent original public-subset reference complete: " + str(args.output), flush=True)
    server = ThreadingHTTPServer(("127.0.0.1", args.serve_port), original.Handler)
    server.reference = reference
    print(f"Independent public-subset search: http://127.0.0.1:{args.serve_port}/search", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
