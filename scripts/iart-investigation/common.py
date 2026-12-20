# @author Vajihe Ansari
# @version 1.0.0
"""Isolated diagnostics; imports preserved verification, never changes production."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True

import numpy as np

REPO = Path(__file__).resolve().parents[2]
ROOT = Path("D:/vitrivr-iart")
OUTPUT = ROOT / "investigation-20261116"
REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
PUBLIC_RUN = ROOT / "public-evaluation/runs/20261115_225112_002203"
PUBLIC_CAPTURE = ROOT / "public-evaluation/captures/20261115_224019_433779"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    path = Path(path)
    if path.resolve().drive.upper() != "D:":
        raise ValueError("Generated investigation evidence must stay on D:")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def module(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(loaded)
    return loaded


def original_reference():
    public = module("preserved_public_reference", REPO / "services/iart-public-comparison/reference.py")
    original = public.preserved_reference()
    args = SimpleNamespace(
        source_root=ROOT / ("sources/indexer/iart-indexer-" + REVISION),
        source_archive=ROOT / "sources/indexer.zip", models_root=ROOT / "models",
        inventory=ROOT / "retrieval-assets.json", host="127.0.0.1", port=6382,
        container="iart-original-redisai-retrievalref", reuse_reference_url="http://127.0.0.1:5008",
        reuse_proof=ROOT / "retrieval/runs/20261113_210829_633622/reference.json",
    )
    return public.verified_reused_reference(original, args)


def metrics(left, right):
    a, b = np.asarray(left, dtype=np.float64), np.asarray(right, dtype=np.float64)
    if a.shape != b.shape or a.ndim != 1 or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Embedding dimensions must agree and contain finite values")
    errors = np.abs(a - b)
    return {"dimension": int(a.size), "cosine": float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))),
            "l2": float(np.linalg.norm(a - b)), "max_absolute_difference": float(errors.max()),
            "within_original_tolerance": bool(np.all(errors <= 1e-6 + 1e-4 * np.abs(a))),
            "float32_bit_exact": bool(np.array_equal(a.astype(np.float32).view(np.uint32), b.astype(np.float32).view(np.uint32)))}


def tensor_record(tensor):
    tensor = np.ascontiguousarray(tensor)
    return {"shape": list(tensor.shape), "dtype": str(tensor.dtype),
            "raw_bytes_sha256": hashlib.sha256(tensor.tobytes()).hexdigest()}


def public_vector(entry):
    annotations = [annotation for feature in entry.get("feature", [])
                   if feature.get("plugin") == "clip_embedding_feature"
                   for annotation in feature.get("annotations", []) if annotation.get("type") == "clip_embedding"]
    if len(annotations) != 1 or len(annotations[0]["feature"]) != 512:
        raise ValueError("Expected one exposed public 512-dimensional CLIP feature")
    return annotations[0]["feature"]
