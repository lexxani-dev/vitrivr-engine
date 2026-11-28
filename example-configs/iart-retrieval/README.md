# Original iART semantic text-to-image retrieval

These isolated examples belong to the basic M1 retrieval milestone, due
December 1, 2026. They reuse vitrivr's existing `CLIP` analyser, image extractor,
512-dimensional `FloatVectorDescriptor`, `DenseRetriever`, PostgreSQL vector
storage and `/api/{schema}/query` endpoint. The completed iART tagging schema
and classifier methods are separate and unchanged.

The `iartclip` field points at the dedicated original-iART encoder service on
`http://127.0.0.1:5007`. It must expose the existing legacy contracts
`POST /extract/clip_image` and `POST /extract/clip_text`, with form field `data`,
returning a bare JSON array of 512 Float32 values. The service must use the
matching original image graph, text graph and BPE from the pinned iART archive;
the generic FES `open_clip_vit_b32` identifier is not sufficient provenance.

## Image indexing

`ingestion.json` reads the prepared local collection under
`D:/vitrivr-iart/retrieval/images`, decodes each image, persists the retrievable
and file metadata, then stores one original CLIP image descriptor per image.
Prepare and inspect the bounded collection before running this general example.
The automated retrieval harness can override the path and schema in generated
configuration on D: without modifying this template. It must use exactly the
same collection in the independent original reference and vitrivr comparison.

The example uses schema `iart_retrieval`, PostgreSQL's existing local demo
credentials and an engine API on port 7071. Runtime tests may select a free port
and a fresh schema to preserve existing data. Do not reset an existing schema.
The original tagging PostgreSQL schema and comparison demo remain independent.

The `indexes: []` setting intentionally uses exact cosine-distance ordering for
the small validation collection. No approximate-neighbor or clustering tuning
is required for M1. PostgreSQL's existing vector reader supports cosine through
the `<=>` operator. The legacy `CLIP` analyser requests `Distance.COSINE` with
ascending distance when a text descriptor is queried.

## Full-sentence queries

Send `query.json` as JSON to `POST /api/iart_retrieval/query`. The `TEXT` input
passes the entire sentence to the original text encoder. It is not split into
tag keywords and does not query existing classifier labels. The example
sentence is `a man behind a white piano`; replace its `data` value with another
natural-language query.

The operation name is `iartclip`, matching the field name, so the existing
context lookup applies the `limit` parameter correctly. Its example limit is
ten. No changes to shared query parsing are needed.

The existing `TextContent.toDataUrl()` transport uses
`data:text/plain;charset=utf-8,<base64-encoded-UTF8>` without a `;base64` marker.
The original-encoder service recognizes this existing contract explicitly.
This transport detail must not alter sentence contents or add a prompt.

## Scores and ranking

Both modalities use the original matching embedding space and L2 normalization.
PostgreSQL ranks by ascending cosine distance `d = 1 - cosine_similarity`.
The unchanged existing `CLIP` retriever exposes its normalized result score as:

```text
vitrivr API score = (2 - d) / 2 = (1 + cosine_similarity) / 2
raw cosine similarity = 2 * vitrivr API score - 1
```

The UI and test report label these values explicitly. This monotonic score
mapping preserves ranking; the raw API score must not be compared directly
against original iART's cosine score. No shared correspondence or retrieval
implementation is modified just to change score display.

The tag/metadata search mode remains lexical and separate. It must not silently
substitute tag matches when semantic retrieval is unavailable. The original
classifier confidence values are unrelated to CLIP retrieval scores.

## Coordination and preservation

The integration contract is documented in
[the coordination note](../../docs/iart-retrieval-coordination.md). The new
`iartclip` field does not overwrite Mahdi's existing `clip` vectors, clustering
assignments or image-to-image retrieval. Equal vector dimensionality alone does
not make different checkpoints compatible.

Original assets and runtime caches stay on D:. No models, image datasets or
generated outputs enter Git. Licensing permissions for the pinned indexer and
archive remain unresolved; no push is authorized. This milestone establishes
the basic sentence-to-vector-to-image path and does not add clustering,
advanced visualizations or alternative embedding models.

The isolated retrieval example uses API port 7073; the team Docker API retains port 7071.
