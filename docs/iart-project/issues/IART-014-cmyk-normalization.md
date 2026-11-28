# IART-014 — Original four-channel normalization also drops CMYK K

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 encoded-format regression |
| Component | Upstream imageio decoding and `utils.image_normalize` |
| Status | Confirmed upstream limitation retained; not corrected by source transport |
| Associated commits | Pinned indexer `4e918250230594c7c09f26ab96cd664b7a392870`; no upstream-model/normalizer change |

## Problem, expected behavior and reproduction

The original channel-normalization helper handles every three-dimensional
four-channel array by taking its first three channels. This works as an alpha
drop for RGBA, but an imageio-decoded CMYK JPEG can also have four channels.
The helper then drops K and passes CMY codes as three model-input channels; it
does not perform a standard CMYK-to-RGB color conversion.

For faithful original-method reproduction, expected behavior in this milestone
is equality with that exact encoded-image indexing path. Such equality must not
be described as colorimetrically correct CMYK rendering or a semantic accuracy
improvement. The source transport preserves the encoded asset unchanged.

Reproduce with `cmyk.jpg` in the current run's
`codec-regression-v2/fixture-manifest.json`, using original
`imageio.imread(encoded_bytes)` followed by `image_normalize`. Inspect the raw
four-channel decode, first-three-channel normalization and model-input tensor.
The production source mode uses the same original Python implementation.

## Hypotheses, experiment and confirmed cause

The format suite explicitly compared raw encoded bytes, production BytesIO and
filename decoding for all ten fixtures. All ten normalized arrays agree,
including CMYK; normal production ingestion and persisted embeddings are
Float32-identical to the original reference. The source helper's unconditional
four-to-three slice establishes why that equality does not imply a proper CMYK
color transform.

This is not a newly introduced Java ICC defect or model-weight mismatch. RGB,
RGBA and CMYK must not be conflated solely because normalized output has three
channels. Converting all source images to sRGB would change the original
method and was not selected.

## Selected policy, implementation and alternatives

Preserve the original normalization and document the limitation. No source
change, replacement model, CMYK-specific conversion or exception is applied.
The source-mode fix delegates first decoding to upstream and avoids extra Java
color processing; it does not repair original normalizer assumptions.

The CMYK fixture, hashes, raw/normalized arrays and actual PostgreSQL result
remain in `D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921/codec-regression-v2`.
The format suite has ten valid fixtures, ten preserved source-byte hashes and
ten Float32-exact production/reference embeddings. This issue has no claimed
before/after accuracy improvement.

## Regression boundary and remaining limitation

Regression tests must preserve the documented original output under the chosen
baseline. A future color-correctness change requires a separate explicit baseline
decision and re-evaluation; it cannot be smuggled into an ICC compatibility fix.
The current suite qualifies its named formats/modes, not every imageio plugin,
bit depth, multiframe image or color space.
