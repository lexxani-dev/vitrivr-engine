# Production Text-to-Image Search validation

This report records the production correction and local completion assessment
following the preserved [embedding investigation](iart-embedding-mismatch-investigation.md).
The central [project index](iart-project/README.md) links the chronological log,
decision records, architecture, verification ledger and structured issue register.

## Scope and confirmed cause

The original iART indexing path passes encoded image bytes to imageio/Pillow,
then applies the pinned channel normalization, image preprocessing and CLIP model.
Vitrivr previously decoded with Java ImageIO and re-encoded PNG before that
service received the image. Embedded ICC profiles caused different code-value
arrays in ten of fifty files and different model crops/embeddings in nine.
The earlier lossless ICC-only metadata counterfactual established that cause;
it was not selected as a production implementation.

The smallest production correction preserves the original encoded bytes for an
explicitly configured iART CLIP field. The original decoder interprets them.
There is no blanket conversion to sRGB, profile deletion, recompression,
historical resize substitution, alternative model or filename-specific rule.

## Implementation and compatibility

The iART field uses `imageInput=source`; the default remains `imageInput=content`.
The source extractor reads an image `SourceAttribute`, sends its bytes through
the existing `/extract/clip_image` protocol and preserves the input stream's
profile, encoding and compression. The iART ingestion configuration bypasses
Java image decoding. File metadata, normal descriptor writing, PostgreSQL cosine
retrieval and the existing query parser remain in use.

The shared `ImageDecoder`, `ImageContent`, content factories, ordinary CLIP
content transport, image-query handling, official models, tokenizer and scoring
are unchanged. Existing constructor signatures/default behavior remain available.
Source mode is for whole-image ingestion; transformed content and video frames
retain the existing content path. It does not implement Image-to-Image Search.
Existing descriptors are not silently rewritten; validation uses new schemas.

A separate discovered defect concerned blank semantic text. Previously the
original service rejected it, but a generic bridge failure became HTTP500.
`InvalidCLIPTextInputException` now rejects blank text before inference, and the
query handler maps only that specific exception to HTTP400. The guard matches
all 29 CPython whitespace codepoints, including U+0085. Nonblank UTF-8 bytes are
not trimmed or normalized by this correction. Other generic DSL error mappings
are deliberately unchanged.

Changed production/configuration files:

- `vitrivr-engine-module-features/src/main/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIP.kt`
- `vitrivr-engine-module-features/src/main/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIPExtractor.kt`
- `vitrivr-engine-module-features/src/main/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/InvalidCLIPTextInputException.kt`
- `vitrivr-engine-server/src/main/kotlin/org/vitrivr/engine/server/api/rest/handlers/Query.kt`
- `example-configs/iart-retrieval/schema.json`
- `example-configs/iart-retrieval/ingestion.json`

## Production evaluation method

Run: `D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`.
The original fifty source files are copied byte-for-byte and hash-checked. No
external pixel normalization or replacement PNGs enter production ingestion.
An independent original-reference process uses its separately verified RedisAI
instance and original source/model assets. The normal vitrivr extractor,
descriptor writer, PostgreSQL vector storage and actual REST retrieval execute
against a fresh explicit fifty-image collection.

An evaluation-only proxy forwards form requests/responses unchanged to the
existing model service. It records actual transported bytes and reconstructs
native pixels, configured model inputs and original text tokens from those
observed payloads with the unchanged upstream source. These are reproducible
stage traces, not a claim to have tapped live RedisAI tensor memory.

The final server validation reuses the successfully ingested vectors after the
separate blank-query correction, whose code does not change image ingestion.
Earlier results, including the observed HTTP500, remain in separate folders.

## Before and after

| Measurement | Natural pipeline before correction | Normal source-mode production after correction |
|---|---:|---:|
| Original source bytes transported unchanged | Java decode/PNG re-encode | 50/50 |
| Decoded arrays equal upstream | 40/50 | 50/50 |
| Preprocessed model inputs equal upstream | 41/50 | 50/50 |
| Image embeddings Float32 bit-exact | 41/50 | 50/50 |
| Five baseline complete rankings equal | 0/5 | 5/5 |
| Maximum observed cosine-score difference | 0.021835815489098354 | 9.594946687174755e-8 across nine queries |
| Direct engine blank text classification | HTTP500 | HTTP400 |

All vectors have 512 finite dimensions. Component tolerance remains
`abs(observed-reference) <= 1e-6 + 1e-4*abs(reference)`. Cosine, L2 and maximum
absolute differences are recorded per vector in CSV/JSON. Float32 bit-exactness
compares Float32 bit patterns; decimal JSON spellings can yield tiny nonzero
float64 distances. Maximum image component difference is 2.953033451102982e-8.
The original-reference versus emitted image vectors have zero L2/component
difference. For original-reference versus persisted decimal values, maximum L2
is 3.30820772100782e-8 and maximum absolute cosine deviation from one is
5.551115123125783e-16. All persisted vectors still have identical Float32 bits.

The original five sentences are retained. Four further cases test a single
keyword, surrounding whitespace, UTF-8 accents/punctuation/a literal plus sign,
and input beyond the original 77-token context. All **9/9 text embeddings and
token arrays match**, all **9/9 full fifty-image rankings match**, and all nine
Top-3 responses preserve their full-ranking prefixes. Three repeated searches
produce identical results.

Fourteen invalid semantic-demo requests return HTTP400. Direct engine empty,
ASCII-whitespace, nonbreaking-space and NEL-only queries also return HTTP400.
Malformed general DSL cases outside this typed CLIP validation retain their
existing classification; this report does not claim every generic API error is
HTTP400.

## Regression tests and end-to-end evidence

The final Gradle build and server distribution installation succeeded. Sixteen
Kotlin tests pass with zero failures/errors:

- Six source transport/extractor tests, including exact ICC-JPEG byte transport
  and unchanged default PNG behavior.
- Six text validation/transport cases, including all 29 upstream whitespace
  codepoints and exact nonblank UTF-8 wire preservation.
- Four actual HTTP query-handler cases, including scoped HTTP400 behavior and
  preservation of unrelated error classification.

The new test source files are:

- `vitrivr-engine-module-features/src/test/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIPSourceInputTest.kt`
- `vitrivr-engine-module-features/src/test/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIPTextInputTest.kt`
- `vitrivr-engine-server/src/test/kotlin/org/vitrivr/engine/server/api/rest/handlers/CLIPQueryValidationTest.kt`

Ten supported mode/format fixtures pass normal production ingestion and
PostgreSQL vector comparison at Float32. They cover plain/profiled RGB JPEG/PNG,
grayscale JPEG/TIFF, RGB TIFF, RGBA PNG, palette PNG and CMYK JPEG. Raw encoded
upstream decoding, BytesIO decoding and file decoding were explicitly compared
for these fixtures. The initial fixture stem-ID collision is retained as a
separate test-harness finding; the second suite uses unique full filename IDs.

A fresh production regression of the previous seventeen cached JPEGs also
passes: **17/17 Float32 vectors**, **5/5 complete rankings**, all 85 score
comparisons, maximum error 9.327360400712692e-8. The old result hashes remain
unchanged. Thus previously successful inputs were tested, not merely assumed
unchanged.

The UI at `http://127.0.0.1:5092` submits complete sentences to both real systems,
displays returned image IDs/ranks/cosines and permits image inspection. Browser
verification covers whitespace feedback, a mother-and-child query with fifty
results per column, landscape retrieval, and the inspection score table.
Screenshots and browser-check records are retained with the run.

## Semantic findings and remaining limitations

Numerical fidelity does not imply perfect semantic retrieval. Manual inspection
of the original Top-1 results found:

| Query | Top image | Vitrivr cosine | Assessment |
|---|---|---:|---|
| a man behind a white piano | architecture_03.jpg | 0.2825476877249222 | Children presenting an architectural drawing; no piano, a shared original false positive |
| a woman holding a child | religious_03.jpg | 0.3117161114469702 | Relevant Virgin-and-child religious artwork |
| a painting of a religious scene | religious_04.jpg | 0.28233689069747925 | Partial match: photograph of an altar with religious paintings |
| a landscape with mountains and a river | landscapes_03.jpg | 0.3228017187953509 | Relevant mountain-and-water landscape |
| an abstract geometric painting | still_life_10.jpg | 0.28105883952800537 | Partial stylistic match: a geometric Cubist still life |

This is qualitative review, not a benchmark accuracy estimate. The fixed target
collection has no verified literal white-piano scene. Models, cropping and
rankings were not changed to hide this limitation.

CMYK parity also preserves an upstream quirk: imageio supplies four CMYK
channels and original channel normalization keeps the first three, dropping K.
The test proves faithful behavior, not correct CMYK-to-sRGB colorimetry.
Other corrupt/unsupported encodings and unusual bit depths are outside the
qualified ten-format fixture set. The existing model-service request-size
limit, original 77-token behavior and whole-source mode boundary remain.

Historical public resizing/cache provenance remains unproven. Public vectors
are available for only 10/50 target images; forty mappings remain unavailable.
The public service's corpus, image rendition history and deployed model/runtime
fingerprints are not established. No full public equivalence is claimed and no
production parameter was changed to imitate those historical outputs. Original
model/code redistribution permissions remain unresolved; nothing was pushed.

## Completion assessment and reproducibility

The local **functional and numerical Text-to-Image completion criteria are met**:
production ingestion/decoding/preprocessing/model execution/persistence,
tokenization/text encoding, similarity ranking, API responses and frontend
display were exercised. The ICC defect is resolved, the complete fifty-image
production evaluation and regressions pass, and remaining limitations are
explicit. This is not a claim of semantic correctness for every query or public
deployment reproduction. Image-to-Image Search was not started.

Reproduction commands and environment requirements are in
`scripts/iart-t2i-validation/README.md`. Before-results require the preserved old
configuration/source revision; rerunning an old helper against the newly updated
example configuration would use source mode and cannot recreate the before
condition. After-results require the final working-tree patch and artifact
fingerprints, since no new commit was created in this task.

Evidence beneath the run directory includes:

- `validation/`: initial post-ICC run, including the discovered blank HTTP500.
- `validation-v2/`: final 50-image/text/query/API metrics and relevance assessment.
- `codec-regression/`, `codec-regression-v2/`: preserved harness failure and ten
  successful normal-production format regressions.
- `prior17-regression/`: fresh no-regression run and original-artifact hashes.
- `transport-audit/`: actual bytes, array/tensor/token traces and original responses.
- `browser-checks.json`, `screenshots/`: interface verification.
- `junit-results.json`, `junit/`: final 16-test results and XML evidence.
- `final-working-tree.patch`, `final-source-state.json`: scoped source state.
- `runtime-classpath.json`, `runtime-jars/`: final distribution fingerprints.
- `preservation.json`, `final-git-status.txt`: protected state and exact Git status.

The central issue register preserves causes, hypotheses, failed approaches,
decisions and remaining limitations. No merge, rebase, reset, staging or push
was performed. The pre-existing user `FetchExportData.kt` edit, infrastructure
fixes/backup, tagging history, original investigation files and Mahdi's work are
preserved. The correction, tests and documentation remain logically separated
as reviewable working-tree changes.

Final Git state is branch `team/image`, HEAD
`860475e84ee1f007f6a545a1454b163a3df01fc7`. Read-only remote verification still
returns `7c34d60e1553d1ec76b0a54ba7527f65b9691412` for `refs/heads/team/image`:
18 local-only commits and five remote-only commits. There are zero new commits
and no staged changes. The five tracked files changed by this task are the two
CLIP implementation files, query handler and two iART example configurations;
the sixth tracked dirty file is the preserved user `FetchExportData.kt` edit.
The typed exception, three tests, new validation tools and documentation are
untracked, alongside the preserved investigation and unrelated user files.
`final-git-status.txt` records the complete expanded status; the scoped patch
excludes the user edit and the unchanged prior investigation files.
