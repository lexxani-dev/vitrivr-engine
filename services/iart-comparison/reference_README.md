# Independent original iART reference

`reference.py` runs the five unmodified classifiers from indexer revision
`4e918250230594c7c09f26ab96cd664b7a392870` using genuine `redisai==1.0.1` and
`ml2rt==0.2.0` clients against a real RedisAI server. It does not import the new
vitrivr TorchScript adapter or use saved adapter predictions as its reference.
The separate reference Python environment does not need PyTorch installed.

The [CPU compose file](https://github.com/TIBHannover/iart/blob/895da77249cddde27ea5d38c1941766d15e8aa4f/docker-compose.yml)
in iART parent revision `895da77249cddde27ea5d38c1941766d15e8aa4f` names
`redislabs/redisai:edge-cpu-bionic`. The locally downloaded image is pinned to:

```text
redislabs/redisai@sha256:91bdcdaba683ecb3de6e481fde735fa93670679a5cdcdad518ebd4b79653232b
```

The tag is mutable. This digest identifies the actual tested image, not a proven
copy of the exact binary used by the original iART authors. The image reports a
creation date of 2024-04-05, Redis 6.2.7, RedisAI version 99.99.99 and RedisAI Git
revision `2fc312d77255c253d8df9d82a1f6577cc2b3d0dc`. Its `INFO ai` reports the
bundled Torch backend version as `NA`; an exact LibTorch release cannot be
established from that reported metadata. The record retains the complete raw
backend metadata rather than inventing a version.

## Setup and bounded run

The unchanged original model assets and pinned source must already exist under
`D:/vitrivr-iart` from `scripts/setup-iart-tagging.ps1`.

```powershell
.\scripts\setup-iart-reference.ps1
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& D:/vitrivr-iart/reference-venv/Scripts/python.exe `
  services/iart-comparison/reference.py `
  --manifest D:/vitrivr-iart/tests/20261112_194233_406408/manifest.json `
  --transport-directory D:/vitrivr-iart/tests/20261112_194233_406408/transport-png `
  --output D:/vitrivr-iart/comparison/reference.json
```

Setup creates a separate environment on D: and a dedicated Docker container
`iart-original-redisai`, published only at `127.0.0.1:6380`. Docker Desktop must
store its image cache on D:; the setup checks the configured WSL disk location.
The current machine uses `D:/Docker/DockerDesktopWSL`. Other existing Docker
services are not replaced or reset. Original models are mounted read-only.

Redis defaults to a 512 MiB maximum bulk request, below the original 606 MB CLIP
graph size. The dedicated server's `proto-max-bulk-len` is increased to 1 GiB
solely to upload the unchanged graph. The loopback port and CPU thread/memory
allocation are deployment settings; model math, thresholds, preprocessing,
labels and the original CPU configuration are unchanged.

The runner verifies the running container's actual image digest and loopback
port binding before loading models. It records the inspected container ID,
image ID, immutable digest, creation/start timestamps and Redis run ID. It also
verifies the pinned source archive and all original Python/configuration files,
and hashes all eleven original model/mapping/embedding assets before loading.

The runner refuses previously loaded model keys, avoiding accidental use of
stale graphs. For a new independent run, use a fresh dedicated container name
and port, for example `setup-iart-reference.ps1 -Container
iart-original-redisai-check2 -Port 6381`, and pass the same `--container` and
`--port` to `reference.py`. Setup preserves existing containers and does not
silently delete cached models or prior output files.

## Inputs and output contract

The comparison uses all distinct image paths in the vitrivr test manifest.
The example above used eight images. For another size, see [the larger
collection instructions](README.md#evaluate-a-larger-collection-issue-15).
Use a new output file for new inference. Both the original reference and vitrivr receive the same Java-decoded
PNG pixel transport. This isolates the model runtime and persistence boundary
from possible Java/Python JPEG decoding differences. It does not assert that
every JPEG decoder produces identical pixels. No additional image transform is
inserted into the original plugins.

Each image record includes the original JPEG SHA256 (`source_sha256`) and the
actual inference PNG SHA256 (`input_sha256`), source path, filename and input
shape/dtype. Classifier responses retain the full original label, concept type,
Float32 protobuf score, original emitted order, plugin name/version and source
revision. The original unsorted IconclassCLIP order is not changed to a score
ranking in the reference record.

The output JSON has `runtime.kind = "redisai"`, an eleven-entry `assets` hash
mapping and one entry in `images` per input with a `classifiers` dictionary.
It is saved after each completed image with `complete=false`. A run is marked
complete only when all five classifiers finish and each model's `AI.INFO` counters
show one call per image and zero errors. Consumers must refuse incomplete records.

The first completed run gained the container-inspection evidence immediately
after inference through `--attach-provenance`; it changed metadata only. Future
runs verify the container before loading and record this evidence directly.

## Interpretation and limits

The comparison's fixed score tolerances are absolute `1e-6` plus relative
`1e-4`, chosen before examining independent results. Different native CPU
libraries can change the last few floating-point bits and tie order. Label
sets, missing/extra concepts, plugin provenance and emitted/ranked ordering
must be checked separately from score tolerance. Incorrect predictions shared
by both implementations are evidence of reproduction, and are reported without
changing thresholds, mappings, graphs or preprocessing.

This is the original classifier implementation and actual RedisAI model
execution. It does not deploy the original Django frontend, Elasticsearch
search analyzers, Qdrant/FAISS indexes or the entire historical iART stack.
Tag search in the local comparison UI must be identified as its own transparent
search over the classifier outputs, rather than an asserted reproduction of
original Elasticsearch ranking or semantic CLIP text-to-image retrieval.

Python 3.11 and compatible image/protobuf/scientific-package pins replace the
indexer's declared Python 3.9 environment. These versions are recorded. The
server-side Torch backend is the one bundled in the independently downloaded
RedisAI image. CPU allocation and serialized single-image requests do not test
historical batching, concurrency or GPU scheduling.

No external source or model files are copied into Git. The separate pinned
indexer's and original archive's licensing/redistribution permissions remain
unresolved; using a real RedisAI reference does not resolve those permissions.
The parent GPL declaration alone does not establish a license for separate
submodule source, learned weights, mappings or text embeddings.
