# @author Vajihe Ansari
# @version 1.0.0
"""Read-only mapping search for the forty currently unmapped local images.

Textual image metadata and scoped existing repository artifacts only. No image
upload, network request, identifier guessing, model load or encoder inference.
"""

import hashlib
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
from PIL import Image, ExifTags

REPO = Path("C:/vitrivr/vitrivr-engine")
OUT = Path("D:/vitrivr-iart/investigation-20261116/data/mapping-search.json")
HEX = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{32}(?![0-9A-Fa-f])")
URL = re.compile(r"https?://[^\s<>\"'\x00]+")
MEDIA = re.compile(r"/media/[0-9a-f]{2}/[0-9a-f]{2}/([0-9a-f]{32})(?:_[a-z])?\.[A-Za-z]+")
TEXT_LIMIT = 64 * 1024


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def text(value):
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return value if isinstance(value, str) else None


def extracted(value):
    urls = list(dict.fromkeys(URL.findall(value)))
    return {"urls": [{"value": url, "role": "license_or_namespace" if any(domain in url for domain in ("creativecommons.org", "ns.adobe.com", "w3.org", "purl.org", "iptc.org", "digikam.org")) else "unverified_source_or_creator_clue"} for url in urls],
            "hex32_candidates": list(dict.fromkeys(HEX.findall(value))),
            "canonical_media_ids": list(dict.fromkeys(MEDIA.findall(value)))}


def metadata(path):
    result = []
    def add(field, value):
        content = text(value)
        if content is None or not content.strip():
            return
        if len(content) > TEXT_LIMIT:
            result.append({"field": field, "text_omitted": "Exceeds 64 KiB textual metadata bound", "character_count": len(content), **extracted(content)})
        else:
            result.append({"field": field, "text": content, **extracted(content)})
    with Image.open(path) as image:
        exif = image.getexif()
        for tag, value in exif.items():
            if tag not in (34853, 34665):
                add("EXIF." + ExifTags.TAGS.get(tag, str(tag)), value)
        if 34665 in exif:
            for tag, value in exif.get_ifd(34665).items():
                add("EXIF.SubIFD." + ExifTags.TAGS.get(tag, str(tag)), value)
        for key, value in image.info.items():
            if key != "icc_profile" and isinstance(value, (str, bytes)):
                if key.lower() in ("comment", "xmp", "xml:com.adobe.xmp", "description", "source", "author", "copyright", "title", "software"):
                    add("ImageInfo." + key, value)
        for key, value in getattr(image, "text", {}).items():
            add("PNGText." + key, value)
        for index, (marker, payload) in enumerate(getattr(image, "applist", [])):
            if marker == "COM":
                add("JPEG.COM." + str(index), payload)
            elif marker == "APP1" and payload.startswith(b"http://ns.adobe.com/xap/1.0/\x00"):
                add("JPEG.APP1.XMP." + str(index), payload.split(b"\x00", 1)[1])
    return result


def scalar_contexts(value, names, location="$", output=None):
    output = [] if output is None else output
    if isinstance(value, dict):
        direct = [(key, item) for key, item in value.items() if isinstance(item, str)]
        mentions = {name for key, item in direct if key.lower() not in ("regex", "notes") for name in names if name.lower() in item.lower()}
        if mentions:
            # Keep immediate metadata/path/ID fields. Do not borrow other image
            # IDs from a parent collection's nested images or feature arrays.
            fields = {key: item for key, item in direct if len(item) <= TEXT_LIMIT and key.lower() not in ("regex",)}
            output.append({"location": location, "filenames": sorted(mentions), "fields": fields,
                           "extracted": extracted("\n".join(fields.values()))})
        for key, item in value.items():
            if key not in ("feature", "vector", "descriptor", "annotations") and isinstance(item, (dict, list)):
                scalar_contexts(item, names, location + "." + key, output)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            if isinstance(item, (dict, list)):
                scalar_contexts(item, names, location + "[" + str(index) + "]", output)
    return output


def main():
    if OUT.exists():
        raise ValueError("Completed mapping search exists; preserve it")
    inventory_path = OUT.parent / "inventory-50.json"
    inventory = load(inventory_path)
    missing = [item for item in inventory["images"] if not item["public_embedding_available"]]
    if len(missing) != 40:
        raise ValueError("Expected the forty explicitly unmapped target images")
    images = []
    for item in missing:
        path = Path(item["path"])
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        if checksum != item["sha256"]:
            raise ValueError("Existing source file changed: " + item["filename"])
        fields = metadata(path)
        images.append({"id": item["id"], "filename": item["filename"], "path": str(path), "sha256": checksum,
                       "metadata_fields": fields, "public_mapping_confirmed": False,
                       "reason": "Textual source clues or document IDs do not establish a unique verified public iART image ID"})
    allowed = set()
    for name in ("example", "docs", "example-configs", "configs"):
        folder = REPO / name
        if folder.exists():
            allowed.update(path for path in folder.rglob("*") if path.is_file() and path.suffix.lower() in (".json", ".md", ".txt", ".csv", ".xml", ".yaml", ".yml"))
    build = REPO / "build"
    allowed.update(path for path in build.rglob("*manifest*.json") if path.is_file())
    allowed.update(path for path in REPO.glob("*config*.json") if path.is_file())
    names = [item["filename"] for item in missing]
    files, contexts, skipped, total = [], [], [], 0
    for path in sorted(allowed):
        size = path.stat().st_size
        if size > 8 * 1024 * 1024 or total + size > 80 * 1024 * 1024:
            skipped.append({"path": str(path), "bytes": size, "reason": "Scoped diagnostic text size bound"})
            continue
        raw = path.read_bytes()
        total += size
        content = raw.decode("utf-8-sig", errors="replace")
        matches = [name for name in names if name.lower() in content.lower()]
        files.append({"path": str(path), "bytes": size, "sha256": hashlib.sha256(raw).hexdigest(), "mentioned_filenames": matches})
        if not matches:
            continue
        if path.suffix.lower() == ".json":
            try:
                for context in scalar_contexts(json.loads(content), matches):
                    contexts.append({"path": str(path), **context})
                continue
            except json.JSONDecodeError:
                pass
        for number, line in enumerate(content.splitlines(), start=1):
            mentioned = [name for name in matches if name.lower() in line.lower()]
            if mentioned:
                contexts.append({"path": str(path), "line": number, "filenames": mentioned,
                                 "text": line[:4096], "extracted": extracted(line)})
    candidates = []
    for context in contexts:
        clues = context["extracted"]
        if clues["hex32_candidates"] or clues["canonical_media_ids"] or any(url["role"] == "unverified_source_or_creator_clue" for url in clues["urls"]):
            candidates.append(context)
    result = {"scope": "Only forty unmapped image textual metadata plus existing example/docs/configuration text and build manifest artifacts",
              "network_requests": 0, "image_uploads": 0, "encoder_inference_performed": False,
              "inventory_path": str(inventory_path), "unmapped_images_scanned": len(images),
              "image_metadata": images, "artifact_files_scanned": files, "artifact_text_bytes": total,
              "artifact_filename_contexts": contexts, "artifact_possible_mapping_clues": candidates, "skipped_artifacts": skipped,
              "new_public_mappings_confirmed": [],
              "interpretation": "Source URLs, creator/copyright text and Adobe/XMP document identifiers are retained as clues. No document hash/UUID or unrelated nearby image ID is promoted to a public iART ID. No live lookup or reverse-image upload was attempted."}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"unmapped_images_scanned": len(images), "artifact_files_scanned": len(files), "artifact_text_bytes": total,
                      "artifact_contexts": len(contexts), "candidate_contexts_for_review": len(candidates), "skipped_artifacts": len(skipped)}, indent=2), flush=True)


if __name__ == "__main__":
    main()
