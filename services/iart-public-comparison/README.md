# Actual public iART comparison

This local extension preserves the completed tagging and twelve-image M1 demo.
It compares a captured anonymous public iART sentence search with an independent
original RedisAI reference and vitrivr over a bounded, rights-qualified subset
of the actual public images. It does not claim full public-collection equivalence.

The original indexer revision remains
`4e918250230594c7c09f26ab96cd664b7a392870`. Original models, tokenizer,
preprocessing, scoring and fixed numerical tolerances are unchanged. The new
reference wrapper invokes the preserved original single-image indexing path;
vitrivr uses its existing CLIP extractor, REST analyser and PostgreSQL cosine
retrieval. No tagging, clustering or image-to-image implementation is modified.

## Evaluation evidence

The recorded capture is on D: at
`D:/vitrivr-iart/public-evaluation/captures/20261115_224019_433779`.
The new isolated run is
`D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203`.
Neither generated evidence nor images/model weights belong in Git.

Selection was fixed before local inference: take up to sixteen explicitly
licensed Rijksmuseum entries within the first forty white-piano results (nine
eligible), then the first eight distinct licensed entries from an ordinary
Rijksmuseum-filtered empty query. The filter was a rights-driven amendment;
the initial unfiltered controls and excluded records remain recorded. No
selection uses local scores or observed ranking agreement. This introduces a
provider and rights bias, and includes unrelated or weakly related public results.

All seventeen museum object pages independently report Public Domain Mark 1.0.
The exact iART cached full-size JPEG is preserved, hashed and used by both local
systems; independent museum previews are used only to inspect visual identity.
Those previews never enter inference. Unknown-rights public images remain
metadata-only with source links in the UI.

## Running the preserved comparison

Prerequisites are the previously installed original assets/reference virtual
environment on D:, the original embedding service on 5007, PostgreSQL,
the existing built vitrivr distribution, and the independent original RedisAI
reference on 6382 with its original twelve-image HTTP server on 5008. The first
attempt to load a third copy in fresh container `iart-original-redisai-publicref`
on 6383 ran out of memory. Its failure logs and container state are preserved.
No model or inference parameter was changed to work around this limit.

The new wrapper can explicitly reuse the verified original reference runtime:
it checks the live server against the saved completed reference proof, actual
container/image/Redis run identities, source archive, asset hashes and CPU/TORCH
model metadata. Unmodified original plugins then use their existing registered
model path. The new process computes its own seventeen-image vectors and
rankings; it consumes no implementation service or saved implementation vectors.
The implementation remains a separate RedisAI instance on 6381. The successful
twelve-image reference and its image collection remain intact. Loaded model
blobs are not exported and rehashed; continuity with the verified original
runtime is recorded explicitly.

Use PowerShell variables for the existing artifacts:

```powershell
$python = 'D:/vitrivr-iart/reference-venv/Scripts/python.exe'
$capture = 'D:/vitrivr-iart/public-evaluation/captures/20261115_224019_433779'
$run = 'D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203'
& $python -B services/iart-public-comparison/reference.py --manifest "$run/manifest.json" --output "$run/reference.json" --serve-port 5009 --port 6382 --container iart-original-redisai-retrievalref --reuse-reference-url http://127.0.0.1:5008
```

The reference refuses to overwrite an existing output. Without explicit verified
reuse it still requires fresh model keys; the preserved twelve-image validator
is unchanged. Reuse the running server rather than rerunning a completed
reference. To restart after shutdown, preserve the completed evidence and use a
new output file; do not delete completed reports merely to bypass these guards.

After reference completion:

```powershell
& $python -B services/iart-public-comparison/evaluate.py --run $run
& $python -B services/iart-public-comparison/diagnose.py --run $run --capture $capture
& $python -B services/iart-public-comparison/server.py --run $run --capture $capture
```

The comparison page is `http://127.0.0.1:5091`. The preserved tagging/M1 demo
remains at `http://127.0.0.1:5090`. Enter a complete sentence to submit a normal
anonymous public search and query both local systems. The local image subset
stays fixed; searches never download or add images automatically. Public
timeouts are reported without substituting another query's response.

## Interpretation

- Public rank means the position in the captured service-returned candidate
  array, not an exhaustive rank of every public image.
- Only independent local iART versus vitrivr is a same-collection numerical
  equivalence test. Float32 vectors, raw cosine scores and complete order are
  checked using absolute `1e-6` plus relative `1e-4` tolerance.
- The public deployed checkpoint, numerical runtime and original indexed image
  rendition are not verified. Its stored vectors and returned scores are
  compared as observations, without modifying the models or loosening tolerance.
- The pinned full workflow includes Qdrant candidate generation, Elasticsearch
  filters, default collections and possible padding/layout/cluster mappings.
  Local exhaustive subset cosine search reproduces the final original mapper;
  it does not deploy that complete public stack. See the API audit.
- This is semantic embedding retrieval. Tag/metadata full-text search remains
  separately available in the preserved demo.

Consult `docs/iart-public-api-audit.md`, `docs/iart-public-data-access.md` and
the generated `public-report.md` for access evidence and measured differences.
Image Public Domain status does not resolve original code/model redistribution
permissions. No push or redistribution is authorized by this evaluation.
