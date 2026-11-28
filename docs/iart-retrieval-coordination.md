# M1 semantic retrieval integration contract

Scope: basic original-iART text-to-image retrieval, due December 1, 2026.
This note records the technical boundary for integration with Mahdi's image
retrieval work. It does not claim an external review or approval from Mahdi.

| Concern | Contract |
|---|---|
| Descriptor | Existing `FloatVectorDescriptor`, 512 Float32 components, one image descriptor per retrievable |
| Field and schema | New `iartclip` field in isolated `iart_retrieval` / generated test schema; existing `clip` field untouched |
| Models | Original archive pair `clip_image/clip_image.pt` and `clip_text/clip_text.pt`, with original BPE; record exact asset hashes |
| Identity | Match checkpoint assets, tokenizer, preprocessing, normalization and source revision; dimension 512 alone is not sufficient |
| Metric | Cosine distance for PostgreSQL search; L2-normalized original embeddings; descending raw cosine in the comparison |
| Existing API score | `(1 + cosine) / 2`; convert to raw cosine for original-iART comparison without changing shared retriever code |
| Encoder service | Dedicated loopback port 5007 implementing existing `/extract/clip_image` and `/extract/clip_text` contracts |
| Index strategy | Exact vector scan for the bounded M1 collection; no ANN, clustering or index tuning |
| Retrieval input | Complete natural-language sentence as `TEXT`; preserve original tokenizer behavior and context limit |

Mahdi's `CLIPKMeansClusterer` was found at commit `b58f10bb` on
`origin/codex/clip-clustering`. It consumes `FloatVectorDescriptor` objects,
requires one retrievable per descriptor and consistent dimensions, and performs
cosine/spherical k-means. That commit is not an ancestor of the current
`team/image` checkout, and its file is not present here. Do not merge, duplicate
or rewrite it as part of text retrieval.

The existing legacy `CLIP` analyser already supports both text and image
embedding requests and cosine retrieval. Reuse it against the dedicated
original-asset service instead of editing that analyser or changing Mahdi's
image retrieval checkpoint. A future deliberate shared-embedding migration
would require reindexing affected image vectors and reviewing that contract
together; mixing fields across checkpoints is not a safe shortcut.

The FES `DenseEmbedding` implementation is another available path, but it uses
asynchronous job APIs and defaults to Euclidean distance. It is unnecessary for
this minimal integration when the existing legacy CLIP path already supports
the required synchronous service contract. No general FES refactor is needed.

The current PostgreSQL NNS configuration has an unrelated parameter forwarding
issue: `AbstractDescriptorTable.initializeIndexes()` retains `type` and
`distance` as index `WITH` options. Exact vector search avoids that path for the
small M1 validation set. This note records the finding without changing shared
database code or adding an unrelated index repair.

Completed tagging classifiers, their thresholds/scoring, the tagging comparison
backend, infrastructure fixes, and unrelated user changes remain outside this
task's modification boundary. The existing lightweight UI gains a separate
semantic mode in new retrieval commits, preserving tag search and inspection.
Tag search and semantic retrieval remain separate
UI modes, and semantic failures are explicit rather than silently falling back
to labels or metadata.
