# @author Vajihe Ansari
# @version 1.0.0
"""Explicitly authorized fifty-image diagnostic; preserves earlier bounded runs."""

import argparse
import datetime
import json
from pathlib import Path
import re
import shutil
import socket
import sys

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np

from common import OUTPUT, REPO, metrics, module, original_reference, public_vector, read, save, tensor_record

retrieval = module("preserved_m1_evaluation", REPO / "services/iart-retrieval/evaluate.py")


def prepare(inventory):
    collection = read(inventory)
    if len(collection["images"]) != 50 or len({image["id"] for image in collection["images"]}) != 50:
        raise ValueError("This investigation must use exactly the inventoried fifty unique images")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    run = OUTPUT / "evaluation50" / stamp
    (run / "images").mkdir(parents=True)
    schema = "iart_investigation_" + stamp
    images = []
    for image in collection["images"]:
        source = Path(image["path"]).resolve(strict=True)
        if retrieval.digest(source) != image["sha256"]:
            raise ValueError("The inventoried user dataset changed")
        target = run / "images" / (image["id"] + source.suffix)
        shutil.copyfile(source, target)
        if retrieval.digest(target) != image["sha256"]:
            raise ValueError("Image copy differs")
        images.append({**image, "original_source_path": str(source), "path": str(target)})
    config = read(REPO / "example-configs/iart-retrieval/schema.json")
    config["schemas"] = {schema: next(iter(config["schemas"].values()))}
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        config["api"]["port"] = listener.getsockname()[1]
    ingestion = read(REPO / "example-configs/iart-retrieval/ingestion.json")
    ingestion["schema"] = schema
    ingestion["operators"]["enumerator"]["parameters"].update(
        path=str(run / "images"), depth="1", limit="50",
        regex="(?:" + "|".join(re.escape(image["path"]) for image in images) + ")")
    distribution = REPO / "vitrivr-engine-server/build/install/vitrivr-engine-server"
    transport = retrieval.legacy_helpers().encode_engine_pixels([Path(image["path"]) for image in images], run, distribution)
    for image in images:
        # Native original path remains JPEG; the separate Java transport lets us
        # quantify decoder effects instead of silently sharing decoded pixels.
        image.update(input_path=image["path"], input_sha256=image["sha256"],
                     engine_input_path=str(transport[Path(image["path"])]))
    save(run / "schema.json", config)
    save(run / "ingestion.json", ingestion)
    save(run / "manifest.json", {**collection, "images": images, "schema": schema, "port": config["api"]["port"],
                                  "notes": collection.get("notes", []) + [
                                      "This is an isolated, explicitly authorized fifty-image investigation; prior17 and12 results stay untouched.",
                                      "Independent original decodes the supplied original JPEG. Vitrivr follows its existing Java image decoding; no production transport changes.",
                                      "Only10 images have established public IDs. Missing public features for40 are not imputed."]})
    print(run, flush=True)


def evaluate(run):
    run = run.resolve(strict=True)
    if (run / "results.json").exists():
        raise ValueError("Completed evaluation already exists; preserve it")
    manifest = read(run / "manifest.json")
    if len(manifest["images"]) != 50:
        raise ValueError("Expected exactly the inventoried fifty images")
    health = retrieval.request_json("http://127.0.0.1:5007/health")
    reference = original_reference()
    if reference.assets != {name: item["sha256"] for name, item in health["assets"].items()} or reference.runtime["container_id"] == health["runtime"]["container_id"]:
        raise ValueError("Original assets differ or implementation runtime is not independent")
    for first in range(0, 50, 12):
        reference.index({**manifest, "images": manifest["images"][first:first + 12]})
    original = {image["id"]: image for image in reference.images}
    original_queries = [reference.search(query) for query in manifest["queries"]]
    save(run / "reference.json", {"complete": True, "indexer_revision": retrieval.REVISION,
                                   "runtime": reference.runtime, "assets": reference.assets,
                                   "images": reference.images, "queries": original_queries})
    process, base, schema = retrieval.start_engine(run)
    try:
        retrieval.ensure_ingestion(run, process, base, schema)
        persisted = retrieval.read_persisted(run)
        save(run / "persisted.json", persisted)
        by_id = {row["id"]: row for row in persisted}
        by_rid = {row["retrievableid"]: row["id"] for row in persisted}
        rows = []
        for image in manifest["images"]:
            left = reference.utils.image_normalize(imageio.imread(image["path"]))
            right = reference.utils.image_normalize(imageio.imread(image["engine_input_path"]))
            decoder_same = left.shape == right.shape and np.array_equal(left, right)
            public = public_vector(read(image["public_entry_file"])["entry"]) if image["public_embedding_available"] else None
            rows.append({"id": image["id"], "filename": image["filename"], "public_id": image["public_id"],
                         "native_original_vs_vitrivr": metrics(original[image["id"]]["feature"], by_id[image["id"]]["vector"]),
                         "decoder_pixels_identical": decoder_same, "native_pixels": tensor_record(left), "engine_pixels": tensor_record(right),
                         "public_vs_original": None if public is None else metrics(public, original[image["id"]]["feature"]),
                         "public_vs_vitrivr": None if public is None else metrics(public, by_id[image["id"]]["vector"]),
                         "public_missing_reason": image.get("public_embedding_missing_reason"),
                         "public_content_identity": "ID confirmed; supplied file versus indexed public rendition identity is not established" if public is not None else "No public mapping"})
        queries = []
        for query in original_queries:
            sentence = query["query"]
            raw = retrieval.request_json(base + f"/{schema}/query", retrieval.query_payload(sentence, 50))["retrievables"]
            if len(raw) != 50:
                raise ValueError("Actual vitrivr REST retrieval did not return the full candidate collection")
            right = [{"id": by_rid[row["id"]], "score": 2 * row["score"] - 1, "rank": index}
                     for index, row in enumerate(raw, start=1)]
            scores = {row["id"]: row["score"] for row in query["results"]}
            errors = [{"id": row["id"], "absolute_error": abs(row["score"] - scores[row["id"]]),
                       "within_tolerance": abs(row["score"] - scores[row["id"]]) <= 1e-6 + 1e-4 * abs(scores[row["id"]])}
                      for row in right]
            limited = retrieval.request_json(base + f"/{schema}/query", retrieval.query_payload(sentence, 3))["retrievables"]
            queries.append({"query": sentence, "text_comparison": metrics(query["feature"], retrieval.implementation_text_feature(sentence)),
                            "original_results": query["results"], "vitrivr_results": right, "score_errors": errors,
                            "same_order": [row["id"] for row in query["results"]] == [row["id"] for row in right],
                            "limit3_passed": [row["id"] for row in limited] == [row["id"] for row in raw[:3]]})
    finally:
        retrieval.stop_engine(process, run)
    result = {"complete_local_evaluation": True, "complete_public_evaluation": False,
              "image_count": 50, "public_available": sum(row["public_vs_original"] is not None for row in rows),
              "public_missing": [row["id"] for row in rows if row["public_vs_original"] is None],
              "local_images_within_tolerance": sum(row["native_original_vs_vitrivr"]["within_original_tolerance"] for row in rows),
              "local_images_float32_bit_exact": sum(row["native_original_vs_vitrivr"]["float32_bit_exact"] for row in rows),
              "decoder_pixels_identical": sum(row["decoder_pixels_identical"] for row in rows),
              "all_query_rankings_identical": all(row["same_order"] for row in queries),
              "maximum_score_error": max(error["absolute_error"] for query in queries for error in query["score_errors"]),
              "all_scores_within_tolerance": all(error["within_tolerance"] for query in queries for error in query["score_errors"]),
              "tolerances": {"atol": 1e-6, "rtol": 1e-4}, "images": rows, "queries": queries,
              "implementation": health, "original_runtime": reference.runtime}
    save(run / "results.json", result)
    print(json.dumps({key: value for key, value in result.items() if key not in ("images", "queries", "implementation", "original_runtime", "public_missing")}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", type=Path)
    action.add_argument("--run", type=Path)
    args = parser.parse_args()
    prepare(args.prepare) if args.prepare else evaluate(args.run)
