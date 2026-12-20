# @author Vajihe Ansari
# @version 1.0.0
"""Re-ingest the preserved seventeen source JPEGs without changing old artifacts."""

import argparse
import datetime
import importlib.util
import json
from pathlib import Path
import re
import socket
import sys

sys.dont_write_bytecode = True

import imageio.v2 as imageio
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/iart-investigation"))
from common import metrics, read, save

specification = importlib.util.spec_from_file_location("preserved_prior17_helpers", ROOT / "services/iart-retrieval/evaluate.py")
retrieval = importlib.util.module_from_spec(specification)
specification.loader.exec_module(retrieval)


def main(run):
    output = run / "prior17-regression"
    if (output / "results.json").exists():
        raise ValueError("Completed prior-seventeen regression already exists")
    output.mkdir(exist_ok=True)
    previous = Path("D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203")
    original_manifest, reference = read(previous / "manifest.json"), read(previous / "reference.json")
    if not reference.get("complete") or len(original_manifest["images"]) != 17:
        raise ValueError("Preserved independent original fixture is incomplete")
    images = []
    identical_inputs = []
    source = Path("D:/vitrivr-iart/sources/indexer/iart-indexer-4e918250230594c7c09f26ab96cd664b7a392870/src")
    sys.path.insert(0, str(source))
    from iart_indexer import utils
    for image in original_manifest["images"]:
        if retrieval.digest(image["path"]) != image["sha256"]:
            raise ValueError("Prior source JPEG changed")
        jpeg = utils.image_normalize(imageio.imread(image["path"]))
        golden_input = utils.image_normalize(imageio.imread(image["input_path"]))
        equal = jpeg.shape == golden_input.shape and bool(np.array_equal(jpeg, golden_input))
        identical_inputs.append({"id": image["id"], "native_jpeg_matches_preserved_reference_pixels": equal})
        if not equal:
            raise ValueError("Golden reference pixels differ from the untouched source JPEG")
        images.append({**image, "input_path": image["path"], "input_sha256": image["sha256"]})
    schema = "iart_prior17_" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    config = read(run / "schema.json")
    config["schemas"] = {schema: next(iter(config["schemas"].values()))}
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        config["api"]["port"] = listener.getsockname()[1]
    ingestion = read(run / "ingestion.json")
    ingestion["schema"] = schema
    paths = [Path(image["path"]) for image in images]
    ingestion["operators"]["enumerator"]["parameters"].update(path=str(paths[0].parent), depth="1", limit="17",
                                                               regex="(?:" + "|".join(re.escape(str(path)) for path in paths) + ")")
    save(output / "schema.json", config)
    save(output / "ingestion.json", ingestion)
    save(output / "manifest.json", {**original_manifest, "images": images, "schema": schema, "port": config["api"]["port"]})
    prior_hashes = {name: retrieval.digest(previous / name) for name in ("manifest.json", "reference.json", "results.json", "persisted.json")}
    originals = {image["id"]: image for image in reference["images"]}
    process, base, name = retrieval.start_engine(output)
    try:
        retrieval.ensure_ingestion(output, process, base, name)
        persisted = retrieval.read_persisted(output)
        save(output / "persisted.json", persisted)
        id_map = {row["retrievableid"]: row["id"] for row in persisted}
        comparisons = [{"id": row["id"], **metrics(originals[row["id"]]["feature"], row["vector"])} for row in persisted]
        queries = []
        for query in reference["queries"]:
            result = retrieval.request_json(base + f"/{name}/query", retrieval.query_payload(query["query"], 17))["retrievables"]
            if len(result) != 17:
                raise ValueError("The actual API did not return all preserved seventeen candidates")
            rows = [{"id": id_map[item["id"]], "score": 2*item["score"]-1, "rank": rank}
                    for rank, item in enumerate(result, start=1)]
            scores = {row["id"]: row["score"] for row in query["results"]}
            differences = [abs(row["score"]-scores[row["id"]]) for row in rows]
            queries.append({"query": query["query"], "original_results": query["results"], "vitrivr_results": rows,
                            "same_order": [row["id"] for row in query["results"]] == [row["id"] for row in rows],
                            "maximum_score_error": max(differences),
                            "all_scores_within_tolerance": all(abs(row["score"]-scores[row["id"]]) <= 1e-6 + 1e-4*abs(scores[row["id"]]) for row in rows)})
    finally:
        retrieval.stop_engine(process, output)
    retained = all(retrieval.digest(previous / name) == value for name, value in prior_hashes.items())
    result = {"complete": True, "image_count": 17, "images": comparisons, "queries": queries,
              "source_jpeg_matches_golden_pixels": identical_inputs,
              "image_vectors_float32_bit_exact": sum(row["float32_bit_exact"] for row in comparisons),
              "all_image_vectors_within_tolerance": all(row["within_original_tolerance"] for row in comparisons),
              "all_rankings_identical": all(query["same_order"] for query in queries),
              "all_scores_within_tolerance": all(query["all_scores_within_tolerance"] for query in queries),
              "maximum_score_error": max(query["maximum_score_error"] for query in queries),
              "old_core_artifacts_unchanged": retained, "old_core_hashes": prior_hashes,
              "tolerances": {"atol": 1e-6, "rtol": 1e-4},
              "scope": "Fresh normal raw-source production ingestion of untouched17cachedJPEGs. Saved independent original reference remains unchanged; its PNG inputs were separately proven pixel-identical to these JPEGs."}
    save(output / "results.json", result)
    print(json.dumps({key: value for key, value in result.items() if key not in ("images", "queries", "source_jpeg_matches_golden_pixels", "old_core_hashes")}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    run = parser.parse_args().run.resolve(strict=True)
    if run.drive.upper() != "D:":
        parser.error("All new regression evidence must remain on D:")
    main(run)
