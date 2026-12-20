# @author Vajihe Ansari
# @version 1.0.0
"""Issue #23. Compare only IconclassCLIP on identical, already saved PNG inputs.

The two bridge processes receive image paths and hashes, never expected labels.
No ingestion, PostgreSQL writes, modified rankings or replacement references.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ICON = "IconclassCLIPClassifier"


def fingerprint(array):
    return {"shape": list(array.shape), "dtype": str(array.dtype),
            "sha256": hashlib.sha256(array.tobytes(order="C")).hexdigest()}


# @author Vajihe Ansari
# @version 1.0.0
class Trace:
    """Observe the original plugin's graph boundary without changing tensors."""
    def __init__(self, client):
        self.client = client

    def __getattr__(self, key):
        return getattr(self.client, key)

    def tensorset(self, key, array):
        self.input = fingerprint(array)
        return self.client.tensorset(key, array)

    def tensorget(self, key):
        array = self.client.tensorget(key)
        self.output = fingerprint(array)
        return array


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False, ensure_ascii=False)


def worker():
    # Separate interpreters prevent Python's plugin and runtime caches crossing runs.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "iart-tagging"))
    from serve import OriginalClassifiers
    import torch

    request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    torch.set_num_threads(request["threads"])
    bridge = OriginalClassifiers(Path(request["source"]), Path(request["models"]),
                                 iconclass_container=request["container"], client_dir=request["client_dir"])
    if ICON not in bridge.plugins:
        bridge.plugins[ICON] = bridge.classes[ICON](config=dict(bridge.configurations[ICON]))
    plugin = bridge.plugins[ICON]
    raw_client = plugin.con
    results = []
    for image_path, expected in request["inputs"]:
        contents = Path(image_path).read_bytes()
        if hashlib.sha256(contents).hexdigest() != expected:
            raise ValueError(f"Transport image changed: {image_path}")
        encoded = "data:image/png;base64," + base64.b64encode(contents).decode("ascii")
        trace = Trace(raw_client)
        plugin.con = trace
        result = bridge.classify(ICON, encoded)
        results.append({"input_sha256": expected, "input": trace.input, "embedding": trace.output, "result": result})
    if request["container"]:
        stats = raw_client.execute_command("AI.INFO", bridge.configurations[ICON]["model_name"])
        stats = [item.decode() if isinstance(item, bytes) else item for item in stats]
        info = dict(zip(stats[::2], stats[1::2]))
        if info.get("calls") != len(results) or info.get("errors") != 0:
            raise RuntimeError("Unexpected RedisAI execution counts")
    save(Path(request["output"]), {"service": bridge.describe(), "images": results})


def compare_runs(images, control, candidate):
    from serve import compare

    rows = []
    for ref, left, right in zip(images, control, candidate, strict=True):
        if not ref["input_sha256"] == left["input_sha256"] == right["input_sha256"]:
            raise ValueError("Runs used different PNG inputs")
        original = ref["classifiers"][ICON]
        for output in (original, left["result"], right["result"]):
            if output["classifier"] != ICON or output["count"] != len(output["concepts"]):
                raise ValueError("Invalid classifier output")
        rows.append({"filename": ref["filename"], "source_sha256": ref["source_sha256"],
                     "same_graph_input": left["input"] == right["input"],
                     "same_embedding": left["embedding"] == right["embedding"],
                     "control": compare(original, left["result"]),
                     "candidate": compare(original, right["result"])})
    return {
        "images": len(rows),
        "same_graph_inputs": sum(r["same_graph_input"] for r in rows),
        "same_embeddings": sum(r["same_embedding"] for r in rows),
        "control_strict": sum(r["control"]["strict_match"] for r in rows),
        "candidate_strict": sum(r["candidate"]["strict_match"] for r in rows),
        "candidate_same_labels": sum(r["candidate"]["same_labels"] for r in rows),
        "regressions": [r["filename"] for r in rows if r["control"]["strict_match"] and not r["candidate"]["strict_match"]],
        "remaining": [r["filename"] for r in rows if not r["candidate"]["strict_match"]],
        "details": rows,
    }


def main():
    from serve import REVISION, read_json, sha256, validate_reference, verify_separate_runtime

    root = Path("D:/vitrivr-iart")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True, help="Frozen 50-image RedisAI reference.json")
    parser.add_argument("--transport-directory", type=Path, required=True, help="Matching Java transport-png directory")
    parser.add_argument("--output", type=Path, required=True, help="New directory for this experiment")
    parser.add_argument("--iconclass-redisai-container", required=True, help="Fresh candidate container")
    parser.add_argument("--redisai-client-dir", type=Path, default=root / "reference-venv/Lib/site-packages")
    parser.add_argument("--source-root", type=Path, default=root / "sources/indexer" / ("iart-indexer-" + REVISION))
    parser.add_argument("--models-root", type=Path, default=root / "models")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    ref = read_json(args.reference)
    validate_reference(ref, 50)
    for name in ("iconclass_clip/clip_image.pt", "iconclass_clip/text_kw_txt_embedding.pl"):
        if sha256(args.models_root / name) != ref["assets"][name]:
            raise ValueError("Mismatched original asset: " + name)
    inputs = []
    for i, record in enumerate(ref["images"], 1):
        png = args.transport_directory / f"{i:02d}.png"
        if sha256(png) != record["input_sha256"]:
            raise ValueError(f"Unexpected image at position {i}")
        inputs.append((str(png), record["input_sha256"]))
    if len({digest for _, digest in inputs}) != 50:
        raise ValueError("Expected 50 distinct transport images")
    args.output.mkdir(parents=True, exist_ok=False)
    runs = []
    for stage, container in (("control", None), ("candidate", args.iconclass_redisai_container)):
        output = args.output / (stage + ".json")
        request = {"inputs": inputs, "source": str(args.source_root), "models": str(args.models_root),
                   "container": container, "client_dir": str(args.redisai_client_dir) if container else None,
                   "threads": args.threads, "output": str(output)}
        print(f"Running {stage} on {len(inputs)} images", flush=True)
        subprocess.run([sys.executable, "-B", "-X", "utf8", __file__, "--worker"],
                       input=json.dumps(request).encode("utf-8"), check=True)
        runs.append(read_json(output))
    verify_separate_runtime(runs[1]["service"]["iconclass_backend"], ref["runtime"])
    report = compare_runs(ref["images"], runs[0]["images"], runs[1]["images"])
    report["reference_sha256"] = sha256(args.reference)
    report["threads"] = args.threads
    save(args.output / "probe.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))
    if report["same_graph_inputs"] != 50 or report["candidate_strict"] != 50:
        raise SystemExit("Check probe.json. Strict compatibility is still unproven.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    else:
        main()
