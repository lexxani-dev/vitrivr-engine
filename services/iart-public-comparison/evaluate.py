# @author Vajihe Ansari
# @version 1.0.0
"""Bounded actual-public-image evaluation, preserving the successful M1 fixture."""

import argparse
import datetime
import importlib.util
import json
from pathlib import Path
import re
import socket
import sys

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
CAP = 24


def retrieval_module():
    path = ROOT / "services/iart-retrieval/evaluate.py"
    spec = importlib.util.spec_from_file_location("preserved_m1_evaluation", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


retrieval = retrieval_module()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def prepare(collection_path):
    collection = read(collection_path)
    images = collection["images"]
    if collection["indexer_revision"] != retrieval.REVISION or not 1 <= len(images) <= CAP:
        raise ValueError("Use the pinned original models and at most 24 authorized images")
    if len({image["id"] for image in images}) != len(images):
        raise ValueError("Duplicate public image IDs")
    paths = [Path(image["path"]).resolve(strict=True) for image in images]
    if any(path.drive.upper() != "D:" for path in paths):
        raise ValueError("Actual public image assets must remain on D:")
    for image, path in zip(images, paths):
        if image["rights"]["status"] != "authorized":
            raise ValueError("Image reuse permission not established: " + image["id"])
        if retrieval.digest(path) != image["sha256"]:
            raise ValueError("Downloaded public image changed: " + image["id"])
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    run = Path("D:/vitrivr-iart/public-evaluation/runs") / stamp
    run.mkdir(parents=True)
    schema_name = "iart_public_" + stamp
    config = read(ROOT / "example-configs/iart-retrieval/schema.json")
    config["schemas"] = {schema_name: next(iter(config["schemas"].values()))}
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        config["api"]["port"] = listener.getsockname()[1]
    ingestion = read(ROOT / "example-configs/iart-retrieval/ingestion.json")
    ingestion["schema"] = schema_name
    # The file enumerator still sees only the explicit authorized manifest paths.
    common = str(Path(paths[0]).parent)
    if any(str(path.parent) != common for path in paths):
        raise ValueError("Keep this bounded collection in one dedicated image directory")
    ingestion["operators"]["enumerator"]["parameters"].update(
        path=common, depth="1", limit=str(len(paths)),
        regex="(?:" + "|".join(re.escape(str(path)) for path in paths) + ")",
    )
    retrieval.write_json(run / "schema.json", config)
    retrieval.write_json(run / "ingestion.json", ingestion)
    distribution = ROOT / "vitrivr-engine-server/build/install/vitrivr-engine-server"
    transport = retrieval.legacy_helpers().encode_engine_pixels(paths, run, distribution)
    collection["images"] = [{**image, "path": str(path), "input_path": str(transport[path]),
                              "input_sha256": retrieval.digest(transport[path])}
                             for image, path in zip(images, paths)]
    collection.update(schema=schema_name, port=config["api"]["port"])
    retrieval.write_json(run / "manifest.json", collection)
    print(run, flush=True)
    return run


def query_engine(base, schema, query, limit):
    if not isinstance(query, str) or not query.strip() or not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= CAP:
        raise ValueError("Use a nonempty sentence and a bounded result limit")
    return retrieval.request_json(base + f"/{schema}/query", retrieval.query_payload(query, limit))["retrievables"]


def evaluate(run):
    run = Path(run).resolve(strict=True)
    manifest, reference = read(run / "manifest.json"), read(run / "reference.json")
    if not reference.get("complete") or reference["indexer_revision"] != retrieval.REVISION:
        raise ValueError("A complete independent original reference is required")
    if not 1 <= len(manifest["images"]) <= CAP:
        raise ValueError("Bounded public evaluation cannot exceed 24 images")
    health = retrieval.request_json("http://127.0.0.1:5007/health")
    if reference["assets"] != {name: value["sha256"] for name, value in health["assets"].items()}:
        raise ValueError("Reference and vitrivr use different original assets")
    if reference["runtime"]["container_id"] == health["runtime"]["container_id"]:
        raise ValueError("The public-subset reference must use a separate RedisAI server")
    original_images = {image["id"]: image for image in reference["images"]}
    if set(original_images) != {image["id"] for image in manifest["images"]}:
        raise ValueError("Reference and vitrivr image collections differ")
    for image in manifest["images"]:
        original = original_images[image["id"]]
        if image["sha256"] != original["source_sha256"] or image["input_sha256"] != original["input_sha256"]:
            raise ValueError("Reference and vitrivr input bytes differ")
    process, base, schema = retrieval.start_engine(run)
    try:
        retrieval.ensure_ingestion(run, process, base, schema)
        persisted = retrieval.read_persisted(run)
        retrieval.write_json(run / "persisted.json", persisted)
        vectors = [{"id": image["id"], "filename": original_images[image["id"]]["filename"],
                    **retrieval.vector_difference(original_images[image["id"]]["feature"], image["vector"])}
                   for image in persisted]
        by_rid = {image["retrievableid"]: image["id"] for image in persisted}
        queries = []
        for original in reference["queries"]:
            sentence = original["query"]
            text = retrieval.implementation_text_feature(sentence)
            raw = query_engine(base, schema, sentence, len(persisted))
            if len(raw) != len(persisted):
                raise AssertionError("Vitrivr did not search the full bounded shared collection")
            results = [{"id": by_rid[row["id"]], "score": 2 * row["score"] - 1,
                        "vitrivr_score": row["score"], "rank": rank, "retrievableid": row["id"]}
                       for rank, row in enumerate(raw, start=1)]
            original_scores = {row["id"]: row["score"] for row in original["results"]}
            differences = [{"id": row["id"], "absolute_error": abs(row["score"] - original_scores[row["id"]]),
                            "within_tolerance": abs(row["score"] - original_scores[row["id"]]) <= retrieval.ATOL + retrieval.RTOL * abs(original_scores[row["id"]])}
                           for row in results]
            limited = query_engine(base, schema, sentence, min(3, len(persisted)))
            if [row["id"] for row in limited] != [row["id"] for row in raw[:3]]:
                raise AssertionError("Actual engine Top-3 does not preserve its full result order")
            queries.append({"query": sentence, "feature_comparison": retrieval.vector_difference(original["feature"], text),
                            "original_results": original["results"], "vitrivr_results": results,
                            "score_comparisons": differences,
                            "ranking_identical": [row["id"] for row in original["results"]] == [row["id"] for row in results],
                            "all_scores_within_tolerance": all(row["within_tolerance"] for row in differences), "limit3_passed": True})
    finally:
        retrieval.stop_engine(process, run)
    result = {
        "indexer_revision": retrieval.REVISION, "schema": schema,
        "collection_id": manifest["collection_id"], "image_count": len(persisted), "query_count": len(queries),
        "implementation": health, "reference_runtime": reference["runtime"],
        "images": vectors, "queries": queries, "tolerances": {"atol": retrieval.ATOL, "rtol": retrieval.RTOL},
        "all_image_vectors_within_tolerance": all(row["within_tolerance"] for row in vectors),
        "all_text_vectors_within_tolerance": all(row["feature_comparison"]["within_tolerance"] for row in queries),
        "all_cosine_scores_within_tolerance": all(row["all_scores_within_tolerance"] for row in queries),
        "all_rankings_identical": all(row["ranking_identical"] for row in queries),
        "score_conversion": "Existing normalized vitrivr score converted to cosine=2*score-1; order is unchanged",
        "public_collection_equivalence_claimed": False,
    }
    retrieval.write_json(run / "results.json", result)
    retrieval.write_report(run, result, manifest)
    retrieval.require_equivalence(result)
    print("Same-collection public-image reference/vitrivr evaluation passed: " + str(run / "report.md"), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", type=Path)
    parser.add_argument("--run", type=Path)
    args = parser.parse_args()
    if args.collection:
        prepare(args.collection)
    elif args.run:
        evaluate(args.run)
    else:
        parser.error("Provide --collection to prepare, or --run to evaluate")


if __name__ == "__main__":
    main()
