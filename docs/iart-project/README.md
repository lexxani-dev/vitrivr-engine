# iART-on-vitrivr project documentation

[Current university-team integration](../iart-team-integration.md) records the November 28 combined branch, preservation checks and observed tests.

This is the central documentation index for the university project's original
iART tagging and semantic Text-to-Image Search work. The active milestone is
**M1: basic Text-to-Image Search, due December 1, 2026**. Image-to-Image Search
and Mahdi's clustering implementation are outside the current task.

The project adopts the original methods, including their limitations. Numerical
reproduction, semantic relevance and public-service equivalence are separate
claims. A successful HTTP request alone is not evidence for any of them.

## Current milestone state

Baseline and current validation status recorded on November 16, 2026:

| Area | Verified state | Completion implication |
|---|---|---|
| Original tagging | Completed and preserved at `c93e28a0` | Preserve classifiers, thresholds, label semantics and persistence |
| Text/image encoder pair | Original matched 512-dimensional CLIP assets | Preserve hashes, original preprocessing and tokenizer |
| Preserved 17-image comparison | 17/17 Float32 image-vector matches; five full rankings match | Valid identical-input evidence, not full public reproduction |
| Before-fix natural 50-image ingestion | 41/50 matching vectors; all five full orders differ | Preserved baseline of the ICC-related defect |
| Identical-pixel 50-image control | 50/50 Float32 matches; all five full orders match | Isolates execution from file decoding; does not replace the primary test |
| Public target-50 coverage | Ten public vectors available; forty unmapped | Full public evaluation remains incomplete |
| Post-fix normal production 50 |50/50 source bytes/pixels/tensors/image vectors match;9/9 text/token/order checks pass | All five baseline full rankings match; no external image replacements |
| Regression/API/frontend qualification |16 Kotlin tests;10 production format fixtures; fresh 17 regression;14 invalid demo and 4 direct blank HTTP 400 cases; actual 50-card browser/modal checks | Basic local Text-to-Image technical criteria met, with stated limitations |
| Image-to-Image Search | Not started by this task | Preserve Mahdi's implementation and integration boundaries |

Current results are appended to the [development log](development-log.md),
[issue register](issues/README.md) and [verification record](verification.md).
Historical reports remain intact even when a later fix resolves a defect.

The technical milestone is complete for the documented local workflow. This
does not mean every query is semantically correct or that the complete public
iART service is reproduced. Semantic false positives, original CMYK behavior,
unmapped public samples, public provenance, generic query-DSL status handling,
licensing and Git divergence remain explicit in the issue register.

## Architecture and implementation decisions

- [Text-to-Image architecture and stage-level evidence](architecture.md)
- [Decision record](decisions.md)
- [Issue register with scientific and technical records](issues/README.md)
- [Chronological development log](development-log.md)
- [Verification and completion criteria](verification.md)
- [Current Text-to-Image validation report](../iart-text-to-image-validation.md)
- [M1 integration contract with Mahdi's work](../iart-retrieval-coordination.md)
- [Preserved tagging milestone and push audit](../iart-milestone-handoff.md)

## Scientific investigations and historical reports

- [Consolidated embedding mismatch investigation](../iart-embedding-mismatch-investigation.md)
- [Exact upstream baseline, history, caching and ranking](../iart-investigation-upstream.md)
- [Official CPU/GPU models and native CUDA comparison](../iart-investigation-models.md)
- [Dataset identities, source renditions and missing public mappings](../iart-investigation-data.md)
- [Public API request and ranking audit](../iart-public-api-audit.md)
- [Public data access and per-image rights audit](../iart-public-data-access.md)
- [Actual public-service comparison results](../iart-public-comparison-results.md)

These documents distinguish confirmed observations from hypotheses. In
particular, historical downscaling and version-based caching provide a supported
explanation for much of the public discrepancy; the public deployment's exact
checkpoint, input bytes and cache history remain unverified.

## Reproduction entry points

- [Production CLIP bridge and basic retrieval](../../services/iart-retrieval/README.md)
- [Independent original retrieval reference](../../services/iart-retrieval/reference_README.md)
- [Public/local comparison demo](../../services/iart-public-comparison/README.md)
- [Isolated investigation commands](../../scripts/iart-investigation/README.md)

Existing numerical evidence is stored on D:, outside Git:

| Evidence | Location |
|---|---|
| Initial twelve-image local retrieval | `D:/vitrivr-iart/retrieval/runs/20261113_210829_633622` |
| Preserved seventeen-image public subset | `D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203` |
| Fifty-image natural-decoder baseline | `D:/vitrivr-iart/investigation-20261116/evaluation50/20261116_203658_187686` |
| ICC causal and identical-pixel controls | `D:/vitrivr-iart/investigation-20261116/decoder50/20261116_203658_187686` |
| Flattened numerical exports | `D:/vitrivr-iart/investigation-20261116/consolidated/` |
| Official CPU/GPU model evidence | `D:/vitrivr-iart/investigation-20261116/models/` |

Generated images, model weights, caches and datasets must not be committed.
Their recorded hashes, dependency versions, manifests and diagnostic commands
provide the reproducibility boundary. Completed evidence directories must not
be overwritten by later runs.

Historical replay is version-qualified. The old investigation preparation
helpers read the current example configuration, which now selects source mode.
To reproduce the 41/50 before condition, use the preserved old run configurations
and old production source/build in an isolated workspace. Do not expect current
defaults to reproduce it or reset the active branch. An after-fix working-tree
diff/build hash is required while HEAD remains unchanged; see
[IART-016](issues/IART-016-reproduction-versioning.md).

## Documentation maintenance rule

For each new investigation, defect, decision or evaluation, append a dated
entry to the development log and create or update a uniquely identified issue.
Record the observation, expected/actual behavior, reproduction procedure,
upstream/source references, initial hypotheses, experiments, unsuccessful
approaches, confirmed cause, chosen solution and alternatives, implementation
changes, numerical results, regression checks, limitations, status and associated
commit identifiers. Use **pending** or **not established** where evidence is
missing; do not infer a successful result from intent.

Preserve infrastructure fixes, the independent backup, existing Git history,
user changes and Mahdi's work. No push, automatic merge/rebase or branch reset
is authorized. Licensing and history divergence remain separate constraints on
future publication.

[Completed source-only preparation](../iart-integration-publication.md) records the publication branch, preservation checks and focused regressions.
