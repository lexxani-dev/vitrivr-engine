# IART-004 — Forty target images have no verified public embedding mapping

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 |
| Component | Evaluation dataset identity, public metadata and access/rights |
| Status | Ten available mappings; forty unavailable public comparisons |
| Associated commits | Investigation remained uncommitted at baseline `860475e8` |

## Problem, expectation and reproduction

The actual target folder contains fifty images. Only ten filenames encode public
IDs that are confirmed by anonymous `/api/get`. Expected full public evaluation
requires a verified image/vector identity for every sample. No public vector or
zero score may be invented for the remaining forty.

The target fifty has zero file-hash overlap with the separate rights-qualified
seventeen-image public subset. Counting that separate subset as additional
coverage of the fifty would be incorrect.

Reproduce using the fixed `data/inventory-50.json`/CSV,
`public-embeddings-10.json`, `public-missing-samples.json` and `mapping-search.json`
under `D:/vitrivr-iart/investigation-20261116`.
Helpers are `scripts/diagnostics/iart-dataset-audit.py` and
`scripts/diagnostics/iart-mapping-search.py`.

## Hypotheses and experiments

Possible IDs in filenames, EXIF/XMP/PNG/JPEG text and earlier local artifacts
were checked. Ten explicit IDs yielded actual512-dimensional public vectors.
The forty remaining files' metadata and 41 scoped text artifacts yielded no new
mapping. Titles/creators or arbitrary32-character strings were not promoted to
image identities without evidence.

The public metadata's repeated Wikidata origin link is inconsistent across
different artworks. An ID lookup therefore does not prove identical historical
image bytes or image licensing. Additional unknown-rights image downloads,
guessed-ID grids and uploading forty files were not used as shortcuts.

## Selected approach, alternatives and changes

Record available and missing cells explicitly; use bounded normal public
metadata requests and rights-verified source/preview acquisition. Keep the
fifty-image local dataset separate from the seventeen-image public cohort.
This avoids silently selecting only easy matches or claiming full coverage.

Implementation changes are isolated inventories, bounded audit helpers and
reports, not the production search pipeline. Alternatives of imputed embeddings,
unverified image substitution, full collection downloads or changing the target
denominator are rejected.

## Results, validation and limitations

All fifty local source hashes are preserved. Ten public vectors have confirmed
IDs/dimensions; forty are explicitly unavailable. The consolidated200 evaluation
rows contain eighty missing public pairwise cells:40×(public/original and
public/vitrivr). This is complete accounting, not complete public evaluation.

All 44 data-acquisition requests returned200 without retries; source/preview
cohorts and limits were fixed in advance. Seventeen authorized provider originals
visually match their cached objects, but historical indexed-byte identity remains
unverified. No change in this issue closes licensing or public provenance gaps.

Closure requires verified mappings and permitted matching indexed image inputs
for the forty remaining target samples. The local ICC correction can be completed
independently while this public limitation remains open.
