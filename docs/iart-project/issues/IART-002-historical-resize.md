# IART-002 — Historical downscaling changed without a CLIP version bump

| Field | Record |
|---|---|
| Discovery date | November 16, 2026; upstream change October 5, 2021 |
| Component | Original `utils.image_resize`, CLIP image plugin/version and configuration |
| Status | Source change confirmed; public historical use remains a hypothesis |
| Associated commits | Upstream `6369092a0de70c1e9e0b2f635031070664d7c776`; local baseline `860475e8`; no production resize change |

## Problem, expected and actual behavior

The pinned configuration specifies min dimension244/max dimensionnull, with
224 center crop. The current helper uses `max(1,ratio)`: large images are not
downscaled. The earlier helper used `min(1,ratio)`. The CLIP feature version
remained0.4 across the change. Expected reproducibility requires distinguishing
these effective preprocessing versions even though their exposed plugin name
and version coincide.

The local pinned implementation faithfully retains the post-change behavior.
On the seventeen cached images it crops only about5.38%–6.68% of full image
area. Merely changing min dimension244 to224 does not shrink those large inputs.

## Reproduction and source references

Use `scripts/iart-investigation/preprocessing.py` with the fixed seventeen-image
manifest and original graph. Plans, raw arrays,224 PNG/NPY inputs, shape/dtype
and SHA256 hashes are preserved under
`D:/vitrivr-iart/investigation-20261116/preprocessing/`.
Exact before/after source files and receipts are in `upstream/` beside it.
See [upstream investigation](../../iart-investigation-upstream.md) and the
[original resize change](https://github.com/TIBHannover/iart-indexer/commit/6369092a0de70c1e9e0b2f635031070664d7c776).

## Hypotheses and experiments

Historical preprocessing, image renditions, interpolation, model precision and
stale caches were considered. Predeclared min224/min244, historical BICUBIC,
BILINEAR/LANCZOS and legitimate rendition comparisons use the same images and
weights. No candidate cohort was selected by agreement.

| Variant | Mean cosine to public vectors | Strict component passes |
|---|---:|---:|
| Pinned min244, full cached images |0.805773766|0/17|
| Pinned min224, full cached images |0.805773766|0/17|
| Historical short244/BICUBIC |0.999482181|0/17|
| Historical short224/BICUBIC |0.961714560|0/17|

Historical244 reproduces the relative order of the nine actually overlapping
public white-piano results. Seventeen-candidate offline orders still differ by
one or two pairs, and component residuals remain. Preview substitution,
alternate interpolation and source ICC-to-sRGB conversion do not establish
exact public equivalence. Those negative results are retained.

## Confirmed cause, solution and alternatives

Confirmed: the source change creates different model inputs and explains a
large measured experimental effect. Unconfirmed: whether the public server's
stored vectors were created by that exact earlier helper or retained cache.

Selected policy [DEC-005](../decisions.md#dec-005--treat-historical-resizing-as-a-diagnostic-not-production-tuning)
preserves the pinned production baseline. Switching production to the best
matching diagnostic is rejected without a justified baseline decision and
operator provenance. No implementation change or new regression target is
selected for this issue; the original source/hash/configuration is the invariant.

## Remaining limitations and next evidence

Obtain the public effective preprocessing/configuration and ingestion/cache
history. Neither version 0.4 nor a high cosine establishes that provenance.
The ICC correction must not silently change this resize behavior. Reopen a
separate implementation decision only if the required baseline changes.
