# @author Vajihe Ansari
# @version 1.0.0
"""Local three-way public iART / original reference / vitrivr comparison."""

import argparse
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import mimetypes
from pathlib import Path
import sys
import threading
from urllib.parse import quote_plus, unquote, urlsplit

sys.dont_write_bytecode = True

import capture
import evaluate


STATIC = Path(__file__).parent / "static"


def values(entry, group, name):
    return [item.get("value_str", item.get("value_int")) for item in entry.get(group, [])
            if item.get("name") == name]


def public_url(query):
    return "https://www.iart.vision/search?lang=en&query=" + quote_plus("+txt:" + query)


def captured_at(directory):
    receipts = sorted(directory.glob("*/response-headers.json"))
    return evaluate.read(receipts[-1])["received_at"] if receipts else None


def finite_score(value):
    if not isinstance(value, (float, int)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError("Result score must be finite")
    return float(value)


# @author Vajihe Ansari
# @version 1.0.0
class Comparison:
    def __init__(self, run, capture_root, base, schema, reference_url):
        self.run, self.capture = run, capture_root
        self.base, self.schema, self.reference_url = base, schema, reference_url.rstrip("/")
        self.manifest = evaluate.read(run / "manifest.json")
        if not 1 <= len(self.manifest["images"]) <= evaluate.CAP:
            raise ValueError("The shared collection must remain bounded")
        self.images = {item["id"]: item for item in self.manifest["images"]}
        self.paths = {}
        for image_id, image in self.images.items():
            path = Path(image["path"]).resolve(strict=True)
            if path.drive.upper() != "D:" or image["rights"]["status"] != "authorized" or evaluate.retrieval.digest(path) != image["sha256"]:
                raise ValueError("Shared image rights, path or bytes changed")
            self.paths[image_id] = path
        persisted = evaluate.retrieval.read_persisted(run)
        self.ids = {item["retrievableid"]: item["id"] for item in persisted}
        self.selected = {item["id"]: item["get_entry"] for item in evaluate.read(capture_root / "rights-selected-entries.json")}
        self.reference = evaluate.retrieval.request_json(self.reference_url + "/health")
        self.embedding = evaluate.retrieval.request_json("http://127.0.0.1:5007/health")
        saved = evaluate.read(run / "reference.json")
        if not saved.get("complete") or self.reference["assets"] != saved["assets"] or self.reference["image_count"] != len(self.images):
            raise ValueError("Independent reference provenance or image collection differs")
        if self.reference["assets"] != {name: item["sha256"] for name, item in self.embedding["assets"].items()}:
            raise ValueError("Implementation and reference models differ")
        if self.reference["runtime"]["redis_run_id"] != saved["runtime"]["redis_run_id"] or self.reference["runtime"]["container_id"] == self.embedding["runtime"]["container_id"]:
            raise ValueError("Independent original-reference runtime identity changed")
        if self.reference["indexer_revision"] != evaluate.retrieval.REVISION or self.embedding["indexer_revision"] != evaluate.retrieval.REVISION:
            raise ValueError("Only the pinned original indexer revision is supported")
        if {image["id"] for image in saved["images"]} != set(self.images):
            raise ValueError("Independent reference image IDs differ")
        for image in saved["images"]:
            common = self.images[image["id"]]
            if image["source_sha256"] != common["sha256"] or image["input_sha256"] != common["input_sha256"]:
                raise ValueError("Independent reference image inputs differ")
        self.settings = evaluate.read(capture_root / "white-piano/search-settings.json")
        if self.settings != capture.parameters(capture.QUERY):
            raise ValueError("The recorded baseline must use the inspected public sentence-search settings")
        self.baseline_public = evaluate.read(capture_root / "white-piano/final-response.json")["entries"]
        self.lock = threading.Lock()
        result = evaluate.read(run / "results.json")
        evaluate.retrieval.require_equivalence(result)
        baseline = next(item for item in result["queries"] if item["query"] == capture.QUERY)
        self.initial = self.response(capture.QUERY, self.baseline_public, capture_root / "white-piano",
                                     baseline["original_results"], baseline["vitrivr_results"], "recorded-evaluation")

    def status(self):
        return {"available": True, "query": capture.QUERY, "capture_id": self.capture.name,
                "captured_at": captured_at(self.capture / "white-piano"), "public_url": public_url(capture.QUERY),
                "settings": self.settings, "shared_collection_count": len(self.images),
                "selection_rule": self.manifest["selection_rule"],
                "model_equivalence": "Public deployed checkpoint/runtime not verified; local original/vitrivr assets are identical",
                "notes": ["Only the two local systems search an identical collection. Public returned ranks have a different collection scope.",
                          "The public baseline is the actual captured white-piano response. New sentences submit a normal anonymous public search.",
                          "Only individually authorized shared images are loaded. Public-only entries remain metadata/source links.",
                          "Semantic CLIP retrieval is separate from tag/metadata search in the preserved demo.",
                          "Original source/model redistribution permissions remain unresolved; no push."]}

    def record(self, entry, rank, score, kind, **extra):
        image_id = entry["id"]
        common = self.images.get(image_id)
        rights = common["rights"] if common else None
        return {"public_id": image_id, "title": " / ".join(map(str, values(entry, "meta", "title"))) or image_id,
                "creator": " / ".join(map(str, values(entry, "meta", "artist_name"))),
                "image_url": "/images/" + image_id if common else None,
                "source_url": next(iter(values(entry, "origin", "link")), None),
                "provider_url": next(iter(values(entry, "meta", "url")), None),
                "score": score, "score_kind": kind, "rank": rank,
                "in_shared_collection": bool(common), "license": rights["license_name"] if rights else values(entry, "meta", "license"),
                "rights": rights, "metadata": entry, **extra}

    def response(self, query, entries, directory, original, implemented, mode):
        for rows in (original, implemented):
            ids = [row["id"] for row in rows]
            if not ids or len(ids) != len(set(ids)) or not set(ids) <= set(self.images):
                raise ValueError("Local response is empty, duplicated or outside the fixed image collection")
        public = []
        seen = set()
        for rank, entry in enumerate(entries, start=1):
            image_id = entry["id"]
            if image_id in seen:
                raise ValueError("Public response has duplicate IDs; preserve before interpreting rank")
            seen.add(image_id)
            if entry.get("collection", {}).get("is_public") is False:
                raise ValueError("Public response contains a non-public collection")
            coordinate = entry.get("coordinates", [])
            score = finite_score(coordinate[0]) if len(coordinate) == 1 else None
            public.append(self.record(entry, rank, score,
                                      "Public reported final cosine coordinate (deployed implementation unverified)" if score is not None else "Public scalar score not exposed in this mode"))
        left = [self.record(self.selected[row["id"]], row["rank"], finite_score(row["score"]), "Original FeatureCosineMapping cosine") for row in original]
        right = [self.record(self.selected[row["id"]], row["rank"], finite_score(row["score"]), "Cosine = 2 × vitrivr normalized score − 1",
                             normalized_score=row.get("vitrivr_score")) for row in implemented]
        scores = {row["public_id"]: row["score"] for row in right}
        pairs = [(row["score"], scores[row["public_id"]]) for row in left if row["public_id"] in scores]
        same_set = {row["public_id"] for row in left} == set(scores)
        return {"query": query, "shared_collection_count": len(self.images),
                "public": {"scope": "public-service-returned-candidates", "capture_id": directory.parent.name + "/" + directory.name,
                           "captured_at": captured_at(directory), "public_url": public_url(query), "settings": capture.parameters(query),
                           "results": public, "mode": "captured-public-response", "returned_count": len(entries)},
                "local_original": {"scope": "shared-subset", "results": left, "mode": mode},
                "vitrivr": {"scope": "shared-subset", "results": right, "mode": mode},
                "comparison": {"local_equivalence": {
                    "same_order": [row["public_id"] for row in left] == [row["public_id"] for row in right],
                    "same_images": same_set, "max_score_delta": max((abs(a - b) for a, b in pairs), default=0),
                    "tolerance_pass": same_set and bool(pairs) and all(abs(a - b) <= evaluate.retrieval.ATOL + evaluate.retrieval.RTOL * abs(a) for a, b in pairs),
                    "atol": evaluate.retrieval.ATOL, "rtol": evaluate.retrieval.RTOL},
                    "public_observation": {"same_collection": False, "notes": [
                        "Public candidates are shown in their original API order. A shared-only display filter retains those original rank numbers.",
                        "Public stored-image vectors and score differences are documented in public-report.md; full ranking equivalence is not established."]}}}

    def search(self, query, limit):
        if not isinstance(query, str) or not query.strip() or len(query.encode("utf-8")) > 65536:
            raise ValueError("Enter a nonempty complete sentence within 64 KiB")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= len(self.images):
            raise ValueError("Result limit must be within the fixed shared collection")
        query = query.strip()
        with self.lock:
            stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
            evidence = self.run / "query-evidence" / stamp
            capture.save(evidence / "request.json", {"query": query, "limit": limit, "public_settings": capture.parameters(query)})
            try:
                if query == capture.QUERY:
                    entries, directory = self.baseline_public, self.capture / "white-piano"
                else:
                    target = self.run / "live-captures" / stamp
                    entries = capture.Capture(target).search("sentence", capture.parameters(query))
                    directory = target / "sentence"
                original = evaluate.retrieval.request_json(self.reference_url + "/search", {"query": query, "limit": limit})
                raw = evaluate.query_engine(self.base, self.schema, query, limit)
                capture.save(evidence / "original-response.json", original)
                capture.save(evidence / "vitrivr-response.json", raw)
                if len(original["results"]) != limit or len(raw) != limit:
                    raise ValueError("Both local systems must return exactly the requested bounded result count")
                implemented = [{"id": self.ids[row["id"]], "score": 2 * finite_score(row["score"]) - 1,
                                "vitrivr_score": finite_score(row["score"]), "rank": rank}
                               for rank, row in enumerate(raw, start=1)]
                result = self.response(query, entries, directory, original["results"], implemented, "live-local-runtime")
                result["evidence_directory"] = str(evidence)
                capture.save(evidence / "comparison.json", result)
                return result
            except Exception as error:
                capture.save(evidence / "failure.json", {"error": type(error).__name__, "message": str(error)})
                raise


# @author Vajihe Ansari
# @version 1.0.0
class Handler(BaseHTTPRequestHandler):
    def send(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def json(self, status, value):
        self.send(status, json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/public/status":
            return self.json(200, self.server.comparison.status())
        if path == "/api/public/data":
            return self.json(200, self.server.comparison.initial)
        if path.startswith("/images/"):
            image = self.server.comparison.paths.get(unquote(path[len("/images/"):]))
            if image:
                return self.send(200, image.read_bytes(), "image/jpeg")
        static = {"/": "index.html", "/static/app.js": "app.js", "/static/styles.css": "styles.css"}.get(path)
        if static:
            return self.send(200, (STATIC / static).read_bytes(), (mimetypes.guess_type(static)[0] or "application/octet-stream") + "; charset=utf-8")
        self.json(404, {"error": "Not found in this local bounded comparison"})

    def do_POST(self):
        if self.path != "/api/public/search":
            return self.json(404, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1024 * 1024:
                return self.json(413, {"error": "Invalid request size"})
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Request must be a JSON object")
            result = self.server.comparison.search(payload.get("query"), payload.get("limit", len(self.server.comparison.images)))
            self.json(200, result)
        except (ValueError, TypeError) as error:
            self.json(400, {"error": str(error)})
        except Exception as error:
            self.json(503, {"error": f"Comparison unavailable: {type(error).__name__}: {error}"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--reference-url", default="http://127.0.0.1:5009")
    parser.add_argument("--port", type=int, default=5091)
    args = parser.parse_args()
    run, captured = args.run.resolve(strict=True), args.capture.resolve(strict=True)
    if run.drive.upper() != "D:" or captured.drive.upper() != "D:":
        parser.error("All evaluation evidence and assets must remain on D:")
    process, base, schema = evaluate.retrieval.start_engine(run)
    try:
        comparison = Comparison(run, captured, base, schema, args.reference_url)
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
        server.comparison = comparison
        print(f"Public three-way comparison: http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        finally:
            server.server_close()
    finally:
        evaluate.retrieval.stop_engine(process, run)


if __name__ == "__main__":
    main()
