# @author Vajihe Ansari
# @version 1.0.0
"""Read-only public/local diagnostics from captured metadata and completed runs.

No network, inference or model/configuration changes. Only the two diagnostic
artifacts are written, in the supplied existing run directory on drive D:.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True

QUERY = "a man behind a white piano"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def fingerprint(path):
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def vector(values):
    if len(values) != 512 or not all(isinstance(value, (int, float)) and math.isfinite(value) for value in values):
        raise ValueError("Expected a finite 512-dimensional original CLIP feature")
    if not any(values):
        raise ValueError("Zero CLIP vector")
    return values


def norm(values):
    return math.sqrt(math.fsum(value * value for value in values))


def cosine(left, right):
    # Diagnostic arithmetic only. Authoritative local scores remain the scores
    # emitted by the original mapper and the actual vitrivr query API.
    return math.fsum(a * b for a, b in zip(left, right)) / (norm(left) * norm(right))


def scalar_difference(expected, observed, atol, rtol):
    error = abs(expected - observed)
    return {"absolute_error": error, "allowed_error": atol + rtol * abs(expected),
            "within_tolerance": error <= atol + rtol * abs(expected)}


def vector_difference(expected, observed, atol, rtol):
    vector(expected)
    vector(observed)
    errors = [abs(a - b) for a, b in zip(expected, observed)]
    failed = [index for index, (a, b) in enumerate(zip(expected, observed))
              if abs(a - b) > atol + rtol * abs(a)]
    return {"max_absolute_error": max(errors), "mean_absolute_error": math.fsum(errors) / len(errors),
            "within_tolerance": not failed, "failed_dimension_count": len(failed),
            "failed_dimensions": failed, "cosine_similarity": cosine(expected, observed),
            "norm_expected": norm(expected), "norm_observed": norm(observed),
            "float32_bit_exact": all(struct.pack("<f", a) == struct.pack("<f", b)
                                      for a, b in zip(expected, observed))}


def stored_clip(entry):
    found = []
    for feature in entry.get("feature", []):
        if feature.get("plugin") != "clip_embedding_feature":
            continue
        for annotation in feature.get("annotations", []):
            if annotation.get("type") == "clip_embedding":
                found.append((vector(annotation["feature"]), {
                    "plugin": feature["plugin"], "version": feature.get("version"),
                    "type": annotation["type"], "dimension": len(annotation["feature"]),
                }))
    if len(found) != 1:
        raise ValueError("Expected exactly one public stored original CLIP image vector: " + entry["id"])
    return found[0]


def title(entry):
    return next((item.get("value_str", "") for item in entry.get("meta", [])
                 if item.get("name") == "title"), entry["id"])


def public_score(entry):
    coordinates = entry.get("coordinates", [])
    if len(coordinates) != 1 or not isinstance(coordinates[0], (int, float)) or not math.isfinite(coordinates[0]):
        raise ValueError("Expected one cosine coordinate for the captured non-UMAP sentence request")
    return coordinates[0]


def report(diagnostic):
    local = diagnostic["local_equivalence"]
    summary = diagnostic["summary"]
    lines = ["# Public iART / independent original / vitrivr comparison", "",
             "Query: `" + diagnostic["query"] + "`", "",
             f"Shared collection: {summary['shared_images']} rights-cleared public images. "
             f"Captured public response: {summary['public_response_entries']} entries; "
             f"{summary['shared_images_in_public_response']} shared images occur in that response.", "",
             "The public response was generated over the public service's default candidate collections. "
             "Its order restricted to the shared IDs is an observed subset, not a public search over exactly our local cohort. "
             "The independent original and vitrivr use exactly the same local cohort and input pixels.", "",
             "## Preserved local numerical tests", "",
             f"Image vectors pass: {local['image_vectors']}; text vectors pass: {local['text_vectors']}; "
             f"cosine scores pass: {local['scores']}; all query rankings identical: {local['rankings']}.", "",
             f"Unchanged tolerance: absolute {diagnostic['tolerances']['atol']:g} + "
             f"relative {diagnostic['tolerances']['rtol']:g} × |expected|.", "",
             "## Public/local differences", "",
             f"Public stored image vectors within that tolerance of independently recomputed original vectors: "
             f"{summary['public_image_vectors_within_tolerance']}/{summary['shared_images']}.",
             f"Public returned scores reproduced by projecting the saved original text vector onto the public stored image vectors: "
             f"{summary['public_score_projection_within_tolerance']}/{summary['shared_images_in_public_response']}.",
             f"Public returned scores within tolerance of independent local original scores: "
             f"{summary['public_score_local_original_within_tolerance']}/{summary['shared_images_in_public_response']}.", "",
             "Projection uses ordinary cosine in Python float64 solely to diagnose differences. "
             "It is not substituted for the authoritative original mapper, public scores, or vitrivr scores.", "",
             "| Public response rank | Public subset rank | Local original rank | Vitrivr rank | Public cosine | Local original cosine | Vitrivr cosine | Title / ID |",
             "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for item in sorted(diagnostic["images"], key=lambda row: row["original_rank"]):
        score = item["public_sentence_score"]
        public_value = "not returned" if score is None else f"{score:.9f}"
        name = item["title"].replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {item['public_sentence_response_rank'] or '—'} | {item['public_response_subset_rank'] or '—'} | "
                     f"{item['original_rank']} | {item['vitrivr_rank']} | {public_value} | "
                     f"{item['original_score']:.9f} | {item['vitrivr_score']:.9f} | {name} / `{item['id']}` |")
    lines += ["", "## Ranking interpretation", "",
              f"Observed public subset order equals local original order restricted to the same returned IDs: "
              f"{diagnostic['ranking']['observed_public_subset_matches_original_restricted']}.",
              f"Public stored-vector diagnostic order over all shared images equals local original order: "
              f"{diagnostic['ranking']['projected_public_vectors_match_original']}.", "",
              "Controls retain their separate default-query ranks in the JSON; these are never reported as white-piano ranks.", "",
              "## Limits and unresolved causes", ""]
    lines.extend("- " + limitation for limitation in diagnostic["limitations"])
    lines += ["", "Full vectors, per-dimension failures, raw score errors, ranks, artifact hashes and "
              "selection provenance remain in `public-diagnostics.json` and the referenced capture/run files.", ""]
    return "\n".join(lines)


def diagnose(run, capture):
    run, capture = run.resolve(strict=True), capture.resolve(strict=True)
    if run.drive.upper() != "D:" or capture.drive.upper() != "D:":
        raise ValueError("Public diagnostic input/output artifacts must remain on drive D:")
    paths = {name: run / filename for name, filename in {
        "manifest": "manifest.json", "reference": "reference.json", "results": "results.json",
        "persisted": "persisted.json"}.items()}
    paths.update({"capture_selection": capture / "rights-selected-entries.json",
                  "public_sentence_response": capture / "white-piano/final-response.json",
                  "public_sentence_settings": capture / "white-piano/search-settings.json",
                  "rights_selection_policy": capture / "rights-sampling-policy.json"})
    inputs = {name: read(path) for name, path in paths.items()}
    manifest, reference, result = (inputs[name] for name in ("manifest", "reference", "results"))
    if not reference.get("complete"):
        raise ValueError("A completed independent original run is required")
    settings = inputs["public_sentence_settings"]
    if settings["settings"]["layout"]["viewType"] == "umap" or settings["query"] != [{"type": "txt", "positive": True, "value": QUERY}]:
        raise ValueError("Public response must be the captured positive sentence cosine request without UMAP")
    atol, rtol = result["tolerances"]["atol"], result["tolerances"]["rtol"]
    if (atol, rtol) != (1e-6, 1e-4):
        raise ValueError("Do not change the preserved original/local comparison tolerances")
    original_query = next(query for query in reference["queries"] if query["query"] == QUERY)
    implementation_query = next(query for query in result["queries"] if query["query"] == QUERY)
    text = vector(original_query["feature"])
    originals = {image["id"]: image for image in reference["images"]}
    persisted = {image["id"]: image for image in inputs["persisted"]}
    selected = {image["id"]: image for image in inputs["capture_selection"]}
    ids = [image["id"] for image in manifest["images"]]
    if len(set(ids)) != len(ids) or any(set(mapping) != set(ids) for mapping in (originals, persisted)) or not set(ids) <= set(selected):
        raise ValueError("Manifest, reference, persisted images and captured shared cohort differ")
    public_entries = inputs["public_sentence_response"]["entries"]
    public = {entry["id"]: (rank, entry) for rank, entry in enumerate(public_entries, start=1)}
    if len(public) != len(public_entries):
        raise ValueError("Public response contains duplicate IDs; preserve and inspect before assigning ranks")
    public_subset = [entry["id"] for entry in public_entries if entry["id"] in set(ids)]
    subset_ranks = {image_id: rank for rank, image_id in enumerate(public_subset, start=1)}
    original_results = {entry["id"]: entry for entry in original_query["results"]}
    implementation_results = {entry["id"]: entry for entry in implementation_query["vitrivr_results"]}
    if set(original_results) != set(ids) or set(implementation_results) != set(ids):
        raise ValueError("Sentence rankings must cover the complete shared cohort")
    images = []
    for image_id in ids:
        chosen = selected[image_id]
        public_vector, public_info = stored_clip(chosen["get_entry"])
        original_vector = vector(originals[image_id]["feature"])
        persisted_vector = vector(persisted[image_id]["vector"])
        original_score = original_results[image_id]["score"]
        projected_score = cosine(text, public_vector)
        public_rank, entry = public.get(image_id, (None, None))
        score = None if entry is None else public_score(entry)
        images.append({
            "id": image_id, "title": title(chosen["get_entry"]), "selection_role": chosen["role"],
            "selection_query": chosen["public_query_label"], "selection_response_rank": chosen["public_rank"],
            "public_sentence_response_rank": public_rank, "public_response_subset_rank": subset_ranks.get(image_id),
            "original_rank": original_results[image_id]["rank"], "vitrivr_rank": implementation_results[image_id]["rank"],
            "public_sentence_score": score, "public_distance_field": None if entry is None else entry.get("distance"),
            "projected_public_image_original_text_cosine": projected_score,
            "original_score": original_score, "vitrivr_score": implementation_results[image_id]["score"],
            "public_stored_feature": public_info,
            "original_vs_public_vector": vector_difference(original_vector, public_vector, atol, rtol),
            "persisted_vs_public_vector": vector_difference(persisted_vector, public_vector, atol, rtol),
            "public_score_vs_projection": None if score is None else scalar_difference(score, projected_score, atol, rtol),
            "public_score_vs_local_original": None if score is None else scalar_difference(score, original_score, atol, rtol),
            "public_score_minus_projected_public_image_local_text": None if score is None else score - projected_score,
            "projected_public_image_local_text_minus_local_original_score": projected_score - original_score,
            "public_collection": None if entry is None else entry.get("collection"),
            "public_padded": None if entry is None else entry.get("padded"),
        })
    projected_order = [image["id"] for image in sorted(images, key=lambda image: image["projected_public_image_original_text_cosine"], reverse=True)]
    original_order = [entry["id"] for entry in original_query["results"]]
    vitrivr_order = [entry["id"] for entry in implementation_query["vitrivr_results"]]
    for item in images:
        item["projected_public_stored_vector_shared_rank"] = projected_order.index(item["id"]) + 1
        item["vitrivr_minus_original_rank"] = item["vitrivr_rank"] - item["original_rank"]
        item["public_subset_minus_original_restricted_rank"] = (
            None if item["public_response_subset_rank"] is None else
            item["public_response_subset_rank"] - [image_id for image_id in original_order if image_id in subset_ranks].index(item["id"]) - 1)
    limitations = [
        "No full public-collection equivalence is claimed. The captured 1,000-entry candidate response does not establish the total collection size or rank every public image.",
        "The public server's checkpoint files, backend/indexer revision, device, numerical precision and preprocessing are not independently verified. Matching frontend source and CLIP feature names do not prove these match.",
        "The exact RGB pixels used when the public stored embeddings were created are unknown. Downloaded indexed media can have been resized/re-encoded; local original/vitrivr input pixel equivalence does not prove public ingestion pixel equivalence.",
        "Original Qdrant candidate collections, size limits, Elasticsearch metadata/collection filters and optional padding can omit shared images. A missing public response ID is not a zero score or a known global rank.",
        "No public subset rerun is asserted. The pinned backend's params.ids handling is defective; the observed public subset order is obtained only by selecting captured IDs without changing their order.",
        "The fixed licensed cohort excludes unknown-rights public results, including the top piano result. Its size and content are not representative of the complete public dataset; controls were chosen from an ordinary provider-filtered default response before local inference.",
        "The projected public-vector ranking is an offline float64 cosine diagnostic over the shared cohort, not an actual public API search or replacement for original runtime results.",
        "Incorrect semantic predictions/rankings remain unchanged. Runtime/pixel/model differences must be documented rather than tuned away or hidden by tolerance changes.",
    ]
    diagnostic = {
        "query": QUERY, "capture": str(capture), "run": str(run), "tolerances": result["tolerances"],
        "artifacts": {name: fingerprint(path) for name, path in paths.items()},
        "local_equivalence": {"image_vectors": result["all_image_vectors_within_tolerance"],
                              "text_vectors": result["all_text_vectors_within_tolerance"],
                              "scores": result["all_cosine_scores_within_tolerance"],
                              "rankings": result["all_rankings_identical"]},
        "summary": {"shared_images": len(ids), "public_response_entries": len(public_entries),
                    "shared_images_in_public_response": len(public_subset),
                    "public_image_vectors_within_tolerance": sum(item["original_vs_public_vector"]["within_tolerance"] for item in images),
                    "public_score_projection_within_tolerance": sum(item["public_score_vs_projection"]["within_tolerance"] for item in images if item["public_score_vs_projection"] is not None),
                    "public_score_local_original_within_tolerance": sum(item["public_score_vs_local_original"]["within_tolerance"] for item in images if item["public_score_vs_local_original"] is not None),
                    "maximum_public_image_vector_absolute_error": max(item["original_vs_public_vector"]["max_absolute_error"] for item in images),
                    "minimum_public_local_image_vector_cosine": min(item["original_vs_public_vector"]["cosine_similarity"] for item in images),
                    "maximum_public_returned_vs_projection_score_error": max((item["public_score_vs_projection"]["absolute_error"] for item in images if item["public_score_vs_projection"] is not None), default=None),
                    "maximum_public_returned_vs_local_original_score_error": max((item["public_score_vs_local_original"]["absolute_error"] for item in images if item["public_score_vs_local_original"] is not None), default=None)},
        "ranking": {"public_response_shared_subset": public_subset,
                    "public_response_missing_shared_ids": [image_id for image_id in ids if image_id not in public],
                    "original_full_shared_collection": original_order,
                    "vitrivr_full_shared_collection": vitrivr_order,
                    "projected_public_stored_vectors_full_shared_collection": projected_order,
                    "observed_public_subset_matches_original_restricted": public_subset == [image_id for image_id in original_order if image_id in subset_ranks],
                    "projected_public_vectors_match_original": projected_order == original_order},
        "images": images, "limitations": limitations,
        "public_full_collection_equivalence_claimed": False,
    }
    save(run / "public-diagnostics.json", diagnostic)
    (run / "public-report.md").write_text(report(diagnostic), encoding="utf-8")
    print(json.dumps(diagnostic["summary"], indent=2), flush=True)
    print(str(run / "public-report.md"), flush=True)
    return diagnostic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--capture", type=Path, required=True)
    args = parser.parse_args()
    diagnose(args.run, args.capture)


if __name__ == "__main__":
    main()
