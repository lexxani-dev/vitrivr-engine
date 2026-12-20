# @author Vajihe Ansari
# @version 1.0.0
"""Predeclared original/historical preprocessing diagnostics, not production tuning."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import uuid

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageOps

from common import OUTPUT, PUBLIC_CAPTURE, PUBLIC_RUN, metrics, original_reference, public_vector, read, save, tensor_record


VARIANTS = (
    ("pinned_config_min244", "pinned", 244, None),
    ("pinned_default_min224", "pinned", 224, None),
    ("historical_short244_bicubic", "historical", 244, Image.Resampling.BICUBIC),
    ("historical_short224_bicubic", "historical", 224, Image.Resampling.BICUBIC),
    ("historical_short244_bilinear", "historical", 244, Image.Resampling.BILINEAR),
    ("historical_short244_lanczos", "historical", 244, Image.Resampling.LANCZOS),
)


def prepare(reference, pixels, kind, dimension, interpolation):
    if kind == "pinned":
        resized = reference.utils.image_resize(pixels, max_dim=None, min_dim=dimension)
    else:
        # The upstream pre-6369092 helper used min(1, ratio). Preserve its shape
        # precision/truncation and center crop; this is an isolated historical test.
        shape = np.asarray(pixels.shape[:2], dtype=np.float32)
        scale = min(1, dimension / min(shape))
        dimensions = np.asarray(shape * scale, dtype=np.int32)
        resized = np.asarray(Image.fromarray(pixels).resize(tuple(dimensions[::-1]), resample=interpolation))
    return reference.utils.image_crop(resized, [224, 224])


def infer_tensor(reference, tensor):
    job = "investigation_" + uuid.uuid4().hex
    try:
        reference.client.tensorset(job, tensor)
        reference.client.modelrun(reference.configs["image"]["model_name"], job, job + "_out")
        raw = reference.client.tensorget(job + "_out")[0, ...]
        # Identical normalization to the original ClipEmbeddingFeature.call.
        output = raw / np.linalg.norm(np.asarray(raw))
        return output.tolist()
    finally:
        reference.client.delete(job, job + "_out")


def experiment():
    root = OUTPUT / "preprocessing"
    if (root / "results.json").exists():
        raise ValueError("Completed preprocessing evidence already exists; preserve it")
    save(root / "plan.json", {"variants": [dict(name=name, resize=kind, min_dim=dimension, interpolation=None if resample is None else resample.name)
                                             for name, kind, dimension, resample in VARIANTS],
                               "scope": "Diagnostic only. Production source/config/models stay unchanged; no best variant is deployed.",
                               "reference": "Exact original RedisAI CPU graph; new verified-reference process and unique tensor keys",
                               "extra_inputs": "Only previously acquired rights-qualified iART cached JPEGs and independently verified museum previews"})
    reference = original_reference()
    original = {item["id"]: item for item in read(PUBLIC_RUN / "reference.json")["images"]}
    public = {item["id"]: public_vector(item["get_entry"]) for item in read(PUBLIC_CAPTURE / "rights-selected-entries.json")}
    manifest = read(PUBLIC_RUN / "manifest.json")
    rows, vectors = [], []
    for ordinal, image in enumerate(manifest["images"]):
        pixels = reference.utils.image_normalize(imageio.imread(image["path"]))
        with Image.open(image["path"]) as opened:
            exif = opened.getexif().get(274)
            rgb = np.asarray(opened.convert("RGB"))
            oriented = np.asarray(ImageOps.exif_transpose(opened).convert("RGB"))
        metadata = {"exif_orientation": exif, "imageio_equals_rgb": bool(np.array_equal(pixels, rgb)),
                    "exif_transpose_changes_pixels": not np.array_equal(rgb, oriented),
                    "input_shape": list(pixels.shape), "source_sha256": image["sha256"]}
        for name, kind, dimension, interpolation in VARIANTS:
            tensor = prepare(reference, pixels, kind, dimension, interpolation)
            feature = infer_tensor(reference, tensor)
            record = {"id": image["id"], "variant": name, "input": metadata, "model_tensor": tensor_record(tensor),
                      "versus_public": metrics(public[image["id"]], feature),
                      "versus_preserved_original": metrics(original[image["id"]]["feature"], feature)}
            if ordinal < 3:
                target = root / "representatives" / image["id"]
                target.mkdir(parents=True, exist_ok=True)
                Image.fromarray(tensor).save(target / (name + ".png"))
                np.save(target / (name + ".npy"), tensor, allow_pickle=False)
                record["saved_tensor"] = str(target / (name + ".npy"))
            rows.append(record)
            vectors.append({"id": image["id"], "variant": name, "feature": feature})
        save(root / "progress.json", {"completed_images": ordinal + 1, "rows": rows})
        print(f"Preprocessing diagnostics {ordinal + 1}/{len(manifest['images'])}: {image['id']}", flush=True)
    summaries = []
    for name, *_ in VARIANTS:
        selected = [row for row in rows if row["variant"] == name]
        summaries.append({"variant": name, "count": len(selected),
                          "public_matches_within_tolerance": sum(row["versus_public"]["within_original_tolerance"] for row in selected),
                          "mean_public_cosine": float(np.mean([row["versus_public"]["cosine"] for row in selected])),
                          "minimum_public_cosine": min(row["versus_public"]["cosine"] for row in selected),
                          "maximum_public_l2": max(row["versus_public"]["l2"] for row in selected),
                          "maximum_public_component_error": max(row["versus_public"]["max_absolute_difference"] for row in selected),
                          "preserved_original_bit_exact": sum(row["versus_preserved_original"]["float32_bit_exact"] for row in selected)})
    save(root / "vectors.json", vectors)
    save(root / "results.json", {"complete": True, "runtime": reference.runtime, "assets": reference.assets,
                                  "summaries": summaries, "rows": rows,
                                  "claim": "An observed numeric match supports effective preprocessing compatibility; it does not identify the public server commit or deployment history."})
    with (root / "metrics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["id", "variant", "dimension", "cosine", "l2", "max_absolute_difference", "within_original_tolerance"])
        writer.writeheader()
        for row in rows:
            writer.writerow({"id": row["id"], "variant": row["variant"], **{key: row["versus_public"][key] for key in writer.fieldnames[2:]}})
    print(json.dumps(summaries, indent=2), flush=True)


if __name__ == "__main__":
    experiment()
