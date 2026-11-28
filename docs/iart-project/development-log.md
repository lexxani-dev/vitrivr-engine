# Chronological development log

Entries are append-only. Later corrections supplement earlier findings rather
than removing them. Dates describe local project work unless an upstream event
is explicitly identified.

## 2026-11-12 — Infrastructure preservation and original tagging adoption

The earlier experimental tagging implementation was preserved in Git before
replacement by the original iART classifier methods. Independent descriptor
persistence and API retry fixes were retained. An independent infrastructure
ZIP and protected-file hashes were recorded. Classifier weights and label
assets stayed on D:.

The original classifiers were integrated without accuracy tuning or changes to
their thresholds, scoring and label semantics. Their independent reference and
PostgreSQL output checks preceded the accepted tagging milestone.

Evidence: [milestone audit](../iart-milestone-handoff.md). Related issues:
[IART-008](issues/IART-008-git-divergence.md),
[IART-009](issues/IART-009-licensing.md).

## 2026-11-13 — Tagging boundary and basic semantic retrieval

The completed tagging/comparison milestone was preserved at `c93e28a0` and
`codex/iart-tagging-complete-2026-11-13`. The M1 Text-to-Image work was committed
separately. Existing CLIP analysis, FloatVectorDescriptor storage and PostgreSQL
cosine retrieval were reused with isolated `iartclip` fields and schemas.

The original image/text archives were verified as a compatible pair. Twelve
images and five sentences produced Float32-identical embeddings, five identical
full orders and sixty cosine scores within the fixed tolerance. The maximum
score error was `5.945229866743951e-8`. This run deliberately used identical
Java-decoded input pixels; it did not establish native Java/Python decoder
equivalence for arbitrary files.

Commits: `6a949161`, `da7c5988`, `81aa9d1d`, `9df585f6`.
Evidence: `D:/vitrivr-iart/retrieval/runs/20261113_210829_633622`;
[architecture contract](../iart-retrieval-coordination.md).

## 2026-11-15 to 2026-11-16 — Actual public iART comparison

The public website/API was inspected and the complete white-piano request,
response order, settings, metadata and original identifiers were captured.
Rights-qualified sampling yielded nine query results and eight controls from
Rijksmuseum. They were selected before local inference. Unknown-rights records
were excluded, and no full collection was downloaded.

A third RedisAI instance ran out of memory while loading the original models.
The new independent reference process then reused the already verified original
runtime after validating source/assets/container/Redis-run continuity. Its
seventeen-entry collection remained distinct from the preserved twelve-entry
reference and from vitrivr's separate model runtime.

All seventeen image vectors and five text vectors matched locally at Float32;
all five full orders matched, with maximum cosine error
`9.327360400712692e-8`. Public stored image vectors and shared-result order did
not match. Public corpus ranks and local subset ranks were kept distinct.

Commits: `c20f4c58`, `7e72a8ea`, `860475e8`.
Evidence: [public comparison](../iart-public-comparison-results.md),
[IART-003](issues/IART-003-public-provenance.md),
[IART-010](issues/IART-010-reference-memory.md).

## 2026-11-16 — Scientific mismatch investigation

The existing target dataset was verified as fifty images, separate from the
seventeen-image public cohort. Ten filename identifiers had public vectors;
forty remained unmapped after a bounded metadata/artifact search. Their missing
comparisons were recorded explicitly.

Natural native-original versus Java-vitrivr decoding gave 41/50 matching
embeddings and zero of five identical full orders. Ten decoded arrays differed;
nine affected the model crop/embedding. Lossless removal of ICC_PROFILE metadata
from separate JPEG copies restored exact Java/native pixels and crops for all
ten. Encoded JPEG image data was unchanged. An identical-pixel execution control
then recovered 50/50 Float32 matches and five identical full orders, maximum
cosine score error `7.876453930744098e-8`. The natural-decoder failures were
preserved rather than replaced by the control.

Upstream history confirmed a 2021 resize change from `min(1, ratio)` to
`max(1, ratio)` without increasing CLIP version 0.4. The older downscaling
behavior raised mean public cosine from 0.805773766 to 0.999482181 on the same
seventeen cached images. It reproduced the actual nine-overlap white-piano
relative order, while strict vectors and exact public provenance still differed.

The official CPU and GPU archives had the same 305 numerical state entries
after lossless dtype conversion. Their precision and serialized/device graphs
differed. Twenty-two unmodified-model forwards plus four dtype probes ran in a
matched native CUDA/CPU runtime using an existing cached image; eleven paired
embeddings still failed strict component tolerance. No alternative weights or
production preprocessing were introduced.

At the end of that investigation, `HEAD` remained `860475e8`, with eighteen
local-only/five remote-only commits and twenty-five new uncommitted investigation
files. No new commit or push was made. The scientific reports and all raw
evidence were preserved.

Evidence: [consolidated investigation](../iart-embedding-mismatch-investigation.md),
[ICC issue](issues/IART-001-icc-decoding.md),
[historical resize](issues/IART-002-historical-resize.md),
[CPU/GPU precision](issues/IART-005-model-precision.md).

## 2026-11-16 — Production ICC correction and Text-to-Image completion task

The user authorized the smallest production correction faithful to upstream
image decoding, with unrelated extractors unchanged. Required validation now
includes codec/color-mode regressions, normal production ingestion of all fifty
images, five complete sentence rankings, edge-case API behavior and frontend
evidence. Image-to-Image Search remains outside scope.

The baseline artifacts were reread directly and confirmed: local17 passes;
natural50 gives 41 matching vectors and maximum score error 0.021835815489098354;
the control50 gives fifty Float32 matches and five identical orders. A central
documentation index, decision record, issue register and verification ledger were
established without modifying the historical reports.

Status at entry creation: **production correction and new validation pending**.
Append the selected implementation, exact test results, run paths, screenshots,
limitations and commit identifiers after they are observed; do not mark the
milestone complete based on the previous control test.

### Selected implementation, pending execution evidence

The smallest correction selected is opt-in `imageInput="source"` on the original
CLIP field. It forwards the original encoded source bytes to the unchanged
original Python decoder. Default content transport and shared Java decoding are
preserved. The dedicated iART retrieval schema enables source mode and its
pipeline omits Java ImageDecoder. No ICC stripping, global color conversion,
model change or historical-resize substitution is introduced.

Two Kotlin production files and two dedicated configuration files implement the
boundary; six Kotlin transport/flow tests were added. Build, format-regression
and new production 50/API/frontend outcomes remain pending. Planned new evidence
uses `D:/vitrivr-iart/t2i-validation/runs/` and separate observation/reference/UI
ports rather than changing successful previous runs.

### Build and transport-test observation

The selected CLIP source-mode transport/flow suite completed six tests with no
failures, errors or skips. The XML timestamp is November 16, 2026,21:33:54UTC.
The server distribution build also succeeded (53 Gradle tasks in the reported
build). This verifies the compiled transport boundary and preservation of
default content-mode behavior; it is not yet the fifty-image numerical result.

The new normal-source validation run is
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`. The independent
fifty-image reference is available on 5011; audit proxy 5010 observes forwarded
bytes and passes them to the unchanged port 5007 encoder; demo 5092 is reserved for
the new collection. The new ingestion/metrics and codec/API/UI results remain
pending at this entry. Existing schemas/descriptors are not modified in place.

### First post-fix fifty-image observation

The new normal production source-mode ingestion persisted 50 descriptors. A
read-only comparison of its `persisted.json` with the independent original
`reference.json` confirms 50/50 Float32 bit-exact image vectors, with maximum
component difference `2.953033451102982e-8` in decimal-JSON float64 arithmetic.
No externally normalized image replacements were supplied. Complete ranking,
text, tensor-audit, codec and UI checks remain pending and must be recorded
before milestone closure.

### Complete production 50, codec and blank-query validation

The first complete source-mode validator (`validation/results.json`) passed 50
source-byte/pixel/model-input/image-vector checks, nine text/token/order checks,
three repeated searches and fourteen malformed demo/gateway requests. It also
discovered that empty/whitespace requests sent directly to the engine returned500.
Those failed responses remain preserved under IART-011.

The codec fixture harness initially assigned duplicate IDs to same-stem JPEG/PNG
and grayscale JPEG/TIFF files. The corrected v2 derives identities from full
filenames, preserving v1. Ten actual production codec cases pass with original
source hashes and Float32 vector parity. All normalized raw-byte/BytesIO/path
decodes agree for those fixtures. CMYK's original four-to-three channel behavior
is retained as IART-014, not described as correct RGB conversion.

A narrow typed blank-text exception and query-handler 400 mapping were added.
An initial Kotlin-isBlank predicate missed NEL (U+0085) compared with Python;
the final guard matches the 29 reference Python whitespace codepoints without
changing nonblank bytes. Final build/JUnit results are 6 source tests, 6 text
tests and 4 real-handler tests, zero failures/errors/skips. The server distribution
build passed. The unrelated generic query-parser 500 classification remains
documented under IART-015.

The final `validation-v2/results.json` passes the same fifty-image/nine-query
matrix, with maximum score error `9.594946687174755e-8`; empty, ASCII whitespace,
NBSP and NEL direct engine requests now return 400. Three repeats are identical.
Fresh `prior17-regression/results.json` matches 17 Float32 image vectors and five
full rankings, maximum score error `9.327360400712692e-8`; old core hashes remain
unchanged. Frontend evidence and the final working-tree/build snapshot are the
remaining record-finalization steps.

### Final local completion and preservation record

The final browser observation confirms that `a woman holding a child` returns 50
cards for each actual system with identical full order and maximum cosine
difference `5.585643775285476e-8`. Inspecting `religious_03.jpg` shows the same
source ID and rank 1 in each system, with original cosine 0.31171616730340795 and
vitrivr cosine 0.3117161114469702. Landscape limit 5/modal checks also pass.
Whitespace feedback is visible and preserves correctly labelled previous
results. Three screenshots and `browser-checks.json` are retained in the new run.

The basic local faithful Text-to-Image workflow therefore meets its documented
technical completion criteria. Semantic correctness for every query and full
public reproduction are explicitly not claimed. Original false positives, CMYK
normalization, missing public mappings, generic DSL status handling and
unverified public history remain in the issue register. Image-to-Image Search
was not started.

No new commit, staging or push was performed; HEAD remains `860475e8`. Read-only
remote verification again returns `7c34d60e`, with 18 local-only/five remote-only
commits. `preservation.json` records all three protected hashes, independent ZIP,
25 prior investigation files,50 original source hashes, eight prior17 artifacts,
three original CLIP asset hashes and preserved refs. The final run snapshots
the working patch/source state,255-JAR classpath inventory, the two changed
runtime JARs and 16 JUnit cases/XML. Historical evidence was not overwritten.

### Semantic assessment retained without tuning

The independent original Top-1s were manually assessed on the fixed fifty-image
collection. Woman/child and mountain/water examples are relevant; religious-scene
and geometric-painting matches are partial. The white-piano query returns
`architecture_03.jpg`, children holding an architectural drawing, and is an
obvious shared false positive. The fixed collection has no verified literal
white-piano scene. [IART-013](issues/IART-013-semantic-relevance.md) records exact
scores and limitations. No original-model, preprocessing or ranking adjustment
was made to improve this result. Frontend correspondence is verified separately.
