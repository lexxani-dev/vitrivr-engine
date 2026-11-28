# Actual public iART comparison: November 16, 2026

The local comparison is working at `http://127.0.0.1:5091`. It displays the
actual public white-piano search capture beside a separately executed original
iART reference and vitrivr's real PostgreSQL retrieval results. Complete new
sentences can also be submitted to all three. The original tagging/M1 demo
remains available at `http://127.0.0.1:5090`.

**Verdict: same-input local numerical equivalence is demonstrated. Faithful
reproduction of the complete deployed public service is not established.**
Public image embeddings and shared-result order differ materially; collection
size alone does not explain the discrepancy.

## Collection, access and runtime

The fixed cohort contains seventeen actual public iART cached JPEGs: nine
eligible results within the first forty white-piano candidates and eight
controls from an ordinary Rijksmuseum-filtered empty query. The rights-driven
selection rule was fixed before local inference. Every selected item has an
independently verified museum Public Domain Mark notice and a visual source
identity check. No selection used local ranking agreement. Unknown-rights
records were excluded, including the public top piano result. The provider and
rights bias, related print variants and weakly relevant results are retained.

Image acquisition totals 1,339,299 bytes. Exact cached JPEGs, independently
fetched identity previews, source metadata, rights evidence and generated
results stay on D:. Only the cached JPEGs enter inference. No full collection
was downloaded, and no fifty-image evaluation was run.

A third RedisAI instance was OOM-killed while loading the original graphs.
Recovery reuses the already verified independent original runtime on 6382,
after validating its live server, saved proof, container/image/Redis identities,
source files, three asset hashes and CPU/TORCH model metadata. The new reference
process on 5009 has its own seventeen-entry collection. The old reference on
5008 still has twelve entries; the implementation runtime remains separate on
6381. No model, scoring or preprocessing parameter changed. Loaded graph blobs
were not exported and rehashed; runtime continuity is the explicit reuse proof.

## Measured results

| Check | Result |
|---|---|
| PostgreSQL image descriptors | Exactly 17, no missing/orphan descriptors |
| Original versus vitrivr image vectors | 17/17 Float32 bit-exact |
| Original versus vitrivr sentence vectors | 5/5 Float32 bit-exact |
| Full seventeen-image rankings | Identical for all five sentences |
| Cosine scores | All 85 pass unchanged tolerance; maximum error 9.327360400712692e-8 |
| Actual engine Top-3 requests | All five preserve full-result order |
| Public white-piano response | 1,000 returned candidates; 9 shared IDs, 8 controls absent |
| Public stored image vectors versus local original | 0/17 within unchanged tolerance |
| Public scores versus local original | 0/9 within unchanged tolerance |
| Public subset order versus local restricted order | Different |

The fixed tolerance remains absolute `1e-6` plus relative `1e-4 × |expected|`.
The five sentences are the white-piano, woman-and-child, religious scene,
mountain/river landscape and abstract geometric painting examples. Both local
systems use the original source revision
`4e918250230594c7c09f26ab96cd664b7a392870` and the same archived CLIP pair.
Vitrivr's existing normalized API score is displayed as raw cosine
`2 × score − 1`, preserving its returned order.

Example actual white-piano results:

| Image / public ID | Public returned rank / cosine | Local original rank / cosine | Vitrivr rank / cosine |
|---|---|---|---|
| Portret van Aleidus Coenen, componist / `c91f7b6b7d863d31b7de1811ac8867d8` | 2 / 0.30991530418395996 | 1 / 0.2789384526121386 | 1 / 0.2789383593385346 |
| Administrateur van de drukkerij / `8faac06be98731428aae693b5ba0d327` | 17 / 0.29170945286750793 | 2 / 0.27558965423172765 | 2 / 0.2755896716607087 |
| Vier Mewati mannen rond een muur in Delhi / `ab1b743d4ecf3132b9500c0aad1b8136` | 3 / 0.3030041754245758 | 6 / 0.24364597913617075 | 6 / 0.24364595304550196 |

Ranks have different scopes: public ranks are positions in the captured
returned array; local ranks cover the fixed seventeen-image subset. Missing
public IDs have unknown global ranks and no reported sentence score. They are
not assigned zero scores.

The composer photograph genuinely includes a man and upright piano, although
it is not a literal white-piano scene. Shared public false positives include
men at a wall, a scarf maker at a loom, portraits without pianos and a sideways
boat drawing. These remain visible; no semantic correction or manual reordering
was applied.

## Discrepancy investigation

Public/local image-vector cosine ranges approximately 0.7383–0.8462, with a
maximum component error of 0.17014456. The maximum public/local returned-score
gap among overlapping IDs is 0.05935820. Projecting the saved original sentence
vector onto public stored image vectors reproduces seven of nine public
scores within the unchanged tolerance. This points to a substantial observed
image-representation difference, without identifying its deployed cause.

A direct decoder audit found bit-identical RGB pixels for all seventeen cached
JPEGs and Java transport PNGs, including after the exact original crop.
The pinned ingestion trace contains no omitted global resize: cached image
bytes are decoded/normalized, passed to the feature manager and then to the
original CLIP plugin. Its `min_dim=244`, `max_dim=null` and original resize
implementation leave these large images unchanged before a 224×224 center
crop, retaining approximately 5.38%–6.68% of their area. This original behavior
is preserved. It is a concrete limitation, not proof of how the public server
created its stored vectors.

The public deployed checkpoint, backend revision, indexed source rendition,
device and preprocessing remain unverified. The pinned full search also
includes Qdrant candidates/default collections, Elasticsearch constraints,
optional padding and layout mappings. The local subset uses the original final
cosine mapper and vitrivr's exhaustive PostgreSQL cosine retrieval. Public
`params.ids` handling in the pinned backend is defective; no exact public
subset search or complete public-collection equivalence is claimed.

## Demo and preservation checks

The UI displays IDs, images, metadata, rights, raw scores and each system's
rank. A display-only shared-image filter retains public rank numbers; switching
it off exposes all returned metadata without acquiring more images. Unknown
rights images are not hotlinked or served. Semantic search remains distinct
from the preserved tag/metadata search.

Live HTTP validation checked all seventeen image hashes, a real sentence
request through both local runtimes, saved query evidence, five rejected invalid
requests, three rejected unlisted/traversal resources and all static assets.
Browser verification covered the new woman-and-child public search, display
filter (9 versus 1,000 cards), and the actual composer-image comparison modal.
The four preserved transport and nine tagging-comparison unit tests still pass.

No existing tagging, model, infrastructure, clustering or image-retrieval source
was edited. Protected file hashes, the independent infrastructure ZIP and both
tagging backup/milestone refs remain intact. The user's pre-existing
`FetchExportData.kt` change is preserved and excluded from these commits.
Original model/code permissions remain unresolved. Nothing was pushed.

## Evidence locations

- Capture and per-item rights: `D:/vitrivr-iart/public-evaluation/captures/20261115_224019_433779`
- Run and exact all-image/all-query scores: `D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203`
- Same-collection numerical report: `report.md`, `results.json`, `persisted.json`, `reference.json`
- Public comparison: `public-report.md`, `public-diagnostics.json`
- Pixel/source trace: `pixel-audit.md`, `pixel-audit.json`, ingestion trace artifacts
- Runtime failure: `runtime-failure.json`, original and reuse reference logs
- Live demo checks: `http-checks.json`, `query-evidence/`, `live-captures/`
- Screenshot: `C:/vitrivr/vitrivr-engine/build/iart-public-comparison/public-comparison-detail.jpg`

See the separate public API and dataset access audits for source links and
request settings, and `services/iart-public-comparison/README.md` for operation.
