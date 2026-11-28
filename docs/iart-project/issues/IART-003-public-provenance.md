# IART-003 — Public embedding provenance and complete-service parity unknown

| Field | Record |
|---|---|
| Discovery date | November 15–16, 2026 |
| Component | Public stored features, search settings, candidate collections and caches |
| Status | Open scientific limitation; no exact public reproduction claim |
| Associated commits | Public capture/demo `c20f4c58`, `7e72a8ea`, `860475e8` |

## Description, expected and actual behavior

Public stored image vectors differ materially from the original pinned local
vectors even for identified images. Expected full-service comparison requires
known model fingerprints, effective preprocessing, indexed image bytes and
equivalent candidate collections. Public APIs expose vectors and metadata but
not those provenance fields.

The public white-piano capture returns 1000 candidates; only nine of the fixed
seventeen local images occur in that response. Public returned-list positions
are not complete-corpus global ranks. The local original and vitrivr reference
use the same explicit subset, while the public service searches different
candidate collections and applies other constraints.

## Reproduction and evidence

Preserve the exact anonymous request/settings, raw response and per-ID lookups
in `D:/vitrivr-iart/public-evaluation/captures/20261115_224019_433779`.
The new investigation's `ranking/` records actual overlap and separate offline
matched-cohort projections. Source references and request semantics are in
[API audit](../../iart-public-api-audit.md),
[public comparison](../../iart-public-comparison-results.md) and
[upstream cache/ranking audit](../../iart-investigation-upstream.md).

## Hypotheses, tests, unsuccessful approaches and cause status

Model selection/precision, file decoding, older resize behavior, image rendition
history, old feature caches and retrieval settings were tested or traced.
All seventeen cached JPEG/Java PNG pixels are identical. Original historical
downscaling closes most of the vector gap, but does not establish exact public
history. Official CPU/GPU state matches numerically, while native precision
differences do not reproduce every public residual. Legitimate source/display
renditions and source color conversion also fail strict equality.

Confirmed mechanisms permit old results: feature caches use IDs/versions without
model/config/pixel digests, RedisAI checks registration names rather than loaded
weight hashes, and backend response caching uses a24-hour request key without
an explicit model/index epoch. Public feature conversion omits even the plugin
version. These mechanisms do not prove stale public weights or failed reindexing.

Pinned Qdrant/Elasticsearch candidate filtering and final cosine reranking are
separate. They can change selected results but cannot explain different raw
embedding arrays for an already identified image. Treating a different corpus
or offline projection as a full public search is rejected.

## Selected approach, rationale and implementation

Keep public investigation and local production correctness separate. Preserve
captured ranks, raw coordinates, settings, image IDs and source rights; label
offline projections and candidate scope. Do not alter weights, preprocessing,
scores, thresholds or ordering to imitate an unverified deployment.

Existing implementation consists of the three-way demo, bounded capture,
licensed acquisition and diagnostic reports. The current ICC production fix is
not a public-compatibility tuning change. No new public-side implementation or
cache invalidation is selected in this issue.

## Numerical results, checks and remaining limitations

Pinned local/public seventeen-image strict vector matches are 0/17. Historical
resize mean cosine rises0.805773766→0.999482181, still0/17 strict passes. The
actual nine-overlap relative order matches under the historical diagnostic,
while the full public collection is never claimed identical. Captured settings,
source hashes and raw rankings are the reproducibility checks; no arbitrary
public regression equality can be defined without the missing provenance.

Next evidence: public loaded model hashes, preprocessing/configuration,
embedding timestamps, indexed rendition and reindex/cache history. No access
controls, rate limits or operator permissions are to be bypassed.
