# M1: original iART semantic text-to-image retrieval

Milestone deadline: **December 1, 2026**. This implements the basic sentence →
original CLIP text embedding → compatible stored image embeddings → cosine
ranking pipeline. The completed tagging milestone is preserved separately at
`codex/iart-tagging-complete-2026-11-13` (`c93e28a0`).

## Implementation and reuse

No Kotlin retrieval or clustering code is changed. The existing vitrivr `CLIP`
analyser already supports image and `TextContent` inputs, 512-dimensional
`FloatVectorDescriptor` persistence, `DenseRetriever`, the REST query parser and
PostgreSQL cosine distance. A dedicated loopback service implements its existing
`/extract/clip_image` and `/extract/clip_text` form-data endpoints, returning the
original 512 Float32 values as a JSON array.

```text
Ingestion: image → existing ImageDecoder/CLIPExtractor → original image plugin
           → original RedisAI graph → PostgreSQL descriptor_iartclip
Query: full sentence → existing TEXT/CLIP query operation → original text plugin
       → compatible original RedisAI graph → PostgreSQL cosine query → ranked IDs
```

The new `iartclip` field and isolated retrieval schema avoid altering or mixing
Mahdi's existing `clip` vectors. The [coordination contract](../../docs/iart-retrieval-coordination.md)
records dimension, checkpoint identity, normalization, metric and index choices;
it does not claim direct approval from Mahdi. Existing infrastructure fixes,
classifiers, thresholds, label mappings, tag comparison backend and unrelated
local edits are unchanged.

The existing CLIP retriever exposes `(1 + cosine) / 2` as its normalized API
score. The comparison UI/report display raw cosine as `2 * score - 1`, preserving
the actual engine order. No shared score function is modified. An operation named
`iartclip` matches the field name so its existing `limit` lookup works.

## Original checkpoint and preprocessing

The source is the original indexer revision
`4e918250230594c7c09f26ab96cd664b7a392870`. The image/text graph pair and BPE come
from the original CPU archive already downloaded on D:.

| Asset | SHA256 |
|---|---|
| `clip_image/clip_image.pt` | `c728ea62c41967ee318edf86d5b1cdf4922fc6724b11be1033608cfc4f862ec9` |
| `clip_text/clip_text.pt` | `d61258e0e75d25d85d9cd8432d8804267752fe49681a784b5c3c568f3c3927a3` |
| `clip_text/bpe_simple_vocab_16e6.txt.gz` | `924691ac288e54409236115652ad4aa250f48203de50a9e4722a6ecd48d6804a` |

`audit_checkpoint.py` compares all 305 named state tensors in both archived
graphs: names, shapes, dtypes and tensor SHA256 values are identical. Their
architecture is a matched ViT-B/32 pair with 512-dimensional output, vocabulary
49,408 and text context 77. The archive/graph fingerprints establish checkpoint
identity and compatibility; a public training/checkpoint alias is not assumed.
Evidence is stored in `D:/vitrivr-iart/retrieval-checkpoint-audit.json`.

Original modules perform tokenizer cleaning/BPE, token packing, image channel
normalization, resizing/cropping and output L2 normalization. Graph preprocessing
remains embedded in the unchanged assets. The pinned CPU image configuration is
`min_dim=244`, `max_dim=null`, followed by center crop 224; the original helper
only upscales small images. The original text tokenizer slices to 77 tokens,
including its existing long-input end-token behavior. These are not corrected
or tuned for this collection.

## Independent comparison

Implementation and reference use **separate genuine RedisAI instances**, ports
6381 and 6382, with the same verified source and assets. The reference invokes
the original `ClipEmbeddingFeature` image/text plugins and
`FeatureCosineMapping` directly, independently of the implementation HTTP service,
vitrivr descriptors and PostgreSQL query results. It also exposes sentence search
at loopback 5008 so arbitrary UI queries are computed rather than replayed from
the five benchmark answers.

The implementation encoder service listens at 5007. The comparison server at
5090 keeps a real vitrivr JVM running, sends sentences through
`POST /api/{schema}/query`, and maps the returned IDs to the shared images. It
does not rank vectors through a SQL shortcut or fall back to tags.

Both sides receive the same hashed source images and identical Java ImageIO PNG
inference pixels. See [the original source audit and reference instructions](reference_README.md)
for the exact roles of `clip_text.py`, `clip_image.py`, `feature_cosine.py`,
`qdrant_indexer.py` and `search.py`.

## Local setup and bounded validation

Large assets, Python environments, Docker image cache and generated results stay
on D:. The separate retrieval inventory does not change the preserved eleven-asset
tagging inventory. From the repository root:

```powershell
.\scripts\setup-iart-retrieval.ps1
.\gradlew.bat :vitrivr-engine-server:installDist
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& D:/vitrivr-iart/reference-venv/Scripts/python.exe services/iart-retrieval/serve.py
```

Prepare a bounded run in another terminal:

```powershell
python services/iart-retrieval/evaluate.py --prepare-only
```

This prints a new D: run directory containing the common manifest, isolated
schema configuration and Java-decoded PNGs. Use that directory in the following
commands, keeping the reference server running in its own terminal:

```powershell
& D:/vitrivr-iart/reference-venv/Scripts/python.exe services/iart-retrieval/reference.py `
  --manifest D:/vitrivr-iart/retrieval/runs/RUN/manifest.json `
  --output D:/vitrivr-iart/retrieval/runs/RUN/reference.json --serve-port 5008
python services/iart-retrieval/evaluate.py `
  --run D:/vitrivr-iart/retrieval/runs/RUN `
  --reference D:/vitrivr-iart/retrieval/runs/RUN/reference.json
python services/iart-retrieval/demo.py --run D:/vitrivr-iart/retrieval/runs/RUN
```

Open `http://127.0.0.1:5090` and choose **Semantic CLIP search**. Tag search remains
the default separate mode. Submit a complete sentence using Search or Enter;
typing alone does not run inference. Clicking a semantic result displays the
image, both ranks and both raw cosine scores, independently of classifier tags.
The original tag mode still inspects all five classifiers on its eight images.

For the already completed run, do not repeat asset preparation, ingestion or the
reference merely to open the UI. Its run directory is
`D:/vitrivr-iart/retrieval/runs/20261113_210829_633622`. Starting `demo.py` reuses
that initialized schema and starts its own configured JVM. The independent
reference and encoder services must remain running. Ctrl+C stops only that demo's
JVM. The reference runner preserves existing outputs and refuses stale model
keys; a new independent run needs a fresh dedicated reference container/port as
documented in `reference_README.md`.

## Tested results

The shared collection contains the original eight tagging images plus three
existing art images relevant to the sentences and one keyboard image: twelve
images total. `collection.json` is an authored input manifest, not a model
vocabulary. Its human descriptions never enter the encoders or determine ranks.

The completed run persisted twelve image descriptors. All twelve image vectors
and all five sentence vectors are bit-exact at Float32 against the independent
reference. All five full twelve-image rankings and all five limit=3 checks match.
All sixty cosine scores pass fixed tolerance `1e-6 + 1e-4 * abs(original)`;
the maximum difference is `5.94523e-8`.

| Full sentence | First result in both systems | vitrivr cosine |
|---|---|---:|
| a man behind a white piano | architecture_03.jpg | 0.282547688 |
| a woman holding a child | religious_03.jpg | 0.316266675 |
| a painting of a religious scene | religious_01.jpg | 0.262663677 |
| a landscape with mountains and a river | landscapes_03.jpg | 0.322801719 |
| an abstract geometric painting | architecture_05.jpg | 0.248848237 |

The exact man/white-piano scene is **absent** from the available collection. The
keyboard-only photograph ranks second at `0.226185356`; it does not validate the
missing person/scene. The original manual query was included, but parity against
that original image/collection remains unverified until its source is supplied.
No model or preprocessing change is made to improve the first result.

Full rankings, vectors and input/model provenance are in the run's `report.md`,
`results.json`, `persisted.json` and `reference.json`. Four transport tests cover
the existing nonstandard TextContent base64 data URL and full UTF-8 sentences.
The browser verified Search and Enter, identical semantic rankings, image/score
inspection, mode isolation and preserved tag search/classifier inspection.
Final HTTP checks on November 15 also tested an additional sentence outside the
saved five-query benchmark, with identical full rankings and score differences
within tolerance. They verified all twelve source image hashes, preserved tag
search, and explicit input-error handling without a tag-search fallback.
The evaluation command fails if numerical equivalence or full ranking equality
fails; the saved current run passes both checks.

## Remaining limits and publication

- This validates original encoders/final cosine mapping with exact PostgreSQL
  search on a small collection. It does not deploy the original complete
  Qdrant/Elasticsearch candidate-filtering stack or test scale/ANN performance.
- Exact historical RedisAI binary identity, historical Python package/Unicode
  tokenizer parity and native Java/Python JPEG-decoder parity are not claimed.
  The actual image digest, dependency versions and input bytes are recorded.
- The exact original piano scene/collection and direct confirmation of the
  documented embedding contract with Mahdi are outstanding.
- Original source/model redistribution permissions remain unresolved. No models,
  caches, datasets or generated reports are committed, and no push is permitted.
- The remote branch has diverged from the accepted local tagging history; see
  [the preservation and eventual-push audit](../../docs/iart-milestone-handoff.md).
  Reconciliation and explicit user approval are required before a future push.

No 50-image evaluation, classifier tuning, clustering or image-to-image retrieval
change is included in this M1 implementation.
