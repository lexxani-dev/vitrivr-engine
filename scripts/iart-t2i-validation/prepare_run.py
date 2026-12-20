# @author Vajihe Ansari
# @version 1.0.0
"""Prepare immutable source images for normal post-fix iART production ingestion."""

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import socket
import sys

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parents[2]
ROOT = Path("D:/vitrivr-iart/t2i-validation/runs")
INVENTORY = Path("D:/vitrivr-iart/investigation-20261116/data/inventory-50.json")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    source = read(INVENTORY)
    if len(source["images"]) != 50 or len({image["id"] for image in source["images"]}) != 50:
        raise ValueError("Use exactly the existing fifty inventoried source images")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    run = ROOT / stamp
    (run / "images").mkdir(parents=True, exist_ok=False)
    images = []
    for image in source["images"]:
        path = Path(image["path"]).resolve(strict=True)
        if digest(path) != image["sha256"]:
            raise ValueError("Existing source image changed: " + str(path))
        target = run / "images" / (image["id"] + path.suffix)
        shutil.copyfile(path, target)
        if digest(target) != image["sha256"]:
            raise ValueError("Source copy changed image bytes")
        images.append({**image, "path": str(target), "original_source_path": str(path),
                       "input_path": str(target), "input_sha256": image["sha256"]})
    schema_name = "iart_t2i_" + stamp
    config = read(REPO / "example-configs/iart-retrieval/schema.json")
    definition = next(iter(config["schemas"].values()))
    config["schemas"] = {schema_name: definition}
    definition["fields"]["iartclip"]["parameters"].update(imageInput="source", host="http://127.0.0.1:5010")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        config["api"]["port"] = listener.getsockname()[1]
    ingestion = read(REPO / "example-configs/iart-retrieval/ingestion.json")
    ingestion["schema"] = schema_name
    ingestion["operators"].pop("decoder", None)
    ingestion["operations"].pop("decoder", None)
    ingestion["operations"]["persist"]["inputs"] = ["enumerator"]
    ingestion["operators"]["enumerator"]["parameters"].update(
        path=str(run / "images"), depth="1", limit="50",
        regex="(?:" + "|".join(re.escape(image["path"]) for image in images) + ")")
    manifest = {**source, "images": images, "schema": schema_name, "port": config["api"]["port"],
                "collection_id": "iart-t2i-source50-" + stamp,
                "reference_url": "http://127.0.0.1:5011", "audit_proxy": "http://127.0.0.1:5010",
                "notes": ["Exact existing fifty source files, copied byte-for-byte; no pixel normalization, ICC removal or replacement PNGs.",
                          "Normal production source-mode CLIP extractor sends original bytes to original Python decoder.",
                          "Evaluation-only proxy forwards request/response bytes unchanged and derives source-stage trace evidence from observed payloads.",
                          "Production image model/configured244 crop unchanged; historical public variants are not used.",
                          "Existing seventeen-image and earlier fifty-image artifacts remain preserved."]}
    save(run / "manifest.json", manifest)
    save(run / "schema.json", config)
    save(run / "ingestion.json", ingestion)
    print(run, flush=True)


if __name__ == "__main__":
    prepare()
