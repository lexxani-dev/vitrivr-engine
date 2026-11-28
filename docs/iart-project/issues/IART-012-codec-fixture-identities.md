# IART-012 — Codec regression fixtures initially shared an identifier

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 format-regression preparation |
| Component | Test harness fixture identity and result joins |
| Status | Resolved in separate v2 harness; ten production fixture comparisons pass |
| Associated commits | Test helper not yet committed; production behavior is not implicated |

## Problem, expected and actual behavior

JPEG and PNG fixtures with the same filename stem received the same harness
identifier. Expected behavior is one unique stable identity per fixture, even
when formats share a stem. Duplicate IDs make manifest validation/result joining
ambiguous and prevent a valid format-comparison conclusion.

This is a test-harness defect, not evidence of a production codec, descriptor
or CLIP model failure. The original failed preparation remains in
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921/codec-regression`.
The corrected run is separate in `codec-regression-v2`.

## Reproduction, hypotheses and experiment

Create fixtures whose names differ only by extension and derive IDs from
`Path.stem`; the IDs collide. The fixture manifest and original failure are the
reproduction evidence. No model inference outcome should be interpreted from
that invalid identity mapping.

Confirmed cause: extension information was omitted from identity construction.
The corrected harness derives IDs from the full filename, retaining uniqueness
across formats. The source bytes, upstream decoder and production extractor need
no change for this issue.

## Solution, alternatives and exact changes

Selected solution is full-filename fixture identity in the isolated regression
helper, with a fresh v2 directory and unchanged original failure evidence.
Deleting the JPEG/PNG case, changing production IDs, overwriting v1 or treating
colliding results as independent successful tests are rejected.

The helper is `scripts/iart-t2i-validation/codec_regression.py`. The v2 suite
has ten uniquely identified format/color-mode fixtures and uses the actual
original encoded-bytes decode path; filename-selected plugins are not assumed
equivalent without checking. Actual encoded-byte/BytesIO/file-path normalized
arrays are identical for these ten cases in `encoded-decode-paths.json`.

## Results, regression and limitations

Before: same-stem fixtures collide and invalidate the harness mapping. After:
v2 fixture identities are unique; `production-results.json` records10/10
original-byte hashes, ten actual persisted vectors and 10/10 Float32 matches.
The initial collision and evidence remain intact. Closure concerns the harness
identity/qualified valid formats; corrupt or unsupported payloads are not part
of those ten cases. This fix provides no new semantic or public-deployment
equivalence claim.
