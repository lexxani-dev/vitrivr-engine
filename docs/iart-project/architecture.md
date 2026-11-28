# Text-to-Image Search architecture and verification boundary

This document concerns semantic natural-language retrieval only. Tag/metadata
full-text search remains a separate mode, and Image-to-Image Search is outside
the active task.

## Fixed scientific baseline

| Component | Identity |
|---|---|
| Original indexer | `4e918250230594c7c09f26ab96cd664b7a392870` |
| Original image graph SHA256 | `c728ea62c41967ee318edf86d5b1cdf4922fc6724b11be1033608cfc4f862ec9` |
| Original text graph SHA256 | `d61258e0e75d25d85d9cd8432d8804267752fe49681a784b5c3c568f3c3927a3` |
| Original BPE SHA256 | `924691ac288e54409236115652ad4aa250f48203de50a9e4722a6ecd48d6804a` |
| Descriptor | Existing FloatVectorDescriptor, 512 Float32 components |
| Field | Isolated `iartclip`; Mahdi's existing `clip` field is preserved |
| Image preprocessing | Original channel normalization, configured min dimension244/max dimensionnull, original resize implementation,224 center crop |
| Text preprocessing | Original cleaning/BPE and 77-token packing/truncation semantics |
| Scoring | Original L2-normalized CLIP vectors and cosine similarity |

The image graph contains the original /255 and CLIP mean/std normalization.
Historical downscaling variants are investigation-only and are not silently
substituted for the pinned source. The framework's exposed API score is
`(1 + cosine)/2`; display/comparison uses `2 × score − 1` without changing order.

## Production data flow before the active ICC correction

```mermaid
flowchart TD
    A[Original image file] --> B[Java ImageDecoder and ImageContent]
    B --> C[Existing CLIPExtractor HTTP transport]
    C --> D[Original iART image decoding and preprocessing]
    D --> E[Original CLIP image graph in RedisAI]
    E --> F[512-dimensional descriptor in PostgreSQL]
    G[User sentence] --> H[TEXT input and existing CLIP analyser]
    H --> I[Original BPE tokenizer and CLIP text graph]
    I --> J[Cosine retrieval over the configured image collection]
    F --> J
    J --> K[Ranked REST response]
    K --> L[Local semantic comparison frontend]
```

The confirmed ICC issue occurs before the original image graph: Java-decoded
pixels can differ from the raw code values produced by upstream imageio/Pillow.
Once changed pixels have been transported as PNG, the Python encoder cannot
recover the source code values from that PNG. The active correction must be
documented as a feature-scoped compatibility policy; it must not change shared
decoding behavior for unrelated extractors implicitly.

Relevant implementation paths:

- `vitrivr-engine-index/.../decode/ImageDecoder.kt`
- `vitrivr-engine-core/.../model/content/element/ImageContent.kt`
- `vitrivr-engine-module-features/.../clip/CLIP.kt`
- `vitrivr-engine-module-features/.../clip/CLIPExtractor.kt`
- `services/iart-retrieval/serve.py`
- Original `utils/image.py`, `plugins/feature/clip_image.py`,
  `plugins/image_text/clip_text.py` and `plugins/mapping/feature_cosine.py`

## Selected production correction: original encoded source input

The CLIP field gains opt-in `imageInput="source"`; the default is
`imageInput="content"`. Source mode opens the original IMAGE SourceAttribute,
base64/form-encodes its unchanged bytes and uses the existing
`/extract/clip_image` endpoint. The first pixel decode then occurs in the original
Python implementation. No ICC metadata is removed, no sRGB conversion is added,
and no external normalization/re-encoding is inserted.

```mermaid
flowchart LR
    A[Original image file] --> B[FileSystemEnumerator source attribute]
    B --> C[Persist retrievable and file metadata]
    C --> D[CLIPExtractor imageInput=source]
    D --> E[Unchanged encoded bytes over existing HTTP contract]
    E --> F[Original imageio/Pillow decode]
    F --> G[Original preprocessing and CLIP graph]
    G --> H[Existing PostgreSQL descriptor/query path]
```

Only `example-configs/iart-retrieval/schema.json` selects source mode. Its
ingestion configuration becomes enumerator → persist → file metadata → iartclip,
omitting ImageDecoder. Shared ImageDecoder/ImageContent, content factories and
unrelated CLIP fields retain their behavior. Whole source-image ingestion is the
scope; default decoded-content mode remains appropriate for transformed regions
or video frames. Invalid mode values and absent required source attributes fail
explicitly rather than silently selecting another decoder.

The selected fix is implemented in `CLIP.kt` and `CLIPExtractor.kt`; transport/
flow regressions are in `CLIPSourceInputTest.kt`. All six source-transport tests
passed, along with six text-input and four real query-handler tests. The server
distribution build, ten-format production regression and normal fifty-image
validation passed. See [DEC-006](decisions.md#dec-006--forward-original-encoded-images-for-the-original-iart-field)
and [IART-001](issues/IART-001-icc-decoding.md).

This correction does not change the preserved five-classifier tagging pipelines
or establish new natural-decoder parity for their outputs. Their previous
shared-input validation remains valid for its stated condition. The selected
reference for format qualification is the original encoded-image indexing path
(`imageio.imread(image_data)` plus `image_normalize`), rather than assuming all
file-path/extension-selected decoder plugins behave identically.

Source mode affects future ingestion only. Existing Java-derived descriptors are
not rewritten automatically. The production-fix comparison must reingest the
original sources into a fresh schema, preserving old41/50 and 12/17 evidence.
Do not mix source-decoded and content-decoded vectors in one comparison field
without an explicit provenance/reindex decision.

## Independence and persistence

The implementation service uses loopback5007 and verified RedisAI 6381. The
original reference uses a separate RedisAI 6382, original source modules and its
own image entries. Verified reuse of its registered original models avoids an
unnecessary third in-memory copy. It does not consume implementation embeddings.
The preserved twelve-image server 5008 and seventeen-image server 5009 have
separate candidate lists. The existing local demos use5090 and 5091.

Ingestion and queries use the actual vitrivr extractor, descriptor writer,
PostgreSQL storage and existing REST/DenseRetriever path. The independent
reference supplies original embeddings and the original final cosine mapper.
Offline projections of exposed public vectors are labelled separately from
actual public API queries.

## Twelve-stage end-to-end evidence ledger

| Stage | Required observation | New production-fix evidence |
|---|---|---|
| Image ingestion | Exactly the fixed fifty files, original hashes |50 original source payloads preserved |
| Image decoding | Decoded pixels against upstream native reference |50 reconstructed arrays identical from actual payloads |
| Preprocessing | Original224 tensors and hashes |50 original model-input tensors identical |
| Image embedding |512 finite values and fixed-tolerance comparisons |50/50 Float32 bit-exact |
| Storage/indexing |50 descriptors; no missing/orphan rows | Actual production PostgreSQL50 confirmed |
| User text input | Complete sentences and edge cases | Five baseline plus four representative valid edge queries |
| Tokenization | Original token arrays/context behavior |9/9 token arrays identical |
| Text embedding |512 finite values; original-reference parity |9/9 Float32 bit-exact |
| Similarity search | Actual production REST retrieval | Nine real fifty-result searches and Top-3 checks pass |
| Ranking | Five complete orders and repeated-query behavior |5/5 baseline and 9/9 tested orders match;3 repeats identical |
| API response | Valid responses and explicit invalid-input failures |14 invalid demo/gateway cases and 4 direct blank cases return 400 |
| Frontend display | Actual images, IDs/scores/order, screenshots | Actual 5092 full 50/limit 5 results and modal verified; screenshots/checks saved in the new run |

The [verification record](verification.md) is the authoritative gate for the
current milestone. Earlier successful runs remain evidence for their stated
conditions, not substitutes for validating the corrected production path.
