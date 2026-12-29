# @author Vajihe Ansari
# @version 1.0.0
"""Isolated read-only CPU/GPU TorchScript inspection and same-input diagnostics."""

import argparse
from collections import Counter
import gc
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import zipfile

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np
from PIL import Image
import torch


BASE = Path("D:/vitrivr-iart")
REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tensor_metadata(array):
    return {"shape": list(array.shape), "dtype": str(array.dtype),
            "sha256": hashlib.sha256(array.tobytes(order="C")).hexdigest()}


def prepare_inputs(output):
    run = BASE / "public-evaluation/runs/20261115_225112_002203"
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8-sig"))
    reference = json.loads((run / "reference.json").read_text(encoding="utf-8-sig"))
    utility = BASE / ("sources/indexer/iart-indexer-" + REVISION + "/src/iart_indexer/utils/image.py")
    specification = importlib.util.spec_from_file_location("unchanged_original_image_utilities", utility)
    utils = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(utils)
    inputs = []
    for item in manifest["images"][:3]:
        source = Path(item["input_path"])
        pixels = utils.image_crop(utils.image_resize(utils.image_normalize(imageio.imread(source)), max_dim=None, min_dim=244), [224, 224])
        target = output / "inputs" / (item["id"] + ".npy")
        target.parent.mkdir(parents=True, exist_ok=True)
        np.save(target, pixels)
        Image.fromarray(pixels).save(target.with_suffix(".png"))
        inputs.append({"kind": "image", "id": item["id"], "path": str(target),
                       "source": str(source), "source_sha256": sha(source), **tensor_metadata(pixels)})
    for index, item in enumerate(reference["queries"], start=1):
        tokens = np.asarray([item["tokens"]], dtype=np.int64)
        target = output / "inputs" / f"sentence-{index}.npy"
        np.save(target, tokens)
        inputs.append({"kind": "text", "query": item["query"], "path": str(target), **tensor_metadata(tokens)})
    save(output / "inputs.json", {"indexer_revision": REVISION, "selection": "First three fixed public-cohort entries in original manifest order, plus all five previously specified sentences; no score-based selection", "inputs": inputs})
    return inputs


def zip_code(path, output):
    with zipfile.ZipFile(path) as archive:
        codes = [name for name in archive.namelist() if "/code/" in name and name.endswith(".py")]
        root = next(name for name in codes if name.endswith("/code/__torch__.py"))
        top = archive.read(root).decode("utf-8")
        all_code = "\n".join(archive.read(name).decode("utf-8") for name in codes)
        output.write_text(all_code, encoding="utf-8")
        return {"code_files": len(codes), "combined_code_sha256": hashlib.sha256(all_code.encode()).hexdigest(),
                "top_level_forward": top, "device_literals": dict(Counter(re.findall(r'torch.device\("([^\"]+)"\)', all_code))),
                "resize_or_interpolation_in_code": bool(re.search(r"interpolate|upsample|resize", all_code)),
                "normalization_present": "torch.div" in top and "frobenius_norm" in top,
                "code_output": str(output)}


def remap_device_constants(model):
    changes = []
    for module_name, module in model.named_modules():
        for method_name in module._c._method_names():
            graph = module._c._get_method(method_name).graph
            for node in graph.findAllNodes("prim::Constant"):
                if "value" in node.attributeNames() and node.kindOf("value") == "s":
                    original = node.s("value")
                    if original.startswith("cuda") and str(node.output().type()) == "Device":
                        node.s_("value", "cpu")
                        changes.append({"module": module_name, "method": method_name,
                                        "from": original, "to": "cpu"})
    return changes


def run_inputs(model, inputs, kind):
    results = []
    for item in [item for item in inputs if item["kind"] == kind]:
        data = np.load(item["path"], allow_pickle=False)
        result = {"input": item}
        try:
            with torch.inference_mode():
                feature = model(torch.from_numpy(data.copy())).detach().cpu().numpy()
            result.update(output=tensor_metadata(feature), values=feature.tolist(), output_norm=float(np.linalg.norm(feature)))
        except Exception as error:
            result.update(error=type(error).__name__, message=str(error))
        results.append(result)
    return results


def inspect_one(path, name, inputs, output):
    print("Loading " + name, flush=True)
    code = zip_code(path, output / (name + "-code.txt"))
    model = torch.jit.load(str(path), map_location="cpu").eval()
    model_record = {"path": str(path), "bytes": path.stat().st_size, "sha256": sha(path),
                    "code": code, "state": {}, "inference": [], "execution": "Original serialized graph loaded with map_location=cpu; no graph, parameter or dtype changes"}
    state = model.state_dict()
    for key, value in state.items():
        array = value.detach().cpu().contiguous().numpy()
        model_record["state"][key] = tensor_metadata(array)
        if np.issubdtype(array.dtype, np.floating):
            model_record["state"][key]["float32_cast_sha256"] = hashlib.sha256(array.astype(np.float32).tobytes(order="C")).hexdigest()
    model_record["parameter_dtypes"] = dict(Counter(str(value.dtype) for value in state.values()))
    model_record["state_count"] = len(state)
    try:
        _, constants = model.code_with_constants
        model_record["graph_constants"] = {key: {**tensor_metadata(value.detach().cpu().numpy()), "values": value.detach().cpu().tolist()} for key, value in constants.const_mapping.items()}
    except Exception as error:
        model_record["graph_constants_error"] = repr(error)
    kind = "image" if "image" in name else "text"
    torch.set_num_threads(4)
    model_record["inference"] = run_inputs(model, inputs, kind)
    if name.startswith("gpu") and any("error" in row for row in model_record["inference"]):
        # Keep the original failure. This optional CPU-only diagnostic changes
        # device literals on the in-memory module, never model files or weights.
        # A failed forward can cache an execution plan containing the original
        # CUDA constants. Use a fresh module before changing its devices.
        del state, model
        gc.collect()
        model = torch.jit.load(str(path), map_location="cpu").eval()
        state = model.state_dict()
        model_record["device_remap"] = remap_device_constants(model)
        model_record["device_remapped_cpu_inference"] = run_inputs(model, inputs, kind)
        model_record["device_remapped_cpu_method"] = "CUDA Device constants changed to CPU in memory after the unaltered graph failed; original weight values/dtypes and input arrays retained; not native GPU execution"
        model_record["original_asset_sha256_after_diagnostic"] = sha(path)
    save(output / (name + ".json"), model_record)
    del state, model
    gc.collect()
    print("Completed " + name, flush=True)
    return model_record


def compare(cpu, gpu):
    common = sorted(set(cpu["state"]) & set(gpu["state"]))
    failures = [key for key in common if any(cpu["state"][key][field] != gpu["state"][key][field] for field in ("shape", "dtype", "sha256"))]
    value_failures = [key for key in common if cpu["state"][key]["shape"] != gpu["state"][key]["shape"] or
                      cpu["state"][key]["sha256"] != gpu["state"][key].get("float32_cast_sha256", gpu["state"][key]["sha256"])]
    rows = []
    for left, right in zip(cpu["inference"], gpu["inference"]):
        row = {"input": left["input"]}
        if "values" in left and "values" in right:
            a, b = np.asarray(left["values"], dtype=np.float64).ravel(), np.asarray(right["values"], dtype=np.float64).ravel()
            row.update(dimension=len(a), cosine=float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))),
                       l2=float(np.linalg.norm(a - b)), max_absolute_difference=float(np.max(np.abs(a - b))),
                       float32_bit_exact=np.asarray(a, dtype=np.float32).tobytes() == np.asarray(b, dtype=np.float32).tobytes())
        else:
            row.update(available=False, cpu_error=left.get("message"), gpu_error=right.get("message"))
        rows.append(row)
    result = {"identical_state_names": set(cpu["state"]) == set(gpu["state"]),
            "same_shape_dtype_and_bytes": not failures and set(cpu["state"]) == set(gpu["state"]),
            "different_tensor_names": failures, "different_values_after_gpu_float32_cast": value_failures,
            "same_values_after_gpu_float32_cast": not value_failures and set(cpu["state"]) == set(gpu["state"]),
            "state_tensor_count": len(common), "same_input_inference": rows}
    if "device_remapped_cpu_inference" in gpu:
        result["cpu_vs_device_remapped_gpu"] = compare(cpu, {**gpu, "inference": gpu["device_remapped_cpu_inference"],
                                                            "device_remapped_cpu_inference": []})["same_input_inference"] if gpu["device_remapped_cpu_inference"] else []
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BASE / "investigation-20261116/models")
    parser.add_argument("--cpu-only", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.drive.upper() != "D:":
        raise ValueError("All diagnostic artifacts must remain on D:")
    output.mkdir(parents=True, exist_ok=True)
    inputs = prepare_inputs(output)
    records = {}
    for distribution in (["cpu"] if args.cpu_only else ["cpu", "gpu"]):
        for kind in ("image", "text"):
            name = distribution + "-" + kind
            target = output / (name + ".json")
            if target.exists():
                records[name] = json.loads(target.read_text())
                continue
            path = (BASE / "models" if distribution == "cpu" else output / "gpu") / (f"clip_{kind}/clip_{kind}.pt")
            records[name] = inspect_one(path, name, inputs, output)
    if not args.cpu_only:
        result = {"torch_version": torch.__version__, "cuda_available": torch.cuda.is_available(),
                  "method": "CPU graph unchanged; GPU raw map_location=cpu attempt preserved. Optional separately labeled in-memory device-only CPU remap never changes original assets, weight values or dtypes. Native GPU execution is not claimed.",
                  "image": compare(records["cpu-image"], records["gpu-image"]),
                  "text": compare(records["cpu-text"], records["gpu-text"])}
        save(output / "cpu-gpu-comparison.json", result)
        print(json.dumps({kind: {"state_tensor_count": result[kind]["state_tensor_count"],
                                "same_values_after_gpu_float32_cast": result[kind]["same_values_after_gpu_float32_cast"],
                                "raw_successes": sum("cosine" in row for row in result[kind]["same_input_inference"])}
                          for kind in ("image", "text")}, indent=2), flush=True)


if __name__ == "__main__":
    main()
