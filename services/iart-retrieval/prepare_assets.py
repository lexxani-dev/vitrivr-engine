# @author Vajihe Ansari
# @version 1.0.0
"""Extract only the three original iART semantic CLIP assets onto drive D:."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import uuid


ARCHIVE_SHA256 = "91d75a39c501cb8106e54bdf1e201ddff0410a395f0f2fe511ac9192c65a553c"
ASSETS = (
    "clip_image/clip_image.pt",
    "clip_text/clip_text.pt",
    "clip_text/bpe_simple_vocab_16e6.txt.gz",
)
EXPECTED = {
    "clip_image/clip_image.pt": {"sha256": "c728ea62c41967ee318edf86d5b1cdf4922fc6724b11be1033608cfc4f862ec9", "bytes": 605657540},
    "clip_text/clip_text.pt": {"sha256": "d61258e0e75d25d85d9cd8432d8804267752fe49681a784b5c3c568f3c3927a3", "bytes": 605656553},
    "clip_text/bpe_simple_vocab_16e6.txt.gz": {"sha256": "924691ac288e54409236115652ad4aa250f48203de50a9e4722a6ecd48d6804a", "bytes": 1356917},
}


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def prepare(root):
    root = root.resolve(strict=True)
    if root.drive.upper() != "D:":
        raise RuntimeError("Original model assets and generated inventory must remain on drive D:")
    archive_path = root / "models/models_cpu.tar.gz"
    if digest(archive_path) != ARCHIVE_SHA256:
        raise RuntimeError("Original CPU archive differs from the reviewed download")
    inventory = {"indexer_revision": "4e918250230594c7c09f26ab96cd664b7a392870",
                 "archive_sha256": ARCHIVE_SHA256, "assets": {},
                 "source": "Original iART installation script models_cpu.tar.gz",
                 "licensing_status": "Unresolved; no redistribution or push"}
    destination = root / "retrieval-assets.json"
    if destination.exists():
        existing = json.loads(destination.read_text(encoding="utf-8"))
        if existing.get("assets") != EXPECTED:
            raise RuntimeError("Existing retrieval inventory differs; preserved: " + str(destination))
        for relative, metadata in EXPECTED.items():
            asset = (root / "models" / relative).resolve(strict=True)
            if not asset.is_relative_to(root) or digest(asset) != metadata["sha256"]:
                raise RuntimeError("Existing original retrieval asset differs; preserved: " + str(asset))
        print(destination)
        return
    with tarfile.open(archive_path, "r:gz") as archive:
        selected = [(archive.getmember("models/" + relative), relative) for relative in ASSETS]
        if shutil.disk_usage(root).free < sum(member.size for member, _ in selected) + 256 * 1024 * 1024:
            raise RuntimeError("Insufficient drive D: free space")
        for member, relative in sorted(selected, key=lambda item: item[0].offset_data):
            if not member.isfile():
                raise RuntimeError("Original model asset is not a regular file")
            target = (root / "models" / relative).resolve()
            if not target.is_relative_to(root):
                raise RuntimeError("Model asset escaped the designated D: root")
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(target.suffix + "." + uuid.uuid4().hex + ".tmp")
            try:
                with archive.extractfile(member) as source, temporary.open("xb") as destination:
                    shutil.copyfileobj(source, destination)
                checksum = digest(temporary)
                if {"sha256": checksum, "bytes": member.size} != EXPECTED[relative]:
                    raise RuntimeError("Original retrieval archive asset differs from the reviewed fingerprint")
                if target.exists():
                    if digest(target) != checksum:
                        raise RuntimeError("Existing asset differs; preserved without overwrite: " + str(target))
                else:
                    temporary.rename(target)
                inventory["assets"][relative] = {"sha256": checksum, "bytes": member.size}
            finally:
                temporary.unlink(missing_ok=True)
    if destination.exists() and json.loads(destination.read_text(encoding="utf-8")) != inventory:
        raise RuntimeError("Existing retrieval inventory differs; preserved: " + str(destination))
    destination.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("D:/vitrivr-iart"))
    prepare(parser.parse_args().root)
