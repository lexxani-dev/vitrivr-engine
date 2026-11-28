# IART-001 — Original-iART image decoding differs after Java ICC processing

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 |
| Component | ImageDecoder/ImageContent → CLIPExtractor → original Python decoder |
| Status | Corrected for configured whole-image source ingestion; production 50 and ten-format parity verified |
| Associated commits | Before-fix baseline `860475e8`; correction/tests uncommitted and identified by final source/build evidence |

## Observation, expected behavior and reproduction

Natural ingestion of the fixed fifty-image dataset gives 41 matching image
embeddings and nine failures. Ten full decoded arrays differ between original
imageio/Pillow and the Java path; nine differences reach the 224 model crop.
Expected behavior is faithful original-iART source decoding for the isolated
original-model field, while unrelated extractor behavior remains unchanged.

Reproduce the primary result using the preserved manifest/run:
`D:/vitrivr-iart/investigation-20261116/evaluation50/20261116_203658_187686`.
Run `scripts/iart-investigation/decoder50.py --run <new-primary-run>` for the
isolated cause/control experiment; never overwrite the completed run. The
source images are the original user-supplied files, not externally prepared PNGs.

Affected source paths are `vitrivr-engine-index/.../ImageDecoder.kt`,
`vitrivr-engine-core/.../content/element/ImageContent.kt`, the existing
`CLIP.kt`/`CLIPExtractor.kt`, and `services/iart-retrieval/serve.py`.
The original reference is pinned `utils/image.py` and imageio/Pillow decoding;
the model graph, resize/crop and output normalization are separate stages.

## Hypotheses, experiments and confirmed cause

Initial possibilities included different weights/runtime precision, resizing,
JPEG decoding, color management, EXIF and alpha handling. The prior seventeen
cached RGB JPEGs have exact Java/Python pixels, so their public mismatch is a
separate question. The broader fifty-image set exposed ICC-dependent cases.

Twenty-seven files contain ICC profiles, but only ten produce different
pixels. Profiles include eciRGB, Camera RGB, Adobe RGB, Display P3 and Rec.2020.
Separate JPEG copies had only ICC_PROFILE APP2 metadata removed. Their encoded
scan tails and every other byte were verified unchanged. Java/native full
pixels and model crops became exact for all ten. One file's original pixel
difference lies outside its crop, explaining why nine embeddings fail.

This confirms a color-profile-handling difference in the Java versus original
native paths. It does not establish that color-managed Java rendering is
generally wrong. The requirement here is original-iART numerical behavior.
EXIF is absent or normal in these cases; rotation does not explain them.

Unsuccessful or insufficient approaches retained in the history:

- Identical-pixel controls yield 50/50 matches but do not correct natural file
  ingestion; using them as the final production test would conceal the defect.
- Global sRGB conversion is not the upstream decoder policy and could affect
  unrelated extractors. Explicit provider-source conversion also failed to
  explain the separate public seventeen-image residual.
- ICC stripping is a useful causal test, not a general multi-format production
  decoder solution. Dataset/profile exceptions and substitute models are rejected.

## Selected solution and rationale

[DEC-006](../decisions.md#dec-006--forward-original-encoded-images-for-the-original-iart-field)
selects an opt-in CLIP field parameter `imageInput="source"`. It forwards
original encoded IMAGE source bytes to the existing original-Python endpoint,
allowing upstream imageio/Pillow to perform the first decode. The default
`imageInput="content"` path remains unchanged. Only the original-iART example
pipeline selects source mode and omits the Java image-decoder stage.

This preserves compressed image data and quality, avoids guessing a color
transform, and isolates compatibility from Mahdi's/unrelated feature extractors.
It also uses upstream codec/color-mode handling instead of implementing another
partial Java equivalent. Source mode is limited to whole original image sources;
it does not claim decoded video-frame, region or transformed-content semantics.

Planned exact changes: the CLIP field/analyser and extractor source transport,
dedicated example configuration, transport/format regressions, new normal
production fifty-image evaluation, and the project documentation. Original model
files, preprocessing parameters, tokenizer, descriptors and scores are unchanged.
The implementation diff contains:

- `vitrivr-engine-module-features/src/main/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIP.kt`: validated mode parameter, original-source HTTP transport and source-mode extractor construction.
- `vitrivr-engine-module-features/src/main/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIPExtractor.kt`: source-attribute matching/extraction, retaining default content constructors and behavior.
- `example-configs/iart-retrieval/schema.json`: opt-in source mode for `iartclip`.
- `example-configs/iart-retrieval/ingestion.json`: omit Java ImageDecoder only in this pipeline.
- `vitrivr-engine-module-features/src/test/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIPSourceInputTest.kt`: six transport/flow cases, all passed.

The shared Java decoder, source files, model files and Python original decoder
are unchanged. The new unit cases cover original ICC-bearing wire bytes,
default PNG transport, absent source attributes, source-only retrievables,
malformed mode configuration and empty/non-image boundaries. They do not by
themselves qualify every upstream codec/color mode; Python format regressions
and actual production ingestion provide that evidence separately.

## Before/after numerical and regression evidence

| Condition | Image vectors | Five full rankings | Maximum score error |
|---|---:|---:|---:|
| Before, natural source decoding |41/50 match|0/5 equal|0.021835815489098354|
| Diagnostic identical-pixel control |50/50 Float32 exact|5/5 equal|7.876453930744098e-8|
| After, normal source-mode production ingestion |50/50 Float32 exact|5/5 baseline and 9/9 tested orders equal|9.594946687174755e-8|

The regression matrix must cover ICC/no-ICC RGB, grayscale, RGBA, other
qualified source formats including CMYK where supported, invalid/truncated
sources and preservation of default content-mode behavior. It must compare with
the actual upstream decoder rather than assume sRGB conversion. The actual
ten-fixture production suite qualifies plain/ICC RGB JPEG and PNG, grayscale
JPEG/TIFF, RGB TIFF, RGBA/palette PNG and CMYK JPEG:10/10 source-byte hashes
preserved and 10/10 persisted embeddings Float32-identical. Encoded-byte,
BytesIO and filename-reference normalized arrays are identical for those ten;
no universal plugin equivalence is inferred. CMYK retains the upstream
first-three-channel quirk documented in IART-014.

The Kotlin test XML records six tests, zero failures/errors/skips, on
November 16, 2026. The command was
`./gradlew.bat :vitrivr-engine-module-features:test --tests '*CLIPSourceInputTest'`;
the server `installDist` also completed successfully. Codec/model regressions and
normal-source numerical validation remain distinct checks with separate evidence.

The first post-fix numerical observation is now recorded: the new normal-source
run `D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921` has 50 persisted
image vectors matching the independent native reference at Float32. Maximum
component error from their decimal JSON representations is
`2.953033451102982e-8`. The full `validation/results.json` now records50/50
source-byte, decoded-pixel and preprocessed-tensor agreement;50 Float32 image
matches;9 Float32 text matches and identical tokenizations;5/5 baseline full
orders and 9/9 tested orders; deterministic three-repeat behavior. Frontend and
the separate direct blank-query correction remain milestone checks rather than
unresolved image-decoder parity.

## Remaining limitations and closure criterion

The image-decoding correction meets the observed production 50 and qualified
format conditions. The IART-006/IART-011 API/UI completion gates also pass as
recorded in the verification ledger. Corrupt/unsupported codec payloads are outside the
ten-valid-fixture qualification; empty/non-image source boundaries have Kotlin
negative tests. Transformed/video image content remains on the legacy default
path. This fix does not resolve historical public preprocessing, missing public
data, cross-device precision, CMYK semantics or licensing. Old affected
descriptors require explicit reingestion/migration; no automatic rewrite occurs.
No push is authorized.
