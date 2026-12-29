# @author Vajihe Ansari
# @version 1.0.0
"""Unmodified official CPU/GPU graphs in an isolated cached CUDA container.

Only /results is writable. Model and input mounts are read-only. No downloads,
model graph/device rewrites, precision flag tuning or production calls occur.
"""

import gc
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np
import torch


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def feature(values):
    result = np.asarray(values, dtype=np.float32).ravel()
    return result / np.linalg.norm(result)


def metrics(left, right):
    a, b = np.asarray(left, dtype=np.float64), np.asarray(right, dtype=np.float64)
    errors = np.abs(a - b)
    failed = np.flatnonzero(errors > 1e-6 + 1e-4 * np.abs(a)).tolist()
    return {"dimension": len(a), "cosine": float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))),
            "l2": float(np.linalg.norm(a - b)), "max_absolute_difference": float(errors.max()),
            "within_fixed_tolerance": not failed, "failed_dimension_count": len(failed)}


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("Native CUDA unavailable; do not substitute CPU emulation")
    torch.set_num_threads(4)
    probe = "--dtype-only" in sys.argv
    output = Path("/results/dtype-probe") if probe else Path("/results")
    output.mkdir(parents=True, exist_ok=True)
    inputs = []
    for source in sorted(Path("/model-inputs").glob("*.npy")):
        inputs.append({"name": source.stem, "kind": "text" if source.stem.startswith("sentence-") else "image",
                       "variant": "pinned_config_min244" if not source.stem.startswith("sentence-") else "original_tokens",
                       "path": str(source)})
    for source in sorted(Path("/historical-inputs").glob("*/historical_short244_bicubic.npy")):
        inputs.append({"name": source.parent.name, "kind": "image", "variant": "historical_short244_bicubic", "path": str(source)})
    if probe:
        inputs = [next(item for item in inputs if item["kind"] == kind) for kind in ("image", "text")]
    result = {"complete": False, "native_cuda_execution": True,
              "method": "Original CPU graph on CPU and original GPU graph on native CUDA, identical saved tensors; original graph files, weights, dtypes and device constants unchanged. Outside-graph NumPy Float32 L2 normalization follows original plugin behavior.",
              "runtime": {"torch": torch.__version__, "cuda_build": torch.version.cuda, "cudnn": torch.backends.cudnn.version(),
                          "gpu": torch.cuda.get_device_name(0), "gpu_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
                          "compute_capability": list(torch.cuda.get_device_capability(0)), "numpy": np.__version__, "python": platform.python_version(),
                          "matmul_allow_tf32": torch.backends.cuda.matmul.allow_tf32, "cudnn_allow_tf32": torch.backends.cudnn.allow_tf32},
              "models": {}, "same_input_comparisons": {}, "historical_public_comparisons": [], "public_score_projections": []}
    for distribution in ("cpu", "gpu"):
        for kind in ("image", "text"):
            name = distribution + "-" + kind
            path = Path("/" + distribution + "-models") / ("clip_" + kind) / ("clip_" + kind + ".pt")
            device = "cuda:0" if distribution == "gpu" else "cpu"
            before = digest(path)
            model = torch.jit.load(str(path), map_location=device).eval()
            record = {"asset_sha256": before, "execution_device": device, "outputs": []}
            for item in [item for item in inputs if item["kind"] == kind]:
                array = np.load(item["path"], allow_pickle=False)
                with torch.inference_mode():
                    tensor = torch.from_numpy(array.copy()).to(device)
                    produced = model(tensor)
                    raw = produced.detach().cpu().numpy()
                record["outputs"].append({**item, "shape": list(array.shape), "dtype": str(array.dtype),
                                           "input_tensor_sha256": hashlib.sha256(array.tobytes(order="C")).hexdigest(),
                                           "input_file_sha256": digest(Path(item["path"])), "raw_output": raw.tolist(),
                                           "raw_output_dtype": str(raw.dtype), "torch_output_dtype": str(produced.dtype),
                                           "feature": feature(raw).tolist()})
                print(name, item["name"], item["variant"], "512-dimensional output", flush=True)
            record["asset_sha256_after"] = digest(path)
            if before != record["asset_sha256_after"]:
                raise RuntimeError("Original model asset changed")
            result["models"][name] = record
            save(output / "progress.json", result)
            del tensor, raw, produced, model
            gc.collect()
            torch.cuda.empty_cache()
    if probe:
        result["complete"] = True
        result["scope"] = "One representative input per graph to record actual runtime output dtypes; preceding22-forward results retained separately"
        save(output / "dtype-probe.json", result)
        print("Native output dtype probe complete", flush=True)
        return
    for kind in ("image", "text"):
        rows = []
        cpu = result["models"]["cpu-" + kind]["outputs"]
        gpu = result["models"]["gpu-" + kind]["outputs"]
        for left, right in zip(cpu, gpu):
            if left["input_tensor_sha256"] != right["input_tensor_sha256"]:
                raise RuntimeError("CPU/GPU input tensors differ")
            rows.append({"name": left["name"], "variant": left["variant"], **metrics(left["feature"], right["feature"])})
        result["same_input_comparisons"][kind] = rows
    public = {}
    for item in json.loads(Path("/public-entries.json").read_text(encoding="utf-8")):
        embedding = next(value for value in item["get_entry"]["feature"] if value["plugin"] == "clip_embedding_feature")
        public[item["id"]] = embedding["annotations"][0]["feature"]
    for distribution in ("cpu", "gpu"):
        for item in result["models"][distribution + "-image"]["outputs"]:
            result["historical_public_comparisons"].append({"distribution": distribution, "id": item["name"],
                                                            "variant": item["variant"], **metrics(item["feature"], public[item["name"]])})
    text = {distribution: next(item["feature"] for item in result["models"][distribution + "-text"]["outputs"] if item["name"] == "sentence-1") for distribution in ("cpu", "gpu")}
    entries = json.loads(Path("/public-search.json").read_text(encoding="utf-8"))["entries"]
    for rank, entry in enumerate(entries, start=1):
        if entry["id"] not in public:
            continue
        row = {"id": entry["id"], "public_rank": rank, "public_score": entry["coordinates"][0]}
        for distribution in ("cpu", "gpu"):
            score = metrics(text[distribution], public[entry["id"]])["cosine"]
            row[distribution + "_score"] = score
            row[distribution + "_absolute_error"] = abs(score - row["public_score"])
            row[distribution + "_within_fixed_tolerance"] = abs(score - row["public_score"]) <= 1e-6 + 1e-4 * abs(row["public_score"])
        result["public_score_projections"].append(row)
    result["complete"] = True
    save(output / "native-cuda-results.json", result)
    print("Native CUDA comparison complete", flush=True)


if __name__ == "__main__":
    main()
