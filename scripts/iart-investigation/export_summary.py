# @author Vajihe Ansari
# @version 1.0.0
"""Export complete/missing evaluation cells without replacing prior evidence."""

import csv
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from common import OUTPUT, read, save


def main():
    root = OUTPUT / "consolidated"
    if (root / "summary.json").exists():
        raise ValueError("Consolidated evidence already exists; preserve it")
    primary_path = OUTPUT / "evaluation50/20261116_203658_187686/results.json"
    control_path = OUTPUT / "decoder50/20261116_203658_187686/results.json"
    primary, control = read(primary_path), read(control_path)
    controlled = {row["id"]: row for row in control["controlled_images"]}
    rows = []
    for image in primary["images"]:
        pairs = {"native_original_vs_vitrivr": image["native_original_vs_vitrivr"],
                 "identical_pixels_original_vs_vitrivr": controlled[image["id"]],
                 "public_vs_native_original": image["public_vs_original"],
                 "public_vs_vitrivr": image["public_vs_vitrivr"]}
        for name, result in pairs.items():
            row = {"id": image["id"], "filename": image["filename"], "comparison": name, "available": result is not None}
            if result is None:
                row["missing_reason"] = image["public_missing_reason"]
            else:
                row.update({key: result[key] for key in ("dimension", "cosine", "l2", "max_absolute_difference", "within_original_tolerance", "float32_bit_exact")})
            rows.append(row)
    root.mkdir(parents=True, exist_ok=True)
    fields = ["id", "filename", "comparison", "available", "dimension", "cosine", "l2", "max_absolute_difference", "within_original_tolerance", "float32_bit_exact", "missing_reason"]
    with (root / "evaluation50.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    all_diagnostics = []
    for directory in ("preprocessing", "renditions", "source-icc", "public50-variants"):
        result = read(OUTPUT / directory / "results.json")
        for row in result["rows"]:
            all_diagnostics.append({"experiment": directory, "id": row["id"], "variant": row["variant"],
                                    **{key: row["versus_public"][key] for key in ("dimension", "cosine", "l2", "max_absolute_difference", "within_original_tolerance")}})
    with (root / "preprocessing.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["experiment", "id", "variant", "dimension", "cosine", "l2", "max_absolute_difference", "within_original_tolerance"])
        writer.writeheader()
        writer.writerows(all_diagnostics)
    public = [row for row in primary["images"] if row["public_vs_original"] is not None]
    summary = {
        "target_dataset_images": 50, "preserved_public_cohort_separate_images": 17,
        "native_original_vs_vitrivr": {"available": 50, "within_tolerance": primary["local_images_within_tolerance"],
                                       "float32_bit_exact": primary["local_images_float32_bit_exact"],
                                       "full_rankings_equal": sum(query["same_order"] for query in primary["queries"]),
                                       "query_count": len(primary["queries"]), "max_score_error": primary["maximum_score_error"]},
        "identical_pixel_execution_control": {"available": 50, "float32_bit_exact": control["controlled_vectors_float32_bit_exact"],
                                               "all_rankings_equal": control["all_controlled_rankings_identical"],
                                               "max_score_error": control["maximum_controlled_score_error"]},
        "public_comparison": {"available": len(public), "missing": 50-len(public), "complete": False,
                              "native_original_mean_cosine": sum(row["public_vs_original"]["cosine"] for row in public)/len(public),
                              "vitrivr_mean_cosine": sum(row["public_vs_vitrivr"]["cosine"] for row in public)/len(public),
                              "public_vs_original_passes": sum(row["public_vs_original"]["within_original_tolerance"] for row in public),
                              "public_vs_vitrivr_passes": sum(row["public_vs_vitrivr"]["within_original_tolerance"] for row in public)},
        "icc_control": {"files_with_icc": control["images_with_embedded_icc"], "different_decoded_files": control["pixel_differing_images"],
                        "lossless_metadata_control_restores_pixels": control["icc_removal_restores_exact_java_native_pixels"],
                        "lossless_metadata_control_restores_crops": control["icc_removal_restores_exact_java_native_crops"]},
        "preprocessing_variants": {directory: read(OUTPUT / directory / "results.json")["summaries"]
                                  for directory in ("preprocessing", "renditions", "source-icc", "public50-variants")},
        "model_distribution": read(OUTPUT / "models/model-distribution-summary.json"),
        "full_public_equivalence_claimed": False, "production_pipeline_modified": False,
        "evaluation_csv_rows": len(rows), "diagnostic_csv_rows": len(all_diagnostics),
        "distance_method": "Cosine, L2 and maximum absolute component difference from JSON vectors in float64; Float32 bit-exact compares re-encoded Float32 bits, not decimal JSON spelling.",
        "tolerances": {"atol": 1e-6, "rtol": 1e-4},
        "primary_result_sha256": hashlib.sha256(primary_path.read_bytes()).hexdigest(),
        "controlled_result_sha256": hashlib.sha256(control_path.read_bytes()).hexdigest(),
    }
    save(root / "evaluation50.json", rows)
    save(root / "summary.json", summary)
    print(json.dumps({key: value for key, value in summary.items() if key not in ("preprocessing_variants", "model_distribution")}, indent=2), flush=True)


if __name__ == "__main__":
    main()
