# @author Vajihe Ansari
# @version 1.0.0
"""Bounded original iART / vitrivr semantic retrieval end-to-end evaluation."""

import argparse
import base64
import datetime
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import socket
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[2]
REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
ATOL = 1e-6
RTOL = 1e-4


def legacy_helpers():
    path = ROOT / "scripts/test-iart-tagging.py"
    specification = importlib.util.spec_from_file_location("_preserved_iart_test_helpers", path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def read_json(path):
    return Path(path).read_text(encoding="utf-8-sig")


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(collection):
    definition = json.loads(read_json(collection))
    if definition["indexer_revision"] != REVISION or not 1 <= len(definition["images"]) <= 12:
        raise ValueError("Use the pinned bounded collection of at most twelve images")
    images = [Path(item["path"]).resolve(strict=True) for item in definition["images"]]
    if len(set(images)) != len(images) or any(digest(path) != item["sha256"] for path, item in zip(images, definition["images"])):
        raise ValueError("Collection paths or hashes are invalid")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    output = Path("D:/vitrivr-iart/retrieval/runs") / stamp
    output.mkdir(parents=True)
    schema_name = "iart_retrieval_" + stamp
    schema = json.loads(read_json(ROOT / "example-configs/iart-retrieval/schema.json"))
    schema["schemas"] = {schema_name: next(iter(schema["schemas"].values()))}
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    schema["api"]["port"] = port
    ingestion = json.loads(read_json(ROOT / "example-configs/iart-retrieval/ingestion.json"))
    ingestion["schema"] = schema_name
    ingestion["operators"]["enumerator"]["parameters"].update({
        "path": str(ROOT / "example"), "depth": "10", "limit": str(len(images)),
        "regex": "(?:" + "|".join(re.escape(str(path)) for path in images) + ")",
    })
    write_json(output / "schema.json", schema)
    write_json(output / "ingestion.json", ingestion)
    distribution = ROOT / "vitrivr-engine-server/build/install/vitrivr-engine-server"
    transport = legacy_helpers().encode_engine_pixels(images, output, distribution)
    definition["images"] = [{**item, "path": str(path), "input_path": str(transport[path]),
                              "input_sha256": digest(transport[path])}
                             for path, item in zip(images, definition["images"])]
    definition["schema"] = schema_name
    definition["port"] = port
    write_json(output / "manifest.json", definition)
    print(output, flush=True)
    return output


def request_json(url, payload=None, timeout=600, form=False):
    return legacy_helpers().request_json(url, payload, timeout=timeout, form=form)


def start_engine(run):
    """Start only this run's configured JVM and return (process, API base, schema)."""
    run = Path(run).resolve(strict=True)
    manifest = json.loads(read_json(run / "manifest.json"))
    schema = manifest["schema"]
    if not re.fullmatch(r"[a-z0-9_]+", schema):
        raise ValueError("Invalid isolated retrieval schema")
    configuration = json.loads(read_json(run / "schema.json"))
    if set(configuration["schemas"]) != {schema}:
        raise ValueError("Runtime schema differs from the common manifest")
    port = configuration["api"]["port"]
    base = f"http://127.0.0.1:{port}/api"
    launcher = ROOT / "vitrivr-engine-server/build/install/vitrivr-engine-server/bin/vitrivr-engine-server.bat"
    log = (run / "engine.log").open("a", encoding="utf-8")
    process = subprocess.Popen(
        ["cmd.exe", "/d", "/c", str(launcher), str(run / "schema.json")],
        cwd=ROOT, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
        text=True, env={**os.environ, "JAVA_OPTS": "-Xms256m -Xmx1536m"},
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    log.close()
    process._iart_run = run
    try:
        legacy_helpers().wait_for(lambda: schema in request_json(base + "/schema/list")["schemas"], process, 180, "retrieval engine readiness")
    except Exception:
        stop_engine(process, run)
        raise
    write_json(run / "engine-process.json", {"pid": process.pid, "base": base, "schema": schema})
    return process, base, schema


def stop_engine(process, run=None):
    legacy_helpers().stop_engine(process, Path(run) if run else process._iart_run)


def query_payload(query, limit):
    return {
        "inputs": {"txt": {"type": "TEXT", "data": query}},
        "operations": {"iartclip": {"field": "iartclip", "inputs": {"txt": "txt"}, "parameters": {"limit": str(limit)}}},
        "output": "iartclip",
    }


def query_engine(base, schema, query, limit):
    """Use vitrivr's real existing REST query parser and CLIP DenseRetriever."""
    if not isinstance(query, str) or not query.strip() or not 1 <= limit <= 12:
        raise ValueError("A complete query and bounded positive limit are required")
    return request_json(base + f"/{schema}/query", query_payload(query, limit))["retrievables"]


def postgres(run, sql):
    configuration = json.loads(read_json(Path(run) / "schema.json"))
    definition = next(iter(configuration["schemas"].values()))
    connection = definition["connection"]["parameters"]
    return legacy_helpers().postgres_json(sql, connection["username"], connection["database"])


def read_persisted(run):
    run = Path(run)
    manifest = json.loads(read_json(run / "manifest.json"))
    schema = manifest["schema"]
    if not re.fullmatch(r"[a-z0-9_]+", schema):
        raise ValueError("Invalid isolated retrieval schema")
    rows = postgres(run, f"SELECT COALESCE(json_agg(x),'[]') FROM (SELECT f.retrievableid::text,f.path,v.descriptor::text::json AS vector FROM {schema}.descriptor_iartclip v JOIN {schema}.descriptor_file f USING(retrievableid) ORDER BY f.path) x")
    by_path = {Path(item["path"]).resolve(): item for item in manifest["images"]}
    if len(rows) != len(by_path) or postgres(run, f"SELECT count(*) FROM {schema}.descriptor_iartclip") != len(rows):
        raise AssertionError("Expected one persisted CLIP descriptor per common collection image and no orphan descriptors")
    if {Path(row["path"]).resolve() for row in rows} != set(by_path):
        raise AssertionError("PostgreSQL image collection differs from the shared manifest")
    return [{**row, "id": str(by_path[Path(row["path"]).resolve()]["id"])} for row in rows]


def ensure_ingestion(run, process, base, schema):
    run = Path(run)
    marker = run / "ingestion-complete.json"
    if marker.exists():
        read_persisted(run)
        print("Reusing completed isolated retrieval ingestion.", flush=True)
        return
    process.stdin.write(schema + " init\n")
    process.stdin.flush()
    legacy_helpers().wait_for(lambda: "Successfully initialized schema" in (run / "engine.log").read_text(encoding="utf-8", errors="replace"), process, 180, "retrieval schema initialization")
    job = request_json(base + f"/{schema}/index", {"pipelineName": "image"}, form=True)
    print("Ingesting bounded collection through existing CLIP extractor: " + job["jobId"], flush=True)

    def completed():
        log = (run / "engine.log").read_text(encoding="utf-8", errors="replace")
        if "Error during extraction" in log or "Error during batched extraction" in log:
            raise AssertionError("Extraction failed; inspect the isolated run engine.log")
        status = request_json(base + f"/{schema}/index/{job['jobId']}")
        return status if status["executionStatus"] != "RUNNING" else None

    status = legacy_helpers().wait_for(completed, process, 1800, "bounded original CLIP ingestion")
    if status["executionStatus"] != "COMPLETED":
        raise AssertionError("Ingestion did not complete: " + str(status))
    rows = read_persisted(run)
    write_json(run / "persisted.json", rows)
    write_json(marker, {"schema": schema, "job": status, "descriptors": len(rows)})


def vector_difference(original, implementation):
    if len(original) != 512 or len(implementation) != 512:
        raise AssertionError("Both original CLIP modalities must have 512 dimensions")
    if not all(math.isfinite(item) for item in [*original, *implementation]):
        raise AssertionError("Non-finite original CLIP vector")
    errors = [abs(a - b) for a, b in zip(original, implementation)]
    failures = [index for index, (a, b) in enumerate(zip(original, implementation)) if abs(a - b) > ATOL + RTOL * abs(a)]
    return {"max_absolute_error": max(errors), "within_tolerance": not failures,
            "float32_bit_exact": all(struct.pack("<f", a) == struct.pack("<f", b) for a, b in zip(original, implementation)),
            "failed_dimensions": failures, "norm_original": math.sqrt(math.fsum(a * a for a in original)),
            "norm_implementation": math.sqrt(math.fsum(a * a for a in implementation))}


def implementation_text_feature(query):
    url = "data:text/plain;base64," + base64.b64encode(query.encode("utf-8")).decode("ascii")
    return request_json("http://127.0.0.1:5007/extract/clip_text", {"data": url}, form=True)


def evaluate(run, reference_path):
    run = Path(run).resolve(strict=True)
    manifest = json.loads(read_json(run / "manifest.json"))
    reference = json.loads(read_json(reference_path))
    if not reference.get("complete") or reference["indexer_revision"] != REVISION or reference["runtime"].get("kind") != "redisai":
        raise ValueError("Use the complete independent original RedisAI reference")
    implementation = request_json("http://127.0.0.1:5007/health")
    if implementation["indexer_revision"] != REVISION or {name: value["sha256"] for name, value in implementation["assets"].items()} != reference["assets"]:
        raise AssertionError("Implementation and independent reference original assets differ")
    if implementation["runtime"]["container_id"] == reference["runtime"]["container_id"]:
        raise AssertionError("Reference and implementation must use separate RedisAI instances")
    original_images = {item["id"]: item for item in reference["images"]}
    if set(original_images) != {str(item["id"]) for item in manifest["images"]}:
        raise AssertionError("Reference image collection differs")
    for image in manifest["images"]:
        original = original_images[str(image["id"])]
        if original["source_sha256"] != image["sha256"] or original["input_sha256"] != image["input_sha256"]:
            raise AssertionError("Original JPEG/PNG input hashes differ")
    process, base, schema = start_engine(run)
    try:
        ensure_ingestion(run, process, base, schema)
        persisted = read_persisted(run)
        write_json(run / "persisted.json", persisted)
        comparisons = [{"id": item["id"], "filename": original_images[item["id"]]["filename"],
                        **vector_difference(original_images[item["id"]]["feature"], item["vector"])} for item in persisted]
        by_rid = {item["retrievableid"]: item["id"] for item in persisted}
        original_queries = {item["query"]: item for item in reference["queries"]}
        queries = []
        for sentence in manifest["queries"]:
            original = original_queries[sentence]
            feature = implementation_text_feature(sentence)
            feature_comparison = vector_difference(original["feature"], feature)
            raw = query_engine(base, schema, sentence, len(manifest["images"]))
            if len(raw) != len(manifest["images"]):
                raise AssertionError("Actual vitrivr query did not retrieve the full bounded collection")
            results = [{"id": by_rid[row["id"]], "score": 2 * row["score"] - 1,
                        "vitrivr_score": row["score"], "rank": rank, "retrievableid": row["id"]}
                       for rank, row in enumerate(raw, start=1)]
            original_scores = {row["id"]: row["score"] for row in original["results"]}
            errors = [{"id": row["id"], "absolute_error": abs(row["score"] - original_scores[row["id"]]),
                       "within_tolerance": abs(row["score"] - original_scores[row["id"]]) <= ATOL + RTOL * abs(original_scores[row["id"]])}
                      for row in results]
            limited = query_engine(base, schema, sentence, 3)
            if len(limited) != 3 or [row["id"] for row in limited] != [row["id"] for row in raw[:3]]:
                raise AssertionError("Existing CLIP query limit=3 did not preserve actual Top-3 order")
            query_result = {"query": sentence, "feature": feature, "feature_comparison": feature_comparison,
                            "original_results": original["results"], "vitrivr_results": results,
                            "score_comparisons": errors,
                            "ranking_identical": [row["id"] for row in original["results"]] == [row["id"] for row in results],
                            "all_scores_within_tolerance": all(item["within_tolerance"] for item in errors), "limit3_passed": True}
            queries.append(query_result)
            print(f"Sentence: {sentence}; rank match={query_result['ranking_identical']}, max cosine error={max(item['absolute_error'] for item in errors):.9g}", flush=True)
    finally:
        stop_engine(process, run)
    result = {"indexer_revision": REVISION, "schema": schema, "collection_id": manifest["collection_id"],
              "image_count": len(manifest["images"]), "query_count": len(queries),
              "tolerances": {"atol": ATOL, "rtol": RTOL}, "implementation": implementation,
              "reference_runtime": reference["runtime"], "images": comparisons, "queries": queries,
              "all_image_vectors_within_tolerance": all(item["within_tolerance"] for item in comparisons),
              "all_text_vectors_within_tolerance": all(item["feature_comparison"]["within_tolerance"] for item in queries),
              "all_rankings_identical": all(item["ranking_identical"] for item in queries),
              "all_cosine_scores_within_tolerance": all(item["all_scores_within_tolerance"] for item in queries),
              "score_conversion": "Existing CLIP DenseRetriever uses similarity=(1+cosine)/2; comparison reports cosine=2*similarity-1"}
    write_json(run / "results.json", result)
    write_report(run, result, manifest)
    require_equivalence(result)
    print("Completed bounded semantic retrieval evaluation: " + str(run / "report.md"), flush=True)
    return result


def require_equivalence(result):
    checks = ("all_image_vectors_within_tolerance", "all_text_vectors_within_tolerance",
              "all_cosine_scores_within_tolerance", "all_rankings_identical")
    if not all(result[key] for key in checks):
        raise AssertionError("Original/vitrivr numerical or ranking equivalence failed; inspect results.json")


def write_report(run, result, manifest):
    filenames = {str(item["id"]): item["filename"] for item in manifest["images"]}
    lines = ["# M1 original iART semantic text-to-image retrieval", "",
             "Milestone deadline: December 1, 2026. This run is bounded to the identical collection in manifest.json.",
             f"Images: {result['image_count']}; complete sentence queries: {result['query_count']}; PostgreSQL schema: `{result['schema']}`.",
             "Original assets, BPE/tokenizer, image preprocessing and cosine scoring are unchanged. Separate RedisAI instances execute implementation/reference.",
             "Image Float32 descriptors are persisted in PostgreSQL. Every search below uses vitrivr's actual REST query parser, existing CLIP analyser and DenseRetriever, not a SQL ranking shortcut.",
             "Fixed tolerance: absolute 1e-6 + relative 1e-4 × |original|.", "",
             f"All image vectors within tolerance: {result['all_image_vectors_within_tolerance']}.",
             f"All text vectors within tolerance: {result['all_text_vectors_within_tolerance']}.",
             f"All cosine scores within tolerance: {result['all_cosine_scores_within_tolerance']}.",
             f"All full rankings identical: {result['all_rankings_identical']}.",
             result["score_conversion"], "", "## Persisted image vectors", "",
             "| Image | Maximum component error | Float32 bit-exact |", "|---|---:|---|"]
    lines += [f"| {item['filename']} | {item['max_absolute_error']:.9g} | {item['float32_bit_exact']} |" for item in result["images"]]
    for query in result["queries"]:
        lines += ["", "## " + query["query"], "", f"Identical full ranking: {query['ranking_identical']}; limit=3 smoke test passed.",
                  f"Maximum text-vector component error: {query['feature_comparison']['max_absolute_error']:.9g}.", "",
                  "| Rank | Original image | Original cosine | vitrivr image | vitrivr cosine |", "|---:|---|---:|---|---:|"]
        for a, b in zip(query["original_results"], query["vitrivr_results"]):
            lines.append(f"| {a['rank']} | {filenames[a['id']]} | {a['score']!r} | {filenames[b['id']]} | {b['score']!r} |")
    lines += ["", "## Collection and scope limitations", "", *["- " + note for note in manifest.get("notes", [])],
              "- Complete sentences go through the original CLIP text encoder, independently of classifier tags and metadata.",
              "- The existing 512-dimensional FloatVectorDescriptor and exact PostgreSQL cosine query are reused in isolated iartclip/schema names. Mahdi's retrieval/clustering field is not modified or mixed with this checkpoint.",
              "- Original final FeatureCosineMapping supplies reference ranks. The full original Qdrant/Elasticsearch application stack and its candidate filtering are not deployed.",
              "- Both sides use identical Java ImageIO PNG transport; native Java/Python JPEG-decoder parity is not asserted.",
              "- The actual pinned RedisAI image is not proven to be the authors' exact historical binary. Python 3.11-compatible dependencies and newer regex are recorded; non-English historical tokenizer parity is not asserted.",
              "- Public training/checkpoint alias is not assumed: original archive graph hashes and all 305 identical state tensors establish this ViT-B/32 pair's identity and compatibility.",
              "- Source/model redistribution licensing remains unresolved. No push or 50-image evaluation is performed.", ""]
    (run / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", type=Path, default=Path(__file__).with_name("collection.json"))
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--run", type=Path)
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    if args.prepare_only:
        prepare(args.collection)
        return
    if not args.run or not args.reference:
        parser.error("Use --prepare-only or provide --run and --reference")
    try:
        evaluate(args.run, args.reference)
    except Exception as error:
        write_json(args.run / "failure.json", {"error": type(error).__name__, "message": str(error)})
        raise


if __name__ == "__main__":
    main()
