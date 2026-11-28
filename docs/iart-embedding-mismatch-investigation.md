# iART embedding mismatch investigation

Investigation date: **November 16, 2026**. This continues the existing
iART-on-vitrivr implementation at `860475e8` on `team/image`. All experiments
are isolated diagnostics; no production embedding, tagging, clustering,
image-retrieval, model or configuration changes are proposed as completed work.

## 1. Executive summary

The investigation separates three questions that the earlier small comparison
could not distinguish:

1. **Execution equivalence on identical pixels is confirmed.** The preserved
   seventeen-image comparison remains valid. A new fifty-image identical-pixel
   control also gives **50/50 Float32 bit-exact image embeddings**, identical
   full orders for five sentences, and a maximum error of
   **7.876453930744098e-8** across 250 actual vitrivr cosine scores.
2. **Natural file decoding is not equivalent for every target image.** Original
   imageio/Pillow versus vitrivr's Java image path gives **41/50 exact matches
   and nine failures**. Lossless ICC-metadata controls confirm color-profile
   handling as the cause of these local differences. This was not fixed or
   hidden by substituting the execution-control inputs.
3. **Historical resizing explains much of the observed public discrepancy,
   but exact public provenance is unresolved.** An upstream 2021 change altered
   downscaling without increasing CLIP version 0.4. Reproducing the older
   resize operation increases mean public-vector cosine from **0.805773766 to
   0.999482181** on the same seventeen cached images, and reproduces the actual
   white-piano ordering of the nine overlapping public results. Strict vector
   equality still fails, and no public deployment commit/cache history is known.

The official CPU/GPU distributions have identical numerical trained state
after lossless dtype conversion, despite different file hashes and execution
precision. CPU/GPU arithmetic alone does not account for the large initial
public-image gap. Full public evaluation of the target fifty images remains
**incomplete: ten public vectors are available and forty mappings are missing**.

## 2. Verified starting state and exact upstream baseline

The three latest local public-comparison commits are preserved:
`c20f4c58`, `7e72a8ea`, `860475e8`. They are not the entirety of unpushed
history. A read-only remote-tip check returned
`origin/team/image = 7c34d60e1553d1ec76b0a54ba7527f65b9691412`;
the branch has **18 local-only and five remote-only commits**. No fetch,
merge, reset, new commit or push was performed for this investigation.

The earlier run at
`D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203` contains the
successful seventeen-image/five-sentence same-input comparison. It is retained
separately from the new target fifty-image dataset. The latter has zero file-hash
overlap with the seventeen public images and eleven matches with the earlier
twelve-image local fixture.

Official parent gitlinks, verified against the upstream Git tree:

| Component | Exact pinned revision |
|---|---|
| iART parent | `895da77249cddde27ea5d38c1941766d15e8aa4f` |
| Indexer | `4e918250230594c7c09f26ab96cd664b7a392870` |
| Backend | `b89b05b6db469eb1a6c6630478d2a939d83e4600` |
| Frontend | `4064920bab6501f7ae2d499ecd66f4b13bbd056e` |

The observed default-branch heads equal those pins. **71 local source/config/
Docker/dependency files match** the pinned archive after newline normalization.
The production bridge and independent reference import this pinned indexer.
Backend/frontend source is audited; the complete original application stack is
not deployed locally. These pins do not establish the public server revision.

The upstream CPU deployment uses a mutable RedisAI `edge-cpu-bionic` tag; GPU
Compose specifies `1.2.7-gpu-bionic`. The local genuine CPU RedisAI image is
pinned by digest, but its 2024 build is not proof of the exact historical binary.
Upstream declares Python 3.8/imageio 2.9 compatibility without a Pillow lock.
The working reference records Python 3.11.9, imageio 2.31.6, Pillow 9.5.0,
NumPy 1.26.4 and genuine RedisAI. Historical Pillow binary parity is unverified.

Sources, exact receipts, Docker/dependency tables and line references:
[upstream investigation](iart-investigation-upstream.md),
[official parent tree](https://github.com/TIBHannover/iart/tree/895da77249cddde27ea5d38c1941766d15e8aa4f),
[pinned indexer](https://github.com/TIBHannover/iart-indexer/tree/4e918250230594c7c09f26ab96cd664b7a392870).

## 3. Official CPU and GPU models

The existing official CPU archive/assets were reused. The official GPU gzip
stream was traversed once, stopping after the two CLIP graphs and tokenizer:
909,598,720 compressed bytes consumed of 1,858,660,413 declared bytes. Only the
three requested members were saved. No unrelated model files or full GPU archive
were retained; the complete GPU archive checksum is therefore unknown.

| Property | CPU distribution | GPU distribution |
|---|---|---|
| CLIP image graph size | 605,657,540 bytes | 353,988,132 bytes |
| CLIP text graph size | 605,656,553 bytes | 353,980,325 bytes |
| State entries | 305 | 305 |
| Dtypes | 302 FP32, 3 Int64 | 107 FP32, 195 FP16, 3 Int64 |
| Numeric state after FP16-to-FP32 conversion | Identical across all 305 entries | Identical across all 305 entries |
| Tokenizer/BPE | Same SHA256 | Same SHA256 |
| Architecture | Matched ViT-B/32, 512 dimensions, 77 text tokens | Same |
| Internal image preprocessing | HWC conversion, /255, CLIP mean/std, encoding and normalization | Same operations/constants; different device/precision |
| Internal resize/interpolation | None found | None found |

File SHA256 values, every state tensor's shape/dtype/value hash, TorchScript
code and constants are recorded in the
[model investigation](iart-investigation-models.md) and D: model evidence.
Different serialized hashes do not imply different trained checkpoint values.

Identical-input CPU versus diagnostic CPU-device execution of the GPU archive
has image cosine at least 0.9999979893 and text cosine at least 0.9999994430,
but **0/8 pass the unchanged component-wise tolerance**. The device-only
in-memory remap is explicitly distinguished from unmodified native CUDA.
CPU Torch 2.5 audit versus genuine RedisAI on the same inputs differs by at
most 2.5331974e-7 per component. No model file, weight, dtype or production
runtime was changed by these tests.

Native CUDA was subsequently found in the already cached FES image. A separate
container with network disabled and read-only asset/input mounts ran both
unedited official graphs sequentially in the **same Torch 2.3.0+cu121 runtime**:
CPU graph on CPU, GPU graph on the NVIDIA MX550 (2 GB). No CUDA package/image
download or change to the live FES service was needed. All **22 forwards**
succeeded: three pinned image crops, three historical crops and five sentences
per distribution. Four separate dtype-verification probes also succeeded with
identical input/output hashes; all raw outputs are Float32. The cached FES image
supplied only the installed Torch/CUDA runtime: its OpenCLIP weights and
preprocessing were not used. Native pinned-image cosine is at least 0.9999977309, maximum
L2 0.0021303265 and maximum component difference 0.0006005634; text cosine is
at least 0.9999993165, maximum L2 0.0011691557 and component difference
0.0003070086. **All eleven paired embeddings fail the unchanged strict
component tolerance.** This is successful original-model execution, not a claim
of CPU/GPU numerical equivalence or of the historical RedisAI GPU binary.

The native GPU historical-crop comparisons remain near 0.9999 cosine to the
three public features, with nonzero component residuals. Native GPU text
projection matches only one of nine recorded public scores within tolerance
(maximum error about 0.000142213), versus seven with matched-runtime CPU text.
This does not identify the public hardware/runtime, and GPU selection does not
by itself reproduce the remaining public discrepancies. The container's cuDNN
fallback warning and a post-inference text-locale failure are retained; all
forward outputs were preserved and numerical postprocessing completed on the
host without repeating inference.

Three historical-resize image inputs were also compared across distributions.
GPU arithmetic did not consistently eliminate their residual against public
stored image vectors. GPU-text CPU-emulation projected onto nine public image
vectors passes six public scores versus seven with the CPU text vector;
neither identifies the public runtime or checkpoint by itself.

## 4. Image preprocessing experiments

All variants were recorded in isolated experiment plans before their inference.
None was selected for production. Every vector comparison includes dimensions,
cosine, L2 and maximum component error. The original tolerance remains
`absolute 1e-6 + relative 1e-4 × |reference component|`.

### Original versus historical resize

The published configuration uses `max_dim=null`, `min_dim=244`; plugin defaults
use 224. Current `image_resize` applies `max(1, min_dim/short_dim)`, so neither
value shrinks these large cached images before their 224×224 center crop. Their
current model inputs retain only about 5.38%–6.68% of the full image area.

Commit `6369092a0de70c1e9e0b2f635031070664d7c776` on October 5, 2021 changed
the helper from `min(1, ratio)` to `max(1, ratio)`. Before/after CLIP plugin
version stayed 0.4, and the relevant configuration remained unchanged.

| Seventeen-image diagnostic | Mean public cosine | Minimum public cosine | Maximum public L2 | Strict vector passes |
|---|---:|---:|---:|---:|
| Pinned full-resolution, min 244 | 0.805773766 | 0.738276139 | 0.723496891 | 0/17 |
| Pinned full-resolution, min 224 | 0.805773766 | 0.738276139 | 0.723496891 | 0/17 |
| Historical short-side 244, BICUBIC | 0.999482181 | 0.998487944 | 0.054991922 | 0/17 |
| Historical short-side 224, BICUBIC | 0.961714560 | 0.946358909 | 0.327539605 | 0/17 |
| Historical short-side 244, BILINEAR | 0.994821482 | 0.989011855 | 0.148244029 | 0/17 |
| Historical short-side 244, LANCZOS | 0.997730128 | 0.995929463 | 0.090227909 | 0/17 |

Historical and current inspected Pillow source defaults RGB resizing to
BICUBIC. Historical dependency binaries are not pinned, so this does not prove
bit-for-bit behavior of the public service's historical decoder/resampler.

Representative exact 224×224 model inputs for the composer photograph:

| Pinned center crop from large input | Historical downscale, then center crop |
|---|---|
| ![Pinned crop](D:/vitrivr-iart/investigation-20261116/preprocessing/representatives/c91f7b6b7d863d31b7de1811ac8867d8/pinned_config_min244.png) | ![Historical crop](D:/vitrivr-iart/investigation-20261116/preprocessing/representatives/c91f7b6b7d863d31b7de1811ac8867d8/historical_short244_bicubic.png) |

Raw contiguous-tensor SHA256, shape and dtype are saved for every case;
representative lossless PNGs and NPY arrays are saved on D:.

### Decoding, color profiles, orientation and ROI

All seventeen full cached JPEGs and their Java PNG transports have identical
RGB pixels, including their final crops. Decoder transport therefore does not
explain that public cohort's original mismatch.

The fifty-image target contains 48 RGB, one grayscale and one RGBA input; 27
embed ICC profiles. Java/native pixels differ for ten RGB JPEGs with profiles
including eciRGB, Camera RGB, Adobe RGB, Display P3 and Rec.2020. Nine change
the selected crop/embedding; one has differences outside the crop only.

Removing **only ICC_PROFILE APP2 metadata** from separate diagnostic copies
restores identical native/Java full pixels and crops for all ten cases. Encoded
JPEG scan tails and every other byte are verified unchanged. This is a causal
color-profile-handling test, not proof that Java color management is incorrect.
The original native path and Java path implement different effective policies.

EXIF orientation is absent or normal (1) throughout the target dataset and
the authorized source renditions, so rotation does not explain these cases.
No general conclusion about images with other orientation values is possible
from this dataset. Original channel normalization repeats grayscale and drops
alpha; it is retained. ROI is supported by the original image-query helper
when supplied, while ordinary encoded-image indexing bypasses that ROI path.
No evidence establishes a public indexed ROI, and none was invented.

The controlled fifty-image comparison uses existing Java PNGs as explicit
identical-pixel inputs to a new original-reference process. The primary natural
JPEG result remains unchanged. See the detailed decoder report under D:.

## 5. Public image provenance and legitimate renditions

The original CLI download/cache route writes a 1024-pixel long-edge JPEG and
passes its bytes into indexing. Backend archive ingestion is a separate route
with configured output renditions; it must not be assumed equivalent. Source
tracing found no omitted universal resize before the CLIP plugin.

For the seventeen independently rights-verified Rijksmuseum images, this task
compared the existing full public JPEGs (long edge 1024), actual `_m` display
previews (short edge roughly 200), recorded provider-source originals (long
edge 2500), and independent museum previews. All seventeen provider originals
visually match their cached objects, but their bytes/pixels and rendition
histories are different. Museum previews can crop the composition.

| Available-rendition diagnostic, 17 each | Mean public cosine |
|---|---:|
| Display preview, pinned min 244 | 0.934734347 |
| Display preview, pinned min 224 | 0.911334491 |
| Museum preview, historical 244 | 0.869552829 |
| Provider original, pinned 244 | 0.753950601 |
| Provider original, historical 244 | 0.985897510 |
| Simulated provider 1024/JPEG cache, historical 244 | 0.997396064 |
| Provider ICC-to-sRGB counterfactual, historical 244 | 0.980751183 |
| Provider ICC-to-sRGB/cache counterfactual, historical 244 | 0.986863913 |

None passes strict equality. Explicit source ICC conversion does not remove
the public residual; the confirmed local ICC effect must not be generalized
into a claimed explanation for all public differences.

Fifty-image public metadata is available for ten filename IDs. Their local
files can be much larger than cached public renditions, and all ten metadata
records repeat an inconsistent Wikidata source link. An ID lookup establishes
the record, not identical historical image bytes or image reuse permissions.
No additional unknown-rights public image bytes were downloaded for those ten.

Acquisition was bounded: ten metadata lookups, seventeen authorized previews
and seventeen recorded source originals, all HTTP 200, no retries or rate-limit
bypasses. No massive collection was requested. Detailed dimensions, URLs,
headers, hashes, exclusions and visual identity checks are in the
[data investigation](iart-investigation-data.md). The historical indexed
rendition of each public stored vector remains unverified.

All available rendition counterfactuals were evaluated over the same seventeen
IDs, without choosing a different image cohort:

| Rendition and diagnostic preprocessing | Mean public cosine | Strict passes |
|---|---:|---:|
| Public display preview, pinned min244 | 0.934734347 | 0/17 |
| Public display preview, pinned min224 | 0.911334491 | 0/17 |
| Current museum preview, historical244 | 0.869552829 | 0/17 |
| Provider original2500, pinned min244 | 0.753950601 | 0/17 |
| Provider original2500, historical244 | 0.985897510 | 0/17 |
| Provider original, simulated1024JPEG, historical244 | 0.997396064 | 0/17 |
| Provider eciRGB explicitly converted to sRGB, historical244 | 0.980751183 | 0/17 |
| Same explicit sRGB conversion plus simulated1024JPEG, historical244 | 0.986863913 | 0/17 |

The current museum previews can crop the composition. Provider originals have
embedded eciRGB profiles; explicitly converting them to sRGB did not improve
agreement. This negative result is retained and does not transfer the confirmed
local fifty-image ICC explanation to the separate public seventeen-image gap.
Simulated JPEGs are diagnostic reconstructions, not asserted historical bytes.

## 6. Historical embeddings and caching

Confirmed source mechanisms permit stale provenance:

- Feature cache lookup accepts the same plugin name with cached version at
  least the current version. Keys do not include model/config/pixel hashes.
- RedisAI registration checks whether a model name exists, without hashing its
  loaded graph against the configured file. A running server can retain an
  earlier registration.
- The backend caches serialized-query responses for 24 hours without an explicit
  model/index epoch in the key.
- Public feature serialization omits the plugin version, weight checksum,
  configuration digest and embedding creation timestamp.

These are confirmed mechanisms, not confirmed observations of stale public
weights or a failed reindex. Version 0.4 would not distinguish the historical
resize behaviors even if it were exposed. The local verified-reference reuse
checks runtime continuity and recorded asset hashes instead of trusting a model
name alone.

## 7. Complete available evaluation and ranking results

The existing fifty-image collection was copied byte-for-byte to a new D: run
and indexed through the unchanged vitrivr CLIP extractor into a new PostgreSQL
schema. Original native decoding and model execution used a separately verified
original reference. Fifty descriptors are persisted without missing/orphan rows.

| Comparison | Coverage | Outcome |
|---|---:|---|
| Preserved local17, identical inputs | 17/17 | Float32 exact; all five rankings match |
| Target50, natural original files/decoders | 50/50 | 41 exact, 9 fail; all five full orders differ |
| Target50, identical-pixel execution control | 50/50 | All exact; all five full orders match |
| Public versus native original on target50 | 10 available, 40 missing | Strict matches 0/10; mean cosine about 0.69836 |
| Public versus vitrivr on target50 | 10 available, 40 missing | Strict matches 0/10; mean cosine about 0.69237 |
| Public cached17 versus historical244 | 17/17 | Mean cosine 0.999482181, strict matches 0/17 |

Natural fifty-image score error reaches 0.02183581549. Full-ranking Kendall
tau-b ranges 0.93143–0.97551 and Spearman rho 0.96984–0.99683; Top-5 sets agree
for all five queries, but this does not make full orders or embeddings equal.
The execution control reduces the maximum of 250 score errors to 7.87645e-8.

For ten mapped images, a predeclared simulated original 1024/JPEG cache followed
by historical244 has mean public cosine 0.998503643, still zero strict passes.
Offline matched-ten ranking diagnostics preserve all five Top-5 sets; complete
orders match in two of five sentences. These are not deployed changes and the
simulated cache is not claimed to equal historical indexed bytes.

For seventeen matched public stored-image vectors and the same saved original
text vectors, historical244 gives Kendall tau-b 0.97059–0.98529 and Spearman
rho 0.99510–0.99755. All five Top-5 sets match; complete seventeen-image orders
still differ by one or two pairs. These are **offline original-mapper
projections**, not actual public searches or verification of the public text
encoder.

The actual captured white-piano search has nine overlapping IDs at public
returned positions **2, 3, 10, 15, 17, 20, 22, 26, 36**. Their historical244
relative order matches exactly; pinned baseline order does not (tau-b 0.38889).
The maximum historical/public score gap is still 0.00154253131. Global public
ranks, local-cohort ranks and offline projection ranks remain separate.

All comparisons retain raw vectors, source identities, scores, returned orders,
ties and missing reasons. Rank statistics were independently checked against
SciPy with maximum discrepancy 2.22e-16 and a separate tie case. Float32
bit-exactness compares encoded Float32 bits; decimal JSON representations can
still produce tiny nonzero float64 L2 differences.

Embedding-distance aggregates (all compared vectors have **512 dimensions**):

| Comparison | Mean cosine | Minimum cosine | Maximum L2 | Maximum component difference |
|---|---:|---:|---:|---:|
| Natural original/vitrivr,50 | 0.994683730 | 0.933582824 | 0.364464464 | 0.105988789 |
| Identical-pixel control,50 | 1.000000000 | approximately1 | 3.30820772e-8 | 2.95303345e-8 |
| Public/native original,10 | 0.698360392 | 0.493750441 | 1.006230133 | 0.317935824 |
| Public/vitrivr,10 | 0.692371002 | 0.493750441 | 1.006230133 | 0.317935824 |

The forty missing public samples were also checked for textual EXIF/XMP/PNG/JPEG
metadata and against 41 scoped local text artifacts. No additional public-ID
mapping was established; this bounded search and all missing cases remain
recorded rather than assigning substitute vectors or scores.

## 8. Embedding generation versus retrieval

The publication/legacy installation describes Faiss. Pinned current Compose and
configuration select Qdrant, while installation scripts still download a Faiss
archive. This does not identify the public deployed index.

Qdrant uses normalized cosine, exact search and `hnsw_ef=512`, with collection
quantization configured. The searcher asks for 500 candidates per request path,
applies Elasticsearch constraints and optional padding, then uses the original
weighted cosine mapper. Default collections can replace requested collections.
Candidate generation does not use the same weighted score fusion as final
mapping. Signed text/image terms are merged within feature types; a simple
positive sentence uses CLIP weight +1, with no classifier-score fusion.

Frontend relevance/ascending preserves API array order; title/date/descending
settings can change display order. Tag/full-text search is distinct from
semantic embedding search. The pinned backend's defective `params.ids` handling
prevents assuming that an arbitrary exact public subset can be requested.

These retrieval differences can affect membership and ranking. **They cannot
explain different embedding arrays for an already identified image.** Local
vitrivr uses exact PostgreSQL cosine over explicit isolated candidate sets; no
Faiss/Qdrant replacement or Mahdi implementation change was introduced.

## 9. Confirmed causes, hypotheses and remaining limitations

**Confirmed:** ICC-dependent decoder policy explains the nine natural local
failures; identical pixels eliminate the vector/ranking gap. The historical
upstream resize change causes very different model inputs without a version
bump. Applying that exact historical behavior strongly closes the measured
public gap. CPU/GPU archived numerical weights and tokenizer match, while
arithmetic precision and serialized graph/device details differ.

**Supported hypothesis:** public embeddings may have been created under the
older downscaling behavior and retained through version-based caching. The
source change, unchanged version, cache design, strong vector alignment and
actual nine-result order support this, but do not prove a public commit,
ingestion date or reindex history.

**Unresolved:** exact public image bytes/rendition history, effective
preprocessing/configuration, loaded graph hashes and original runtime. Residual
image-vector differences remain under every tested legitimate rendition and
preprocessing variant. Forty target samples have no public mapping; full
public50 evaluation and complete-corpus ranking equivalence are unavailable.
Image rights do not clear the separately unresolved original code/model
redistribution permissions. No successful-pipeline claim substitutes for these
remaining failures or missing data.

## 10. Recommended next steps and reproducibility

1. Obtain public operators' effective model SHA256 values, plugin/configuration
   versions, image rendition/ingestion history and cache/reindex provenance.
   This is more decisive than further unbounded parameter searches.
2. Agree whether the required historical baseline is the pinned post-change
   source or the older effective preprocessing. Preserve both diagnostic
   findings; do not silently change the production pipeline to match public
   scores or semantic expectations.
3. Define an explicit decoder/color policy for faithful original-vitrivr
   reproduction. Any implementation fix should be a separate reviewed task and
   avoid changing Mahdi's shared image retrieval behavior incidentally.
4. Supply verified mappings for the forty missing public samples and, where
   permitted, an identical public/local candidate collection with known indexed
   bytes before making full-public equivalence claims.
5. Add model/config/pixel fingerprints to future embedding provenance and cache
   invalidation as a separately authorized change. No such change was made here.

Reproduction instructions are in `scripts/iart-investigation/README.md`.
All generated artifacts, models and additional images remain beneath
`D:/vitrivr-iart/investigation-20261116/`:

- `consolidated/`: coverage summary and flattened cosine/L2/component-error CSV/JSON.
- `data/`: exact fifty-image inventory, ten public vectors, forty missing records,
  source/preview acquisition receipts and identity evidence.
- `evaluation50/20261116_203658_187686/`: primary actual PostgreSQL/native-reference
  evaluation, all vectors, five complete rankings and schema/engine logs.
- `decoder50/20261116_203658_187686/`: ICC causal controls, identical-pixel
  fifty-image reference and preservation hashes.
- `preprocessing/`, `renditions/`, `source-icc/`, `public50-variants/`: predeclared
  plans, representative crops/NPY arrays, tensor hashes and all variant results.
- `models/`: official graph inventories, archive receipts, same-input CPU/GPU
  diagnostics and native-runtime results.
- `ranking/`: matched-set correlations, full arrays, captured-public overlap and
  independent statistics validation.
- `upstream/`: exact official source/history receipts.

New repository files consist only of this report and three investigation
appendices, isolated scripts under `scripts/iart-investigation/`, bounded
dataset-audit/mapping helpers under `scripts/diagnostics/`, and model-diagnostic helpers
under `services/iart-investigation/`. Production source and the user's existing
`FetchExportData.kt` edit remain untouched. Infrastructure fixes, independent
backup, tagging commits and Mahdi's work are preserved. No push was performed.

There are **25 new, uncommitted investigation files**; `HEAD` remains
`860475e84ee1f007f6a545a1454b163a3df01fc7`. The only tracked working-file change
is the preserved user edit to `FetchExportData.kt`. Exact new paths and their
review patch are saved in D: `changed-files.json` and
`investigation-review.patch`. `preservation-and-verification.json` verifies the
original fifty source hashes, seventeen-image core artifact hashes, protected
infrastructure/user-file hashes, independent ZIP, original CLIP assets and
continued health of both existing demos and reference services.

The consolidated export contains **200 evaluation rows**, including eighty
explicitly unavailable public pairwise cells (forty images × two comparisons),
and **268 preprocessing/rendition diagnostic rows**. JSON retains the same
coverage and complete detailed vectors/rankings through the referenced artifacts.
