# @author Vajihe Ansari
# @version 1.0.0
"""Isolated official archive acquisition; never mutates production model assets."""

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import tarfile
import time
import urllib.request


GPU_URL = "https://tib.eu/cloud/s/8j6QQoeHpjNtgtC/download/models_gpu.tar.gz"
TARGETS = {"models/clip_image/clip_image.pt", "models/clip_text/clip_text.pt",
           "models/clip_text/bpe_simple_vocab_16e6.txt.gz"}


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


# @author Vajihe Ansari
# @version 1.0.0
class BoundedReader:
    def __init__(self, source, limit):
        self.source, self.limit, self.count = source, limit, 0
        self.sha256 = hashlib.sha256()

    def read(self, size=-1):
        if size < 0:
            raise ValueError("Archive reads must remain bounded")
        value = self.source.read(size)
        self.count += len(value)
        if self.count > self.limit:
            raise ValueError("Official archive exceeded the 2 GiB acquisition bound")
        self.sha256.update(value)
        return value


def acquire(output):
    output = output.resolve()
    if output.drive.upper() != "D:":
        raise ValueError("All model acquisition assets must remain on drive D:")
    output.mkdir(parents=True, exist_ok=True)
    if (output / "acquisition.json").exists():
        raise ValueError("Existing acquisition evidence is preserved; choose a new output directory")
    record = {"source": GPU_URL, "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "complete": False, "members_seen": [], "assets": {},
              "method": "One sequential anonymous gzip/tar stream, extract only three explicit CLIP assets, stop immediately after all are found; no HTTP retry"}
    started = time.monotonic()
    try:
        with urllib.request.urlopen(GPU_URL, timeout=60) as response:
            record.update(status=response.status, resolved_url=response.geturl(),
                          headers={name: response.headers[name] for name in ("Content-Length", "Last-Modified", "ETag", "Content-Type") if name in response.headers})
            if response.status != 200 or response.headers.get("Content-Type") != "application/gzip":
                raise ValueError("Official GPU archive did not return HTTP200 gzip")
            stream = BoundedReader(response, 2 * 1024 ** 3)
            with tarfile.open(fileobj=stream, mode="r|gz") as archive:
                for member in archive:
                    if time.monotonic() - started > 1800:
                        raise TimeoutError("Bounded archive acquisition exceeded thirty minutes")
                    record["members_seen"].append({"name": member.name, "bytes": member.size})
                    print(member.name, member.size, "compressed bytes", stream.count, flush=True)
                    if member.name not in TARGETS:
                        continue
                    if not member.isfile() or not 0 < member.size < 1024 ** 3:
                        raise ValueError("Unexpected CLIP asset type or size")
                    relative = Path(*member.name.split("/")[1:])
                    target = output / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    checksum, count = hashlib.sha256(), 0
                    with archive.extractfile(member) as source, target.open("xb") as destination:
                        while block := source.read(1024 * 1024):
                            count += len(block)
                            if count > member.size:
                                raise ValueError("Archive member size mismatch")
                            checksum.update(block)
                            destination.write(block)
                    if count != member.size:
                        raise ValueError("Truncated original model asset")
                    record["assets"][relative.as_posix()] = {"sha256": checksum.hexdigest(), "bytes": count}
                    record.update(compressed_bytes_read=stream.count,
                                  compressed_prefix_sha256=stream.sha256.hexdigest())
                    save(output / "progress.json", record)
                    if len(record["assets"]) == len(TARGETS):
                        record["complete"] = True
                        break
            record.update(compressed_bytes_read=stream.count, compressed_prefix_sha256=stream.sha256.hexdigest(),
                          archive_sha256=None, full_archive_downloaded=False,
                          elapsed_seconds=time.monotonic() - started)
        if not record["complete"]:
            raise ValueError("Official GPU archive did not contain all three required CLIP assets")
        save(output / "acquisition.json", record)
    except Exception as error:
        record.update(error=type(error).__name__, message=str(error), elapsed_seconds=time.monotonic() - started)
        save(output / "acquisition-failure.json", record)
        raise
    print(json.dumps(record, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu-output", type=Path, required=True)
    acquire(parser.parse_args().gpu_output)
