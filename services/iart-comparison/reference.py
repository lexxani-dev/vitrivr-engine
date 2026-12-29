# @author Vajihe Ansari
# @version 1.0.0
"""Run unmodified pinned iART classifier plugins against a real RedisAI server.

This reference deliberately does not import the vitrivr HTTP bridge, its runtime
adapter, PyTorch, or its saved predictions. RedisAI executes the archived graphs.
"""

import argparse
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path, PurePosixPath
import platform
import subprocess
import sys
import time
import zipfile

sys.dont_write_bytecode = True

REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
PARENT_REVISION = "895da77249cddde27ea5d38c1941766d15e8aa4f"
SOURCE_ARCHIVE_SHA256 = "88c9d869ca8ad3b79ae5b359a9ec829aaa2c7605092fe8f7fa8e69b80242d0fa"
IMAGE = "redislabs/redisai@sha256:91bdcdaba683ecb3de6e481fde735fa93670679a5cdcdad518ebd4b79653232b"
MODULES = {
    "IconclassCLIPClassifier": "iconclass_clip",
    "IconclassLSTMClassifier": "iconclass_lstm",
    "KaggleResnetClassifier": "kaggle_classifier",
    "IMet2020ResnetClassifier": "imet2020_resnet",
    "ImageNetResnetClassifier": "imagenet_resnet",
}


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify_checkout(root, archive):
    """Check original Python/config files without importing any bridge helper."""
    if digest(archive) != SOURCE_ARCHIVE_SHA256:
        raise RuntimeError("Original source archive differs from the reviewed pinned archive")
    prefix = "iart-indexer-" + REVISION + "/"
    checked = 0
    with zipfile.ZipFile(archive) as source:
        for name in source.namelist():
            if not name.startswith(prefix):
                raise RuntimeError("Source archive does not contain the pinned revision")
            relative = name[len(prefix):]
            if not relative or name.endswith("/"):
                continue
            if not (relative.endswith(".py") or relative == "config.json"):
                continue
            original = source.read(name).replace(b"\r\n", b"\n")
            local = root.joinpath(*PurePosixPath(relative).parts).read_bytes().replace(b"\r\n", b"\n")
            if original != local:
                raise RuntimeError("Original source has changed: " + relative)
            checked += 1
    return checked


def jsonable(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, dict):
        return {str(jsonable(key)): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    return value


def save(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def inspect_runtime(container, host, port, client):
    """Verify the actual container image and the loopback endpoint it publishes."""
    if host not in ("127.0.0.1", "localhost"):
        raise RuntimeError("The comparison reference must use the local dedicated container")
    detail = json.loads(subprocess.check_output(["docker", "inspect", container], text=True))[0]
    if not detail["State"]["Running"]:
        raise RuntimeError("The reference container is not running")
    published = detail["NetworkSettings"]["Ports"].get("6379/tcp") or []
    if not any(item["HostIp"] == "127.0.0.1" and item["HostPort"] == str(port) for item in published):
        raise RuntimeError("The reference endpoint is not the dedicated container's loopback binding")
    image = json.loads(subprocess.check_output(["docker", "image", "inspect", detail["Image"]], text=True))[0]
    digests = image.get("RepoDigests") or []
    if IMAGE not in digests:
        raise RuntimeError("The running container does not use the verified original RedisAI image digest")
    return {
        "image": IMAGE, "image_digest": IMAGE.split("@", 1)[1],
        "container_id": detail["Id"], "container_image_id": detail["Image"],
        "image_repo_digests": digests, "image_created": image.get("Created"),
        "container_started": detail["State"]["StartedAt"],
        "host": host, "port": port, "published_ports": published,
        "redis_run_id": client.info()["run_id"],
    }


def read_manifest(path, expected_images=None):
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    images = manifest.get("images")
    if manifest.get("indexer_revision") != REVISION or not isinstance(images, list) or not images:
        raise ValueError("Use a nonempty image manifest from the pinned vitrivr run")
    if expected_images is not None and len(images) != expected_images:
        raise ValueError(f"Expected {expected_images} images, found {len(images)}")
    paths = {Path(entry["path"]).resolve() for entry in images}
    if len(paths) != len(images):
        raise ValueError("Duplicate image path in the vitrivr manifest")
    return images


def run(args):
    if args.output.resolve().drive.upper() != "D:":
        raise RuntimeError("Reference outputs must remain on D:")
    images = read_manifest(args.manifest, args.expected_images)
    if args.output.exists():
        raise FileExistsError("Use a new --output path to preserve the saved reference")
    import imageio.v2 as imageio
    import redisai

    checked = verify_checkout(args.source_root, args.source_archive)
    if "torchscript_runtime" in sys.modules or "torch" in sys.modules:
        raise RuntimeError("The independent reference must not load the local TorchScript adapter")
    client = redisai.Client(host=args.host, port=args.port, socket_timeout=600)
    if not client.ping():
        raise RuntimeError("RedisAI reference server is unavailable")
    inspected_runtime = inspect_runtime(args.container, args.host, args.port, client)
    modules = jsonable(client.execute_command("MODULE", "LIST"))
    if not any("ai" in entry for entry in modules):
        raise RuntimeError("The reference requires the genuine RedisAI server module")
    deployment = json.loads((args.source_root / "config.json").read_text(encoding="utf-8"))
    configurations = {item["type"]: dict(item["params"]) for item in deployment["classifiers"] if item["type"] in MODULES}
    if set(configurations) != set(MODULES):
        raise RuntimeError("The original configuration does not contain all five classifiers")
    assets = {}
    for name, configuration in configurations.items():
        if configuration["model_device"] != "cpu":
            raise RuntimeError("Expected the original CPU deployment")
        configuration["host"], configuration["port"] = args.host, args.port
        for key, value in list(configuration.items()):
            if key.endswith("_file") and value is not None:
                relative = PurePosixPath(value).relative_to("/data/models").as_posix()
                asset = args.models_root.joinpath(*PurePosixPath(relative).parts).resolve(strict=True)
                if not asset.is_relative_to(args.models_root.resolve()):
                    raise RuntimeError("Model asset escaped models root")
                assets[relative] = digest(asset)
                configuration[key] = str(asset)
    if len(assets) != 11:
        raise RuntimeError("Expected exactly eleven original classifier assets")
    existing = {jsonable(item[0]) for item in client.modelscan()}
    collisions = existing & {configuration["model_name"] for configuration in configurations.values()}
    if collisions:
        raise RuntimeError("Restart the dedicated reference container before this run; models already loaded: " + str(sorted(collisions)))
    # No model code, inference implementation or inference results are shared
    # with the vitrivr bridge. These are genuine package imports.
    sys.path.insert(0, str(args.source_root / "src"))
    utils = importlib.import_module("iart_indexer.utils")
    plugins = {}
    for name, module_name in MODULES.items():
        print("Loading original " + name, flush=True)
        module = importlib.import_module("iart_indexer.plugins.classifier." + module_name)
        plugins[name] = getattr(module, name)(config=configurations[name])
    info = client.info()
    module_versions = [dict(zip(entry[::2], entry[1::2])) for entry in modules]
    ai_version = next(item["ver"] for item in module_versions if item.get("name") == "ai")
    runtime = {
        "kind": "redisai", "image": IMAGE, "container": args.container,
        "image_digest": IMAGE.split("@", 1)[1], "redisai_version": str(ai_version),
        "original_compose_tag": "redislabs/redisai:edge-cpu-bionic",
        "parent_revision": PARENT_REVISION,
        "redis_version": info.get("redis_version"), "modules": modules,
        "python": platform.python_version(),
        "packages": {name: importlib.metadata.version(name) for name in ("redisai", "redis", "ml2rt", "numpy", "scipy", "Pillow", "imageio", "protobuf")},
        "source_files_verified": checked,
        "input_decoder": "Java ImageIO PNG transport" if args.transport_directory else "Python imageio original JPEG",
        "settings_changes": ["Loopback port 6380 replaces original port 6379", "Redis proto-max-bulk-len increased to 1 GiB for the unchanged 606 MB CLIP graph"],
    }
    runtime.update(inspected_runtime)
    result = {"runtime": runtime, "indexer_revision": REVISION, "assets": assets, "images": [], "complete": False}
    for ordinal, entry in enumerate(images, start=1):
        original_path = Path(entry["path"]).resolve(strict=True)
        if digest(original_path) != entry["sha256"]:
            raise RuntimeError("Test image differs from the completed vitrivr run: " + str(original_path))
        path = args.transport_directory / f"{ordinal:02d}.png" if args.transport_directory else original_path
        image = utils.image_normalize(imageio.imread(path))
        image_result = {
            "id": f"{ordinal:02d}", "filename": original_path.name, "path": str(original_path),
            "source_sha256": entry["sha256"], "input_path": str(path), "input_sha256": digest(path),
            "shape": list(image.shape), "dtype": str(image.dtype), "classifiers": {},
        }
        for name, plugin in plugins.items():
            started = time.monotonic()
            response = plugin([image])._annotations[0][0]
            concepts = [{"label": item.concept, "type": item.type, "score": float(item.prob)} for item in response.classifier.concepts]
            image_result["classifiers"][name] = {
                "classifier": name, "plugin": response.plugin, "version": response.version,
                "indexer_revision": REVISION, "concepts": concepts, "count": len(concepts),
            }
            print(f"{ordinal:02d} {original_path.name} / {name}: {len(concepts)} concepts ({time.monotonic()-started:.3f}s)", flush=True)
        result["images"].append(image_result)
        save(args.output, result)
    result["runtime"]["redis_info_ai"] = jsonable(client.execute_command("INFO", "ai"))
    result["runtime"]["model_info"] = {
        name: jsonable(client.execute_command("AI.INFO", configuration["model_name"]))
        for name, configuration in configurations.items()
    }
    for name, values in result["runtime"]["model_info"].items():
        info = dict(zip(values[::2], values[1::2]))
        if info.get("calls") != len(images) or info.get("errors") != 0:
            save(args.output, result)
            raise RuntimeError(f"Expected {len(images)} successful reference calls for {name}")
    result["complete"] = True
    save(args.output, result)
    print("Reference complete: " + str(args.output), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path("D:/vitrivr-iart/sources/indexer/iart-indexer-" + REVISION))
    parser.add_argument("--source-archive", type=Path, default=Path("D:/vitrivr-iart/sources/indexer.zip"))
    parser.add_argument("--models-root", type=Path, default=Path("D:/vitrivr-iart/models"))
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--expected-images", type=int, help="Reject a manifest of a different size before loading models")
    parser.add_argument("--transport-directory", type=Path)
    parser.add_argument("--output", type=Path, default=Path("D:/vitrivr-iart/comparison/reference.json"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=6380)
    parser.add_argument("--container", default="iart-original-redisai")
    parser.add_argument("--attach-provenance", action="store_true", help="Verify and attach container evidence to an existing completed run without repeating inference")
    args = parser.parse_args()
    if args.attach_provenance:
        import redisai

        result = json.loads(args.output.read_text(encoding="utf-8"))
        if not result.get("complete") or result["runtime"]["kind"] != "redisai" or result["indexer_revision"] != REVISION:
            raise RuntimeError("Expected a completed genuine RedisAI reference record")
        client = redisai.Client(host=args.host, port=args.port, socket_timeout=600)
        result["runtime"].update(inspect_runtime(args.container, args.host, args.port, client))
        result["runtime"]["provenance_attachment"] = "Container identity verified after the initial run; no inference output changed. Later runs verify before loading models."
        save(args.output, result)
    else:
        run(args)


if __name__ == "__main__":
    main()
