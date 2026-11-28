# IART-016 — Historical preparation helpers now read changed production defaults

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 ICC configuration update |
| Component | Experiment preparation, example defaults and source/build provenance |
| Status | Documented reproducibility boundary; final source/build snapshot to accompany evidence |
| Associated commits | Historical before baseline `860475e8`; after fix remains uncommitted unless separately recorded |

## Problem and expected behavior

Earlier investigation helpers prepare fresh runs from
`example-configs/iart-retrieval/schema.json` and `ingestion.json`. Those defaults
now select source-mode ingestion and omit Java ImageDecoder. Running an old
helper against the new defaults will not reproduce the historical 41/50 natural
decoder result, even when the helper filename itself is unchanged.

Expected reproducibility requires the exact source/build, configuration, data,
models and input mode—not only a script name or unchanged repository HEAD.
The historical results and commands remain valid records of their original
condition; they must not be rewritten to imply that current defaults are old.

## Reproduction and confirmed cause

Compare the preserved before-run `schema.json`/`ingestion.json` at
`D:/vitrivr-iart/investigation-20261116/evaluation50/20261116_203658_187686`
with the new run at
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`.
The before pipeline uses Java decoding/default content transport; the after
pipeline forwards original bytes in explicit source mode. The original iART
model/source/preprocessing remains the same.

This behavior follows from deliberate configuration evolution, not random model
variation or a failure of the preserved baseline. No new numerical experiment
is needed to establish which files the preparation helper reads.

## Selected response, alternatives and exact changes

Retain the historical report, manifests and failed/successful evidence. Add an
explicit version qualification to the new central documentation. Reproduce the
before condition with its archived configurations and `860475e8` production
source/build in a separate isolated workspace if a replay is required; never
reset the active branch or overwrite current results. For the after condition,
archive the actual working-tree diff and compiled distribution hashes, since
HEAD alone may still be `860475e8` while the fix is uncommitted.

Rejected approaches include changing old results, deleting before evidence,
assuming current example defaults recreate the old run, or implying a committed
version exists before it does. No production code is modified for this issue.

## Before/after records, checks and remaining limits

Before:41/50 natural decoder parity under the archived Java-content pipeline.
After:50/50 image parity under the new actual source-mode production pipeline.
The difference must be interpreted with those configuration/source versions.

Final evidence should include input hashes, original model fingerprints,
configuration copies, source-diff hash, JAR/distribution hashes, dependency/runtime
records and exact run IDs. Associated final snapshot paths/commit IDs belong in
the verification ledger. This requirement is separate from incomplete public
deployment provenance or licensing.
