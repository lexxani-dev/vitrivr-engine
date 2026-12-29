# @author Vajihe Ansari
# @version 1.0.0
"""Compare legitimate, explicitly acquired renditions with stored public vectors."""

import argparse
import io
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
from PIL import Image

from common import OUTPUT, PUBLIC_CAPTURE, metrics, original_reference, public_vector, read, save, tensor_record
from preprocessing import infer_tensor, prepare


def run(source_manifest=None):
    target = OUTPUT / "renditions"
    if (target / "results.json").exists():
        raise ValueError("Completed rendition evidence already exists")
    inventory = read(OUTPUT / "data/authorized-renditions-17.json")["images"]
    sources = {} if source_manifest is None else {row["id"]: row for row in read(source_manifest)}
    save(target / "plan.json", {
        "cohort": [item["id"] for item in inventory],
        "variants": ["public_preview_pinned244", "public_preview_pinned224", "museum_preview_historical244",
                     "provider_original_pinned244", "provider_original_historical244", "provider_cache1024jpeg_historical244"],
        "scope": "All available authorized renditions in the fixed17 cohort; no source images selected by score. Diagnostics only, no deployment or threshold/model changes.",
        "cache_simulation": "Original utils.image_resize(max_dim=1024) followed by imageio default JPEG write/read, then historical short-side244 resize and224center crop",
    })
    reference = original_reference()
    public = {row["id"]: public_vector(row["get_entry"]) for row in read(PUBLIC_CAPTURE / "rights-selected-entries.json")}
    rows, vectors = [], []
    for index, item in enumerate(inventory):
        candidates = []
        preview = item.get("public_display_preview", {})
        if preview.get("available"):
            candidates += [("public_preview_pinned244", preview["path"], "pinned", 244, False),
                           ("public_preview_pinned224", preview["path"], "pinned", 224, False)]
        museum = item.get("independent_museum_preview", {})
        if museum.get("source_preview"):
            candidates += [("museum_preview_historical244", museum["source_preview"], "historical", 244, False)]
        source = sources.get(item["id"], {})
        if source.get("available"):
            candidates += [("provider_original_pinned244", source["path"], "pinned", 244, False),
                           ("provider_original_historical244", source["path"], "historical", 244, False),
                           ("provider_cache1024jpeg_historical244", source["path"], "historical", 244, True)]
        for name, path, method, dimension, cache in candidates:
            with Image.open(path) as opened:
                # Original remote download uses pilmode=RGB. Existing public
                # cached previews are already RGB; no EXIF transpose is inserted.
                pixels = np.asarray(opened.convert("RGB"))
            input_record = tensor_record(pixels)
            if cache:
                pixels = reference.utils.image_resize(pixels, max_dim=1024)
                buffer = io.BytesIO()
                imageio.imwrite(buffer, pixels, format="jpeg")
                encoded = buffer.getvalue()
                simulated = target / "cache-simulation" / (item["id"] + ".jpg")
                simulated.parent.mkdir(parents=True, exist_ok=True)
                simulated.write_bytes(encoded)
                pixels = reference.utils.image_normalize(imageio.imread(io.BytesIO(encoded)))
            tensor = prepare(reference, pixels, method, dimension, Image.Resampling.BICUBIC)
            feature = infer_tensor(reference, tensor)
            row = {"id": item["id"], "variant": name, "input_path": path, "decoded_source_tensor": input_record,
                   "model_tensor": tensor_record(tensor), "versus_public": metrics(public[item["id"]], feature),
                   "source_identity": "Museum previews can crop the original composition; provider content may have changed. No claim of historical indexed-byte identity."}
            if index < 3:
                example = target / "representatives" / item["id"]
                example.mkdir(parents=True, exist_ok=True)
                Image.fromarray(tensor).save(example / (name + ".png"))
                np.save(example / (name + ".npy"), tensor, allow_pickle=False)
                row["saved_tensor"] = str(example / (name + ".npy"))
            rows.append(row)
            vectors.append({"id": item["id"], "variant": name, "feature": feature})
        save(target / "progress.json", {"completed_images": index + 1, "rows": rows})
        print(f"Rendition diagnostics {index+1}/17: {item['id']}", flush=True)
    summaries = []
    for name in dict.fromkeys(row["variant"] for row in rows):
        group = [row["versus_public"] for row in rows if row["variant"] == name]
        summaries.append({"variant": name, "available_count": len(group),
                          "mean_public_cosine": float(np.mean([row["cosine"] for row in group])),
                          "minimum_public_cosine": min(row["cosine"] for row in group),
                          "maximum_public_l2": max(row["l2"] for row in group),
                          "maximum_public_component_error": max(row["max_absolute_difference"] for row in group),
                          "public_matches_within_tolerance": sum(row["within_original_tolerance"] for row in group)})
    save(target / "vectors.json", vectors)
    save(target / "results.json", {"complete_available_renditions": True, "all_historical_source_inputs_available": len(sources) == 17 and all(row.get("available") for row in sources.values()),
                                   "summaries": summaries, "rows": rows, "assets": reference.assets, "runtime": reference.runtime})
    print(json.dumps(summaries, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path)
    run(parser.parse_args().source_manifest)
