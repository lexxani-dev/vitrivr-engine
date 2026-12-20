# @author Vajihe Ansari
# @version 1.0.0
"""Read-only architecture and full-weight compatibility audit of original assets."""

import argparse
import hashlib
import json
from pathlib import Path

import torch


def checkpoint(path):
    model = torch.jit.load(str(path), map_location="cpu").eval()
    state = model.state_dict()
    checksums = {}
    canonical = hashlib.sha256()
    for name, value in sorted(state.items()):
        tensor = value.detach().cpu().contiguous()
        raw = tensor.numpy().tobytes()
        metadata = {"shape": list(tensor.shape), "dtype": str(tensor.dtype),
                    "sha256": hashlib.sha256(raw).hexdigest()}
        checksums[name] = metadata
        canonical.update(name.encode("utf-8") + b"\0")
        canonical.update(json.dumps(metadata, sort_keys=True).encode("ascii") + b"\n")
    result = {"tensor_inventory_sha256": canonical.hexdigest(), "tensors": checksums,
              "tensor_count": len(checksums), "parameter_values": sum(t.numel() for t in state.values())}
    del state, model
    return result


def audit(root, output):
    if output.resolve().drive.upper() != "D:":
        raise RuntimeError("Checkpoint audit artifacts must remain on D:")
    image = checkpoint(root / "models/clip_image/clip_image.pt")
    text = checkpoint(root / "models/clip_text/clip_text.pt")
    tensors = image["tensors"]
    names = ("model.visual.conv1.weight", "model.visual.positional_embedding",
             "model.token_embedding.weight", "model.positional_embedding", "model.text_projection",
             "model.visual.proj")
    architecture = {name: tensors[name]["shape"] for name in names if name in tensors}
    image_keys, text_keys = set(image["tensors"]), set(text["tensors"])
    mismatches = [name for name in sorted(image_keys & text_keys) if image["tensors"][name] != text["tensors"][name]]
    compatible = image_keys == text_keys and not mismatches
    result = {
        "indexer_revision": "4e918250230594c7c09f26ab96cd664b7a392870",
        "assets": json.loads((root / "retrieval-assets.json").read_text(encoding="utf-8")),
        "image": image, "text": text, "architecture_shapes": architecture,
        "identical_parameter_names": image_keys == text_keys,
        "mismatched_tensor_names": mismatches, "identical_full_model_weights": compatible,
        "checkpoint_identity": "Original iART CPU archive assets; public training/checkpoint alias not independently established",
        "method": "Sequential CPU torch.jit.load; compare every named state tensor's name, shape, dtype and SHA256; no inference or asset mutation",
        "audit_torch_version": torch.__version__,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"compatible": compatible, "tensor_count": image["tensor_count"],
                      "architecture_shapes": architecture, "output": str(output)}, indent=2))
    if not compatible:
        raise RuntimeError("Original image/text graph parameter sets differ; compatibility is not established")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("D:/vitrivr-iart"))
    parser.add_argument("--output", type=Path, default=Path("D:/vitrivr-iart/retrieval-checkpoint-audit.json"))
    args = parser.parse_args()
    audit(args.root, args.output)
