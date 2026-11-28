# Local comparison UI contract

The page at `/` loads `/static/styles.css`, `/static/app.js`, and JSON from
`GET /api/data`. Image URLs are `/images/<URL-encoded id>`.

Expected response:

```json
{
  "run": {
    "reference_runtime": "Original iART / historical RedisAI runtime",
    "implementation_runtime": "vitrivr / original iART TorchScript bridge / PostgreSQL",
    "reference_status": "complete",
    "indexer_revision": "original revision",
    "tolerances": {"atol": 0.000001, "rtol": 0.0001},
    "input_description": "Description of the shared image bytes / decoder contract",
    "asset_description": "Location of the model asset hash inventory",
    "schema": "PostgreSQL schema",
    "notes": ["Runtime, input, licensing or missing-feature limitations"]
  },
  "classifiers": ["IconclassCLIPClassifier", "IconclassLSTMClassifier", "KaggleResnetClassifier", "IMet2020ResnetClassifier", "ImageNetResnetClassifier"],
  "images": [{
    "id": "opaque-local-id",
    "filename": "example.jpg",
    "original": [{"classifier": "IconclassCLIPClassifier", "plugin": "original_name", "version": "0.1", "concepts": [{"label": "complete original label", "type": "concept", "score": 0.123}]}],
    "vitrivr": [{"classifier": "IconclassCLIPClassifier", "plugin": "original_name", "version": "0.1", "concepts": [{"label": "complete original label", "type": "concept", "score": 0.123}]}]
  }]
}
```

Every available side should contain five classifier response entries. Valid
empty predictions use `concepts: []`. Missing independent results use
`original: []`; the UI displays unavailable and does not claim equivalence.
Concept arrays must retain emitted order. Images and outputs are supplied by the
server; the UI contains no hardcoded test image names or model predictions.

Search is client-side literal case-insensitive AND substring matching against
the selected side's labels, concept types, classifier/plugin names, and image
filename. Results on each side use deterministic filename/id ascending order.
They do not claim semantic relevance ranking. A classifier dropdown restricts
the searched prediction fields. Metadata search can still match a filename for
an image with valid empty classifier outputs.

The inspection dialog compares exact label/type pairs. Duplicate labels are
paired to minimize absolute score error, sorting scores with emitted-position
ties; unequal multiplicities select the best ordered subset by dynamic
programming, preferring earlier equal-score occurrences. This avoids treating
swapped duplicate labels as numerical differences. Scores use
`abs(vitrivr-original) <= atol + rtol*abs(original)`.
Original emitted position changes are highlighted separately. Displaying
descending scores does not change the saved outputs or comparison rule. The
display uses full JSON score values without a fixed-decimal rounding step.

Tag/metadata search remains the default mode. The semantic extension below is
optional: the established tagging-only server continues to work and marks
semantic retrieval unavailable when its compatible service is absent. The UI
never falls back to an unmatched CLIP model or substitutes tag results for
semantic results.

## Optional semantic text-to-image mode

`GET /api/semantic/status` advertises the separately configured original CLIP
retrieval pipeline:

```json
{
  "available": true,
  "indexer_revision": "4e918250230594c7c09f26ab96cd664b7a392870",
  "collection_count": 12,
  "embedding_dimension": 512,
  "model_identity": {"description": "Verified matching original image/text encoder assets"},
  "query_examples": ["a man behind a white piano"],
  "notes": ["Collection, runtime, checkpoint and relevance limitations"]
}
```

A 404, unsuccessful status or `available=false` disables only the semantic mode.
Tag search, its eight-image collection, and all five classifier inspection
panels remain available through the original API.

Semantic mode accepts complete sentences. It sends no inference requests while
the user types or switches modes. Search or Enter submits:

```http
POST /api/semantic/search
Content-Type: application/json

{"query":"a man behind a white piano","limit":12}
```

The result contract is:

```json
{
  "query": "a man behind a white piano",
  "measure": "cosine_similarity",
  "collection_count": 12,
  "original": [{"id":"12","filename":"example.png","image_url":"/semantic-images/12","score":0.31,"rank":1}],
  "vitrivr": [{"id":"12","filename":"example.png","image_url":"/semantic-images/12","score":0.31000001,"rank":1,"normalized_score":0.655000005}],
  "comparison": {"same_order":true,"max_score_delta":0.00000001,"tolerance_pass":true},
  "notes": ["Optional query-specific limitations"]
}
```

The numbers and filename above illustrate the schema; they are not fixed model
predictions. Each side's response order and rank are displayed as returned by
the server. Higher cosine similarity ranks first. The optional engine
`normalized_score` is identified separately in the inspector and does not
replace the displayed cosine score.

Semantic cards use only the returned image records and scores. Clicking a card
opens a separate image/rank/cosine inspector; the tagging classifier dialog is
unchanged. Search errors are shown explicitly without a lexical-search fallback.
Each mode retains its own query text.

The semantic collection can be larger than the preserved tagging collection.
Its sources and SHA256 hashes are declared in
`services/iart-retrieval/collection.json`. Descriptions in that manifest are
inspection metadata and must never become encoder input or a ranking rule.
Any missing scene needed to assess a query is a documented collection limitation;
a related object image must not be presented as proof that the complete scene
is present.
