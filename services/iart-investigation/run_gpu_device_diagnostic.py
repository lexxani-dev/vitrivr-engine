# @author Vajihe Ansari
# @version 1.0.0
"""Fresh-load CPU execution of official GPU graphs after explicit device remapping.

The preceding unaltered GPU attempts and failed cached-plan remap are preserved.
This diagnostic patches device constants before creating any execution plan.
Weights, their dtypes and original model files are not modified.
"""

import json
from pathlib import Path

import numpy as np
import torch

import compare_official_models as audit


def metrics(left, right):
    a, b = np.asarray(left, dtype=np.float32).ravel(), np.asarray(right, dtype=np.float32).ravel()
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    x, y = a.astype(np.float64), b.astype(np.float64)
    return {"cosine": float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y))),
            "l2": float(np.linalg.norm(x - y)), "max_absolute_difference": float(np.max(np.abs(x - y))),
            "dimension": len(x), "method": "Original plugin-style NumPy float32 L2 normalization, diagnostic metrics evaluated in float64"}


def main():
    output = Path("D:/vitrivr-iart/investigation-20261116/models")
    inputs = json.loads((output / "inputs.json").read_text())["inputs"]
    torch.set_num_threads(4)
    result = {"torch_version": torch.__version__, "native_cuda_execution": False,
              "method": "Fresh map_location=cpu load, before first forward change only CUDA device constants to CPU in memory; official FP16/FP32 weights and original model files unchanged", "models": {}}
    for kind in ("image", "text"):
        path = output / "gpu" / ("clip_" + kind) / ("clip_" + kind + ".pt")
        original = json.loads((output / ("gpu-" + kind + ".json")).read_text())
        cpu = json.loads((output / ("cpu-" + kind + ".json")).read_text())
        if audit.sha(path) != original["sha256"]:
            raise RuntimeError("Official GPU asset changed")
        model = torch.jit.load(str(path), map_location="cpu").eval()
        changes = audit.remap_device_constants(model)
        outputs = audit.run_inputs(model, inputs, kind)
        comparisons = []
        for a, b in zip(cpu["inference"], outputs):
            row = {"input": b["input"]}
            if "values" in a and "values" in b:
                row.update(metrics(a["values"], b["values"]))
            else:
                row.update(available=False, cpu_error=a.get("message"), gpu_error=b.get("message"))
            comparisons.append(row)
        entry = {"original_sha256": original["sha256"], "sha256_after": audit.sha(path),
                 "device_changes": changes, "outputs": outputs, "cpu_normalized_embedding_comparisons": comparisons}
        audit.save(output / ("gpu-" + kind + "-fresh-device-remap.json"), entry)
        result["models"][kind] = {"device_constants_remapped": len(changes), "comparisons": comparisons,
                                  "success_count": sum("cosine" in item for item in comparisons)}
        print(kind, result["models"][kind]["success_count"], "successful comparisons", flush=True)
        del model
    audit.save(output / "cpu-gpu-device-remapped-comparison.json", result)


if __name__ == "__main__":
    main()
