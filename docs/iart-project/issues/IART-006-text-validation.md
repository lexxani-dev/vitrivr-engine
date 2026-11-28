# IART-006 — Text-to-Image production completion requires post-fix evidence

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 completion review |
| Component | Ingestion, encoder service, PostgreSQL, text API and local frontend |
| Status | Basic local Text-to-Image technical completion criteria met; semantic/public limitations retained |
| Associated commits | Existing semantic path `da7c5988`, `81aa9d1d`, `9df585f6`; current correction remains an identified uncommitted working-tree change |

## Problem, expectation and reproduction

Earlier twelve/seventeen-image successes used identical decoded pixels and
established encoder/retriever parity under that condition. The natural
fifty-image test exposed a production decoder difference. Expected completion
requires the corrected ordinary ingestion path, format regressions and actual
sentence/API/frontend behavior—not a precomputed control or source inspection.

The production architecture and twelve required stages are in
[architecture](../architecture.md); exact acceptance checks are in
[verification](../verification.md). Use the five existing evaluation sentences
and fixed fifty-image manifest. Keep semantic CLIP retrieval distinct from
classifier-tag/metadata matching.

## Hypotheses, experiments and failed/insufficient approaches

Potential failures include altered image transport, byte/format handling,
tokenization, invalid-input handling, descriptor persistence, score conversion,
candidate limits and frontend ID/order mapping. The previous actual production
REST and PostgreSQL tests established several working stages but cannot prove
post-fix behavior that has not been executed.

An HTTP200, visually plausible tags, repeated benchmark answers replayed from
files, a SQL ranking shortcut or externally normalized replacement images would
not demonstrate end-to-end production completion. Exact-rank equality on a
collection lacking the requested scene would also not establish semantic recall.

## Selected solution and rationale

Reuse the existing original-CLIP image/text path and lightweight comparison UI.
Apply only the feature-scoped ICC correction in IART-001. Then ingest the original
fifty files through normal production operators and query the actual API with
complete sentences. Record source/payload-derived decoder/model-input hashes,
original reference vectors, persisted vectors, raw scores, full orders and
frontend screenshots.

Use separate original-reference and implementation runtimes. Query/reference
collections must contain the same explicit identifiers. A proxy recording the
actual request body can provide reproducible transport evidence, but is not a
tap into live RedisAI memory. Preserve models, tokenizer, original 77-token
behavior, resize/crop and cosine scoring.

The production correction is CLIP source-mode ingestion in two CLIP files and
two dedicated example configurations. A separate blank-query correction adds
`InvalidCLIPTextInputException` and a scoped `Query.kt` catch. Three focused
Kotlin test files provide16 tests; validation helpers are under
`scripts/iart-t2i-validation/`. The current run is
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`.
Image-to-Image Search and Mahdi's work are unchanged.

## Before/after results and regression requirements

Before: natural50 image parity41/50, full orders0/5, maximum score error
0.021835815489098354. Identical-pixel control:50/50 and 5/5, maximum score error
7.876453930744098e-8. The new normal-source production result is 50/50 image
matches,50 source-byte/pixel/model-input matches,9 Float32 text/token matches,
five baseline and all nine tested full orders equal, maximum score error
9.594946687174755e-8. Three repeats are stable. Fourteen demo/gateway invalid
cases and four direct blank-text cases return 400 in `validation-v2`.

Required edge cases include ordinary/multi-word sentences, empty/whitespace,
repeated queries, invalid types/limits, Unicode/punctuation and long text where
supported. Record actual status/error behavior and the original token arrays.
Ensure invalid requests do not silently fall back to tags, and that images,
IDs, scores and order shown in the frontend correspond to the API response.

The six source, six text and four server-handler tests pass. The ten valid
codec/color-mode fixtures also pass normal production ingestion and independent
original parity. A fresh 17-image source-mode regression matches all image vectors
and five orders while preserving the previous core artifacts. Initial500,
same-stem fixture-collision and intermediate Kotlin-isBlank/NEL findings remain
recorded rather than overwritten.

## Closure and remaining limitations

The local closure criteria are met:50/50 normal production image parity,5/5
baseline orders and all nine tested orders, documented text/token parity,
passing format/transport regressions and actual API/UI behavior. The5092 browser
shows50 cards for each system with equal full order, correct image identity/rank/
score inspection and visible whitespace-query feedback. Screenshots and
`browser-checks.json` accompany the run.

Public provenance,40 missing public mappings, licensed publication, generic DSL
error classification and original semantic errors remain separate limitations.
Do not adjust tolerance or claim all five queries are semantically correct.
Image-to-Image Search was not started. Final source changes remain uncommitted,
identified by working-tree/JAR fingerprints rather than a fictitious commit.
