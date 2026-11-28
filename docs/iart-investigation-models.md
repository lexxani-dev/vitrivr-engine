# Official CPU and GPU CLIP distributions

Investigation date: November 16, 2026. All experiments are isolated from the
production embedding/tagging pipeline. Original model files, parameters, dtypes,
configuration and the preserved seventeen-image results were not changed.

## Official sources and bounded acquisition

The exact parent revision
`895da77249cddde27ea5d38c1941766d15e8aa4f` contains separate
[CPU installation](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/install.sh)
and [GPU installation](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/install.gpu.sh)
scripts. Their official archive links match the user-provided URLs. Both scripts
also install a Faiss archive; that does not establish which backend is currently
deployed by the public website.

The existing CPU archive and extracted assets were reused. Its recorded full
archive SHA256 is
`91d75a39c501cb8106e54bdf1e201ddff0410a395f0f2fe511ac9192c65a553c`.
The GPU endpoint returned HTTP 200, declared size 1,858,660,413 bytes, and
Last-Modified December 7, 2021. A single sequential gzip/tar stream extracted
only the image graph, text graph and BPE vocabulary. It stopped immediately
after those members, consuming 909,598,720 compressed bytes in 465.8 seconds.
The preceding BYOL member had to be traversed because gzip is sequential; it
was not saved. No later unrelated model was acquired. There were no HTTP retries.

The GPU archive was not downloaded completely. Its complete archive checksum
is therefore **unknown**, not the checksum of the consumed prefix. The prefix
checksum and exact member inventory are recorded separately in
`models/gpu/acquisition.json`. All acquired assets and generated evidence stay
under `D:/vitrivr-iart/investigation-20261116/`.

| Asset | CPU SHA256 | GPU SHA256 |
|---|---|---|
| Image graph | `c728ea62c41967ee318edf86d5b1cdf4922fc6724b11be1033608cfc4f862ec9` | `f602fe35b2c5027e17b5ce6db17812ca9e0e3110c8a5b11c80b5658c2f1a6718` |
| Text graph | `d61258e0e75d25d85d9cd8432d8804267752fe49681a784b5c3c568f3c3927a3` | `7a294f3907599eabe58fc3c53fcd35ab32bc126b99c6b432b9ebded4a4bd9f05` |
| BPE vocabulary | `924691ac288e54409236115652ad4aa250f48203de50a9e4722a6ecd48d6804a` | identical |

CPU image/text graph sizes are 605,657,540 and 605,656,553 bytes. GPU sizes are
353,988,132 and 353,980,325 bytes. The difference is real serialization/device
and dtype variation; it is not evidence of different trained weight values.

## Architecture, weights and preprocessing inside the graphs

All four graphs expose the same 305 state names and shapes. Shapes establish a
ViT-B/32 image encoder with 224-pixel input and 512-dimensional outputs, text
context 77 and vocabulary 49,408. Examples are visual convolution
`[768,3,32,32]`, image position embedding `[50,768]`, token embedding
`[49408,512]`, text projection `[512,512]` and visual projection `[768,512]`.
The external public training/checkpoint alias is not established by those shapes.

| State dictionary dtype | CPU graph | GPU graph |
|---|---:|---:|
| Float32 entries | 302 | 107 |
| Float16 entries | 0 | 195 |
| Int64 entries/buffers | 3 | 3 |

Every GPU floating state tensor, after exact Float16-to-Float32 conversion where
needed, has the same SHA256 as the corresponding CPU tensor. All 305 state
values match numerically; weight-value L2 and maximum absolute differences are
zero after that lossless conversion. The 195 raw byte/dtype differences must not
be reported as different trained weights. This does not identify the weights
currently loaded by the public server.

Neither graph contains an embedded resize/interpolation operation. Both image
wrappers divide RGB values by 255 and use identical Float32 normalization
constants: means `[0.4814546704,0.4578275084,0.4082107246]`, standard deviations
`[0.2686295509,0.2613025904,0.2757771015]`. Both image wrappers normalize their
output. Text wrappers return raw image-compatible text features; the original
plugin applies L2 normalization afterward. External crop/resize behavior remains
in the unchanged original indexer utilities and plugin.

## Identical-input execution and compatibility boundary

Three image inputs were selected as the first three entries in the existing
fixed public manifest, before inspecting CPU/GPU differences. Exact pinned
`min_dim=244`/224-center-crop tensors, representative PNGs and tensor hashes are
saved in `models/inputs/`. All five previously specified sentences use their
saved original 77-token tensors. Both distributions receive identical arrays.

The initial Windows audit build is PyTorch `2.5.1+cpu`. A later read-only
capability check found the existing cached FES container image already includes
PyTorch `2.3.0+cu121`. Its production container does not expose GPU devices, but
an isolated `--gpus all` container successfully exposes the NVIDIA MX550 with
2 GiB, driver 546.92, compute capability 7.5. **Native CUDA execution was then
completed without installing any package or downloading another image.** The
production FES container and every RedisAI service remained unchanged.

Loading the original GPU graph with `map_location=cpu` alone does not work:
TorchScript contains hardcoded CUDA device constants. Those original failures
are preserved in the GPU inspection JSON. After recording them, a separate
fresh in-memory load changed only CUDA device constants to CPU, before any
execution plan was created. It retained all official mixed Float16/Float32
weights, dtypes, operations and original input tensors. This is an explicitly
labeled CPU emulation diagnostic, **not numerical verification of native CUDA**.
The 132 changed device constants per graph are individually recorded. Original
file hashes were unchanged before and after. A first attempt to patch an
already-failed execution plan also failed; that compatibility failure is retained
and does not replace the successful fresh-load results.

After original-plugin-style Float32 normalization:

| Same-input comparison | Samples | Minimum cosine | Maximum L2 | Maximum component difference |
|---|---:|---:|---:|---:|
| CPU versus device-remapped GPU archive, images | 3 | 0.9999979893 | 0.0020053557 | 0.0004717112 |
| CPU versus device-remapped GPU archive, text | 5 | 0.9999994430 | 0.0010554770 | 0.0003800020 |

These small arithmetic differences occur despite identical numerical weight
values and are consistent with the distributions' different computation dtypes.
They do not reproduce the large public/pinned-image discrepancy by themselves.
All eight CPU/GPU-emulation embedding pairs fail the existing strict component
tolerance (`1e-6 + 1e-4 × |CPU|`); close cosine agreement is not numerical
equivalence. No tolerance was relaxed. Per-dimension failures and flat CSV metrics
are saved in `cpu-gpu-fixed-tolerance.json` and `cpu-gpu-metrics.csv`.

A separate comparison of already saved CPU-audit outputs with the genuine
RedisAI reference required no additional inference. All three input hashes and
prepared image tensors match. Across three images and five sentences, minimum
cosine was `0.9999999999995088`, maximum L2 `9.9194302e-7`, maximum component
difference `2.5331974e-7`. They are not bit-exact across these runtime versions.
That difference is much smaller than the public image mismatch.

## Native CUDA with a matched framework runtime

The official CPU graph ran on CPU and official GPU graph on native CUDA inside
the same cached PyTorch `2.3.0+cu121`, cuDNN 8902 runtime. The exact three pinned
image crops, three historical-resize crops and five token tensors were reused
for each distribution: **22 successful main forward passes**. Original graph
files, device constants, weight values and dtypes were unchanged. Inputs and
models were mounted read-only; the short-lived container had no network and only
the D: result folder was writable. The image was used for its existing runtime
libraries; no FES/OpenCLIP alternative model was loaded.

| Native matched-runtime comparison | Pairs | Minimum cosine | Maximum L2 | Maximum component difference |
|---|---:|---:|---:|---:|
| CPU/CPU versus GPU/CUDA, pinned image inputs | 3 | 0.9999977309 | 0.0021303265 | 0.0006005634 |
| CPU/CPU versus GPU/CUDA, historical image inputs | 3 | 0.9999981096 | 0.0019444504 | 0.0002618283 |
| CPU/CPU versus GPU/CUDA, text inputs | 5 | 0.9999993165 | 0.0011691557 | 0.0003070086 |

All eleven pairs fail the existing strict component tolerance. No precision
flags were tuned: observed defaults include matmul TF32 disabled and cuDNN TF32
enabled. The MX550 does not establish how another public-server GPU executes
the graphs. Native CUDA success also does not establish historical RedisAI GPU
runtime equivalence.

cuDNN emitted an unsupported execution-plan warning and automatically fell back
to a working plan. All model forwards succeeded. After the 22nd forward, the
container encountered an ASCII-locale error while reading non-ASCII public
metadata for aggregation. Complete outputs, input/model hashes and the original
log remained in `native-cuda/progress.json`. Host-side UTF-8 aggregation recovered
the report without repeating those 22 forwards. This postprocessing failure must
not be reported as a model inference failure.

The graph wrappers cast raw outputs to Float32 and the original plugin then
normalizes them using NumPy Float32 semantics. Four separate auxiliary forwards
(one input per graph) verified actual NumPy `float32`/Torch `float32` output types.
Those input hashes and raw outputs match their corresponding main-run samples
exactly. The dtype probe is retained separately and does not replace the main run.

## Historical-resize and public-score diagnostics

The following initial CPU-emulation results used the same three predeclared
historical short-edge-244/bicubic input tensors from
the preprocessing investigation were also run through the GPU archive using the
fresh device-only CPU remap. Original CPU features and public stored features
were not overwritten.

| Public image ID | CPU/public cosine | GPU-archive/public cosine | GPU/public maximum component difference |
|---|---:|---:|---:|
| `53f0dec876983db6ba55f7ed21d10903` | 0.9999129961 | 0.9999102183 | 0.0038195252 |
| `ab1b743d4ecf3132b9500c0aad1b8136` | 0.9998914311 | 0.9999012678 | 0.0027833629 |
| `c91f7b6b7d863d31b7de1811ac8867d8` | 0.9998377866 | 0.9998401102 | 0.0039363503 |

GPU precision did not consistently remove these remaining differences. The
maximum GPU/CPU component difference on those identical historical-resize inputs
was `0.0004808456`, smaller than their residual against public features.

For the white-piano sentence, GPU-archive versus original CPU text cosine was
`0.9999996529`, L2 `0.0008331850`, maximum component difference `0.0001351237`.
Projecting that GPU text feature onto the nine overlapping public stored image
vectors passed the unchanged tolerance for 6/9 scores, versus 7/9 with the
original CPU text vector. Maximum errors were `5.9532234e-5` and `6.4150003e-5`.
This offline projection is a diagnostic, not a public API rerun or replacement
retrieval algorithm. It does not establish the public device/checkpoint.

The subsequent **native CUDA** historical-image/public cosines are
`0.9999127305`, `0.9998994472`, `0.9998442929` for the same three IDs in table
order. Their maximum component differences are `0.0036636293`, `0.0028955516`,
`0.0037274510`. None passes the strict tolerance. Native GPU precision does not
consistently eliminate the remaining public discrepancy.

Native GPU text projected onto the nine public stored vectors passes only
**1/9** returned scores, with maximum error `0.0001422127`; the matched-runtime
CPU text passes **7/9**, maximum error `0.0000641271`. These results are distinct
from the earlier CPU-emulated GPU numbers. They provide no basis to assert that
the public deployment uses the official GPU graph, or that choosing that archive
alone explains the residual.

## Conclusions and evidence

Confirmed: the official distributions serialize identical numerical trained
state with different dtypes/devices; tokenizer and normalization constants
match. CPU/GPU arithmetic variation is small in these same-input diagnostics.
The archive choice alone is not a demonstrated cause of the large pinned/public
image mismatch or of every smaller historical-resize residual.

Native GPU numerical behavior is now measured in the available MX550/runtime.
Unresolved: the public server's actual asset fingerprints, loaded RedisAI models,
runtime, device and preprocessing provenance, plus historical RedisAI GPU parity.
Those cannot be inferred solely from feature version 0.4 or model family.
Original model licensing permissions remain unresolved; no models belong in Git
and no push was made.

Evidence directory: `D:/vitrivr-iart/investigation-20261116/models/`:

- `gpu/acquisition.json`, `official-install-sources.json`: official source and acquisition receipts.
- `cpu-image.json`, `cpu-text.json`, `gpu-image.json`, `gpu-text.json`: complete 305-tensor inventories, graph constants, original code/device references and raw execution outcomes.
- `cpu-gpu-comparison.json`: name/shape/dtype/value-hash comparison and preserved compatibility failures.
- `cpu-gpu-device-remapped-comparison.json`, `gpu-*-fresh-device-remap.json`: successful separate device-only CPU emulation, inputs and outputs.
- `cpu-gpu-fixed-tolerance.json`, `cpu-gpu-metrics.csv`: unchanged-tolerance failures and flat cosine/L2/component-error metrics.
- `gpu-public-historical.json`: historical-resize/public-vector and text-score projection metrics.
- `runtime-comparison.json`: saved CPU-audit versus genuine RedisAI metrics.
- `native-cuda/native-cuda-results.json`, `native-cuda/native-cuda-summary.json`: completed matched-runtime CPU/native-GPU comparison, historical public comparisons and score projections.
- `native-cuda/progress.json`, `container.log`: preserved 22 successful forwards and postprocessing locale failure; no main inference rerun.
- `native-cuda/dtype-probe/`: separate representative native output dtype evidence.
- `inputs.json`, `inputs/`: representative tensor hashes, exact input arrays and preprocessed image PNGs.

Reproducible diagnostic tools are isolated under `services/iart-investigation/`:
`model_distributions.py`, `compare_official_models.py`,
`run_gpu_device_diagnostic.py`, `compare_gpu_public.py`,
`run_native_gpu_models.py`, `finalize_native_gpu.py`. They never register
models into the running RedisAI services or alter production configuration.
