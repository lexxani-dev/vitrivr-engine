# @author Vajihe Ansari
# @version 1.0.0
"""Capture bounded, anonymous public iART search metadata without image downloads."""

import argparse
from copy import deepcopy
import datetime
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.request


BASE = "https://www.iart.vision/api"
QUERY = "a man behind a white piano"
SAFE_HEADERS = ("Date", "Content-Type", "Content-Length", "Last-Modified", "ETag", "Cache-Control", "Server", "Retry-After")
AGGREGATIONS = ["meta.depicts", "meta.genre", "meta.location", "meta.medium",
                "meta.object_type", "meta.institution", "meta.artist_name", "origin.name"]


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def parameters(query):
    return {
        "lang": "en",
        "query": [] if query is None else [{"type": "txt", "positive": True, "value": query}],
        "random": None, "filters": {},
        "settings": {
            "weights": {},
            "layout": {"itemSize": 0, "sortOrder": "asc", "sortType": "relevance",
                       "viewGrid": False, "viewType": "flexible"},
            "cluster": {},
        },
        "full_text": [], "date_range": [], "bookmarks": False,
        "aggregate": list(AGGREGATIONS),
    }


# @author Vajihe Ansari
# @version 1.0.0
class Capture:
    def __init__(self, root):
        self.root = root
        self.requests = 0

    def post(self, endpoint, payload, directory):
        """No cookie jar, authorization header, authentication or hidden endpoint."""
        url = BASE + endpoint
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(url, body, {"Content-Type": "application/json"})
        self.requests += 1
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
        save(directory / "request.json", {"method": "POST", "url": url, "body": payload,
                                          "started_at": stamp, "request_bytes": len(body)})
        try:
            response = urllib.request.urlopen(request, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            # Metadata only, with a hard response-size limit and no image requests.
            raw = response.read(20 * 1024 * 1024 + 1)
            if len(raw) > 20 * 1024 * 1024:
                raise RuntimeError("Public metadata response exceeds the 20 MiB safety bound")
            headers = {key: response.headers[key] for key in SAFE_HEADERS if key in response.headers}
            status = response.status
        record = {"url": url, "status": status, "headers": headers,
                  "received_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "response.raw").write_bytes(raw)
        save(directory / "response-headers.json", record)
        if status != 200:
            raise RuntimeError(f"Public endpoint returned HTTP {status}; capture preserved, no automatic retry")
        try:
            result = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RuntimeError("Public endpoint did not return JSON; raw response preserved") from error
        save(directory / "response.json", result)
        return result

    def search(self, label, params):
        target = self.root / label
        save(target / "search-settings.json", params)
        start = time.monotonic()
        result = self.post("/search", {"params": params}, target / "000-submit")
        polls = 0
        while "job_id" in result:
            if time.monotonic() - start >= 120:
                raise TimeoutError("Public search exceeded the bounded 120-second polling interval")
            time.sleep(1)
            polls += 1
            result = self.post("/search", {"params": {"job_id": result["job_id"]}}, target / f"{polls:03d}-poll")
        if not isinstance(result.get("entries"), list):
            raise RuntimeError("Public search response has no entries array")
        save(target / "final-response.json", result)
        save(target / "ranking.json", [{"rank": rank, **entry} for rank, entry in enumerate(result["entries"], start=1)])
        print(f"{label}: {len(result['entries'])} public results, {polls} polls", flush=True)
        return result["entries"]


def select(entries, count, used, role):
    selected = []
    for rank, entry in enumerate(entries, start=1):
        image_id = entry.get("id")
        if not isinstance(image_id, str) or not image_id or image_id in used:
            continue
        # Do not obtain restricted collections or silently reinterpret them as public.
        collection = entry.get("collection")
        if isinstance(collection, dict) and collection.get("is_public") is False:
            raise RuntimeError("Anonymous response contains a non-public collection; stop for access review")
        used.add(image_id)
        selected.append({"id": image_id, "role": role, "public_rank": rank, "search_entry": deepcopy(entry)})
        if len(selected) == count:
            break
    if len(selected) != count:
        raise RuntimeError(f"Only {len(selected)} unique public entries available for fixed {role} sample of {count}")
    return selected


def is_explicit_rijks_pdm(entry):
    licenses = [item.get("value_str", "").rstrip("/") for item in entry.get("meta", []) if item.get("name") == "license"]
    origins = [item.get("value_str", "").casefold() for item in entry.get("origin", []) if item.get("name") == "name"]
    return "rijksmuseum" in origins and "https://creativecommons.org/publicdomain/mark/1.0" in licenses


def amend_rights(root):
    """Retain initial captures; amend eligibility solely for documented rights."""
    root = root.resolve(strict=True)
    if root.drive.upper() != "D:":
        raise ValueError("Captured public metadata must stay on drive D:")
    white = json.loads((root / "white-piano/final-response.json").read_text(encoding="utf-8"))["entries"]
    filtered_params = parameters(None)
    filtered_params["filters"] = {"origin.name": [{"name": "rijksmuseum", "positive": True}]}
    policy = {
        "previous_policy": "sampling-policy.json", "reason": "Per-image redistribution/access rights could not be established for many initial Artigo/Wikidata/Kenom records; selection must not use local ranking agreement.",
        "positive_candidate_window": 40, "positive_maximum": 16,
        "positive_eligibility": "First at most 16 unique entries within captured white-piano ranks 1..40 with explicit Rijksmuseum origin and Public Domain Mark metadata.",
        "control_candidate_window": 40, "control_count": 8,
        "control_selection": "First eight distinct explicitly PDM Rijksmuseum entries from a separate default search with the normal public origin.name=rijksmuseum filter, excluding positive IDs.",
        "not_used_for_selection": ["Local model scores", "Local/public ranking agreement", "Manual visual relevance"],
        "control_search_params": filtered_params, "image_downloads": 0,
    }
    policy_path = root / "rights-sampling-policy.json"
    if policy_path.exists() and json.loads(policy_path.read_text(encoding="utf-8")) != policy:
        raise ValueError("Existing rights amendment differs; preserve it rather than overwrite")
    save(policy_path, policy)
    capture = Capture(root)
    control_file = root / "rijksmuseum-default-controls/final-response.json"
    if control_file.exists():
        controls = json.loads(control_file.read_text(encoding="utf-8"))["entries"]
    else:
        controls = capture.search("rijksmuseum-default-controls", filtered_params)
    selected, used = [], set()
    for rank, entry in enumerate(white[:40], start=1):
        if not is_explicit_rijks_pdm(entry) or entry["id"] in used:
            continue
        used.add(entry["id"])
        selected.append({"id": entry["id"], "role": "white-piano", "public_rank": rank,
                         "public_query_label": "white-piano", "search_entry": entry})
        if len(selected) == 16:
            break
    positive_count = len(selected)
    for rank, entry in enumerate(controls[:40], start=1):
        if not is_explicit_rijks_pdm(entry) or entry["id"] in used:
            continue
        used.add(entry["id"])
        selected.append({"id": entry["id"], "role": "default-control", "public_rank": rank,
                         "public_query_label": "rijksmuseum-default-controls", "search_entry": entry})
        if len(selected) - positive_count == 8:
            break
    if not positive_count or len(selected) - positive_count != 8:
        raise RuntimeError("The fixed rights-eligible candidate windows do not supply the bounded cohort")
    save(root / "rights-selected-search-entries.json", selected)
    cache = {}
    for filename in ("selected-entries.json", "rights-selected-entries.json"):
        path = root / filename
        if path.exists():
            for entry in json.loads(path.read_text(encoding="utf-8")):
                if entry.get("get_entry"):
                    cache[entry["id"]] = entry["get_entry"]
    lookup_calls = 0
    try:
        for number, item in enumerate(selected, start=1):
            if item["id"] in cache:
                item["get_entry"] = cache[item["id"]]
                item["lookup_reused"] = True
            else:
                # At most two attempts after a connection timeout; never retry HTTP
                # access/rate-limit errors or recapture successful public searches.
                for attempt in (1, 2):
                    time.sleep(3 if attempt == 1 else 10)
                    target = root / "rights-entry-lookups" / f"{number:02d}" / f"attempt-{attempt}"
                    lookup_calls += 1
                    if lookup_calls > 24:
                        raise RuntimeError("Rights amendment reached the additional metadata-lookup bound")
                    try:
                        response = capture.post("/get", {"params": {"id": item["id"]}}, target)
                    except urllib.error.URLError as error:
                        save(target / "connection-error.json", {"error": type(error).__name__, "message": str(error)})
                        if attempt == 2:
                            raise
                        continue
                    entry = response.get("entry")
                    if not isinstance(entry, dict) or entry.get("id") != item["id"]:
                        raise RuntimeError("Rights-eligible lookup returned a different/missing ID")
                    item["get_entry"] = entry
                    item["lookup_reused"] = False
                    break
            save(root / "rights-selected-entries.json", selected)
            print(f"Rights metadata {number}/{len(selected)}: {item['id']} ({item['role']})", flush=True)
        save(root / "rights-capture-manifest.json", {
            "complete": True, "positive_count": positive_count, "control_count": 8,
            "selected_count": len(selected), "additional_http_requests": capture.requests,
            "additional_lookup_attempts": lookup_calls, "image_downloads": 0,
            "selection_file": "rights-selected-entries.json", "policy_file": "rights-sampling-policy.json",
            "interpretation": "Public ranks are positions in captured responses, not an exhaustive ranking of every public image. Public subset order is not a new public same-collection search.",
            "licensing_status": "Per-item explicit PDM metadata selected; provider confirmation is recorded by the separate rights audit.",
        })
        print("Rights-amended bounded metadata complete: " + str(root), flush=True)
    except Exception as error:
        save(root / "rights-capture-failure.json", {"complete": False, "error": type(error).__name__, "message": str(error), "additional_http_requests": capture.requests})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=Path("D:/vitrivr-iart/public-evaluation/captures"))
    parser.add_argument("--amend-rights", type=Path, help="Reuse existing search captures and apply the explicit rights-based sampling amendment")
    args = parser.parse_args()
    if args.amend_rights:
        amend_rights(args.amend_rights)
        return
    root = args.output_root.resolve()
    if root.drive.upper() != "D:":
        parser.error("Capture metadata and any later assets must stay on drive D:")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    output = root / stamp
    output.mkdir(parents=True, exist_ok=False)
    capture = Capture(output)
    policy = {
        "query": QUERY, "positive_count": 16, "control_count": 8,
        "selection": "First 16 unique anonymous public sentence-search entries, then first 8 unique default-search entries excluding already selected IDs. API order preserved. No score/performance/semantic agreement filtering.",
        "source": BASE, "image_downloads": 0,
        "scope": "Bounded normal public search/get requests only; no login, private collections or dataset enumeration.",
    }
    save(output / "sampling-policy.json", policy)
    print(output, flush=True)
    try:
        positive = capture.search("white-piano", parameters(QUERY))
        control = capture.search("default-controls", parameters(None))
        used = set()
        selected = select(positive, 16, used, "white-piano") + select(control, 8, used, "default-control")
        save(output / "selected-search-entries.json", selected)
        for number, item in enumerate(selected, start=1):
            # 24 sequential metadata lookups at a modest request rate. No image bytes.
            time.sleep(1)
            record = capture.post("/get", {"params": {"id": item["id"]}}, output / "entry-lookups" / f"{number:02d}")
            entry = record.get("entry")
            if not isinstance(entry, dict) or entry.get("id") != item["id"]:
                raise RuntimeError("Public entry lookup returned a different or missing image ID")
            item["get_entry"] = entry
            save(output / "selected-entries.json", selected)
            print(f"Metadata {number}/24: {item['id']} ({item['role']}, public rank {item['public_rank']})", flush=True)
        save(output / "capture-manifest.json", {"complete": True, **policy,
             "http_requests": capture.requests, "positive_results": len(positive), "control_results": len(control),
             "selected_count": len(selected), "selected_file": "selected-entries.json",
             "interpretation": "Public ranks are positions in captured responses, not an exhaustive ranking of every public image. Filtering to selected IDs is not a public same-collection rerun."})
        print("Public metadata capture complete: " + str(output), flush=True)
    except Exception as error:
        save(output / "capture-failure.json", {"complete": False, "error": type(error).__name__, "message": str(error), "http_requests": capture.requests})
        raise


if __name__ == "__main__":
    main()
