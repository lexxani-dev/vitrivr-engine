# Public iART request and ranking audit

This audit distinguishes observed public frontend behavior from behavior found
in the original pinned source. The public server does not expose a verified
indexer commit or checkpoint identifier in the inspected frontend bundle.

## Live frontend evidence

`GET https://www.iart.vision/` returns a Vue single-page application. Its observed
application bundle is `/js/app~01e7b97c.91e60434.js` (34,808 bytes), with SHA256
`6820195dfac21959eeb93c2c64dc0d1e95ca6770a170665af564ee6544fc4264`.
The fetched bundle is cached outside Git at
`D:/vitrivr-iart/public-evaluation/api-audit/`.

The deployed bundle explicitly sets `API_LOCATION: "/api"`. It submits
`POST /api/search` with a JSON object containing `params`, and polls that same
endpoint when the response contains a `job_id`. Its request/state shape matches
the original frontend's `api.module.js`; matching frontend behavior does not
prove that the deployed backend or model assets match the pinned revision.

The browser requires committing the text into a query term before search. A
request with an empty `query` is a different search and must not be recorded as
the user's sentence query merely because text was typed into the input.

## Sentence-search request

The bundle's initial anonymous state yields the following complete shape for a
single positive semantic sentence query. Persisted browser settings can differ,
so capture the actual settings and response rather than assuming them.

```json
{
  "params": {
    "lang": "en",
    "query": [{"type": "txt", "positive": true, "value": "a man behind a white piano"}],
    "random": null,
    "filters": {},
    "settings": {
      "weights": {},
      "layout": {
        "itemSize": 0,
        "sortOrder": "asc",
        "sortType": "relevance",
        "viewGrid": false,
        "viewType": "flexible"
      },
      "cluster": {}
    },
    "full_text": [],
    "date_range": [],
    "bookmarks": false,
    "aggregate": [
      "meta.depicts", "meta.genre", "meta.location", "meta.medium",
      "meta.object_type", "meta.institution", "meta.artist_name", "origin.name"
    ]
  }
}
```

A response `{"job_id":"..."}` is polled with
`{"params":{"job_id":"..."}}` until the response contains `entries` and
`aggregations`. The original frontend waits 500 ms between polls. Respect server
errors or rate limits; polling must be bounded rather than retried indefinitely.

In the original backend, query terms with `type="txt"` become semantic
`ImageTextSearchTerm` requests using `clip_embedding_feature`, weight 1. A
positive flag selects the original positive text feature. In contrast,
`full_text` and metadata `filters` become lexical/range query terms. These are
different search mechanisms, not interchangeable ways to submit the sentence.

For a sentence-only request with empty settings, backend defaults are CLIP
weight 1 and one cluster. One cluster causes no actual clustering. UMAP is
enabled only when explicitly selected by `layout.viewType="umap"`.

## Results, IDs, URLs and scores

The original backend emits each search entry with:

- `id`: original public image ID.
- `meta` and `origin`: lists of original metadata records.
- `classifier` and `feature`: annotations, when included by the indexer response.
- `coordinates`, `distance`, `cluster`, `padded`.
- `collection`: ID, name, public flag and user-collection flag.
- `path`: full indexed image URL; `preview`: display preview URL.

`POST /api/get` with `{"params":{"id":"original-id"}}` requests a single
entry. The pinned implementation returns original metadata, annotations and
stored feature vectors as well as image URLs. A CLIP vector, when exposed, has
the shape `feature[].annotations[].feature`; this differs from the indexer's
internal `annotations[].value` structure. A bounded single-entry lookup can
therefore diagnose public stored-vector versus local recomputed-vector
differences without guessing a public checkpoint from its model family name.

The pinned URL helper constructs full media paths as
`media/<id[0:2]>/<id[2:4]>/<id>.jpg`; previews use `<id>_m.jpg`.
Always preserve and resolve returned URLs instead of assuming that the deployed
prefix is identical. Download/index the full returned `path`, not the preview,
for a pixel-faithfulness test. Original backend settings describe a separate
preview resolution and a final resolution used for indexing; the public
original-source URL can be a different image encoding/resolution.

For original feature sorting without UMAP, `FeatureCosineMapping` replaces
`coordinates` with `[cosine_score]` and sorts descending. Thus
`coordinates[0]` is the final cosine score for this specific mode. It must not
be interpreted as a score if UMAP/mapping coordinates are selected. The separate
`distance` field is copied only when an internal entry supplies it; its default
zero is not evidence of identical images or a zero cosine distance.

The frontend `Main.vue` preserves backend array order for the default
`sortType="relevance"`, `sortOrder="asc"`. Title/date modes resort locally;
`sortOrder="desc"` reverses the displayed array. Masonry layout position is not
a reliable substitute for the recorded API rank.

## Original candidate/filter behavior relevant to discrepancies

The pinned `Searcher` merges weighted features, requests candidates from the
indexer with size 500, applies whitelist/collection/text/range constraints while
retrieving records from Elasticsearch, may pad very small result sets, and
finally runs the original cosine mapper for feature sorting. Record `padded`
and collection metadata, rather than silently treating every returned record
as an ordinary unrestricted nearest neighbor.

Pinned `QdrantIndexer.search` uses normalized query vectors, `Distance.COSINE`,
`exact=True` and `hnsw_ef=512`, queries each selected collection, then combines
and sorts candidate scores. When default collections are included, that source
uses five hardcoded collection IDs. **No `score_threshold` argument is supplied
in the pinned Qdrant search call**; do not assert a threshold of zero based on
earlier assumptions.

The pinned backend's `params.ids` handling is defective: anonymous `ids=None`
does not receive the requested IDs, while the other branch assigns the return
value of `list.extend` to `ids`. Do not assume that sending `params.ids`
restricts the public service to a selected local collection. Such behavior
needs direct public evidence; deployed source may differ.

An honest bounded comparison can show three distinct things:

1. The captured public response rank and score for each sampled image, over the
   service's configured default collections and candidate pipeline. This is not
   an assertion that the returned response exhaustively ranks every public image.
2. Public returned order restricted to the shared sampled IDs, explicitly
   labelled a subset of a public response, not a new public subset search.
3. Independent local iART and vitrivr ranks over exactly the downloaded shared
   collection, including control images selected by a predefined rule.

Missing public candidates, collection filters, padding, image preprocessing,
deployed checkpoint/runtime differences and ties must be investigated rather
than manually reordering local results to match the public display.

## Bounded public capture and fixed shared cohort

The successful public metadata capture is retained at
`D:/vitrivr-iart/public-evaluation/captures/20261115_224019_433779/`.
The white-piano request returned 1,000 entries; the independent empty/default
request returned 500. These are observed response sizes, not total collection
sizes. Both complete response bodies, settings, original response ranks and
safe HTTP headers are preserved. The first eight individual lookups succeeded;
the ninth connection timed out. The partial capture and its failure record
were preserved without resubmitting the successful searches.

The initial fixed selection of 16 sentence results and eight default controls
could not supply a rights-cleared image cohort. Before local inference on the
new images, eligibility was amended solely for licensing: take at most the
first 16 distinct explicit Public Domain Mark Rijksmuseum records within the
first 40 sentence results. This yields nine images. Take eight further distinct
explicit Public Domain Mark records within the first 40 results of a separate
empty/default search with the ordinary public provider filter:

```json
{"filters":{"origin.name":[{"name":"rijksmuseum","positive":true}]}}
```

This filtered default response returned 500 entries after four normal polling
requests. The fixed cohort contains 17 images: nine sentence results and eight
controls. Selection did not use local model scores, local/public ranking
agreement or manual visual relevance. The original policy, initial default
capture and partial lookups remain intact. The amendment and full records are
in `rights-sampling-policy.json`, `rights-selected-search-entries.json` and
`rights-selected-entries.json`; `rights-capture-manifest.json` records successful
completion. The amendment used 20 further HTTP requests, including 15 individual
metadata lookups; two successful original lookups were reused. This capture
program downloaded no image bytes.

The new helper `services/iart-public-comparison/capture.py` records request URL,
JSON, UTC time, HTTP status, response hash and selected non-sensitive HTTP
headers. It uses no authentication or cookie jar, bounds metadata response size,
poll duration and individual lookups, and preserves error responses. A resumed
rights amendment reuses successful search and entry captures. Do not rerun the
initial capture merely to refresh already recorded results.

The public top result, `3b1563ceefaf4fc29ebd2ab5f52cdaeb` ("Selbstbildnis am
Klavichord"), has a captured cosine score of `0.31329306960105896`. Its source
rights were not established, so it remains metadata-only. The licensed cohort
starts with public rank 2, `c91f7b6b7d863d31b7de1811ac8867d8` ("Portret van
Aleidus Coenen, componist"), at `0.30991530418395996`. This lawful subset does
not represent all piano results or the complete public collection.

Some captured Wikidata entries reuse the same historical Museu Paulista origin
link despite having different artwork IDs; some Kenom entries likewise share a
source link across different coins. These links are not reliable per-image
rights evidence. The fixed downloadable cohort uses explicit Rijksmuseum
metadata with provider verification in the separate rights audit.

A read-only diagnostic compared eight already exposed public stored CLIP
vectors with a previously saved independent original-runtime text vector for
the exact sentence. Absolute differences from public returned scores ranged
from approximately `3.24e-6` to `8.78e-5`. Several exceed the existing numerical
comparison tolerance. This is evidence of a public/local scoring difference,
not proof of its cause: deployed checkpoint, device precision and runtime remain
unverified. It does not change the original models, tolerances or rankings.
The diagnostic is saved as `public-feature-original-text-diagnostic.json` and
must remain distinct from the existing successful local iART/vitrivr tests.

## Access and rights boundary

The observed `/robots.txt` returns the same HTTP 200 HTML SPA shell as `/`, not
a robots policy. This is absence of a discovered machine-readable policy, not
permission for unrestricted crawling or dataset redistribution. Public API
visibility likewise is not a blanket dataset license. Use a bounded number of
normal search/get requests, capture original source and per-image rights, and
do not enumerate private collections, use authentication bypasses or download a
massive collection. Detailed image rights findings belong in the separate
dataset audit and collection manifest.

## Primary sources

- [Public iART interface](https://www.iart.vision/)
- [Observed deployed application bundle](https://www.iart.vision/js/app~01e7b97c.91e60434.js)
- [Parent repository and exact submodule revisions](https://github.com/TIBHannover/iart/tree/895da77249cddde27ea5d38c1941766d15e8aa4f)
- [Original frontend request/state module](https://github.com/TIBHannover/iart-frontend/blob/4064920bab6501f7ae2d499ecd66f4b13bbd056e/src/store/modules/api.module.js)
- [Original frontend display sorting](https://github.com/TIBHannover/iart-frontend/blob/4064920bab6501f7ae2d499ecd66f4b13bbd056e/src/components/Main.vue)
- [Original backend search translation and response](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/backend/views/search.py)
- [Original entry lookup](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/backend/views/get.py)
- [Original image URL helper](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/backend/utils/urls.py)
- [Original image resolution settings](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/iart/settings.py)
- [Pinned indexer search workflow](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/search.py)
- [Pinned final cosine mapper](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/mapping/feature_cosine.py)
- [Pinned Qdrant candidate search](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/indexer/qdrant_indexer.py)
