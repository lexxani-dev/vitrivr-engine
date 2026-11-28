# IART-007 — Unrelated PostgreSQL ANN option forwarding

| Field | Record |
|---|---|
| Discovery date | November 13, 2026 integration audit |
| Component | Shared `AbstractDescriptorTable.initializeIndexes()` configuration |
| Status | Deferred; outside current Text-to-Image correction |
| Associated commits | Documented in `6a949161`/coordination contract; no repair selected |

## Problem and behavior

The existing NNS setup retains `type` and `distance` as index `WITH` options.
Expected configuration should separate index-selection/metric concerns from
database-specific index parameters. The observed forwarding can make an ANN
configuration inappropriate for the actual database index statement.

The small M1 collection works through exact PostgreSQL cosine scanning without
that ANN creation path. This is a source-inspected configuration concern, not a
claim that every possible ANN configuration was executed or failed.

## Reproduction, hypotheses and decisions

Inspect the shared index-initialization implementation and the parameters in the
[coordination contract](../../iart-retrieval-coordination.md). No additional
destructive schema/index experiment is required to validate the isolated ICC fix.
The initial hypothesis is incorrect parameter forwarding; a full database/index
repair investigation is deferred, with no claimed causal repair or before/after
benchmark.

Selected solution for this milestone is exact bounded cosine search. Alternatives
of broad shared-database refactoring, ANN tuning or changing Mahdi's index are
rejected as scope expansion. Production shared index source remains unchanged.

## Results, tests and limitations

Existing actual query tests demonstrate bounded exact cosine retrieval and
descriptor persistence, not ANN equivalence. No new ANN regression suite or
performance/large-scale claim is made. Revisit in a separately scoped index
task with explicit database version, index type/metric and parameter tests.
