# @author Vajihe Ansari
# @version 1.0.0
"""Reference-based format regressions, including the actual production source path."""

import argparse
import base64
import datetime
import importlib.util
import io
import json
import mimetypes
from pathlib import Path
import re
import socket
import sys

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/iart-investigation"))
from common import metrics, original_reference, read, save, tensor_record

specification = importlib.util.spec_from_file_location("preserved_retrieval", ROOT / "services/iart-retrieval/evaluate.py")
retrieval = importlib.util.module_from_spec(specification)
specification.loader.exec_module(retrieval)


def generate(run):
    root = run / "codec-regression-v2"
    if (root / "reference.json").exists():
        raise ValueError("Codec reference evidence already exists")
    folder = root / "fixtures"
    folder.mkdir(parents=True, exist_ok=True)
    yy, xx = np.indices((263, 279))
    rgb = np.stack(((xx * 5 + yy) % 256, (yy * 7 + xx * 2) % 256, (xx ^ yy) % 256), axis=-1).astype(np.uint8)
    rgba = np.concatenate((rgb, (((xx + yy) % 256).astype(np.uint8))[..., None]), axis=-1)
    gray = ((xx * 3 + yy * 2) % 256).astype(np.uint8)
    inventory = read(Path("D:/vitrivr-iart/investigation-20261116/data/inventory-50.json"))
    profiled = next(item for item in inventory["images"] if item["filename"] == "architecture_04.jpg")
    with Image.open(profiled["path"]) as original:
        profile = original.info["icc_profile"]
    cases = [
        ("rgb_plain.jpg", Image.fromarray(rgb), {}),
        ("rgb_icc.jpg", Image.fromarray(rgb), {"icc_profile": profile}),
        ("grayscale.jpg", Image.fromarray(gray), {}),
        ("rgba.png", Image.fromarray(rgba), {}),
        ("rgb_plain.png", Image.fromarray(rgb), {}),
        ("rgb_icc.png", Image.fromarray(rgb), {"icc_profile": profile}),
        ("palette.png", Image.fromarray(rgb).convert("P"), {}),
        ("rgb.tiff", Image.fromarray(rgb), {}),
        ("grayscale.tiff", Image.fromarray(gray), {}),
        ("cmyk.jpg", Image.fromarray(rgb).convert("CMYK"), {}),
    ]
    images = []
    for filename, image, options in cases:
        path = folder / filename
        image.save(path, **options)
        with Image.open(path) as reopened:
            mode, bands = reopened.mode, reopened.getbands()
        images.append({"id": "codec_" + path.name.replace(".", "_"), "filename": filename, "path": str(path),
                       "sha256": retrieval.digest(path), "mode": mode, "bands": list(bands),
                       "input_path": str(path), "input_sha256": retrieval.digest(path)})
    save(root / "fixture-manifest.json", {"indexer_revision": retrieval.REVISION, "images": images,
                                           "reason": "Deterministic encoded inputs generated on D: only; native upstream decoding is the reference. No model accuracy changes.",
                                           "cmyk_limit": "Original native imageio returns CMYK channels; upstream image_normalize keeps the first3 channels. This existing behavior is reproduced, not silently corrected to sRGB."})
    reference = original_reference()
    rows = []
    for image in images:
        pixels = reference.utils.image_normalize(imageio.imread(image["path"]))
        tensor = reference.utils.image_crop(reference.utils.image_resize(pixels, max_dim=None, min_dim=244), [224, 224])
        original = list(reference.image_plugin([pixels])._annotations[0][0].feature.feature)
        mime = mimetypes.guess_type(image["path"])[0] or "image/" + Path(image["path"]).suffix.lstrip(".")
        data = "data:" + mime + ";base64," + base64.b64encode(Path(image["path"]).read_bytes()).decode("ascii")
        observed = retrieval.request_json("http://127.0.0.1:5010/extract/clip_image", {"data": data}, form=True)
        rows.append({**image, "decoded_pixels": tensor_record(pixels), "model_input": tensor_record(tensor),
                     "original_feature": original, "bridge_feature": observed, "comparison": metrics(original, observed)})
        print("Codec native/bridge reference: " + image["filename"], flush=True)
    save(root / "reference.json", {"complete": True, "cases": rows, "all_passed": all(row["comparison"]["within_original_tolerance"] for row in rows),
                                    "all_float32_exact": all(row["comparison"]["float32_bit_exact"] for row in rows),
                                    "runtime": reference.runtime, "assets": reference.assets})
    print(root / "reference.json", flush=True)


def production(run):
    root = run / "codec-regression-v2"
    if (root / "production-results.json").exists():
        raise ValueError("Completed production codec evidence already exists")
    reference = read(root / "reference.json")
    fixture = read(root / "fixture-manifest.json")
    if len({image["id"] for image in fixture["images"]}) != len(fixture["images"]):
        raise ValueError("Every codec fixture must have a unique complete-filename identity")
    # Pin the true upstream encoded-byte indexing path rather than assuming
    # that a filename and an in-memory stream always select the same codec.
    sys.path.insert(0, "D:/vitrivr-iart/sources/indexer/iart-indexer-4e918250230594c7c09f26ab96cd664b7a392870/src")
    from iart_indexer import utils
    initial = {image["id"]: image for image in reference["cases"]}
    decoder_rows = []
    for image in fixture["images"]:
        encoded = Path(image["path"]).read_bytes()
        raw = utils.image_normalize(imageio.imread(encoded))
        buffered = utils.image_normalize(imageio.imread(io.BytesIO(encoded)))
        by_path = utils.image_normalize(imageio.imread(image["path"]))
        decoder_rows.append({"id": image["id"], "filename": image["filename"],
                             "raw_encoded_upstream": tensor_record(raw), "bytesio_production": tensor_record(buffered),
                             "file_path_initial_reference": tensor_record(by_path),
                             "raw_vs_bytesio_identical": raw.shape == buffered.shape and bool(np.array_equal(raw, buffered)),
                             "raw_vs_file_path_identical": raw.shape == by_path.shape and bool(np.array_equal(raw, by_path)),
                             "preserved_reference_pixels_match": initial[image["id"]]["decoded_pixels"] == tensor_record(raw)})
    save(root / "encoded-decode-paths.json", {"upstream_method": "Pinned IndexingJob: imageio.imread(raw encoded bytes), then image_normalize",
                                              "production_method": "imageio.imread(BytesIO(payload)), then image_normalize",
                                              "initial_reference_method": "File-path decode retained and explicitly verified",
                                              "cases": decoder_rows})
    if not all(row["raw_vs_bytesio_identical"] and row["preserved_reference_pixels_match"] for row in decoder_rows):
        raise ValueError("Codec differs from upstream raw-byte reference; inspect encoded-decode-paths.json before comparison")
    child = root / "production"
    child.mkdir(exist_ok=True)
    manifest = read(run / "manifest.json")
    schema = "iart_codec_" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    config = read(run / "schema.json")
    config["schemas"] = {schema: next(iter(config["schemas"].values()))}
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        config["api"]["port"] = listener.getsockname()[1]
    ingestion = read(run / "ingestion.json")
    ingestion["schema"] = schema
    paths = [Path(image["path"]) for image in fixture["images"]]
    ingestion["operators"]["enumerator"]["parameters"].update(path=str(root / "fixtures"), depth="1", limit=str(len(paths)),
                                                               regex="(?:" + "|".join(re.escape(str(path)) for path in paths) + ")")
    save(child / "schema.json", config)
    save(child / "ingestion.json", ingestion)
    save(child / "manifest.json", {**manifest, "images": fixture["images"], "schema": schema, "port": config["api"]["port"]})
    process, base, name = retrieval.start_engine(child)
    try:
        retrieval.ensure_ingestion(child, process, base, name)
        stored = retrieval.read_persisted(child)
    finally:
        retrieval.stop_engine(process, child)
    originals = {image["id"]: image for image in reference["cases"]}
    rows = [{"id": image["id"], "filename": originals[image["id"]]["filename"],
             **metrics(originals[image["id"]]["original_feature"], image["vector"])} for image in stored]
    hashes = {image["sha256"]: image["id"] for image in fixture["images"]}
    events = [read(path) for path in (run / "transport-audit").glob("*/event.json")]
    mapped = [event for event in events if event.get("kind") == "image" and event.get("payload_sha256") in hashes]
    seen = {hashes[event["payload_sha256"]] for event in mapped}
    result = {"complete": True, "schema": schema, "count": len(stored), "cases": rows,
              "all_passed": len(stored) == len(originals) and all(row["within_original_tolerance"] for row in rows),
              "all_float32_exact": all(row["float32_bit_exact"] for row in rows),
              "actual_original_byte_requests_observed": len(seen), "request_hashes_match_original_fixtures": seen == set(originals)}
    save(root / "production-results.json", result)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--generate", action="store_true")
    action.add_argument("--production", action="store_true")
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.drive.upper() != "D:":
        parser.error("All generated fixtures/results must remain on D:")
    generate(run) if args.generate else production(run)
