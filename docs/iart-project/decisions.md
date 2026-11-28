# Implementation and scientific decision record

Decisions are recorded with their evidence and scope. A selected design is not
a validated outcome until the linked issue and verification record contain
observed results.

## DEC-001 — Adopt original iART assets and source

- **Date/status:** November 12–13, 2026; implemented and preserved.
- **Decision:** use the pinned original classifier methods and matched CLIP
  image/text archives, external model/label assets on D:, and original scoring,
  thresholds, preprocessing and label semantics.
- **Rationale:** the supervisor requires faithful methods, including incorrect
  predictions; changing semantic accuracy would confound reproduction.
- **Alternatives rejected:** Qwen/caption-derived vocabularies, manually tuned
  candidates, substitute checkpoints and semantic threshold tuning.
- **Evidence/commits:** tagging milestone `c93e28a0`; retrieval
  `da7c5988`, `81aa9d1d`; [milestone preservation](../iart-milestone-handoff.md).
- **Limit:** licensing/publication permissions remain unresolved.

## DEC-002 — Reuse existing vitrivr retrieval and isolate feature identity

- **Date/status:** November 13, 2026; implemented.
- **Decision:** reuse CLIP analysis,512-dimensional FloatVectorDescriptor,
  PostgreSQL cosine and the real REST/DenseRetriever pipeline. Use the isolated
  `iartclip` field and generated schemas; preserve Mahdi's `clip` checkpoint and
  clustering/image-retrieval implementation.
- **Rationale:** equal vector dimension is not checkpoint compatibility. An
  isolated field prevents accidental mixing and avoids a broad retrieval refactor.
- **Alternatives rejected:** replacing Mahdi's vectors, introducing another
  embedding method, or treating tag/full-text search as semantic retrieval.
- **Evidence/commits:** `81aa9d1d`, `9df585f6`;
  [coordination contract](../iart-retrieval-coordination.md).
- **Limit:** exact bounded PostgreSQL search does not reproduce complete public
  Qdrant/Elasticsearch candidate generation.

## DEC-003 — Preserve original score semantics

- **Date/status:** November 13, 2026; implemented.
- **Decision:** retain the framework's normalized API score `(1+cosine)/2` and
  convert only for reporting/display using `2×score−1`; preserve returned order.
- **Rationale:** altering the shared retriever to match a display convention would
  affect unrelated retrieval. Scores from different collection scopes are not
  presented as complete-public equivalents.
- **Evidence:** [architecture](architecture.md),
  [public API audit](../iart-public-api-audit.md).

## DEC-004 — Use verified reference-runtime reuse after OOM

- **Date/status:** November 15–16, 2026; implemented.
- **Decision:** reuse the already verified original RedisAI 6382 models after
  checking live/saved asset and runtime continuity. Give each reference process
  its own image entries and rankings; keep implementation RedisAI 6381 separate.
- **Rationale:** a third full model copy exhausted memory without adding a
  scientific independence benefit over a verified independent runtime.
- **Alternatives rejected:** a TorchScript adapter used as both sides, changing
  model precision/settings to fit memory, or discarding successful prior runs.
- **Evidence/commit:** `7e72a8ea`; [IART-010](issues/IART-010-reference-memory.md).
- **Limit:** continuity proof does not export/re-hash loaded graph blobs or
  establish the exact historical RedisAI binary.

## DEC-005 — Treat historical resizing as a diagnostic, not production tuning

- **Date/status:** November 16, 2026; retained baseline policy.
- **Decision:** preserve post-change pinned min244/maxnull preprocessing in
  production. Evaluate pre-change downscaling only as a named counterfactual.
- **Rationale:** strong public agreement does not prove deployment provenance;
  changing the baseline to obtain matching scores would change the experiment.
- **Evidence:** [IART-002](issues/IART-002-historical-resize.md),
  [historical source audit](../iart-investigation-upstream.md).
- **Limit:** a deliberate historical-baseline selection would require its own
  justified task and evidence, not an undocumented correction.

## DEC-006 — Forward original encoded images for the original-iART field

- **Date/status:** November 16, 2026; implemented and qualified by normal production 50/format10 validation; overall milestone gates remain separate.
- **Decision:** add opt-in `imageInput="source"` to the CLIP field. Its extractor
  forwards original encoded IMAGE source bytes to the unchanged original-Python
  `/extract/clip_image` endpoint. Default `imageInput="content"` retains the
  existing ImageContent transport. Only the original-iART example pipeline
  selects source mode and omits the preceding Java ImageDecoder.
- **Rationale:** the original imageio/Pillow decoder should perform the first
  pixel decode. Original encoded bytes preserve image quality and allow upstream
  codec/color-mode behavior without changing the shared Java decoder or applying
  a guessed color conversion.
- **Alternatives rejected:** global sRGB conversion; changing every vitrivr
  extractor; losslessly stripping ICC metadata as a production workaround;
  per-file/profile/dataset exceptions; alternate CLIP weights; externally prepared
  PNGs supplied merely to make evaluation pass.
- **Exact planned boundary:** the CLIP analyser/extractor parameter and the
  dedicated retrieval example configuration. Model files, tokenizer, resize,
  crop, normalization, descriptor and scoring remain unchanged.
- **Applicability:** whole original image sources. Source mode does not claim
  to preserve transformed regions or decoded video frames; content mode remains
  available for those semantics. Supported source formats are qualified against
  the actual upstream decoder by regression tests, not inferred from a JPEG-only
  result.
- **Evidence/issue:** [IART-001](issues/IART-001-icc-decoding.md). New normal
  production 50 image/pixel/tensor parity and five baseline rankings pass;
  all ten qualified format fixtures pass at Float32. This does not by itself
  close the direct-query/UI completion gates.
- **Commit:** uncommitted; identified by the final working-tree/source/build snapshot, without amending completed tagging/retrieval history.

## DEC-007 — Retain separate natural and controlled evaluations

- **Date/status:** November 16, 2026; applied to all reports.
- **Decision:** retain the natural41/50 result and its raw artifacts. Keep the
  identical-pixel50/50 execution control separate from the post-fix normal
  production-ingestion evaluation.
- **Rationale:** the control establishes encoder/retriever equivalence but cannot
  demonstrate correction of the actual source-decoding defect.
- **Evidence:** [verification record](verification.md); new reruns use a new D:
  run directory and original source hashes.

## DEC-008 — Preserve unrelated infrastructure and defer index repair

- **Date/status:** ongoing preservation constraint.
- **Decision:** preserve DescriptorWriter/addAll persistence and API retry fixes,
  the independent infrastructure backup, the user's FetchExportData edit and
  Mahdi's work. Do not repair unrelated ANN option forwarding in this milestone.
- **Rationale:** exact bounded cosine search works without changing shared index
  code; unrelated changes would broaden the review and risk regression.
- **Evidence:** [IART-007](issues/IART-007-ann-index-options.md), protected hashes
  and preservation checks in the existing/new D: evidence.

## DEC-009 — Do not publish or reconcile diverged history automatically

- **Date/status:** active.
- **Decision:** no push, force-push, reset, automatic merge or rebase. Keep source
  fixes, regression tests, documentation and previous diagnostics logically
  separable for review.
- **Rationale:** licensing is unresolved and the branch has distinct local/remote
  history. These are independent constraints on future publication.
- **Evidence:** [IART-008](issues/IART-008-git-divergence.md),
  [IART-009](issues/IART-009-licensing.md).

## DEC-010 — Reject blank CLIP text with a narrow typed client error

- **Date/status:** November 16, 2026; implemented, final build and actual live rerun pass.
- **Decision:** validate blank text before any remote feature request in
  `CLIP.newRetrieverForContent`; throw `InvalidCLIPTextInputException`; catch only
  that type at the existing engine query handler and use HTTP400.
- **Rationale:** the previous path converted the Python HTTP 400 into a missing-feature
  exception and then engine500. A browser-only guard does not protect API clients.
  A broad exception catch would mask unrelated server/parser errors.
- **Compatibility detail:** Kotlin `isBlank` missed U+0085 NEXT LINE while Python
  classifies it as whitespace. The final predicate matches the 29 whitespace
  codepoints enumerated from reference CPython 3.11, including U+0085. It does not
  trim or modify nonblank UTF-8 data, including embedded NEL.
- **Alternatives rejected:** retaining a misleading500, broad catch-all mapping,
  empty-result/tag fallbacks, changing the tokenizer, or normalizing valid text
  to make tests pass.
- **Changes:** new feature-specific exception, the CLIP content-query guard,
  narrow `Query.kt` catch and focused feature/server tests.
- **Observed checks:** six text-input and four server-handler tests pass;
  four direct engine blank variants return 400; nine valid text/token/order
  comparisons remain unchanged. Six source-transport tests also pass.
- **Evidence/issues:** [IART-011](issues/IART-011-empty-query-status.md), with
  [IART-015](issues/IART-015-generic-parser-status.md) explicitly deferred.
- **Commit:** uncommitted; the final working-tree patch retains its separate logical scope from ICC transport.
