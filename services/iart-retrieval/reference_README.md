# Independent original iART semantic retrieval reference

This reference invokes the unmodified original image and text `ClipEmbeddingFeature`
plugins and `FeatureCosineMapping` from indexer revision
`4e918250230594c7c09f26ab96cd664b7a392870`. Genuine RedisAI executes the original
archived graphs in a dedicated container, independent from the implementation
embedding service and vitrivr's PostgreSQL search. No implementation embeddings,
scores or rankings are read by this runner.

## Original workflow audited

The pinned CPU configuration selects `clip_image/clip_image.pt`,
`clip_text/clip_text.pt` and `clip_text/bpe_simple_vocab_16e6.txt.gz` from the
original iART CPU archive. These are semantic retrieval assets, separate from the
Iconclass label-text embedding table used for tagging.

The original code paths are:

1. [`image_text/clip_text.py`](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/image_text/clip_text.py)
   takes the complete query string. Its original tokenizer applies ftfy cleaning,
   two HTML-unescape passes, whitespace cleaning, lowercasing and the original
   byte BPE. It prepends the start token, appends the end token and creates an
   INT64 `[1,77]` input. The original code slices tokens to 77, including the
   possibility of removing the end token for overly long text; this behavior is
   retained rather than corrected. The plugin L2-normalizes the graph output and
   emits a Float32 protobuf feature of type `clip_embedding`.
2. [`feature/clip_image.py`](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/feature/clip_image.py)
   uses the original RGB/channel helper, CPU `min_dim=244`, `max_dim=null`, then
   takes a central 224 x 224 crop. The original resize helper only upscales small
   images. The graph performs its embedded normalization. The plugin then
   L2-normalizes its output and emits the same feature type. Both plugins are
   named `clip_embedding_feature`, version `0.4`.
3. [`search.py`](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/search.py)
   distinguishes lexical `text` terms from semantic `image_text` terms. It
   obtains semantic text features through the text plugin, merges weighted
   features, asks the indexer for candidates, loads the records, and applies
   `FeatureCosineMapping` when feature sorting is requested. One positive query
   with weight 1 preserves its text vector and uses cosine sorting.
4. [`mapping/feature_cosine.py`](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/mapping/feature_cosine.py)
   computes `dot(image,text)/(norm(image)*norm(text))*weight`, matches the plugin
   name, and sorts descending. This reference imports and executes that exact
   mapping class over its own image vectors. No custom score calibration,
   thresholds or tag matching are introduced.
5. [`indexer/qdrant_indexer.py`](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/indexer/qdrant_indexer.py)
   stores normalized vectors with `Distance.COSINE`, normalizes the query again,
   requests `exact=True`, `hnsw_ef=512`, and sorts scores descending. The bounded
   reference considers every collection image and directly runs the original
   final cosine mapper. It does not claim to deploy Qdrant, Elasticsearch or the
   full historical application's collection filtering and candidate/padding
   behavior. Vitrivr can use its existing PostgreSQL cosine-distance retrieval
   for the same basic mathematics without changing Mahdi's indexer.

## Checkpoint compatibility established from original assets

`prepare_assets.py` extracts only the three exact archive members onto D:, checks
their fingerprints and preserves existing files. It writes a separate
`D:/vitrivr-iart/retrieval-assets.json`; the completed tagging inventory is not
changed. All large files and caches remain on D:.

`audit_checkpoint.py` is a read-only architecture/weight inspection using the
existing D: CPU PyTorch installation. Both original image and text graphs contain
**exactly identical 305 named state tensors**: every name, shape, dtype and tensor
SHA256 matches. Architecture shapes establish a CLIP ViT-B/32 pair with 512 output
dimensions, visual patch convolution `[768,3,32,32]`, visual positions `[50,768]`,
text vocabulary `[49408,512]`, context positions `[77,512]`, text projection
`[512,512]` and visual projection `[768,512]`.

The exact checkpoint identity is the original archive and graph fingerprints;
no unverified public training/checkpoint alias is assumed. The audit is saved as
`D:/vitrivr-iart/retrieval-checkpoint-audit.json`. Inspecting graph state with
PyTorch is not the reference's inference path; the reference itself imports no
Python torch or new TorchScript adapter.

## Setup and bounded run

From the repository root:

```powershell
.\scripts\setup-iart-retrieval.ps1
```

This reuses the existing tested RedisAI setup with separate dedicated containers:

| Purpose | Container | Loopback port |
|---|---|---:|
| Implementation embedding service | iart-original-redisai-retrieval | 6381 |
| Independent original reference | iart-original-redisai-retrievalref | 6382 |

Tagging's container/configuration and classifier assets remain unchanged. Docker
storage must already be on D:, and the setup checks that configuration. The
dedicated Redis bulk upload limit is 1 GiB to transport the unchanged 606 MB
graphs. It does not alter model mathematics.

Prepare the shared bounded manifest with the common collection, original JPEG
hashes and the same inference pixel inputs as vitrivr. Its shape is:

```json
{
  "indexer_revision": "4e918250230594c7c09f26ab96cd664b7a392870",
  "images": [{"id":"01", "path":"C:/path/image.jpg", "sha256":"...", "input_path":"D:/path/01.png", "input_sha256":"..."}],
  "queries": ["a man behind a white piano", "a woman holding a child"]
}
```

The included evaluation harness prepares this manifest, runtime configurations
and Java ImageIO PNGs without changing the preserved tagging test:

```powershell
python services/iart-retrieval/evaluate.py --prepare-only `
  --collection services/iart-retrieval/collection.json
```

It prints the newly created `D:/vitrivr-iart/retrieval/runs/<timestamp>` directory.
Use that path for the reference command and later evaluation. Existing completed
runs can be reused without regenerating PNGs or rerunning original encoders.

`input_path` is optional. For controlled comparison it points to a lossless PNG
made from the same Java ImageIO pixels vitrivr sends to its embedding service.
This isolates decoder differences without introducing a new original-plugin
preprocessing transform. The manifest supports at most twelve images; no
50-image evaluation is run implicitly.

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& D:/vitrivr-iart/reference-venv/Scripts/python.exe `
  services/iart-retrieval/reference.py `
  --manifest D:/vitrivr-iart/retrieval/run/manifest.json `
  --output D:/vitrivr-iart/retrieval/run/reference.json `
  --serve-port 5008
```

The runner checks original source/configuration against the pinned source ZIP,
all three asset hashes, and the actual running container's immutable image digest
and loopback binding. It refuses stale preloaded retrieval model keys and refuses
to overwrite an existing result file. For another independent run use a fresh
dedicated container/port and result filename; do not delete a preserved model run
merely to restart the comparison UI.

The JSON result contains original normalized image/text vectors, full query
sentences, original token IDs, original cosine ranks/scores, input/asset hashes
and runtime provenance. It is marked complete only after the bounded run ends.

With `--serve-port 5008`, the original reference remains available for arbitrary
new sentences:

- `GET /health` returns the independent runtime, asset hashes, dimension and count.
- `POST /search` with `{"query":"complete sentence", "limit":12}` returns the
  original text feature, token IDs and original cosine-mapped image ranks/scores.

The live endpoint encodes each complete sentence through the original text plugin
on reference RedisAI 6382. It searches its own original image vectors, not the
implementation service or PostgreSQL output. Calls are serialized around original
plugin execution and saved outputs are not modified by interactive requests.

Once `reference.json` is complete, evaluate the real installed vitrivr pipeline:

```powershell
python services/iart-retrieval/evaluate.py `
  --run D:/vitrivr-iart/retrieval/runs/<timestamp> `
  --reference D:/vitrivr-iart/retrieval/runs/<timestamp>/reference.json
```

Replace `<timestamp>` with the actual printed directory name. This starts an
isolated JVM/schema, ingests only the common collection once, verifies persisted
512-dimensional image vectors, submits all five full-sentence queries through
vitrivr's actual REST query parser and existing CLIP/DenseRetriever, and tests
`limit=3`. It then stops its own JVM, saving vectors, ranks, scores and a report
on D:. The `ingestion-complete.json` marker allows later UI restarts to reuse that
schema without resetting or repeating ingestion. Raw cosine is recovered from
the existing bounded CLIP similarity using `2*score-1`; no Kotlin scoring method
is changed.

## Runtime and licensing limitations

The RedisAI image is the same recorded immutable digest from the earlier
independent comparison, resolving the original mutable CPU image family. Its
2024 binary is not proven to be the authors' exact historical deployment binary,
and it reports the bundled Torch version as `NA`. Python 3.11-compatible package
pins are recorded. `ftfy==5.9` follows the original declared range; the explicitly
pinned newer `regex==2024.11.6` supplies a Python 3.11 wheel. Non-English/Unicode
tokenization parity against a historical Python 3.9 package environment is not
claimed. The original tokenizer implementation and BPE bytes remain unchanged.

Original indexer/model/embedding redistribution permissions remain unresolved.
The earlier [licensing audit](../iart-comparison/LICENSING.md) still applies.
No external source, graph weights, datasets or generated results are committed,
and no push is authorized while that blocker remains open.
