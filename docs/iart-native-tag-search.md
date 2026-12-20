# Native iART tag TEXT search (Issue 14)

Author: Vajihe Ansari. Documentation version: 1.0.0.

This path searches the existing PostgreSQL `iarttags` labels through the engine query API. It does not call a model. Semantic sentence-to-image search remains a separate query against `iartclip`; the team's `clip` field retains its own checkpoint and configuration.

## Request

The schema must contain a persisted field using `IartClassification` / `IartLabelDescriptor` and the PostgreSQL backend. Existing iART tagging schema configurations can be reused. No new extraction or model service is required to search retained tags.

```http
POST /api/{schema}/query
Content-Type: application/json
```

```json
{
  "inputs": {"text": {"type": "TEXT", "data": "abstract"}},
  "operations": {
    "search": {
      "field": "iarttags",
      "inputs": {"q": "text"},
      "parameters": {"limit": "5", "classifier": "KaggleResnetClassifier"}
    }
  },
  "output": "search"
}
```

`iarttags.label` is an equivalent field alias. Replace `iarttags` if the field has another configured name. Operation parameters belong to the operation alias (`search` above). Omit `classifier` to search all classifiers. Parameter values are strings.

Canonical classifier filters are:

- `IconclassCLIPClassifier`
- `IconclassLSTMClassifier`
- `KaggleResnetClassifier`
- `IMet2020ResnetClassifier`
- `ImageNetResnetClassifier`

PowerShell, with an already running engine configured for the retained evaluation schema:

```powershell
$uri = 'http://127.0.0.1:57256/api/iart_test_issue23_e2e_20261219_live01/query'
$body = @{
    inputs = @{ text = @{ type = 'TEXT'; data = 'abstract' } }
    operations = @{ search = @{
        field = 'iarttags'
        inputs = @{ q = 'text' }
        parameters = @{ limit = '5'; classifier = 'KaggleResnetClassifier' }
    } }
    output = 'search'
} | ConvertTo-Json -Depth 8
$result = Invoke-RestMethod -Method Post -Uri $uri -ContentType 'application/json' -Body $body
$result.retrievables | ForEach-Object {
    $imageId = $_.id
    $_.tagMatches | ForEach-Object {
        [pscustomobject]@{
            image = $imageId; descriptor = $_.id; field = $_.field
            label = $_.values.label; confidence = $_.values.confidence
            classifier = $_.values.classifier; position = $_.values.position
        }
    }
}
```

## Matching and response contract

- Case-insensitive, literal contiguous substring of the stored **label** only, using PostgreSQL `lower` and `strpos`. `abstract`, `ABSTRACT` and `strac` match; `%`, `_`, quotes and backslashes have no wildcard or query-language meaning. This is not stemming, word/token AND, metadata/filename search or semantic similarity.
- Leading/trailing whitespace is trimmed. Empty/blank, NUL-containing and oversized text is rejected. Maximum length is 4096 Kotlin string code units after trimming; case folding follows the PostgreSQL database locale.
- Optional canonical classifier filter applies to the **same matching tag row**, not another tag on the same image.
- `limit` counts distinct image IDs, not matching tags. Default is 100; field parameter `tagSearchLimit` can override it, and query parameter `limit` overrides that. Allowed range: 1–1000.
- Images appear once, ordered by ascending PostgreSQL UUID. This predicate search has no relevance ranking: `score` is 0.0. Original classifier confidence is in `tagMatches[].values.confidence`.
- Every matching persisted tag for the selected images is returned in `tagMatches`, including descriptor ID, field, original label, confidence, classifier, plugin, version, concept_type, source_revision and original position. Nonmatching tags are not included.
- `tagMatches` is ordered by field, classifier (Kotlin string order), original position, descriptor UUID string. It does not reorder predictions by confidence. SQL locale collation may order classifier names differently; comparisons must use descriptor IDs and the documented response ordering.
- The existing flat `descriptors` property remains for compatibility. It cannot represent multiple matching tags losslessly; use `tagMatches` for iART tag inspection. Non-iART results omit the added property.
- A valid no-match query returns HTTP 200 with an empty `retrievables` array. Invalid tag inputs, classifier names, limits or attribute suffixes return HTTP 400. Unrelated internal error behavior remains unchanged.

## Verification and reproduction

The retained Issue23 schema contains 50 images and 2494 tags. The completed independent 250/250 model agreement evidence remains separate from this database-search validation; no model was rerun for Issue14.

Live query checks (2026-12-20): 43/43 passed against independent SELECT-only SQL. `abstract`, `ABSTRACT` and `strac` each returned 33 images /160 matching tags; `abstract` with Kaggle filter returned 23 images /27 tags; `limit=5` returned five distinct images /30 matching tags. All five classifier filters had a positive control. All returned tag IDs, values and confidence scores matched stored rows; maximum numeric difference was zero. All four existing table counts/fingerprints remained identical.

Local evidence (kept outside Git, including private configuration):

```text
D:/vitrivr-iart/tag-evaluation/2026-12-20/task14-native-search/
  verify_native_search.py
  live-verification.json
  case-*.json
  database-before.json
  database-after.json
  oracle-correction.md
```

The first verifier run assumed database classifier collation equalled DTO string ordering. Its five reported order discrepancies were verified by ID to contain identical values; the corrected verifier compares tag values by ID and emitted order separately. Both runs are preserved. No production changes were made to force agreement.

Server startup is not strictly SQL-read-only: the existing connection performs idempotent extension/schema DDL. Verification confirmed the objects existed beforehand, used query endpoints only, and checked all table fingerprints afterward. The private query-only configuration omits extraction pipeline definitions; the original schema configuration is preserved. The temporary server was stopped after testing; PostgreSQL was left running.

Focused unit/API tests use controlled model/reader fixtures where stated. They validate routing, serialization and error handling, not fresh encoder numerical equivalence. Full live semantic inference, clustering and ingestion were not repeated for this tag-search change. Existing successful evidence is retained. The change does not add a migration or a specialized substring index; query performance on substantially larger datasets and pagination are not yet evaluated.

For PostgreSQL regression tests set `IART_TAG_PG_CONFIG` to an existing private schema config. `IartTagTextQueryIntegrationTest` creates and drops only its owned random `iart_tag_test_...` schema. Do not run generic database fixture suites against retained evaluation data: some use a fixed schema and initialize/deinitialize it.
