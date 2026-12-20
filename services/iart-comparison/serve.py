# @author Vajihe Ansari
# @version 1.0.0
"""Read-only local comparison of real RedisAI iART results and PostgreSQL tags."""

import argparse
from collections import Counter, defaultdict
import datetime
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import mimetypes
from pathlib import Path
import re
import struct
import subprocess
from urllib.parse import parse_qs, unquote, urlsplit


REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
CLASSIFIERS = (
    "IconclassCLIPClassifier", "IconclassLSTMClassifier", "KaggleResnetClassifier",
    "IMet2020ResnetClassifier", "ImageNetResnetClassifier",
)
# Fixed before collecting independent reference results. Models are unchanged.
ATOL = 1e-6
RTOL = 1e-4
STATIC = Path(__file__).with_name("static")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def align_group(left, right):
    """Minimum absolute-error pairing for duplicate labels, retaining positions.

    Sorted one-dimensional assignments preserve score order. A small dynamic
    program chooses the subset when one side has additional duplicate labels.
    Equal-cost choices retain the earliest available occurrence.
    """
    swapped = len(left) > len(right)
    small, large = (right, left) if swapped else (left, right)
    small = sorted(small, key=lambda item: (item[1]["score"], item[0]))
    large = sorted(large, key=lambda item: (item[1]["score"], item[0]))
    costs = [[math.inf] * (len(large) + 1) for _ in range(len(small) + 1)]
    take = [[False] * (len(large) + 1) for _ in range(len(small) + 1)]
    costs[0] = [0.0] * (len(large) + 1)
    for i in range(1, len(small) + 1):
        for j in range(1, len(large) + 1):
            match = costs[i - 1][j - 1] + abs(small[i - 1][1]["score"] - large[j - 1][1]["score"])
            skip = costs[i][j - 1]
            take[i][j] = match < skip
            costs[i][j] = min(match, skip)
    pairs = []
    i, j = len(small), len(large)
    while i:
        if take[i][j]:
            a, b = small[i - 1], large[j - 1]
            pairs.append((b, a) if swapped else (a, b))
            i -= 1
        j -= 1
    return pairs


def compare(original, vitrivr):
    left, right = original["concepts"], vitrivr["concepts"]
    groups = defaultdict(lambda: ([], []))
    for side, values in enumerate((left, right)):
        for position, concept in enumerate(values):
            groups[(concept["type"], concept["label"])][side].append((position, concept))
    pairs = [pair for group in groups.values() for pair in align_group(*group)]
    matched_left = {a[0] for a, _ in pairs}
    matched_right = {b[0] for _, b in pairs}
    missing = [value for position, value in enumerate(left) if position not in matched_left]
    additional = [value for position, value in enumerate(right) if position not in matched_right]
    score_changes, order_changes = [], []
    max_absolute, max_relative, bit_exact = 0.0, 0.0, True
    for (left_position, a), (right_position, b) in pairs:
        error = abs(a["score"] - b["score"])
        allowed = ATOL + RTOL * abs(a["score"])
        max_absolute = max(max_absolute, error)
        max_relative = max(max_relative, error / abs(a["score"]) if a["score"] else (0 if not error else math.inf))
        bit_exact &= struct.pack("<f", a["score"]) == struct.pack("<f", b["score"])
        if error > allowed:
            score_changes.append({
                "label": a["label"], "type": a["type"], "original_position": left_position,
                "original_score": a["score"], "vitrivr_score": b["score"],
                "absolute_error": error, "allowed_error": allowed,
            })
        if left_position != right_position:
            order_changes.append({
                "label": a["label"], "type": a["type"],
                "original_position": left_position, "vitrivr_position": right_position,
            })
    # This is a display ranking only. Neither source's emitted order is changed.
    right_to_left = {b[0]: a[0] for a, b in pairs}
    left_ranked = sorted(range(len(left)), key=lambda position: -left[position]["score"])
    right_ranked = [right_to_left.get(position, -1) for position in sorted(range(len(right)), key=lambda position: -right[position]["score"])]
    same_labels = not missing and not additional
    provenance = all(original.get(key) == vitrivr.get(key) for key in ("classifier", "plugin", "version", "indexer_revision"))
    equivalent = same_labels and not score_changes and provenance
    same_order = same_labels and not order_changes
    same_ranking = same_labels and left_ranked == right_ranked
    return {
        "original_count": len(left), "vitrivr_count": len(right),
        "same_labels": same_labels, "scores_within_tolerance": not score_changes,
        "provenance_equal": provenance,
        "emitted_order_equal": same_order,
        "score_ranking_equal": same_ranking,
        "identical_float32_scores": same_labels and bit_exact,
        "equivalent": equivalent,
        "strict_match": equivalent and same_order and same_ranking,
        "max_absolute_score_error": max_absolute,
        "max_relative_score_error": max_relative if math.isfinite(max_relative) else None,
        "missing_from_vitrivr": missing, "additional_in_vitrivr": additional,
        "score_differences": sorted(score_changes, key=lambda item: item["original_position"]),
        "order_differences": sorted(order_changes, key=lambda item: item["original_position"]),
    }


def postgres(sql, definition, container):
    connection = definition["connection"]["parameters"]
    result = subprocess.run([
        "docker", "exec", "-e", "PGCLIENTENCODING=UTF8", container,
        "psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", connection["username"],
        "-d", connection["database"], "-tA", "-c", sql,
    ], check=True, capture_output=True, encoding="utf-8")
    return json.loads(result.stdout)


def validate_reference(reference, expected_images=None):
    if reference.get("complete") is not True:
        raise ValueError("Independent reference run must be complete before comparison")
    if reference.get("indexer_revision") != REVISION:
        raise ValueError("Independent reference must use the pinned original source revision")
    runtime = reference.get("runtime", {})
    if not isinstance(runtime, dict) or runtime.get("kind") != "redisai":
        raise ValueError("Reference must be genuine RedisAI; the TorchScript adapter is not an independent reference")
    if not runtime.get("redisai_version") or not runtime.get("image_digest"):
        raise ValueError("Reference must record RedisAI version and immutable container image digest")
    if not runtime.get("source_files_verified") or set(runtime.get("model_info", {})) != set(CLASSIFIERS):
        raise ValueError("Reference must include verified source and all five RedisAI execution records")
    images = reference.get("images")
    if not isinstance(images, list) or not images:
        raise ValueError("Independent reference must contain images")
    if expected_images is not None and len(images) != expected_images:
        raise ValueError("Reference image count differs from the vitrivr manifest")
    for name, values in runtime["model_info"].items():
        info = dict(zip(values[::2], values[1::2]))
        if info.get("calls") != len(images) or info.get("errors") != 0 or info.get("backend") != "TORCH" or info.get("device") != "cpu":
            raise ValueError(f"Reference must prove {len(images)} successful original CPU model calls: {name}")


def summarize(pairs):
    """Count verified empty pairs separately, keeping one-sided omissions as failures."""
    nonempty = [p for p in pairs if p["original_count"] or p["vitrivr_count"]]
    return {
        "strict_matches": sum(p["strict_match"] for p in pairs),
        "both_empty": len(pairs) - len(nonempty),
        "nonempty_pairs": len(nonempty),
        "nonempty_strict_matches": sum(p["strict_match"] for p in nonempty),
        "original_tags": sum(p["original_count"] for p in pairs),
        "vitrivr_tags": sum(p["vitrivr_count"] for p in pairs),
    }


def verify_separate_runtime(backend, independent):
    if backend["image"].split("@")[-1] != independent["image_digest"]:
        raise ValueError("IconclassCLIP candidate and reference RedisAI image digests differ")
    for field in ("container_id", "redis_run_id"):
        if not independent.get(field) or not backend.get(field) or backend[field] == independent[field]:
            raise ValueError(f"Cannot establish distinct IconclassCLIP runtimes: {field}")


def load_dataset(test_run, reference_path, inventory_path, container, expected_images=None):
    manifest = read_json(test_run / "manifest.json")
    old_run = read_json(test_run / "results.json")
    reference = read_json(reference_path)
    if manifest["indexer_revision"] != REVISION or old_run["indexer_revision"] != REVISION:
        raise ValueError("The vitrivr run must use the same pinned original source")
    image_count = len(manifest["images"])
    if expected_images is not None and image_count != expected_images:
        raise ValueError(f"Expected {expected_images} images, found {image_count}")
    validate_reference(reference, image_count)
    runtime_path = test_run / "classifiers.json"
    service = read_json(runtime_path) if runtime_path.is_file() else {}
    runtime = service.get("runtime", "torchscript-cpu")
    implementation_runtime = "local CPU PyTorch 2.5.1"
    if runtime == "torchscript-cpu+redisai-iconclass":
        verify_separate_runtime(service["iconclass_backend"], reference["runtime"])
        implementation_runtime = "IconclassCLIP on separate RedisAI CPU, four other classifiers on local PyTorch CPU"
    elif runtime != "torchscript-cpu":
        raise ValueError(f"Unknown tagging runtime: {runtime}")
    paths = {Path(entry["path"]).resolve() for entry in manifest["images"]}
    previous = {Path(item["path"]).resolve(): item for item in old_run["images"]}
    if len(paths) != image_count or len(old_run["images"]) != image_count or paths != previous.keys():
        raise ValueError("Manifest and saved run must contain the same distinct image paths")
    inventory = read_json(inventory_path)
    assets = {item["path"].removeprefix("models/"): item["sha256"]
              for item in inventory["files"] if item["path"].startswith("models/")}
    if len(assets) != 11 or reference.get("assets") != assets:
        raise ValueError("Independent reference model/mapping/embedding hashes differ from the original eleven assets")
    schema = old_run["schema"]
    if not re.fullmatch(r"[a-z0-9_]+", schema):
        raise ValueError("Invalid test schema identifier")
    configuration = read_json(test_run / "schema.json")
    definition = configuration["schemas"][schema]
    files = postgres(f"SELECT COALESCE(json_agg(x),'[]') FROM (SELECT retrievableid::text,path FROM {schema}.descriptor_file ORDER BY path) x", definition, container)
    rows = postgres(
        f"SELECT COALESCE(json_agg(x),'[]') FROM (SELECT f.path,t.* FROM {schema}.descriptor_iarttags t "
        f"JOIN {schema}.descriptor_file f USING(retrievableid) ORDER BY f.path,t.classifier,t.position) x",
        definition, container,
    )
    count = postgres(f"SELECT count(*) FROM {schema}.descriptor_iarttags", definition, container)
    by_path = {Path(item["path"]).resolve(): item for item in files}
    if len(files) != image_count or by_path.keys() != paths or count != len(rows):
        raise ValueError("Persisted files must match the manifest without orphan tag descriptors")
    if len({item["retrievableid"] for item in files}) != image_count:
        raise ValueError("Duplicate persisted image ID")
    if any(item["retrievableid"] != previous[path]["retrievableid"] for path, item in by_path.items()):
        raise ValueError("Persisted image ID differs from the saved run")
    stored = defaultdict(list)
    for row in rows:
        if row["source_revision"] != REVISION or row["classifier"] not in CLASSIFIERS:
            raise ValueError("Unexpected persisted descriptor provenance")
        stored[(Path(row["path"]).resolve(), row["classifier"])].append(row)
    refs = {(item["filename"], item["source_sha256"]): item for item in reference["images"]}
    if len(refs) != image_count:
        raise ValueError("Duplicate reference image name and source hash")
    engine_log = (test_run / "engine.log").read_text(encoding="utf-8", errors="replace")
    calls = re.findall(r"Original iART (\w+) returned (\d+) concepts for ([\w-]+)", engine_log)
    call_counts = Counter((rid, classifier) for classifier, _, rid in calls)
    emitted_counts = {(rid, classifier): int(number) for classifier, number, rid in calls}
    expected_calls = {(item["retrievableid"], classifier) for item in files for classifier in CLASSIFIERS}
    if set(call_counts) != expected_calls or any(number != 1 for number in call_counts.values()):
        raise ValueError(f"Vitrivr log must prove all {len(expected_calls)} classifier calls exactly once, including empty responses")
    images, image_paths = [], {}
    for index, entry in enumerate(manifest["images"], start=1):
        path = Path(entry["path"]).resolve(strict=True)
        if sha256(path) != entry["sha256"] or path not in by_path:
            raise ValueError(f"Vitrivr image file changed or is missing from PostgreSQL: {path.name}")
        image_id = f"{index:02d}"
        png = test_run / "transport-png" / (image_id + ".png")
        source = refs.pop((path.name, entry["sha256"]), None)
        if source is None:
            raise ValueError(f"No matching reference source name and hash: {path.name}")
        if source.get("input_sha256") != sha256(png):
            raise ValueError(f"Reference did not use the identical engine transport pixels: {path.name}")
        if set(source["classifiers"]) != set(CLASSIFIERS):
            raise ValueError("Reference must execute all five original classifiers")
        originals, implementations, comparisons = [], [], {}
        for classifier in CLASSIFIERS:
            original = source["classifiers"][classifier]
            if original["classifier"] != classifier or original["indexer_revision"] != REVISION:
                raise ValueError("Reference classifier provenance mismatch")
            if original["count"] != len(original["concepts"]):
                raise ValueError("Reference count mismatch")
            selected = stored[(path, classifier)]
            rid = by_path[path]["retrievableid"]
            if len(selected) != emitted_counts[(rid, classifier)]:
                raise ValueError("Persisted descriptor count differs from extraction log")
            metadata = previous[path]["classifiers"][classifier]
            if metadata["classifier"] != classifier or metadata["indexer_revision"] != REVISION:
                raise ValueError("Saved classifier provenance mismatch")
            implementation = {key: metadata[key] for key in ("classifier", "plugin", "version", "indexer_revision")}
            for position, row in enumerate(selected):
                if row["position"] != position:
                    raise ValueError("Persisted classifier positions are not consecutive")
                if any(row[key] != implementation[key] for key in ("classifier", "plugin", "version")):
                    raise ValueError("Persisted classifier metadata mismatch")
            implementation["concepts"] = [{"label": row["label"], "type": row["concept_type"], "score": row["confidence"]} for row in selected]
            implementation["count"] = len(selected)
            for output in (original, implementation):
                if any(not math.isfinite(concept["score"]) for concept in output["concepts"]):
                    raise ValueError("Non-finite classifier score")
            originals.append(original)
            implementations.append(implementation)
            comparisons[classifier] = compare(original, implementation)
        image_paths[image_id] = path
        images.append({"id": image_id, "filename": path.name, "original": originals,
                       "vitrivr": implementations, "comparison": comparisons,
                       "source_sha256": entry["sha256"], "input_sha256": source["input_sha256"]})
    pairs = [comparison for image in images for comparison in image["comparison"].values()]
    data = {
        "run": {
            "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "indexer_revision": REVISION, "image_count": image_count, "classifier_comparisons": len(pairs),
            "summary": summarize(pairs),
            "by_classifier": {
                name: summarize([image["comparison"][name] for image in images]) for name in CLASSIFIERS
            },
            "tolerances": {"atol": ATOL, "rtol": RTOL},
            "reference_runtime": reference["runtime"], "reference_status": "Independent RedisAI reference executed",
            "implementation_runtime": f"vitrivr IartClassification → {implementation_runtime} → PostgreSQL descriptors",
            **({"iconclass_backend": service["iconclass_backend"]} if "iconclass_backend" in service else {}),
            "postgres_schema": schema, "persisted_descriptors": len(rows),
            "numerically_equivalent_pairs": sum(item["equivalent"] for item in pairs),
            "identical_order_pairs": sum(item["emitted_order_equal"] for item in pairs),
            "score_ranking_equal_pairs": sum(item["score_ranking_equal"] for item in pairs),
            "bit_exact_pairs": sum(item["identical_float32_scores"] for item in pairs),
            "assets": assets, "reference_file_sha256": sha256(reference_path),
            "search_mode": "Case-insensitive AND token matching over tags and metadata; filename order. No semantic CLIP retrieval.",
            "semantic_retrieval_available": False,
            "notes": [
                f"Both sides use the same {image_count} source images and identical Java-decoded PNG transport.",
                "Vitrivr values are read from PostgreSQL at demo startup; classifier tensors are not recomputed for search.",
                "Incorrect shared predictions are retained. No model, preprocessing, threshold, scoring or label changes.",
                "Historical image tag was mutable; the resolved digest and runtime version are recorded.",
                "Source/model redistribution permissions remain unresolved; no push or model redistribution.",
                "Semantic retrieval requires matching original image/text encoders and is not enabled in this tag-focused demo.",
            ],
        },
        "classifiers": list(CLASSIFIERS), "images": images,
    }
    return data, image_paths


def search(data, query, classifier=""):
    terms = query.casefold().split()
    matches = {"original": [], "vitrivr": []}
    for side in matches:
        for image in sorted(data["images"], key=lambda item: (item["filename"].casefold(), item["id"])):
            selected = [output for output in image[side] if not classifier or output["classifier"] == classifier]
            text = " ".join([image["filename"], *[
                " ".join([output["classifier"], output["plugin"], *[concept["label"] + " " + concept["type"] for concept in output["concepts"]]])
                for output in selected
            ]]).casefold()
            if all(term in text for term in terms):
                matches[side].append(image["id"])
    return matches


def nonempty_ratio(summary):
    if not summary["nonempty_pairs"]:
        return "n/a"
    return f"{summary['nonempty_strict_matches']}/{summary['nonempty_pairs']}"


def write_report(data, output):
    output.mkdir(parents=True, exist_ok=True)
    (output / "comparison.json").write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    run = data["run"]
    total = run["classifier_comparisons"]
    summary = run["summary"]
    lines = ["# Independent original iART / vitrivr comparison", "",
             f"{run['image_count']} images, {total} classifier pairs, {run['persisted_descriptors']} PostgreSQL descriptors.",
             f"Strict matches: {summary['strict_matches']}/{total}. Both outputs empty: {summary['both_empty']}.",
             f"Strict matches where at least one side emitted tags: {nonempty_ratio(summary)}.",
             f"Numerically equivalent pairs: {run['numerically_equivalent_pairs']}/{total}.",
             f"Original emitted order equal: {run['identical_order_pairs']}/{total}. Descending-score ranking equal: {run['score_ranking_equal_pairs']}/{total}.",
             f"Bit-exact Float32 pairs: {run['bit_exact_pairs']}/{total}.",
             "Fixed tolerance: |vitrivr - original| <= 1e-6 + 1e-4 * |original|. Label/type multiplicities and provenance must also match.",
             "Strict matches also require both ordering checks. One-sided empty outputs count as nonempty mismatches.",
             "Empty classifier responses count as comparisons, with execution proved in both run records.", "",
             "| Classifier | Original tags | DB tags | Both empty | Strict overall | Strict with tags |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, stats in run["by_classifier"].items():
        lines.append(f"| {name} | {stats['original_tags']} | {stats['vitrivr_tags']} | {stats['both_empty']} "
                     f"| {stats['strict_matches']}/{run['image_count']} | {nonempty_ratio(stats)} |")
    lines.extend(["",
             run["implementation_runtime"], "",
             "Reference runtime:", "", "```json", json.dumps(run["reference_runtime"], indent=2), "```", "",
             "| Image | Classifier | Original / DB count | Max absolute score error | Labels equal | Scores pass | Emitted order equal | Ranking equal | Strict |",
             "|---|---|---:|---:|---|---|---|---|---|"])
    for image in data["images"]:
        for name, item in image["comparison"].items():
            lines.append(f"| {image['id']} {image['filename']} | {name} | {item['original_count']} / {item['vitrivr_count']} "
                         f"| {item['max_absolute_score_error']:.9g} | {item['same_labels']} | {item['scores_within_tolerance']} "
                         f"| {item['emitted_order_equal']} | {item['score_ranking_equal']} | {item['strict_match']} |")
    lines.extend(["", "## Limits and interpretation", "", *["- " + note for note in run["notes"]], "",
                  "The complete labels, scores, provenance, unmatched labels, score failures and order changes are in comparison.json and the local UI.",
                  "These checks measure agreement with the reference. Assess whether the labels describe the artwork separately.", ""])
    (output / "comparison-report.md").write_text("\n".join(lines), encoding="utf-8")


# @author Vajihe Ansari
# @version 1.0.0
class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, value):
        self.send_bytes(status, json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/data":
            return self.send_json(200, self.server.data)
        if url.path == "/api/search":
            parameters = parse_qs(url.query)
            classifier = parameters.get("classifier", [""])[0]
            if classifier and classifier not in CLASSIFIERS:
                return self.send_json(400, {"error": "Unknown classifier"})
            return self.send_json(200, search(self.server.data, parameters.get("q", [""])[0], classifier))
        if url.path.startswith("/images/"):
            path = self.server.image_paths.get(unquote(url.path.removeprefix("/images/")))
            if path:
                return self.send_bytes(200, path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        files = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/styles.css": "styles.css",
                 "/static/app.js": "app.js", "/static/styles.css": "styles.css"}
        if url.path in files:
            path = STATIC / files[url.path]
            return self.send_bytes(200, path.read_bytes(), mimetypes.guess_type(path.name)[0] or "text/plain")
        self.send_json(404, {"error": "Not found"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-run", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--expected-images", type=int, help="Reject a manifest of a different size")
    parser.add_argument("--inventory", type=Path, default=Path("D:/vitrivr-iart/sha256-inventory.json"))
    parser.add_argument("--output-root", type=Path, default=Path("D:/vitrivr-iart/comparison/demo"))
    parser.add_argument("--postgres-container", default="vitrivr-postgres")
    parser.add_argument("--port", type=int, default=5070)
    parser.add_argument("--export-only", action="store_true")
    arguments = parser.parse_args()
    output = arguments.output_root.resolve()
    if output.drive.upper() != "D:":
        parser.error("Generated comparison artifacts must stay on drive D:")
    data, images = load_dataset(arguments.test_run.resolve(), arguments.reference.resolve(), arguments.inventory.resolve(),
                                arguments.postgres_container, arguments.expected_images)
    write_report(data, output)
    run = data["run"]
    print(f"Strict matches: {run['summary']['strict_matches']}/{run['classifier_comparisons']}. "
          f"Report: {output / 'comparison-report.md'}", flush=True)
    if arguments.export_only:
        return
    server = ThreadingHTTPServer(("127.0.0.1", arguments.port), Handler)
    server.data, server.image_paths = data, images
    print(f"Local comparison demo: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
