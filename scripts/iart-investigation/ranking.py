# @author Vajihe Ansari
# @version 1.0.0
"""Offline ranking diagnostics over exactly matched candidate ID collections.

The original mapper is imported from verified pinned source. No image/text
encoder is called, no public request is made, and no existing output is changed.
Public stored-image projections use saved original CPU sentence vectors and are
explicitly not public API searches or proof of the deployed text checkpoint.
"""

import argparse
import hashlib
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from common import OUTPUT, PUBLIC_CAPTURE, PUBLIC_RUN, REVISION, metrics, original_reference, public_vector, read, save


def valid_rows(rows):
    ids = [item["id"] for item in rows]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Rankings must contain nonempty unique image IDs")
    if not all(math.isfinite(item["score"]) for item in rows):
        raise ValueError("Ranking scores must be finite")
    return ids


def restrict(rows, ids):
    """Filter without reordering, retaining original full-collection positions."""
    result = []
    for item in rows:
        if item["id"] in ids:
            result.append({**item, "parent_rank": item["rank"], "rank": len(result) + 1})
    if set(valid_rows(result)) != set(ids):
        raise ValueError("Restricted ranking does not cover the equivalent candidate IDs")
    return result


def tied_ranks(rows):
    # Average observed positions of exactly equal scores. Returned arrays are
    # preserved; correlation statistics do not substitute a new display order.
    groups = {}
    for position, row in enumerate(rows, start=1):
        groups.setdefault(row["score"], []).append(position)
    return {row["id"]: math.fsum(groups[row["score"]]) / len(groups[row["score"]]) for row in rows}


def pearson(left, right):
    mean_a, mean_b = math.fsum(left) / len(left), math.fsum(right) / len(right)
    a, b = [value - mean_a for value in left], [value - mean_b for value in right]
    denominator = math.sqrt(math.fsum(value * value for value in a) * math.fsum(value * value for value in b))
    return None if denominator == 0 else math.fsum(x * y for x, y in zip(a, b)) / denominator


def compare(left, right):
    left_ids, right_ids = valid_rows(left), valid_rows(right)
    if set(left_ids) != set(right_ids):
        raise ValueError("Ranking statistics require the exact same candidate ID set")
    left_scores = {row["id"]: row["score"] for row in left}
    right_scores = {row["id"]: row["score"] for row in right}
    concordant = discordant = left_only = right_only = both = 0
    for i, first in enumerate(left_ids):
        for second in left_ids[i + 1:]:
            a = (left_scores[first] > left_scores[second]) - (left_scores[first] < left_scores[second])
            b = (right_scores[first] > right_scores[second]) - (right_scores[first] < right_scores[second])
            if a == 0 and b == 0:
                both += 1
            elif a == 0:
                left_only += 1
            elif b == 0:
                right_only += 1
            elif a == b:
                concordant += 1
            else:
                discordant += 1
    denominator = math.sqrt((concordant + discordant + left_only) * (concordant + discordant + right_only))
    tau = None if denominator == 0 else (concordant - discordant) / denominator
    a, b = tied_ranks(left), tied_ranks(right)
    top_k = min(5, len(left_ids))
    shared_top = [image_id for image_id in left_ids[:top_k] if image_id in set(right_ids[:top_k])]
    left_positions = {image_id: position for position, image_id in enumerate(left_ids, start=1)}
    right_positions = {image_id: position for position, image_id in enumerate(right_ids, start=1)}
    score_metrics = metrics([left_scores[image_id] for image_id in left_ids],
                            [right_scores[image_id] for image_id in left_ids])
    return {"candidate_count": len(left_ids), "full_order_equal": left_ids == right_ids,
            "kendall_tau_b": tau, "spearman_rho_average_tied_ranks": pearson([a[image_id] for image_id in left_ids], [b[image_id] for image_id in left_ids]),
            "concordant_pairs": concordant, "discordant_pairs": discordant,
            "tie_pairs_left_only": left_only, "tie_pairs_right_only": right_only, "tie_pairs_both": both,
            "top5": {"k": top_k, "overlap_count": len(shared_top), "overlap_fraction": len(shared_top) / top_k, "shared_ids_in_left_order": shared_top},
            "aligned_score_values": {"value_kind": "retrieval scores, not CLIP embedding components", **score_metrics},
            "mean_absolute_score_delta": math.fsum(abs(left_scores[image_id] - right_scores[image_id]) for image_id in left_ids) / len(left_ids),
            "per_id": [{"id": image_id, "left_position": left_positions[image_id], "right_position": right_positions[image_id],
                        "right_minus_left_position": right_positions[image_id] - left_positions[image_id],
                        "left_score": left_scores[image_id], "right_score": right_scores[image_id],
                        "absolute_score_delta": abs(left_scores[image_id] - right_scores[image_id])} for image_id in left_ids]}


def mapped(reference, vectors, query):
    ids = [image["id"] for image in vectors]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate projected candidate IDs")
    entries = [{"id": image["id"], "feature": [{"plugin": "clip_embedding_feature", "annotations": [{"value": image["feature"]}]}]} for image in vectors]
    rows = reference.mapping(entries, [{"plugin": "clip_embedding_feature", "type": "clip_embedding", "value": query["feature"], "weight": 1.0}])
    result = [{"id": row["id"], "rank": rank, "score": float(row["coordinates"][0])} for rank, row in enumerate(rows, start=1)]
    valid_rows(result)
    return result


def query_comparison(query, rankings, pairs):
    return {"query": query, "rankings": rankings,
            "comparisons": {name: compare(rankings[left], rankings[right]) for name, left, right in pairs}}


def fingerprint(path):
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def report(data):
    lines = ["# Matched-candidate ranking diagnostics", "",
             "No encoder inference, production changes or external requests were performed. The pinned original FeatureCosineMapping generated the offline projections.",
             "Public stored image vectors are paired with saved original CPU text vectors. These are offline diagnostics, not actual public API queries or verification of the deployed text encoder.", ""]
    for key, title in (("A_actual_fifty", "A. Actual original / vitrivr over fifty images"),
                       ("B_public_vectors_ten_offline", "B. Offline public-image projection over the ten available public IDs"),
                       ("C_public_historical_seventeen_offline", "C. Offline projections over the preserved seventeen public images")):
        group = data[key]
        lines += ["## " + title, "", group["interpretation"], "",
                  "| Sentence | Comparison | Full order equal | Kendall tau-b | Spearman rho | Top-5 overlap | Max score delta |",
                  "|---|---|---|---:|---:|---:|---:|"]
        for query in group["queries"]:
            for name, item in query["comparisons"].items():
                tau = "undefined" if item["kendall_tau_b"] is None else f"{item['kendall_tau_b']:.9f}"
                rho = "undefined" if item["spearman_rho_average_tied_ranks"] is None else f"{item['spearman_rho_average_tied_ranks']:.9f}"
                lines.append(f"| {query['query']} | {name} | {item['full_order_equal']} | {tau} | {rho} | {item['top5']['overlap_count']}/{item['top5']['k']} | {item['aligned_score_values']['max_absolute_difference']:.9g} |")
    actual = data["D_actual_public_white_piano_overlap"]
    lines += ["", "## D. Actual captured public white-piano order", "", actual["interpretation"],
              "", "Original public returned positions: " + ", ".join(str(row["parent_rank"]) for row in actual["rankings"]["actual_public_returned_overlap"]) + ".", "",
              "| Comparison | Full order equal | Kendall tau-b | Spearman rho | Top-5 overlap | Max score delta |",
              "|---|---|---:|---:|---:|---:|"]
    for name, item in actual["comparisons"].items():
        lines.append(f"| {name} | {item['full_order_equal']} | {item['kendall_tau_b']} | {item['spearman_rho_average_tied_ranks']} | {item['top5']['overlap_count']}/{item['top5']['k']} | {item['aligned_score_values']['max_absolute_difference']:.9g} |")
    lines += ["", "## Interpretation and limitations", "", *["- " + note for note in data["limitations"]],
              "", "All raw ranking arrays, parent positions, scores, per-ID displacements and tie-pair counts are preserved in results.json. Correlations use exact score ties; no result order is changed to increase agreement.", ""]
    return "\n".join(lines)


def main(evaluation, output):
    if (output / "results.json").exists():
        raise ValueError("Completed ranking evidence exists; preserve it")
    paths = {"evaluation50_results": evaluation / "results.json", "evaluation50_reference": evaluation / "reference.json",
             "public10": OUTPUT / "data/public-embeddings-10.json", "public17_selection": PUBLIC_CAPTURE / "rights-selected-entries.json",
             "public17_reference": PUBLIC_RUN / "reference.json", "public17_results": PUBLIC_RUN / "results.json",
             "historical_variants": OUTPUT / "preprocessing/vectors.json", "actual_public_white_response": PUBLIC_CAPTURE / "white-piano/final-response.json"}
    loaded = {key: read(path) for key, path in paths.items()}
    reference = original_reference()
    local50, original50 = loaded["evaluation50_results"], loaded["evaluation50_reference"]
    if local50["image_count"] != 50 or not original50.get("complete") or original50["indexer_revision"] != REVISION:
        raise ValueError("Completed pinned fifty-image evidence required")
    original_queries50 = {query["query"]: query for query in original50["queries"]}
    public10 = loaded["public10"]["entries"]
    if len(public10) != 10:
        raise ValueError("Expected exactly ten available public vectors")
    ten_ids = {image["id"] for image in public10}
    a_queries, b_queries = [], []
    for query in local50["queries"]:
        sentence = query["query"]
        a_queries.append(query_comparison(sentence, {"actual_original_50": query["original_results"], "actual_vitrivr_50": query["vitrivr_results"]}, [("original_vs_vitrivr", "actual_original_50", "actual_vitrivr_50")]))
        b_rankings = {"offline_public_image_CPU_text_10": mapped(reference, public10, original_queries50[sentence]),
                      "actual_original_50_restricted_to_10": restrict(query["original_results"], ten_ids),
                      "actual_vitrivr_50_restricted_to_10": restrict(query["vitrivr_results"], ten_ids)}
        b_queries.append(query_comparison(sentence, b_rankings, [
            ("public_projection_vs_original", "offline_public_image_CPU_text_10", "actual_original_50_restricted_to_10"),
            ("public_projection_vs_vitrivr", "offline_public_image_CPU_text_10", "actual_vitrivr_50_restricted_to_10"),
            ("original_vs_vitrivr", "actual_original_50_restricted_to_10", "actual_vitrivr_50_restricted_to_10")]))
    public17 = [{"id": item["id"], "feature": public_vector(item["get_entry"])} for item in loaded["public17_selection"]]
    historical17 = [item for item in loaded["historical_variants"] if item["variant"] == "historical_short244_bicubic"]
    if len(public17) != 17 or {item["id"] for item in historical17} != {item["id"] for item in public17}:
        raise ValueError("Historical and public stored vector cohorts must match exactly")
    original_queries17 = {query["query"]: query for query in loaded["public17_reference"]["queries"]}
    c_queries = []
    for query in loaded["public17_results"]["queries"]:
        sentence = query["query"]
        ranking = {"offline_public_image_CPU_text_17": mapped(reference, public17, original_queries17[sentence]),
                   "baseline_original_17": query["original_results"], "baseline_vitrivr_17": query["vitrivr_results"],
                   "historical244_image_CPU_text_17": mapped(reference, historical17, original_queries17[sentence])}
        c_queries.append(query_comparison(sentence, ranking, [
            ("public_projection_vs_baseline_original", "offline_public_image_CPU_text_17", "baseline_original_17"),
            ("public_projection_vs_baseline_vitrivr", "offline_public_image_CPU_text_17", "baseline_vitrivr_17"),
            ("public_projection_vs_historical244", "offline_public_image_CPU_text_17", "historical244_image_CPU_text_17")]))
    white = next(query for query in c_queries if query["query"] == "a man behind a white piano")
    seventeen_ids = {image["id"] for image in public17}
    actual_rows = []
    for rank, entry in enumerate(loaded["actual_public_white_response"]["entries"], start=1):
        if entry["id"] in seventeen_ids:
            actual_rows.append({"id": entry["id"], "score": float(entry["coordinates"][0]), "rank": len(actual_rows) + 1, "parent_rank": rank})
    overlap_ids = set(valid_rows(actual_rows))
    rankings = {"actual_public_returned_overlap": actual_rows,
                **{name: restrict(rows, overlap_ids) for name, rows in white["rankings"].items()}}
    actual = query_comparison(white["query"], rankings, [
        ("actual_public_vs_offline_public_projection", "actual_public_returned_overlap", "offline_public_image_CPU_text_17"),
        ("actual_public_vs_baseline_original", "actual_public_returned_overlap", "baseline_original_17"),
        ("actual_public_vs_historical244", "actual_public_returned_overlap", "historical244_image_CPU_text_17")])
    actual["interpretation"] = "Only the nine overlapping captured returned IDs are compared. Their original global-response positions remain in parent_rank. This is not a new public search restricted to our local cohort or proof of complete-corpus ranking equivalence."
    result = {"indexer_revision": REVISION, "encoder_inference_performed": False, "external_network_requests": 0,
              "local_runtime_provenance_checked": reference.runtime, "artifacts": {key: fingerprint(path) for key, path in paths.items()},
              "A_actual_fifty": {"candidate_count": 50, "interpretation": "Actual independent original native-decoder and actual vitrivr REST rankings over exactly the same fifty source files; decoder differences remain visible.", "queries": a_queries},
              "B_public_vectors_ten_offline": {"candidate_count": 10, "interpretation": "Exact same ten candidate IDs. Public stored image vectors use saved original CPU text vectors; this is an offline projection, not actual public API search. Original/vitrivr full50 orders are filtered without reordering and retain their parent ranks.", "queries": b_queries},
              "C_public_historical_seventeen_offline": {"candidate_count": 17, "interpretation": "Exact same seventeen candidate IDs. Historical244 vectors are isolated preprocessing diagnostics; they do not replace production inputs. All projections use saved original CPU text vectors and the unchanged original mapper.", "queries": c_queries},
              "D_actual_public_white_piano_overlap": actual,
              "limitations": ["The public deployed text encoder, weighting and runtime are not established by these offline projections.",
                              "Forty of fifty target images lack verified public IDs/vectors, so full public50 ranking comparison is unavailable.",
                              "Public Qdrant/Elasticsearch collection candidate generation and filters are not reproduced by an offline fixed-cohort cosine mapper.",
                              "Exact-score ties use average ranks for Spearman and tau-b tie correction; full_order_equal still requires identical returned arrays.",
                              "Parent ranks describe their own full candidate collection; only within-cohort positions enter matched-set correlations.",
                              "Score differences remain raw and use the original fixed numerical tolerance; no manual ordering or semantic correction is applied."]}
    save(output / "results.json", result)
    (output / "report.md").write_text(report(result), encoding="utf-8")
    print(str(output / "results.json"), flush=True)
    for key in ("A_actual_fifty", "B_public_vectors_ten_offline", "C_public_historical_seventeen_offline"):
        print(key + ": " + str(len(result[key]["queries"])) + " queries", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", type=Path, default=OUTPUT / "evaluation50/20261116_203658_187686")
    parser.add_argument("--output", type=Path, default=OUTPUT / "ranking")
    args = parser.parse_args()
    main(args.evaluation, args.output)
