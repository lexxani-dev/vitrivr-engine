# @author Vajihe Ansari
# @version 1.0.0
"""Acquire only the fixed, individually authorized public iART evaluation subset."""

import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
import urllib.request

sys.dont_write_bytecode = True

from PIL import Image

import capture


REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
MAX_IMAGES, MAX_FILE, MAX_TOTAL = 24, 20 * 1024 * 1024, 200 * 1024 * 1024


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def collect(root):
    root = root.resolve(strict=True)
    if root.drive.upper() != "D:":
        raise ValueError("Images, evidence and generated collection state must stay on D:")
    inventory = read(root / "rights-inventory.json")
    selected = [item for item in inventory["entries"] if item["selected"]]
    if not 1 <= len(selected) <= MAX_IMAGES or any(item["rights_status"] != "authorized" for item in selected):
        raise ValueError("Only the fixed, individually authorized cohort may be downloaded")
    if len({item["id"] for item in selected}) != len(selected):
        raise ValueError("Duplicate selected image IDs")
    lookup = {item["id"]: item for item in read(root / "rights-selected-entries.json")}
    output = root / "collection"
    if (output / "manifest.json").exists():
        raise ValueError("Collection is already complete; preserve its manifest and bytes")
    image_dir = output / "images"
    image_dir.mkdir(parents=True, exist_ok=True)
    images, total = [], 0
    for item in selected:
        image_id = item["id"]
        url = item["cached_image_url"]
        parsed = urlsplit(url)
        if not re.fullmatch(r"[a-f0-9]{32}", image_id) or parsed.scheme != "https" or parsed.netloc != "www.iart.vision" or parsed.path != f"/media/{image_id[:2]}/{image_id[2:4]}/{image_id}.jpg" or parsed.query:
            raise ValueError("Only the captured full-size public iART media URL is allowed")
        path = image_dir / (image_id + ".jpg")
        receipt = output / "receipts" / (image_id + ".json")
        if path.exists():
            record = read(receipt)
            data = path.read_bytes()
            if record["sha256"] != hashlib.sha256(data).hexdigest() or record["url"] != url:
                raise ValueError("Existing image does not match its original acquisition receipt")
        else:
            started = datetime.datetime.now(datetime.timezone.utc).isoformat()
            request = urllib.request.Request(url, headers={"User-Agent": "vitrivr-iART-bounded-local-evaluation/1.0"})
            # Sequential, bounded requests to the same anonymous media route used by the UI.
            with urllib.request.urlopen(request, timeout=45) as response:
                if response.status != 200 or not response.headers.get("Content-Type", "").startswith("image/"):
                    raise ValueError("Captured media URL did not return an image")
                if response.geturl() != url:
                    raise ValueError("Unexpected redirect: inspect before acquiring image bytes")
                data = response.read(MAX_FILE + 1)
                headers = {name: response.headers[name] for name in capture.SAFE_HEADERS if name in response.headers}
            if len(data) > MAX_FILE or total + len(data) > MAX_TOTAL:
                raise ValueError("Bounded collection acquisition size exceeded")
            path.write_bytes(data)
            record = {"url": url, "received_at": started, "headers": headers,
                      "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            capture.save(receipt, record)
            time.sleep(1)
        total += len(data)
        if total > MAX_TOTAL or len(data) > MAX_FILE:
            raise ValueError("Bounded collection acquisition size exceeded")
        with Image.open(path) as image:
            dimensions = list(image.size)
            image.verify()
        source = lookup[image_id]
        images.append({"id": image_id, "filename": path.name, "path": str(path),
                       "sha256": record["sha256"], "bytes": len(data), "dimensions": dimensions,
                       "title": " / ".join(item["title"]), "creator": item["creator"],
                       "role": item["role"], "public_rank": item["public_rank"],
                       "public_query_label": source["public_query_label"],
                       "image_url": url, "rights": {**item, "status": item["rights_status"]},
                       "capture_entry_file": str(root / "rights-selected-entries.json")})
        print(f"Acquired {len(images)}/{len(selected)}: {image_id} {len(data)} bytes {dimensions}", flush=True)
    manifest = {"indexer_revision": REVISION, "collection_id": "iart-public-" + root.name,
                "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "public_capture": str(root), "selection_rule": inventory["selection_rule"],
                "queries": [capture.QUERY, "a woman holding a child", "a painting of a religious scene",
                            "a landscape with mountains and a river", "an abstract geometric painting"],
                "images": images, "downloaded_bytes": total,
                "notes": ["Fixed rights-qualified subset of actual public iART images; not a full collection comparison.",
                          "Nine white-piano returned candidates plus eight independently sampled controls. No selection by local score.",
                          "Exact full-size public cached JPEGs retained unchanged; original public indexed pixel rendition is unknown.",
                          "Museum Public Domain item notices do not resolve separate original source/model redistribution permissions."]}
    capture.save(output / "manifest.json", manifest)
    print("Collection manifest: " + str(output / "manifest.json"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    collect(parser.parse_args().capture)
