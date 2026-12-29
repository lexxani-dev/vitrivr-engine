# @author Vajihe Ansari
# @version 1.0.0
"""Finish metrics from completed native inference after a metadata locale error.

No model is loaded and no inference is repeated. The native progress and error
log remain unchanged; the final report records this separate aggregation phase.
"""

import json
from pathlib import Path
import platform

import numpy as np


ROOT = Path("D:/vitrivr-iart")
CAPTURE = ROOT / "public-evaluation/captures/20261115_224019_433779"
OUTPUT = ROOT / "investigation-20261116/models/native-cuda"


def metrics(left, right):
    a, b = np.asarray(left, dtype=np.float64), np.asarray(right, dtype=np.float64)
    errors = np.abs(a - b)
    failures = np.flatnonzero(errors > 1e-6 + 1e-4 * np.abs(a)).tolist()
    return {"dimension": len(a), "cosine": float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))),
            "l2": float(np.linalg.norm(a - b)), "max_absolute_difference": float(errors.max()),
            "within_fixed_tolerance": not failures, "failed_dimension_count": len(failures)}


def main():
    result = json.loads((OUTPUT / "progress.json").read_text(encoding="utf-8"))
    if not result.get("native_cuda_execution") or set(result["models"]) != {"cpu-image", "cpu-text", "gpu-image", "gpu-text"}:
        raise ValueError("All four native model executions must be present")
    for name, item in result["models"].items():
        expected = 6 if name.endswith("image") else 5
        if len(item["outputs"]) != expected or item["asset_sha256"] != item["asset_sha256_after"]:
            raise ValueError("Native inference count or original asset hash differs")
    for kind in ("image", "text"):
        rows = []
        for a, b in zip(result["models"]["cpu-" + kind]["outputs"], result["models"]["gpu-" + kind]["outputs"]):
            if a["input_tensor_sha256"] != b["input_tensor_sha256"]:
                raise ValueError("Native CPU/GPU input hashes differ")
            rows.append({"name": a["name"], "variant": a["variant"], **metrics(a["feature"], b["feature"])})
        result["same_input_comparisons"][kind] = rows
    public = {}
    for item in json.loads((CAPTURE / "rights-selected-entries.json").read_text(encoding="utf-8")):
        feature = next(feature for feature in item["get_entry"]["feature"] if feature["plugin"] == "clip_embedding_feature")
        public[item["id"]] = feature["annotations"][0]["feature"]
    for distribution in ("cpu", "gpu"):
        for item in result["models"][distribution + "-image"]["outputs"]:
            result["historical_public_comparisons"].append({"distribution": distribution, "id": item["name"],
                                                            "variant": item["variant"], **metrics(item["feature"], public[item["name"]])})
    text = {name: next(item["feature"] for item in result["models"][name + "-text"]["outputs"] if item["name"] == "sentence-1") for name in ("cpu", "gpu")}
    for rank, entry in enumerate(json.loads((CAPTURE / "white-piano/final-response.json").read_text(encoding="utf-8"))["entries"], start=1):
        if entry["id"] not in public:
            continue
        row = {"id": entry["id"], "public_rank": rank, "public_score": entry["coordinates"][0]}
        for name in ("cpu", "gpu"):
            score = metrics(text[name], public[entry["id"]])["cosine"]
            row[name + "_score"] = score
            row[name + "_absolute_error"] = abs(score - row["public_score"])
            row[name + "_within_fixed_tolerance"] = abs(score - row["public_score"]) <= 1e-6 + 1e-4 * abs(row["public_score"])
        result["public_score_projections"].append(row)
    result.update(complete=True, aggregation={"native_inference_repeated": False, "reason": "All22 native forwards completed; original container then failed reading non-ASCII metadata under ASCII locale", "python": platform.python_version(), "numpy": np.__version__, "preserved_source": "progress.json", "container_image": "faberf/featureextractionserver@sha256:a17b6538b986ec9699b0d2bdd5f13878b6cddc6f7a022cdc0d69f0400f8a5199"})
    (OUTPUT / "native-cuda-results.json").write_text(json.dumps(result, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    summary = {"runtime": result["runtime"], "same_input": result["same_input_comparisons"],
               "public_score_projection": {name: {"pass_count": sum(row[name + "_within_fixed_tolerance"] for row in result["public_score_projections"]), "maximum_error": max(row[name + "_absolute_error"] for row in result["public_score_projections"])} for name in ("cpu", "gpu")},
               "historical_public": [item for item in result["historical_public_comparisons"] if item["variant"] == "historical_short244_bicubic"]}
    (OUTPUT / "native-cuda-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
