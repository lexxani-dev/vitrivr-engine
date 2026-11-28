# IART-011 — Direct engine blank-text requests return an internal error

| Field | Record |
|---|---|
| Discovery date | November 16, 2026 post-fix end-to-end validation |
| Component | CLIP text analysis and direct engine REST error classification |
| Status | Resolved for blank CLIP text; scoped live HTTP400 and valid-query regressions pass |
| Associated commits | Current correction not committed; baseline `860475e8` |

## Problem, expected and actual behavior

The demo/gateway rejects fourteen invalid requests with client errors, but the
direct engine query endpoint accepts an empty or whitespace TEXT payload far
enough to request a CLIP feature. That request fails and returns HTTP500 with
`Failed to generate CLIP descriptor`. Retrieval is rejected, yet invalid client
input is incorrectly presented as an internal server error.

Expected behavior is explicit client rejection for blank semantic text, without
calling the encoder or falling back to classifier tags. Valid sentences and
original tokenization/scoring must remain unchanged.

## Reproduction and source references

Send the normal production `POST /api/{schema}/query` payload with TEXT data
`""` or `"   "`, using the configured `iartclip` operation. The exact requests,
responses and status500 records are retained in the current run's
`validation/results.json`, under `direct_engine_invalid_requests`:
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`.
Relevant source is `CLIP.kt` and the existing core/server query exception mapping.

## Hypotheses, experiments and confirmed cause boundary

The completed end-to-end validator distinguishes demo/gateway validation from
the actual engine endpoint. Empty and whitespace cases both produce500;
ordinary/Unicode/long/repeated valid queries produce the expected numerical
results. The observed behavior is therefore not a failure of every text query
or the ICC source transport.

The confirmed path is blank TEXT → CLIP external request → Python decoder400
→ external analyser returns no descriptor → generic CLIP analysis exception
→ engine generic500 response. It is an error-boundary classification defect,
not a valid-query embedding failure. A frontend-only required input field is
insufficient because direct API clients remain affected.

## Selected solution and rationale

The selected correction validates blank text in `CLIP.newRetrieverForContent`
before remote inference, raising a feature-specific
`InvalidCLIPTextInputException`. The existing query handler catches only that
type and returns the existing HTTP400 error representation. Other parser
exceptions preserve their prior classification; see
[IART-015](IART-015-generic-parser-status.md). Nonblank text is not trimmed or
re-encoded differently, and the model/tokenizer/scoring remain unchanged.

The first guard used Kotlin `isBlank`, which did not reject U+0085 (NEXT LINE)
although Python's whitespace check does. That compatibility gap was found before
final completion. The final guard uses `Char.isWhitespace` plus U+0085, matching
all 29 whitespace codepoints enumerated in the original CPython 3.11 environment.
An exhaustive29-codepoint unit loop verifies rejection with no HTTP calls;
nonblank UTF-8 containing embedded NEL remains byte-exact. The unsuccessful first
predicate and its replacement do not justify changing valid Unicode text.

Exact source changes are `CLIP.kt`, the new
`InvalidCLIPTextInputException.kt`, and the scoped catch in server
`rest/handlers/Query.kt`. The initial build passed four feature tests and three
real-handler tests: blank rejection/no HTTP, exact valid UTF-8 wire text,
blank-to400 and preservation of unrelated exception500. The final suite passes
six text-input tests and four real-handler tests, alongside six source-transport
tests (sixteen total). It includes NEL and all 29 whitespace codepoints.

Alternatives rejected: treating500 as an acceptable completed validation,
silently returning empty retrievals, relying only on the browser, or introducing
a fallback tag search. No general text-retrieval refactor is authorized.

## Before/after results, regression tests and closure

Before: two direct blank/whitespace requests return 500; both reject retrieval.
Fourteen malformed demo/gateway cases already return 400. After-fix actual engine
requests for empty, ASCII whitespace, NBSP and NEL all return 400 in
`validation-v2/results.json`. Nine valid/edge-case text vectors/tokenizations and
full orders remain identical; three repeats are stable. Unit HTTP counters
prove blank inputs do not reach the encoder. Initial500 responses remain in
`validation/results.json`, separate from the successful v2 record.

The scoped closure criteria are met. This does not imply every invalid generic
query DSL request has correct status classification; IART-015 remains deferred.
The issue is separate from the ICC correction, semantic relevance and incomplete
public coverage.
