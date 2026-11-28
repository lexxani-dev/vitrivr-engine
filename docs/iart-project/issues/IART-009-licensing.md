# IART-009 — Original source/model publication permissions unresolved

| Field | Record |
|---|---|
| Discovery date | Recorded by the preserved tagging milestone, November 13, 2026 |
| Component | Original source/model assets, dataset access and future publication |
| Status | Open publication constraint; no push authorized |
| Associated commits | Applies to preserved tagging/retrieval/public-comparison history |

## Problem, evidence and expectation

The project has not established all permissions required to publish or redistribute
the adopted original code/model assets. Per-image Public Domain evidence for the
seventeen Rijksmuseum images does not clear model/code permissions or the rights
of the fifty user-provided dataset images.

Expected handling is to retain original notices/provenance, keep weights and
datasets out of Git, avoid unsupported legal claims and refrain from publishing
until permissions and user approval are resolved. Public API visibility, a
Wikidata metadata CC0 statement or a download URL is not blanket image/model
redistribution permission.

## Reproduction, hypotheses and selected approach

Review the [milestone audit](../../iart-milestone-handoff.md),
[public access/rights audit](../../iart-public-data-access.md),
[model investigation](../../iart-investigation-models.md) and acquisition receipts.
The investigation distinguishes image notices from source/model permissions;
there is no inferred clearance from model numerical compatibility.

Selected approach: local authorized evaluation with bounded access, attribution,
per-image evidence and all large assets on D:. No access-control or rate-limit
bypass, no massive collection download and no push. Alternatives of assuming
permission, redistributing archive members in Git or using inaccessible private
collections are rejected.

## Changes, checks and limitations

Documentation and asset inventories record hashes/URLs without committing model
or dataset files. Numerical tests do not resolve this issue. No licensing
permission was obtained by the current software fix, and no external operator
communication was sent as a substitute. Closure requires appropriate documented
permissions and explicit user publishing approval, separately from Git-history
reconciliation.
