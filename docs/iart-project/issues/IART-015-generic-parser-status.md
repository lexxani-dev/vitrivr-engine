# IART-015 — Unrelated query-parser failures retain generic server classification

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 scoped blank-query regression |
| Component | Existing query DSL parser and server exception mapping |
| Status | Existing limitation documented; broader correction deferred |
| Associated commits | No generic parser/status repair selected in the current task |

## Observation, expectation and reproduction

The regression for the scoped CLIP blank-text correction includes an unrelated
parser failure, such as an unavailable field. Its existing response remains500.
Therefore the project must not claim that every malformed direct engine query
is now classified as a400 client error.

Expected behavior within this task is narrow correction of confirmed blank
CLIP text, preserving unrelated valid queries and existing exception behavior.
A general invalid-DSL error taxonomy could separately improve request validation,
but it is not implemented or established by the current source-mode/blank fix.

Reproduce through `CLIPQueryValidationTest` in the server module: its real
handler test checks the specific blank exception becomes400 and an unrelated
parser exception retains500. See `rest/handlers/Query.kt` and the existing
QueryParser behavior. Actual valid-query and malformed demo/gateway results are
recorded separately in the new end-to-end run.

## Hypotheses, selected scope and alternatives

The generic server boundary treats unclassified exceptions as internal errors.
No broad causal repair has been tested across the full query DSL. Catching every
IllegalArgumentException or parser exception as400 would risk masking genuine
server defects and expand the task beyond the confirmed CLIP input problem.

Selected solution is to catch only `InvalidCLIPTextInputException` for IART-011.
This register retains the unrelated500 observation instead of silently treating
it as desirable or globally resolved. No model, parser algorithm, shared
retrieval or blanket exception-handler change is introduced.

## Results, tests and remaining limitation

Before/after generic parser status is intentionally unchanged at HTTP 500 in its
regression; blank CLIP status is separately corrected and verified under
IART-011. The first real-handler suite has three passing cases; final build
results are recorded in the verification ledger.

Closure of a broader parser-error issue requires a separately scoped taxonomy,
representative DSL failure cases and tests distinguishing user mistakes from
server errors. This remaining limitation does not invalidate the documented
valid Text-to-Image workflow, but limits claims about arbitrary API invalid input.
