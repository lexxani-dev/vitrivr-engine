# @author Vajihe Ansari
# @version 1.0.0
"""Offline-only ranking comparison for all three predeclared public10 variants.

No encoder inference, RedisAI connection, HTTP request or production mutation.
"""

import importlib
from pathlib import Path
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True

from common import OUTPUT, REPO, ROOT, REVISION, module, read, save
from ranking import fingerprint, mapped, query_comparison


def main():
    destination = OUTPUT / "ranking/public10-variants.json"
    if destination.exists():
        raise ValueError("Completed public10 variant rankings exist; preserve them")
    paths = {"public": OUTPUT / "data/public-embeddings-10.json",
             "variants": OUTPUT / "public50-variants/vectors.json",
             "text": OUTPUT / "evaluation50/20261116_203658_187686/reference.json"}
    loaded = {name: read(path) for name, path in paths.items()}
    source = ROOT / ("sources/indexer/iart-indexer-" + REVISION)
    provenance = module("original_source_verification_only", REPO / "services/iart-comparison/reference.py")
    verified_files = provenance.verify_checkout(source, ROOT / "sources/indexer.zip")
    sys.path.insert(0, str(source / "src"))
    original = importlib.import_module("iart_indexer.plugins.mapping.feature_cosine")
    reference = SimpleNamespace(mapping=original.FeatureCosineMapping(config={}))
    variants = ("existing_full_historical244", "simulated_cache1024jpeg_pinned244", "simulated_cache1024jpeg_historical244")
    public = loaded["public"]["entries"]
    ids = {image["id"] for image in public}
    if len(public) != 10 or len(ids) != 10:
        raise ValueError("Exactly ten confirmed public vectors are required")
    vectors = {name: [item for item in loaded["variants"] if item["variant"] == name] for name in variants}
    if set(item["variant"] for item in loaded["variants"]) != set(variants):
        raise ValueError("Use all and only the three predeclared rendition variants")
    for rows in vectors.values():
        if len(rows) != 10 or {row["id"] for row in rows} != ids:
            raise ValueError("Variant and public candidate IDs must match exactly")
    queries = []
    for query in loaded["text"]["queries"]:
        rankings = {"offline_public_image_CPU_text": mapped(reference, public, query),
                    **{name: mapped(reference, rows, query) for name, rows in vectors.items()}}
        queries.append(query_comparison(query["query"], rankings,
                                       [(name, "offline_public_image_CPU_text", name) for name in variants]))
    result = {"indexer_revision": REVISION, "source_files_verified": verified_files,
              "encoder_inference_performed": False, "network_requests": 0, "candidate_count": 10,
              "variant_names": list(variants), "artifacts": {name: fingerprint(path) for name, path in paths.items()},
              "queries": queries,
              "interpretation": "All rankings are offline original FeatureCosineMapping projections using identical saved original CPU sentence vectors over exactly the same ten candidate IDs. Public stored-image vectors are not a live public API search or verification of the public text encoder.",
              "limitations": ["All three variants were predeclared; none is selected as a production change or substituted to improve semantic output.",
                              "Original full-resolution local files share confirmed IDs but public indexed byte/rendition identity is not established.",
                              "The simulated 1024-pixel JPEG cache is a diagnostic reconstruction, not downloaded public cached pixels.",
                              "Forty target images still have no public vectors. Complete public50 ranking equivalence is unavailable.",
                              "Original scores, returned orders, ties and all rank arrays are preserved. No manual ordering or tolerance relaxation."]}
    save(destination, result)
    lines = ["# Offline public10 predeclared-variant rankings", "", result["interpretation"], "",
             "No encoder inference, RedisAI connection or HTTP requests were performed. The pinned original mapper source was verified against its archive.", "",
             "| Sentence | Predeclared variant | Full order equal | Kendall tau-b | Spearman rho | Top-5 overlap | Max score delta |",
             "|---|---|---|---:|---:|---:|---:|"]
    for query in queries:
        for name, item in query["comparisons"].items():
            lines.append(f"| {query['query']} | {name} | {item['full_order_equal']} | {item['kendall_tau_b']:.9f} | {item['spearman_rho_average_tied_ranks']:.9f} | {item['top5']['overlap_count']}/{item['top5']['k']} | {item['aligned_score_values']['max_absolute_difference']:.9g} |")
    lines += ["", "## Limits", "", *["- " + note for note in result["limitations"]],
              "", "Full rank arrays, scores, per-ID displacements, tie counts and input artifact hashes are in public10-variants.json.", ""]
    (OUTPUT / "ranking/public10-variants.md").write_text("\n".join(lines), encoding="utf-8")
    print(destination, flush=True)


if __name__ == "__main__":
    main()
