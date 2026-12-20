# @author Vajihe Ansari
# @version 1.0.0
"""Measure the real source-byte ingestion, PostgreSQL and semantic REST workflow."""

import argparse
import csv
import datetime
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/iart-investigation"))
from common import metrics, read, save, tensor_record

specification = importlib.util.spec_from_file_location("preserved_retrieval_validation", ROOT / "services/iart-retrieval/evaluate.py")
retrieval = importlib.util.module_from_spec(specification)
specification.loader.exec_module(retrieval)


def request(url, payload=None, raw=None):
    body = raw if raw is not None else None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"} if body is not None else {})
    try:
        response = urllib.request.urlopen(req, timeout=600)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        data = response.read()
        try:
            value = json.loads(data)
        except (UnicodeError, json.JSONDecodeError):
            value = {"non_json_body": data.decode("utf-8", errors="replace")}
        return response.status, value


def successful(url, payload=None):
    status, result = request(url, payload)
    if status != 200:
        raise ValueError(f"Actual endpoint {url} returned HTTP{status}: {result}")
    return result


def audit_events(run):
    return [(path.parent, read(path)) for path in sorted((run / "transport-audit").glob("*/event.json"))]


def compare_ranks(original, implemented):
    scores = {row["id"]: row["score"] for row in original}
    same_set = set(scores) == {row["id"] for row in implemented}
    pairs = [(row["score"], scores[row["id"]]) for row in implemented if row["id"] in scores]
    return {"same_order": [row["id"] for row in original] == [row["id"] for row in implemented],
            "same_images": same_set, "max_score_error": max(abs(a-b) for a, b in pairs),
            "all_scores_within_tolerance": same_set and all(abs(a-b) <= 1e-6 + 1e-4 * abs(b) for a, b in pairs)}


def validate(run, demo_url, reference_url, output_name="validation"):
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", output_name):
        raise ValueError("Use a simple evidence subdirectory name within the run")
    output = run / output_name
    if (output / "results.json").exists():
        raise ValueError("Completed validation already exists; preserve it")
    output.mkdir(exist_ok=True)
    manifest = read(run / "manifest.json")
    if len(manifest["images"]) != 50:
        raise ValueError("Use the exact complete fifty-image manifest")
    engine = read(run / "engine-process.json")
    base, schema = engine["base"], engine["schema"]
    status = successful(demo_url + "/api/semantic/status")
    if status["collection_count"] != 50:
        raise ValueError("Frontend is not bound to the full production fifty-image schema")
    reference = read(run / "reference.json")
    if not reference.get("complete"):
        raise ValueError("Independent original reference is incomplete")
    original_images = {image["id"]: image for image in reference["images"]}
    stored = retrieval.read_persisted(run)
    save(output / "persisted.json", stored)
    by_id = {row["id"]: row for row in stored}
    by_rid = {row["retrievableid"]: row["id"] for row in stored}
    events = audit_events(run)
    sys.path.insert(0, "D:/vitrivr-iart/sources/indexer/iart-indexer-4e918250230594c7c09f26ab96cd664b7a392870/src")
    from iart_indexer import utils
    from iart_indexer.plugins.image_text.clip_text import SimpleTokenizer, tokenize
    tokenizer = SimpleTokenizer("D:/vitrivr-iart/models/clip_text/bpe_simple_vocab_16e6.txt.gz")
    image_results = []
    for image in manifest["images"]:
        candidates = [(folder, event) for folder, event in events if image["id"] in event.get("matched_image_ids", []) and event.get("upstream_status") == 200]
        if not candidates:
            raise ValueError("No actual source-byte request observed for " + image["id"])
        folder, event = candidates[-1]
        source_bytes = Path(image["path"]).read_bytes()
        actual_bytes = (folder / "payload.bin").read_bytes()
        native = utils.image_normalize(imageio.imread(image["path"]))
        observed = utils.image_normalize(imageio.imread(folder / "payload.bin"))
        expected_tensor = utils.image_crop(utils.image_resize(native, max_dim=None, min_dim=244), [224, 224])
        transported_tensor = np.load(folder / "model-input.npy", allow_pickle=False)
        emitted = read(folder / "response.raw")
        image_results.append({"id": image["id"], "filename": image["filename"], "request_trace": str(folder),
                              "source_byte_sha256": image["sha256"], "observed_payload_sha256": event["payload_sha256"],
                              "original_bytes_preserved": source_bytes == actual_bytes,
                              "decoded_pixels_identical": native.shape == observed.shape and bool(np.array_equal(native, observed)),
                              "native_pixels": tensor_record(native), "actual_payload_pixels": tensor_record(observed),
                              "preprocessed_inputs_identical": expected_tensor.shape == transported_tensor.shape and bool(np.array_equal(expected_tensor, transported_tensor)),
                              "expected_model_input": tensor_record(expected_tensor), "observed_model_input": tensor_record(transported_tensor),
                              "original_vs_emitted": metrics(original_images[image["id"]]["feature"], emitted),
                              "original_vs_persisted": metrics(original_images[image["id"]]["feature"], by_id[image["id"]]["vector"]),
                              "emitted_vs_persisted": metrics(emitted, by_id[image["id"]]["vector"])})
    queries = []
    edge_queries = ["piano", "  a woman holding a child  ", "Une mère + son enfant — a woman holding a child.", "a painting with " + "mountains and a river " * 40]
    for sentence in [*manifest["queries"], *edge_queries]:
        original = successful(reference_url + "/search", {"query": sentence, "limit": 50})
        raw = successful(base + f"/{schema}/query", retrieval.query_payload(sentence, 50))["retrievables"]
        if len(raw) != 50:
            raise ValueError("Normal production REST search did not return fifty candidates")
        implemented = [{"id": by_rid[row["id"]], "score": 2*row["score"]-1, "rank": rank}
                       for rank, row in enumerate(raw, start=1)]
        demo = successful(demo_url + "/api/semantic/search", {"query": sentence, "limit": 50})
        limited = successful(base + f"/{schema}/query", retrieval.query_payload(sentence, 3))["retrievables"]
        text_events = [(folder, event) for folder, event in audit_events(run) if event.get("kind") == "text" and event.get("text") == sentence and event.get("upstream_status") == 200]
        if not text_events:
            raise ValueError("Actual engine text request was not observed")
        folder, event = text_events[-1]
        feature = read(folder / "response.raw")
        expected_tokens = tokenize(tokenizer, sentence)
        tokens = np.load(folder / "model-input.npy", allow_pickle=False)
        queries.append({"query": sentence, "baseline_query": sentence in manifest["queries"],
                        "original_results": original["results"], "vitrivr_results": implemented,
                        "ranking_comparison": compare_ranks(original["results"], implemented),
                        "text_embedding_comparison": metrics(original["feature"], feature),
                        "tokenization_identical": bool(np.array_equal(expected_tokens, tokens)) and np.asarray(original["tokens"]).reshape(1, 77).tolist() == tokens.tolist(),
                        "token_count": int(tokens.shape[-1]), "model_tokens": event["model_input"], "actual_text_preserved": event["text"] == sentence,
                        "frontend_api_matches_engine": [row["id"] for row in demo["vitrivr"]] == [row["id"] for row in implemented],
                        "frontend_equivalence": demo["comparison"], "frontend_response_evidence": demo["evidence_directory"],
                        "limit3_passed": [row["id"] for row in limited] == [row["id"] for row in raw[:3]], "text_request_trace": str(folder)})
        print("Actual text-to-image query validated: " + sentence[:80], flush=True)
    repeats = [successful(demo_url + "/api/semantic/search", {"query": manifest["queries"][0], "limit": 50}) for _ in range(3)]
    repeated_equal = all(row["original"] == repeats[0]["original"] and row["vitrivr"] == repeats[0]["vitrivr"] for row in repeats)
    invalid = []
    cases = [{}, {"query": ""}, {"query": " \t\n"}, {"query": None}, {"query": 42}, {"query": True}, [],
             *[{"query": "test", "limit": value} for value in (0, -1, 51, True, "5", 1.2)]]
    for value in cases:
        code, result = request(demo_url + "/api/semantic/search", value)
        invalid.append({"payload": value, "status": code, "response": result, "rejected_as_client_error": 400 <= code < 500})
    malformed_code, malformed_result = request(demo_url + "/api/semantic/search", raw=b"{notjson")
    invalid.append({"malformed_json": True, "status": malformed_code, "response": malformed_result, "rejected_as_client_error": 400 <= malformed_code < 500})
    direct_invalid = []
    for value in ("", "   ", "\u00a0", "\u0085"):
        code, result = request(base + f"/{schema}/query", retrieval.query_payload(value, 50))
        direct_invalid.append({"query": value, "status": code, "response": result, "retrieval_rejected": code != 200})
    row = {"complete": True, "image_count": 50, "schema": schema, "engine_base": base,
           "images": image_results, "queries": queries, "repeat_count": 3, "repeated_queries_identical": repeated_equal,
           "invalid_requests": invalid, "direct_engine_invalid_requests": direct_invalid,
           "summary": {"source_bytes_preserved": sum(item["original_bytes_preserved"] for item in image_results),
                       "decoded_pixels_identical": sum(item["decoded_pixels_identical"] for item in image_results),
                       "preprocessed_inputs_identical": sum(item["preprocessed_inputs_identical"] for item in image_results),
                       "image_embeddings_within_tolerance": sum(item["original_vs_persisted"]["within_original_tolerance"] for item in image_results),
                       "image_embeddings_float32_bit_exact": sum(item["original_vs_persisted"]["float32_bit_exact"] for item in image_results),
                       "text_embeddings_within_tolerance": sum(item["text_embedding_comparison"]["within_original_tolerance"] for item in queries),
                       "tokenizations_identical": sum(item["tokenization_identical"] for item in queries),
                       "baseline_rankings_identical": sum(item["ranking_comparison"]["same_order"] for item in queries if item["baseline_query"]),
                       "all_rankings_identical": all(item["ranking_comparison"]["same_order"] for item in queries),
                       "maximum_score_error": max(item["ranking_comparison"]["max_score_error"] for item in queries),
                       "all_invalid_demo_requests_rejected": all(item["rejected_as_client_error"] for item in invalid),
                       "all_blank_engine_requests_rejected_as_http400": all(item["status"] == 400 for item in direct_invalid),
                       "repeated_queries_identical": repeated_equal},
           "tolerances": {"atol": 1e-6, "rtol": 1e-4},
           "trace_limit": "Pixels, model inputs and tokens are reconstructed with unchanged pinned source from actual observed HTTP bytes; this is not a direct RedisAI tensor-memory probe.",
           "public_equivalence_claimed": False}
    save(output / "results.json", row)
    with (output / "image-metrics.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["id", "filename", "dimension", "cosine", "l2", "max_absolute_difference", "within_original_tolerance", "float32_bit_exact"])
        writer.writeheader()
        for image in image_results:
            writer.writerow({"id": image["id"], "filename": image["filename"], **image["original_vs_persisted"]})
    parts = ["<!doctype html><meta charset=utf-8><title>Unaltered Top-5 relevance review</title><style>body{font-family:Arial}section{display:flex;gap:15px}figure{width:210px;margin:0}img{width:200px;height:200px;object-fit:contain}figcaption{font-size:12px}</style><h1>Original-model Top-5 relevance review</h1><p>Numerical fidelity does not imply semantic accuracy. Review the actual unchanged ranks. No result has been reordered.</p>"]
    images = {image["id"]: image for image in manifest["images"]}
    for query in queries[:5]:
        parts.append("<h2>" + html.escape(query["query"]) + "</h2><section>")
        for result in query["vitrivr_results"][:5]:
            image = images[result["id"]]
            parts.append('<figure><img src="' + Path(image["path"]).as_uri() + '"><figcaption>' + html.escape(f"#{result['rank']} {image['filename']} cosine={result['score']}") + "</figcaption></figure>")
        parts.append("</section>")
    (output / "relevance-review.html").write_text("\n".join(parts), encoding="utf-8")
    print(json.dumps(row["summary"], indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--demo-url", default="http://127.0.0.1:5092")
    parser.add_argument("--reference-url", default="http://127.0.0.1:5011")
    parser.add_argument("--output-subdir", default="validation", help="New evidence folder; completed folders are never overwritten")
    args = parser.parse_args()
    run = args.run.resolve(strict=True)
    if run.drive.upper() != "D:":
        parser.error("All evaluation evidence must remain on D:")
    validate(run, args.demo_url.rstrip("/"), args.reference_url.rstrip("/"), args.output_subdir)
