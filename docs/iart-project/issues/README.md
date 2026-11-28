# Structured issue register

Issue identifiers are stable. Resolution updates preserve the discovery,
unsuccessful experiments and before-fix evidence. Status **documented
limitation** does not imply that numerical equivalence was established.

| Identifier | Discovery | Component | Current status |
|---|---|---|---|
| [IART-001](IART-001-icc-decoding.md) |2026-11-16|Source image decoding/CLIP transport|Source-mode production 50 and ten-format parity verified|
| [IART-002](IART-002-historical-resize.md) |2026-11-16|Original resize/version history|Confirmed source change; public historical use unproven|
| [IART-003](IART-003-public-provenance.md) |2026-11-15–16|Public embeddings/caches/runtime|Open provenance limitation|
| [IART-004](IART-004-public-coverage.md) |2026-11-16|Target 50 public mapping/data access|Forty unavailable comparisons|
| [IART-005](IART-005-model-precision.md) |2026-11-16|Official CPU/GPU archives/runtime|Characterized precision limitation|
| [IART-006](IART-006-text-validation.md) |2026-11-16|Production Text-to-Image/API/frontend|Basic local technical criteria met; stated limitations retained|
| [IART-007](IART-007-ann-index-options.md) |2026-11-13|Shared PostgreSQL ANN configuration|Deferred unrelated issue|
| [IART-008](IART-008-git-divergence.md) |2026-11-13, reverified2026-11-16|Repository integration history|Open; no automatic reconciliation|
| [IART-009](IART-009-licensing.md) |By2026-11-13|Source/model/dataset publication rights|Unresolved; no push|
| [IART-010](IART-010-reference-memory.md) |2026-11-15|Reference runtime memory/provenance|Operationally resolved by verified reuse|
| [IART-011](IART-011-empty-query-status.md) |2026-11-16|Direct engine blank-text API validation|Resolved: four actual blank variants return 400; valid text unchanged|
| [IART-012](IART-012-codec-fixture-identities.md) |2026-11-16|Codec regression harness sample identities|Resolved in preserved-v1/separate-v2 harness;10/10 production cases pass|
| [IART-013](IART-013-semantic-relevance.md) |2026-11-13; reassessed2026-11-16|Original CLIP relevance and collection coverage|Shared false positives/partial matches retained|
| [IART-014](IART-014-cmyk-normalization.md) |2026-11-16|Original channel normalization for CMYK|Upstream semantic limitation preserved; format parity passes|
| [IART-015](IART-015-generic-parser-status.md) |2026-11-16|Existing query DSL exception classification|Unrelated parser 500 retained; broader taxonomy deferred|
| [IART-016](IART-016-reproduction-versioning.md) |2026-11-16|Historical helper/default configuration provenance|Before/after configuration and working-tree version qualification required|

Each record identifies expected/actual behavior, reproduction and references,
hypotheses and experiments, unsuccessful approaches, root cause, chosen
solution/rationale, exact changes, alternatives, before/after results,
regression evidence, remaining limitations, status and commits. Fields that
remain unavailable are explicitly identified as such. New fixes remain
uncommitted and are identified by the final working-tree/build evidence.
