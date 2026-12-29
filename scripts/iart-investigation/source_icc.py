# @author Vajihe Ansari
# @version 1.0.0
"""One isolated color-management counterfactual on authorized provider sources."""

import io
import json
import sys

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageCms

from common import OUTPUT, PUBLIC_CAPTURE, metrics, original_reference, public_vector, read, save, tensor_record
from preprocessing import infer_tensor, prepare


def main():
    root = OUTPUT / "source-icc"
    if (root / "results.json").exists():
        raise ValueError("Completed ICC-source diagnostic already exists")
    sources = read(OUTPUT / "data/source-renditions-17.json")
    save(root / "plan.json", {"ids": [image["id"] for image in sources],
                              "variants": ["provider_icc_to_srgb_historical244", "provider_icc_to_srgb_cache1024jpeg_historical244"],
                              "reason": "Source originals have embedded eciRGB profiles; cached public JPEGs have none. Test explicit color conversion as one documented counterfactual.",
                              "scope": "Diagnostic only. This is not asserted to be the original public or pinned ingestion behavior. No existing file/model/pipeline is changed."})
    reference = original_reference()
    public = {row["id"]: public_vector(row["get_entry"]) for row in read(PUBLIC_CAPTURE / "rights-selected-entries.json")}
    rows, vectors = [], []
    for ordinal, source in enumerate(sources):
        with Image.open(source["path"]) as opened:
            profile = ImageCms.ImageCmsProfile(io.BytesIO(opened.info["icc_profile"]))
            description = ImageCms.getProfileDescription(profile).strip()
            converted = ImageCms.profileToProfile(opened, profile, ImageCms.createProfile("sRGB"), outputMode="RGB")
            pixels = np.asarray(converted)
        for cache in (False, True):
            name = "provider_icc_to_srgb_" + ("cache1024jpeg_" if cache else "") + "historical244"
            current = pixels
            if cache:
                resized = reference.utils.image_resize(current, max_dim=1024)
                buffer = io.BytesIO()
                imageio.imwrite(buffer, resized, format="jpeg")
                current = imageio.imread(io.BytesIO(buffer.getvalue()))
            tensor = prepare(reference, current, "historical", 244, Image.Resampling.BICUBIC)
            feature = infer_tensor(reference, tensor)
            rows.append({"id": source["id"], "variant": name, "source_profile": description,
                         "model_tensor": tensor_record(tensor), "versus_public": metrics(public[source["id"]], feature)})
            vectors.append({"id": source["id"], "variant": name, "feature": feature})
            if ordinal < 3:
                target = root / "representatives" / source["id"]
                target.mkdir(parents=True, exist_ok=True)
                Image.fromarray(tensor).save(target / (name + ".png"))
                np.save(target / (name + ".npy"), tensor, allow_pickle=False)
        print(f"Source ICC diagnostic {ordinal+1}/17", flush=True)
    summaries = []
    for name in dict.fromkeys(row["variant"] for row in rows):
        selected = [row["versus_public"] for row in rows if row["variant"] == name]
        summaries.append({"variant": name, "count": len(selected), "mean_public_cosine": float(np.mean([row["cosine"] for row in selected])),
                          "minimum_public_cosine": min(row["cosine"] for row in selected),
                          "maximum_public_component_error": max(row["max_absolute_difference"] for row in selected),
                          "matches_within_tolerance": sum(row["within_original_tolerance"] for row in selected)})
    save(root / "vectors.json", vectors)
    save(root / "results.json", {"summaries": summaries, "rows": rows, "littlecms_version": ImageCms.core.littlecms_version,
                                  "public_ingestion_color_management_verified": False})
    print(json.dumps(summaries, indent=2), flush=True)


if __name__ == "__main__":
    main()
