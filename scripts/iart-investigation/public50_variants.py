# @author Vajihe Ansari
# @version 1.0.0
"""Diagnostic historical preprocessing on the ten mapped existing local images."""

import io
import json
import sys

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
from PIL import Image

from common import OUTPUT, metrics, original_reference, public_vector, read, save, tensor_record
from preprocessing import infer_tensor, prepare


def main():
    root = OUTPUT / "public50-variants"
    if (root / "results.json").exists():
        raise ValueError("Completed public subset diagnostic already exists")
    inventory = read(OUTPUT / "data/inventory-50.json")
    images = [image for image in inventory["images"] if image["public_embedding_available"]]
    save(root / "plan.json", {"ids": [image["id"] for image in images],
                              "variants": ["existing_full_historical244", "simulated_cache1024jpeg_pinned244", "simulated_cache1024jpeg_historical244"],
                              "scope": "Diagnostic only on existing supplied bytes; no new unknown-rights public image downloads. Simulated cache is not claimed to equal public indexed bytes."})
    reference = original_reference()
    rows, vectors = [], []
    for ordinal, image in enumerate(images):
        public = public_vector(read(image["public_entry_file"])["entry"])
        with Image.open(image["path"]) as opened:
            pixels = np.asarray(opened.convert("RGB"))
        resized = reference.utils.image_resize(pixels, max_dim=1024)
        buffer = io.BytesIO()
        imageio.imwrite(buffer, resized, format="jpeg")
        cached = reference.utils.image_normalize(imageio.imread(io.BytesIO(buffer.getvalue())))
        for name, value, method in (("existing_full_historical244", pixels, "historical"),
                                    ("simulated_cache1024jpeg_pinned244", cached, "pinned"),
                                    ("simulated_cache1024jpeg_historical244", cached, "historical")):
            tensor = prepare(reference, value, method, 244, Image.Resampling.BICUBIC)
            feature = infer_tensor(reference, tensor)
            rows.append({"id": image["id"], "variant": name, "model_tensor": tensor_record(tensor),
                         "versus_public": metrics(public, feature), "content_identity_verified": False})
            vectors.append({"id": image["id"], "variant": name, "feature": feature})
        print(f"Mapped local/public variants {ordinal+1}/{len(images)}", flush=True)
    groups = []
    for variant in dict.fromkeys(row["variant"] for row in rows):
        selected = [row["versus_public"] for row in rows if row["variant"] == variant]
        groups.append({"variant": variant, "count": len(selected), "mean_public_cosine": float(np.mean([row["cosine"] for row in selected])),
                       "minimum_public_cosine": min(row["cosine"] for row in selected),
                       "max_component_error": max(row["max_absolute_difference"] for row in selected),
                       "within_tolerance": sum(row["within_original_tolerance"] for row in selected)})
    save(root / "vectors.json", vectors)
    save(root / "results.json", {"complete_available_subset": True, "unmapped_public_samples": 40, "summaries": groups, "rows": rows})
    print(json.dumps(groups, indent=2), flush=True)


if __name__ == "__main__":
    main()
