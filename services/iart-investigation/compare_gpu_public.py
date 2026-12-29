# @author Vajihe Ansari
# @version 1.0.0
"""Isolated GPU-archive/device-remapped diagnostics against public vectors."""

import json
from pathlib import Path

import numpy as np
import torch

import compare_official_models as audit


ROOT = Path("D:/vitrivr-iart")
OUTPUT = ROOT / "investigation-20261116/models"
CAPTURE = ROOT / "public-evaluation/captures/20261115_224019_433779"


def normalized(values):
    result = np.asarray(values, dtype=np.float32).ravel()
    return result / np.linalg.norm(result)


def metrics(a, b):
    x, y = np.asarray(a, dtype=np.float64).ravel(), np.asarray(b, dtype=np.float64).ravel()
    return {"dimension": len(x), "cosine": float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y))),
            "l2": float(np.linalg.norm(x - y)), "max_absolute_difference": float(np.max(np.abs(x - y)))}


def main():
    original = json.loads((OUTPUT / "gpu-image.json").read_text())
    path = OUTPUT / "gpu/clip_image/clip_image.pt"
    if audit.sha(path) != original["sha256"]:
        raise RuntimeError("Official GPU image asset changed")
    model = torch.jit.load(str(path), map_location="cpu").eval()
    changes = audit.remap_device_constants(model)
    torch.set_num_threads(4)
    public = {}
    for item in json.loads((CAPTURE / "rights-selected-entries.json").read_text()):
        feature = next(feature for feature in item["get_entry"]["feature"] if feature["plugin"] == "clip_embedding_feature")
        public[item["id"]] = feature["annotations"][0]["feature"]
    cpu = {(item["id"], item["variant"]): item["feature"] for item in json.loads((ROOT / "investigation-20261116/preprocessing/vectors.json").read_text())}
    result = {"native_cuda_execution": False,
              "method": "Official GPU graph and original mixed FP16/FP32 weights, fresh in-memory CUDA-device constants remapped to CPU before execution. Same saved historical244-bicubic diagnostic inputs as original CPU tests; no production change.",
              "original_model_sha256": original["sha256"], "device_constants_remapped": len(changes), "images": [], "text_score_projection": []}
    for source in sorted((ROOT / "investigation-20261116/preprocessing/representatives").glob("*/historical_short244_bicubic.npy")):
        pixels = np.load(source, allow_pickle=False)
        image_id = source.parent.name
        with torch.inference_mode():
            output = model(torch.from_numpy(pixels)).detach().cpu().numpy()
        feature = normalized(output)
        result["images"].append({"id": image_id, "input": str(source), **audit.tensor_metadata(pixels),
                                 "gpu_feature": feature.tolist(),
                                 "gpu_vs_public": metrics(feature, public[image_id]),
                                 "cpu_vs_public": metrics(cpu[(image_id, "historical_short244_bicubic")], public[image_id]),
                                 "gpu_vs_cpu": metrics(feature, cpu[(image_id, "historical_short244_bicubic")])})
        print("Historical image GPU-archive diagnostic: " + image_id, flush=True)
        audit.save(OUTPUT / "gpu-public-historical-progress.json", result)
    del model
    gpu_text = json.loads((OUTPUT / "gpu-text-fresh-device-remap.json").read_text())
    text = normalized(gpu_text["outputs"][0]["values"])
    reference = json.loads((ROOT / "public-evaluation/runs/20261115_225112_002203/reference.json").read_text())
    cpu_text = reference["queries"][0]["feature"]
    result["white_piano_gpu_vs_original_cpu_text"] = metrics(text, cpu_text)
    entries = json.loads((CAPTURE / "white-piano/final-response.json").read_text())["entries"]
    for rank, entry in enumerate(entries, start=1):
        if entry["id"] not in public:
            continue
        reported = entry["coordinates"][0]
        gpu_score = metrics(text, public[entry["id"]])["cosine"]
        cpu_score = metrics(cpu_text, public[entry["id"]])["cosine"]
        result["text_score_projection"].append({"id": entry["id"], "rank": rank, "public_score": reported,
                                                "gpu_text_public_image_cosine": gpu_score, "cpu_text_public_image_cosine": cpu_score,
                                                "gpu_absolute_error": abs(gpu_score - reported), "cpu_absolute_error": abs(cpu_score - reported),
                                                "gpu_within_fixed_tolerance": abs(gpu_score - reported) <= 1e-6 + 1e-4 * abs(reported),
                                                "cpu_within_fixed_tolerance": abs(cpu_score - reported) <= 1e-6 + 1e-4 * abs(reported)})
    result["original_model_sha256_after"] = audit.sha(path)
    audit.save(OUTPUT / "gpu-public-historical.json", result)


if __name__ == "__main__":
    main()
