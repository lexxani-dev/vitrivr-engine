# iART upstream, history, caching and retrieval investigation

Investigation date: November 16, 2026. This document supplements the consolidated
investigation report. It records source evidence, not a claim about the private
configuration or historical state of the public iART deployment. No production
code, models, datasets, Git history or existing evaluation output was changed by
this audit.

## Exact upstream baseline

The official parent repository's Git tree contains these **gitlinks**, verified
through the GitHub API rather than inferred from submodule branch names:

| Component | Exact revision | Latest default-branch commit observed in this audit |
|---|---|---|
| iART parent | `895da77249cddde27ea5d38c1941766d15e8aa4f` | Same; March 20, 2025 |
| Indexer | `4e918250230594c7c09f26ab96cd664b7a392870` | Same; March 20, 2025 |
| Backend | `b89b05b6db469eb1a6c6630478d2a939d83e4600` | Same; October 18, 2023 |
| Frontend | `4064920bab6501f7ae2d499ecd66f4b13bbd056e` | Same; March 20, 2025 |

The parent's `.gitmodules` points all three components to the official
TIBHannover repositories. The local indexer checkout was compared against the
previously preserved pinned source archive: **71 Python/configuration/Docker/
dependency-declaration files match**, after normalizing line endings. This
includes both CPU/GPU configurations and the source used by the current
reference. The existing reference proof independently records 68 Python/config
checks. The backend and frontend are used as source/request references, not
deployed locally as a full original application stack.

Primary evidence: [parent Git tree](https://api.github.com/repos/TIBHannover/iart/git/trees/895da77249cddde27ea5d38c1941766d15e8aa4f?recursive=1),
[gitmodules](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/.gitmodules),
[indexer](https://github.com/TIBHannover/iart-indexer/tree/4e918250230594c7c09f26ab96cd664b7a392870),
[backend](https://github.com/TIBHannover/iart-backend/tree/b89b05b6db469eb1a6c6630478d2a939d83e4600),
[frontend](https://github.com/TIBHannover/iart-frontend/tree/4064920bab6501f7ae2d499ecd66f4b13bbd056e).

These current repository heads do **not** identify the public server's deployed
commit, model hashes or ingestion date. Matching frontend behavior is
insufficient to establish deployment provenance.

## Installation, containers and dependency limits

The parent's CPU installer links the official `models_cpu.tar.gz`; the GPU
installer links `models_gpu.tar.gz`. Both subsequently download a separate
Faiss index archive. No archive checksum is supplied in those scripts. Download
URLs identify official distribution endpoints, not immutable model versions.

Both pinned CLIP image configurations specify `max_dim=null`, `min_dim=244`,
`multicrop=true`, model key `clip_image` and the same relative `.pt` path. Both
text configurations use `clip_text` plus the same BPE path. Their relevant
configuration difference is `model_device=cpu` versus `gpu`; matching paths do
not prove matching archived graph contents. The image plugin does not implement
a `multicrop` branch despite the configuration flag.

| Dependency/deployment item | Pinned upstream declaration | Existing local original-reference proof |
|---|---|---|
| Python | `python:3.9`; Poetry `3.9.*` | 3.11.9 |
| RedisAI client / ml2rt | `^1.0.1` / `^0.2.0` | 1.0.1 / 0.2.0 |
| imageio | `^2.9.0` | 2.31.6 |
| Pillow | No explicit exact pin | 9.5.0 |
| NumPy | No explicit exact pin | 1.26.4 |
| ftfy / regex | `^5.9` / `^2021.3.17` | 5.9 / 2024.11.6 |
| CPU RedisAI image | `redislabs/redisai:edge-cpu-bionic` | Verified digest ending `...79653232b`, image created April 5, 2024 |
| GPU RedisAI image | `redislabs/redisai:1.2.7-gpu-bionic` | Not a claim of local GPU execution |
| Qdrant server / client | v1.1.2 / 1.1.1 | Original full application stack not deployed for the subset test |
| Elasticsearch | 7.9.1 | Vitrivr persists/retrieves through existing PostgreSQL instead |

The complete CPU RedisAI digest is
`sha256:91bdcdaba683ecb3de6e481fde735fa93670679a5cdcdad518ebd4b79653232b`.
The running server reports Redis 6.2.7 and RedisAI `999999`. This is a genuine
RedisAI runtime with recorded provenance; the mutable original CPU tag does not
prove identity to a binary used for the original public embeddings.

The indexer Dockerfile resolves dependencies through Poetry 1.3.0 without a
committed lockfile in the inspected checkout. Backend Docker installation uses
many unpinned packages atop Ubuntu 22.04. Frontend declares Vue `^2.6.11`,
Vuetify 2.4.4 and Axios `^0.21.1`; its pinned revision adds `package-lock.json`.
These details limit claims of exact historical package/runtime equivalence.

Primary evidence: [CPU installer](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/install.sh),
[GPU installer](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/install.gpu.sh),
[CPU Compose](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/docker-compose.yml),
[GPU Compose](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/docker-compose.gpu.yml),
[indexer dependency declarations](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/pyproject.toml),
[backend Dockerfile](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/Dockerfile).

## Confirmed historical preprocessing change

The strongest relevant source-history finding is a behavior change that did not
change the CLIP plugin version:

| Event | Revision/date | Observed change |
|---|---|---|
| Version for normalized image embeddings | `0348b20db1ef761e3cb162a746e98e05e8a46f31`, April 6, 2021 | Image plugin 0.1 to 0.2 |
| CLIP normalization update | `3c02eae38cbb...`, June 23, 2021 | Adds L2 normalization; full SHA in captured history |
| Image/text version bump | `0c05e7028dc8a9f2c76ca5af888943743cb3f4a3`, June 23, 2021 | Image 0.3 to 0.4; text 0.1 to 0.4 |
| Version representation | `90a26f577a30faa92e1b59ac658346a21e63247e`, June 28, 2021 | Numeric 0.4 becomes string `"0.4"` |
| ROI support | `b23af88c3d0c75a3f0c0a0d3d88ceffa282d6070`, September 25, 2021 | Optional normalized ROI coordinates applied before feature extraction |
| Resize change | `6369092a0de70c1e9e0b2f635031070664d7c776`, October 5, 2021 | Short-side scaling changes from `min(1, ratio)` to `max(1, ratio)`; image plugin remains 0.4 |
| Utility module split | `f9b1a9710c3d581e677b0ab984674194d8dcdc76`, November 19, 2021 | Utilities move from `utils.py` into a package |
| Multilingual text switch | `04c6d04e0d66658ed2852f6c4e974f87cc716ff0`, November 22, 2022 | Original text plugin becomes `OldClipEmbeddingFeature`; default configuration points to multilingual graph |
| Original text plugin restored | `67239edef2e30a34952a07b2bea92dbdfe591e29`, December 12, 2022 | Original export restored; multilingual class gets its own name |
| Qdrant changes | `6072d0ce428d05e09f7b7cbeeac98a3b5c6380b6`, May 7, 2023 | Qdrant work; token array dtype changes from deprecated `np.long` to `np.int64` |

Before the October change, large images were downscaled toward the configured
short side before center cropping. Afterward, large images remain full-sized,
so the same crop captures a much smaller part of the picture. Images smaller
than the requested short side behave oppositely. Changing 244 to 224 alone has
no resize effect for images already larger than both values under the pinned
`max(1, ...)` implementation.

The exact before/after configurations and dependency files are identical in
the captured October commits. Both image plugins retain version 0.4. This makes
historically different embeddings with the same version **possible**. It does
not, by itself, establish which preprocessing generated the public vectors.
The isolated historical-resize numerical experiments belong in the consolidated
report; their findings must not silently replace the production algorithm.

The utility calls Pillow resize without an explicit interpolation argument.
Pillow 8.3.2 source and the locally used Pillow 9.5.0 source both default RGB
resize to BICUBIC. This verifies the default selection, not equality of every
resampler implementation or the unknown historical/public installed version.
Neither upstream dependency declaration identifies an exact historical Pillow
installation. The original helper has no explicit EXIF transpose. ROI slicing
is a separate **image-query** path: `utils/image.py:image_from_proto` applies
normalized ROI coordinates only when both dimensions are positive. Backend
`views/search.py` transfers an `idx` term's ROI and sends its upload/media JPEG
for recomputation; without ROI, an indexed ID can reuse stored features.
`search.py` calls `image_from_proto` only for an uncached image-feature query.
Ordinary indexing instead transfers `image_data` bytes through `server.py` and
decodes/normalizes them in `jobs/indexing.py`, without this query-ROI helper.
There is no evidence of universal ROI processing at public ingestion. Plain
sentence search does not request an image ROI.

Primary evidence: [October resize commit](https://github.com/TIBHannover/iart-indexer/commit/6369092a0de70c1e9e0b2f635031070664d7c776),
[exact earlier helper](https://github.com/TIBHannover/iart-indexer/blob/b23af88c3d0c75a3f0c0a0d3d88ceffa282d6070/src/iart_indexer/utils.py),
[current helper](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/utils/image.py),
[Pillow 8.3.2](https://github.com/python-pillow/Pillow/blob/8.3.2/src/PIL/Image.py),
[Pillow 9.5.0](https://github.com/python-pillow/Pillow/blob/9.5.0/src/PIL/Image.py).

## Historical feature and model caching

There are three separate confirmed cache mechanisms:

1. **Stored feature cache.** `Cache` stores feature vectors under
   plugin/type/version names with image-ID lookup tables. The feature manager
   skips computation when the same plugin has a cached version greater than or
   equal to the current version. Indexing copies retained cached vectors into
   the Elasticsearch document. Source bytes, model SHA, preprocessing/config
   hash and dependency versions are not part of that invalidation rule. The
   unchanged version across the October resize change can therefore preserve
   older preprocessing results when this cache is present.
2. **RedisAI registered models.** The image and text plugins scan registered
   model names and skip registration when their configured key exists. They do
   not compare loaded graph bytes with the model file. A RedisAI server that
   remains running can retain an earlier loaded graph even after files change.
   The Compose declaration does not explicitly mount RedisAI persistence data;
   container recreation/persistence semantics and the public server's actual
   operating procedure are not established by this source inspection.
3. **Backend search-response cache.** The backend hashes the serialized gRPC
   request and caches the returned search response in memcached. The pinned
   setting is a 24-hour TTL. The key has no explicit model/index epoch or stored
   feature checksum, so an unchanged request may reuse an earlier result during
   that period. This cannot alone explain every stored image-vector difference.

These are mechanisms and hypotheses about possible stale provenance, **not
evidence that the public server used stale weights or failed to reindex**.
The local reference reuse path explicitly verifies runtime continuity and asset
provenance; it does not rely only on an unverified matching key name.

Public metadata does not resolve the question. The pinned API conversion
`feature_from_proto` emits plugin name, type and vector values but omits the
plugin version. Captured public feature records likewise do not expose model
checksums, configuration hashes or embedding creation timestamps. Artwork
creation dates are not embedding ingestion dates. Even a visible version 0.4
would not distinguish the two historical resize behaviors.

Primary evidence: [feature manager](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/feature_plugin.py),
[feature cache](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/cache.py),
[indexing cache reuse](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/jobs/indexing.py),
[CLIP registration](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/feature/clip_image.py),
[API feature conversion](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/utils/proto.py),
[backend cache/settings](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/iart/settings.py).

## Faiss, Qdrant and ranking are separate from embedding generation

The 2021 publication and legacy parent README describe a Faiss-era deployment.
The pinned 2025 parent Compose starts Qdrant v1.1.2, and both CPU/GPU indexer
configurations select `QDrantIndexer`. The installation scripts still fetch
a Faiss archive and the README retains `faiss_train`/`faiss_indexing` commands.
These are inconsistent historical instructions, not proof that the public
server currently uses Faiss or Qdrant.

The retained Faiss implementation normalizes training, indexed and query
vectors, builds an IVF index with an `IndexFlatIP` quantizer and requests up to
1,000 candidates. Its IVF constructor does not explicitly pass a metric;
`index_type="cos"` should not be treated as proof of an explicit inner-product
metric assignment at every stage. Candidate approximation, trained index
contents and default/private collections can affect which IDs survive. Final
cosine reranking is a separate step.

The pinned Qdrant implementation:

- Stores named vectors with cosine distance and explicitly L2-normalizes both
  image vectors and queries. Collection setup enables INT8 scalar quantization.
- Uses `exact=True`, `hnsw_ef=512` and the caller's result size, without a supplied
  `score_threshold`. It queries each selected collection and feature, combines
  returned IDs and sorts by candidate score.
- Replaces requested collection IDs with five fixed defaults when
  `include_default_collection` is true. The candidate stage does not use the
  feature weight field for a weighted fusion of its own scores.

The searcher asks the candidate indexer for size 500, then applies Elasticsearch
whitelist/text/range restrictions and optional padding. It merges signed feature
vectors within each plugin/type using the average of weighted vectors and an
average absolute weight. `FeatureCosineMapping` computes the final weighted
sum of cosine similarities against stored features and sorts descending.
Thus candidate/index differences can change membership and order, while they
cannot cause two already compared image embedding arrays to become different.

For the actual anonymous sentence request, frontend defaults are empty weights,
relevance/ascending layout and no active cluster/mapping. The backend constructs
the text term using original CLIP with weight 1; its default cluster count of
one does not trigger clustering. Full-text/metadata constraints are distinct
from text-embedding queries. Relevance/ascending preserves the backend array;
title/date and descending display settings can change the visible order.
Positive and negative text/image terms multiply their feature weights by +1
and -1 respectively before feature merging. Image terms can select feature
weights; a simple positive sentence uses the single CLIP text feature with
weight +1, rather than a hidden combination of classifier scores. Optional ROI,
clustering and alternate layout settings must not be assumed for that request.

The pinned backend's `params.ids` path is defective (`list.extend` return value
is assigned, while anonymous `ids=None` is not populated). A public search over
an exact supplied subset cannot be assumed. The existing local comparison uses
an explicitly identical subset only for independent original versus vitrivr;
public returned-array positions have a different collection/candidate scope.

Primary evidence: [publication](https://arxiv.org/abs/2108.01542),
[Qdrant candidate implementation](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/indexer/qdrant_indexer.py),
[Faiss implementation](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/indexer/faiss_indexer.py),
[searcher](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/search.py),
[final cosine mapper](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/mapping/feature_cosine.py),
[backend query translation](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/backend/views/search.py),
[frontend defaults](https://github.com/TIBHannover/iart-frontend/blob/4064920bab6501f7ae2d499ecd66f4b13bbd056e/src/store/modules/api.module.js).

## Reproducibility and remaining evidence

A separate fifty-image diagnostic found a **confirmed local decoding cause**:
27 source files have embedded ICC profiles, and ten yield different pixels in
the native imageio/Pillow path versus vitrivr's Java JPEG/PNG path. Losslessly
removing only ICC_PROFILE APP2 metadata from separate copies restores exact
native/Java pixels and model crops for all ten. Encoded JPEG scan tails and all
other bytes are preserved. Nine cases change embeddings; the tenth has no
pixel difference within the selected model crop. An identical-pixel original
reference using existing Java PNGs matches all fifty persisted vectors at
Float32 and all five actual engine rankings; maximum cosine score error across
250 comparisons is `7.876453930744098e-8`. The natural 41/50 pass, 9/50 failure
result remains intact, and production decoding is unchanged. This confirmed
local color-profile effect is separate from the seventeen public-image mismatch,
whose native JPEG and Java PNG pixels were already identical.

Exact evidence and representative crops/tensors are under
`D:/vitrivr-iart/investigation-20261116/decoder50/20261116_203658_187686/`;
the isolated script is `scripts/iart-investigation/decoder50.py`.

Machine-readable source findings and the downloaded official source/history
receipts are under `D:/vitrivr-iart/investigation-20261116/upstream/`. They record
URLs, UTC acquisition time, HTTP status and SHA256, exact before/after helper
files and bounded commit-history pages. The historical helper before the resize
change has SHA256 `c55f0e03f8cabe2a4e9a4ec7f63b6787824d93f1e35df3d30c1ab251b42e0c07`;
the after helper has SHA256
`98aeb9d8a286ef0e073ac16730ae9a315de81c0c1fa506cf561cc136aa56ec5f`.
Their configurations share SHA256
`97b73604a1f5f404e0ede9a45afb7f7bcfd10a72be0074846dd521d033dab035`.

Public operator evidence would still be needed to prove a historical root
cause: indexed input tensor hashes/renditions, graph checksums, plugin source
commit, dependency/runtime versions, cache/reindex dates and actual query
index/collection configuration. Near agreement in an isolated historical
experiment is valuable causal evidence about the local algorithm; it is not
an authenticated deployment record.
