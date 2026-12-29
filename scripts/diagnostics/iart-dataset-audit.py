# @author Vajihe Ansari
# @version 1.0.0
"""Inventory the existing 50 local images and bounded public provenance evidence.

No existing image, evaluation output, model or production configuration is edited.
Only explicit existing public IDs are looked up; only the independently cleared
17-image cohort can acquire additional public preview or source rendition bytes.
"""

import argparse
import csv
import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
from PIL import Image

ROOT = Path("C:/vitrivr/vitrivr-engine")
CAPTURE = Path("D:/vitrivr-iart/public-evaluation/captures/20261115_224019_433779")
OUTPUT = Path("D:/vitrivr-iart/investigation-20261116/data")
API = "https://www.iart.vision/api/get"
HEADERS = ("Date", "Content-Type", "Content-Length", "ETag", "Last-Modified", "Cache-Control", "Retry-After")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def image_record(path):
    raw = path.read_bytes()
    with Image.open(path) as image:
        return {"path": str(path.resolve()), "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw), "dimensions": list(image.size), "mode": image.mode,
                "format": image.format, "exif_orientation": image.getexif().get(274),
                "icc_profile_sha256": hashlib.sha256(image.info["icc_profile"]).hexdigest() if image.info.get("icc_profile") else None}


def fetch(url, directory, body=None, maximum=3 * 1024 * 1024):
    directory.mkdir(parents=True, exist_ok=True)
    receipt = directory / "receipt.json"
    raw_file = directory / "response.raw"
    if receipt.exists() and raw_file.exists():
        record, raw = read(receipt), raw_file.read_bytes()
        if record["url"] != url or hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError("Existing captured evidence differs; do not overwrite")
        return record, raw
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    headers = {"User-Agent": "vitrivr-iART-bounded-diagnostic/1.0"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, None if body is None else json.dumps(body).encode(), headers)
    save(directory / "request.json", {"url": url, "method": request.get_method(), "body": body, "started_at": started})
    try:
        try:
            response = urllib.request.urlopen(request, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read(maximum + 1)
            record = {"url": url, "status": response.status,
                      "final_url": response.geturl(), "headers": {key: response.headers[key] for key in HEADERS if key in response.headers},
                      "received_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if len(raw) > maximum:
            raise ValueError("Bounded response size exceeded")
        raw_file.write_bytes(raw)
        save(receipt, record)
        return record, raw
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        save(directory / "failure.json", {"error": type(error).__name__, "message": str(error)})
        return {"url": url, "status": None, "error": str(error)}, b""


def inventory():
    folder = ROOT / "example/demo-images"
    paths = sorted(path for path in folder.rglob("*") if path.is_file() and path.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if len(paths) != 50:
        raise ValueError("Expected the existing 50-image dataset; inspect changes rather than expanding selection")
    existing_path = OUTPUT / "inventory-50.json"
    if existing_path.exists():
        existing = read(existing_path)
        by_path = {str(Path(item["path"]).resolve()): item for item in existing["images"]}
        if len(by_path) != 50 or set(by_path) != {str(path.resolve()) for path in paths}:
            raise ValueError("Existing diagnostic inventory collection differs; preserve the completed evidence")
        for path in paths:
            if hashlib.sha256(path.read_bytes()).hexdigest() != by_path[str(path.resolve())]["sha256"]:
                raise ValueError("Existing source image changed; preserve old inventory and investigate")
        return existing
    old = read(CAPTURE / "collection/manifest.json")
    previous = read(Path("D:/vitrivr-iart/retrieval/runs/20261113_210829_633622/manifest.json"))
    sha_public = {image["sha256"]: image["id"] for image in old["images"]}
    sha_prior = {image["sha256"]: image for image in previous["images"]}
    result = []
    for path in paths:
        image = image_record(path)
        public_id = path.stem if re.fullmatch(r"[0-9a-f]{32}", path.stem) else None
        image.update({"id": public_id or "local_" + image["sha256"][:24], "filename": path.name,
                      "relative_path": path.relative_to(folder).as_posix(), "category_directory": path.parent.name,
                      "public_id": public_id, "public_id_evidence": "Existing filename is a 32-hex ID; server lookup must independently confirm" if public_id else "No public ID mapping found in existing dataset",
                      "rights_status": "Existing user-provided local dataset; external redistribution rights not established",
                      "public_embedding_available": False, "public_embedding_missing_reason": "Pending bounded ID lookup" if public_id else "No publicly discoverable image ID mapping",
                      "prior_17_public_sha_match": sha_public.get(image["sha256"]),
                      "prior_12_local_evaluation_sha_match": image["sha256"] in sha_prior})
        result.append(image)
    manifest = {"schema_version": 1, "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "indexer_revision": "4e918250230594c7c09f26ab96cd664b7a392870", "collection_id": "existing-local-demo-50-20261116",
                "source_directory": str(folder), "image_count": len(result), "images": result,
                "queries": old["queries"], "notes": ["The existing 50 local images and the separately preserved 17 public comparison images are different cohorts.", "No source images were modified or acquired to fill this inventory."]}
    save(OUTPUT / "inventory-50.json", manifest)
    return manifest


def public_lookups(manifest):
    blocked = False
    for image in manifest["images"]:
        image_id = image["public_id"]
        if not image_id:
            continue
        if blocked:
            image["public_embedding_missing_reason"] = "Further public requests stopped after HTTP 429"
            continue
        directory = OUTPUT / "public-id-lookups" / image_id
        record, raw = fetch(API, directory, {"params": {"id": image_id}})
        image["public_lookup_receipt"] = str(directory / "receipt.json")
        image["public_lookup_status"] = record["status"]
        if record["status"] == 429:
            blocked = True
            image["public_embedding_missing_reason"] = "HTTP 429; no retry"
        elif record["status"] == 200:
            response = json.loads(raw)
            save(directory / "response.json", response)
            entry = response.get("entry", {})
            if entry.get("id") != image_id:
                image["public_embedding_missing_reason"] = "Public lookup returned missing or different entry ID"
            else:
                features = [annotation["feature"] for feature in entry.get("feature", []) if feature.get("plugin") == "clip_embedding_feature"
                            for annotation in feature.get("annotations", []) if annotation.get("type") == "clip_embedding"]
                image.update({"public_id_evidence": "Exact existing filename ID confirmed by anonymous public /api/get",
                              "public_entry_file": str(directory / "response.json"), "public_metadata": entry.get("meta", []),
                              "public_origin": entry.get("origin", []), "public_cached_path": entry.get("path"), "public_preview_path": entry.get("preview"),
                              "public_embedding_dimensions": [len(feature) for feature in features],
                              "public_embedding_available": len(features) == 1 and len(features[0]) == 512,
                              "public_embedding_missing_reason": None if len(features) == 1 and len(features[0]) == 512 else "No unique 512-dimensional public CLIP embedding"})
        else:
            image["public_embedding_missing_reason"] = "Public metadata unavailable: " + str(record["status"])
        save(OUTPUT / "inventory-50.json", manifest)
        print(f"Public ID lookup {image_id}: {record['status']}, vector available={image['public_embedding_available']}", flush=True)
        time.sleep(2)
    save(OUTPUT / "inventory-50.json", manifest)
    return blocked


def previews(blocked):
    selected = read(CAPTURE / "rights-selected-entries.json")
    rights = {item["id"]: item for item in read(CAPTURE / "rights-inventory.json")["entries"] if item["selected"]}
    result = []
    for item in selected:
        image_id, permission = item["id"], rights[item["id"]]
        if permission["rights_status"] != "authorized":
            raise ValueError("Only the individually cleared 17 public images may acquire previews")
        url = urljoin("https://www.iart.vision", item["get_entry"]["preview"])
        parsed = urlsplit(url)
        expected = f"/media/{image_id[:2]}/{image_id[2:4]}/{image_id}_m.jpg"
        if parsed.scheme != "https" or parsed.netloc != "www.iart.vision" or parsed.path != expected:
            raise ValueError("Preview is not the captured normal public media URL")
        if blocked:
            result.append({"id": image_id, "available": False, "reason": "Further requests stopped after HTTP 429"})
            continue
        directory = OUTPUT / "public-previews" / image_id
        record, raw = fetch(url, directory, maximum=5 * 1024 * 1024)
        if record["status"] == 429:
            blocked = True
        value = {"id": image_id, "url": url, "status": record["status"], "available": False}
        if record["status"] == 200 and record["headers"].get("Content-Type", "").startswith("image/"):
            path = directory / (image_id + "_m.jpg")
            if path.exists() and path.read_bytes() != raw:
                raise ValueError("Existing preview bytes changed; do not overwrite")
            path.write_bytes(raw)
            value.update({"available": True, **image_record(path), "rights_evidence_id": image_id})
        result.append(value)
        save(OUTPUT / "public-preview-inventory.json", result)
        print(f"Authorized public preview {image_id}: {record['status']}", flush=True)
        time.sleep(2)
    save(OUTPUT / "public-preview-inventory.json", result)


def sources():
    """Obtain only the exact original-origin URLs of the already cleared cohort."""
    rights = [item for item in read(CAPTURE / "rights-inventory.json")["entries"] if item["selected"]]
    if len(rights) != 17 or any(item["rights_status"] != "authorized" for item in rights):
        raise ValueError("The fixed independently authorized 17-image cohort is required")
    selected_ids = {item["id"] for item in read(CAPTURE / "collection/manifest.json")["images"]}
    if {item["id"] for item in rights} != selected_ids:
        raise ValueError("Source acquisition must not change the preserved public cohort")
    directory = OUTPUT / "source-renditions"
    plan = {"created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "selection": "Exact origin_url values of the fixed 17 independently verified PDM objects, with no variants or replacements",
            "maximum_file_bytes": 20 * 1024 * 1024, "maximum_total_bytes": 150 * 1024 * 1024,
            "timeout_seconds": 30, "request_interval_seconds": 2, "retry_policy": "No retry; HTTP429 stops all later requests",
            "images": [{"id": item["id"], "url": item["origin_url"], "rights_evidence": str(CAPTURE / "rights-inventory.json")} for item in rights]}
    plan_path = directory / "acquisition-plan.json"
    if plan_path.exists():
        prior = read(plan_path)
        if prior["images"] != plan["images"]:
            raise ValueError("Existing fixed source-acquisition plan differs; preserve it")
    else:
        save(plan_path, plan)
    total, stopped, records = 0, None, []
    for item in rights:
        image_id, url = item["id"], item["origin_url"]
        address = urlsplit(url)
        if address.scheme not in ("http", "https") or address.username or address.password:
            raise ValueError("Unexpected original source URL; review before requesting")
        record = {"id": image_id, "url": url, "available": False,
                  "rights_status": item["rights_status"], "museum_object_number": item["museum_object_number"],
                  "identity_status": "Not yet compared visually with cached image"}
        remaining = plan["maximum_total_bytes"] - total
        if stopped or remaining <= 0:
            record["reason"] = stopped or "Total download bound reached"
        else:
            target = directory / image_id
            try:
                receipt, raw = fetch(url, target, maximum=min(plan["maximum_file_bytes"], remaining))
                record.update(status=receipt.get("status"), receipt=str(target / "receipt.json"))
                total += len(raw)
                if receipt.get("status") == 429:
                    stopped = "HTTP429 received; no retry or subsequent source requests"
                if receipt.get("status") == 200 and receipt.get("headers", {}).get("Content-Type", "").startswith("image/"):
                    with Image.open(target / "response.raw") as image:
                        extension = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "TIFF": ".tiff"}.get(image.format)
                    if extension is None:
                        record["reason"] = "Unsupported source format preserved as raw response; not substituted"
                    else:
                        image_path = target / (image_id + "-source" + extension)
                        if image_path.exists() and image_path.read_bytes() != raw:
                            raise ValueError("Existing original source bytes differ; do not overwrite")
                        image_path.write_bytes(raw)
                        record.update(available=True, **image_record(image_path))
                else:
                    record["reason"] = "Source did not provide an accessible image: " + str(receipt.get("status"))
            except (ValueError, OSError) as error:
                record["reason"] = type(error).__name__ + ": " + str(error)
                save(target / "acquisition-failure.json", record)
            time.sleep(2)
        records.append(record)
        save(directory / "inventory.json", {"plan": str(plan_path), "image_count": 17, "completed_count": len(records),
                                            "available_count": sum(row["available"] for row in records),
                                            "response_bytes": total, "stopped_reason": stopped, "images": records})
        save(OUTPUT / "source-renditions-17.json", records)
        print(f"Original source {len(records)}/17 {image_id}: available={record['available']}, status={record.get('status')}", flush=True)


def summarize_existing():
    manifest = read(OUTPUT / "inventory-50.json")
    embeddings = []
    for image in manifest["images"]:
        if not image["public_id"]:
            continue
        directory = OUTPUT / "public-id-lookups" / image["public_id"]
        record = read(directory / "receipt.json")
        image["public_lookup_receipt"] = str(directory / "receipt.json")
        image["public_entry_file"] = str(directory / "response.raw")
        if record["status"] != 200:
            continue
        entry = json.loads((directory / "response.raw").read_bytes())["entry"]
        if entry["id"] != image["public_id"]:
            raise ValueError("Public lookup did not confirm the requested existing image ID")
        image["public_id_lookup_verified"] = True
        image["public_id_evidence"] = "Existing 32-hex filename ID independently confirmed by anonymous public /get response"
        image["public_image_byte_identity_verified"] = False
        found = []
        for feature in entry.get("feature", []):
            if feature.get("plugin") == "clip_embedding_feature":
                for annotation in feature.get("annotations", []):
                    if annotation.get("type") == "clip_embedding":
                        vector = annotation["feature"]
                        if len(vector) != 512 or not all(math.isfinite(value) for value in vector):
                            raise ValueError("Invalid public CLIP vector")
                        found.append({"id": image["id"], "dimension": len(vector), "feature": vector,
                                      "norm": math.sqrt(math.fsum(value * value for value in vector)),
                                      "plugin": feature["plugin"], "plugin_version": feature.get("version"),
                                      "type": annotation["type"], "source_lookup_receipt": str(directory / "receipt.json"),
                                      "public_path": entry.get("path"), "public_preview": entry.get("preview"),
                                      "metadata": entry.get("meta", []), "origin": entry.get("origin", [])})
        if len(found) != 1:
            raise ValueError("Expected exactly one exposed public CLIP feature per verified ID")
        embeddings.extend(found)
    save(OUTPUT / "inventory-50.json", manifest)
    save(OUTPUT / "public-embeddings-10.json", {"embedding_count": len(embeddings), "entries": embeddings,
                                               "limitation": "The IDs are confirmed; current public cached bytes and original indexed pixel identity are not verified for these existing local files."})
    missing = [image for image in manifest["images"] if not image["public_embedding_available"]]
    save(OUTPUT / "public-missing-samples.json", {"count": len(missing), "images": [{key: image.get(key) for key in ("id", "filename", "path", "public_embedding_missing_reason")} for image in missing]})
    columns = ("id", "filename", "category_directory", "sha256", "bytes", "mode", "exif_orientation", "public_id", "public_embedding_available", "public_embedding_missing_reason")
    with (OUTPUT / "inventory-50.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows({key: image.get(key) for key in columns} for image in manifest["images"])
    selected = read(CAPTURE / "collection/manifest.json")
    public_previews = {item["id"]: item for item in read(OUTPUT / "public-preview-inventory.json")}
    source_previews = {item["id"]: item for item in read(CAPTURE / "identity-reference/identity-inspection.json")["entries"]}
    renditions = []
    for image in selected["images"]:
        image_id = image["id"]
        renditions.append({"id": image_id,
                           "full_public_cached": {"path": image["path"], "sha256": image["sha256"], "dimensions": image["dimensions"], "url": image["image_url"]},
                           "public_display_preview": public_previews[image_id],
                           "independent_museum_preview": {key: source_previews[image_id].get(key) for key in ("source_preview", "source_preview_url", "source_preview_sha256", "source_preview_dimensions", "notes")},
                           "rights_evidence": str(CAPTURE / "rights-inventory.json"),
                           "indexed_rendition_verified": False})
    save(OUTPUT / "authorized-renditions-17.json", {"image_count": len(renditions), "images": renditions,
                                                    "limitation": "Full, public display preview and museum preview are legitimate public renditions; none is asserted to be the historical embedding input."})
    print(json.dumps({"local_images": len(manifest["images"]), "public_embeddings_available": len(embeddings),
                      "public_embeddings_unavailable": len(missing), "authorized_rendition_groups": len(renditions)}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lookup-public-ids", action="store_true")
    parser.add_argument("--download-authorized-previews", action="store_true")
    parser.add_argument("--summarize-existing", action="store_true", help="Summarize completed evidence without any new network requests")
    parser.add_argument("--download-authorized-sources", action="store_true", help="Acquire the exact original-origin renditions of the already cleared 17-image cohort")
    args = parser.parse_args()
    if OUTPUT.resolve().drive.upper() != "D:":
        raise ValueError("Diagnostic artifacts must remain on D:")
    if args.summarize_existing:
        summarize_existing()
        sys.exit(0)
    if args.download_authorized_sources:
        sources()
        sys.exit(0)
    manifest = inventory()
    print(str(OUTPUT / "inventory-50.json"), flush=True)
    blocked = public_lookups(manifest) if args.lookup_public_ids else False
    if args.download_authorized_previews:
        previews(blocked)
