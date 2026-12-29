# Original iART classifier bridge

This loopback HTTP service imports the original classifier modules from the external
`TIBHannover/iart-indexer` checkout at revision
`4e918250230594c7c09f26ab96cd664b7a392870`. The source files are checked against
`source-sha256.json`, allowing only CRLF/LF normalization. The repository contains
the adapter and source fingerprints. The original classifier source, model graphs,
label mappings and text embeddings are external dependencies.

The service supports the original `IconclassCLIPClassifier`,
`IconclassLSTMClassifier`, `KaggleResnetClassifier`, `IMet2020ResnetClassifier` and
`ImageNetResnetClassifier`. It uses the pinned source's CPU `config.json` and only
rebases `/data/models/...` paths to `--models-root`. All referenced assets must
exist and have nonzero size before the HTTP service starts. Classifier modules and
assets are loaded from trusted local files.

## Runtime behavior

The original Python plugin functions perform the resizing, center cropping,
label lookup, scoring and threshold filtering. The original TorchScript graphs
perform model preprocessing and prediction. The service preserves the plugins'
concept order, concept type, plugin name, version and protobuf float32 scores.
It adds the original class name and indexer revision to the HTTP response.

The deployment values differ from some class defaults. They are taken directly
from the pinned CPU deployment file:

| Classifier | Deployment threshold | Additional selection |
|---|---:|---|
| IconclassCLIPClassifier | 0.001 | Original `k=25`, scaled softmax and original argpartition order |
| IconclassLSTMClassifier | 0.001 | Original beam decoding and hierarchy pruning |
| KaggleResnetClassifier | 0.4 | Original style and genre heads |
| IMet2020ResnetClassifier | 0.25 | Original prefix-removal setting |
| ImageNetResnetClassifier | 0.5 | Original label-index mapping |

There are no service-level threshold or Top-K overrides.

The runtime adapter replaces RedisAI transport with local CPU `torch.jit.load`
and direct execution of the same archived graphs. It implements only the
`Client` methods called by these five original plugins and an `ml2rt.load_model`
file-reference adapter. Raw HWC tensors retain their shape and dtype at the graph
boundary. Tuple outputs retain their original ordering. Calls execute under an
inference lock, and transient tensors are released after each request. Graphs and
mapping objects are loaded lazily and cached in the process.

This is a runtime deviation from the historical RedisAI deployment. It excludes
RedisAI dynamic batching and GPU scheduling. The boundary tests compare the adapter
with direct execution of a small TorchScript graph. Parity of the actual learned
graphs with a historical RedisAI build requires that build and the same assets.

## Local deployment

Use Python 3.11 and the pinned CPU dependencies in `requirements.txt`. Keep the
virtual environment, downloads, caches and original model files on drive D.
The expected layout is:

```text
D:/vitrivr-iart/
  sources/indexer/iart-indexer-4e918250230594c7c09f26ab96cd664b7a392870/
  models/iconclass_clip/...
  models/iconclass_lstm/...
  models/kaggle_classifier/...
  models/imet2020/...
  models/imagenet_resnet/...
  venv/
  cache/pip/
  cache/tmp/
```

From the repository root:

```powershell
$env:PIP_CACHE_DIR = 'D:/vitrivr-iart/cache/pip'
$env:TORCH_HOME = 'D:/vitrivr-iart/cache/torch'
$env:TEMP = 'D:/vitrivr-iart/cache/tmp'
$env:TMP = $env:TEMP
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
& D:/vitrivr-iart/venv/Scripts/python.exe -m pip install -r services/iart-tagging/requirements.txt
& D:/vitrivr-iart/venv/Scripts/python.exe services/iart-tagging/test_runtime.py
& D:/vitrivr-iart/venv/Scripts/python.exe services/iart-tagging/serve.py `
  --source-root D:/vitrivr-iart/sources/indexer/iart-indexer-4e918250230594c7c09f26ab96cd664b7a392870 `
  --models-root D:/vitrivr-iart/models --host 127.0.0.1 --port 5006 --threads 4
```

`GET /health` checks service availability. Its `models=lazy` value records that
not every graph has run yet. `GET /classifiers` lists the five pinned classifier
configurations and whether each has loaded. A missing or incompatible original
model fails explicitly, with the classifier name included in the error.

`POST /classify` accepts:

```json
{"classifier":"KaggleResnetClassifier","image":"data:image/jpeg;base64,..."}
```

The response contains:

```json
{
  "classifier": "KaggleResnetClassifier",
  "plugin": "kaggle_resnet_classifier",
  "version": "0.1",
  "indexer_revision": "4e918250230594c7c09f26ab96cd664b7a392870",
  "concepts": [{"label": "original label", "type": "style", "score": 0.75}],
  "count": 1
}
```

The label in this schema illustration is a placeholder. Actual values come from
the original mappings. Requests contain image bytes and the classifier name.
No image path, filename or dataset category is passed to inference.

UTF-8 mode keeps the original plugins' plain `open()` calls consistent with their
Linux deployment when decoding mapping files on Windows.

The pinned indexer checkout has no top-level license file. This adapter does not
copy its classifier or preprocessing source into vitrivr. Check the upstream
code and model/label rights before redistributing the external source or archives.

## Issue #23: test IconclassCLIP against a frozen independent reference

The default is unchanged. The optional bridge runs only IconclassCLIP using
the original RedisAI CPU plugin and a separate, freshly loaded graph.
The four other plugins retain their TorchScript clients. Both modes use the
same verified source, models, thresholds, softmax, unsorted Top-25 selection
and output format. No reference predictions go to either classifier.

Use the existing Windows tagging environment. Find the **complete** 50-image
RedisAI `reference.json` and matching Java `transport-png` directory from the
19 December run `m2_20261219_live01`. Use a new directory on D: for each
attempt. The helper uses only a locally cached Docker image and publishes a
random loopback port. The candidate must have its own container and Redis
run ID. Do not start it on the reference instance.

From the repository root in PowerShell, set `$ref` and `$png` to those paths.

```powershell
$py = 'D:/vitrivr-iart/venv/Scripts/python.exe'
$out = 'D:/vitrivr-iart/tag-evaluation/issue23-' + [guid]::NewGuid().ToString('N')
$id = & $py -B services/iart-tagging/iconclass_cpu.py --start
if ($LASTEXITCODE -ne 0 -or -not $id) { throw 'Candidate did not start' }
try {
    & $py -B -X utf8 services/iart-comparison/probe_iconclass.py `
        --reference $ref --transport-directory $png --output $out `
        --iconclass-redisai-container $id
    if ($LASTEXITCODE -ne 0) { throw "Probe failed. Inspect $out and the console." }
} finally {
    docker stop $id
}
```

The two sequential processes run the tagging bridge directly, one model per
image. They avoid loading both copies into the same Python process. The
default paths assume the original D: layout. Override `--source-root`,
`--models-root`, `--threads` or `--redisai-client-dir` to match the saved run.
The optional client directory defaults in the probe to the existing
`D:/vitrivr-iart/reference-venv/Lib/site-packages` and is appended after the
tagging environment. Only client libraries are needed from this directory.

Read `probe.json` alongside `control.json` and `candidate.json`. Check the
control against the earlier 39/50, the 11 affected cases and the portrait.
The probe reports fingerprints of the cropped inputs and output embeddings.
Different fingerprints locate a divergence at the measured boundary, without
isolating any individual floating-point operation. Require 50/50 equal inputs
and 50/50 strict candidate matches before trying the new mode in the engine.
A control that already passes needs further investigation before attributing
any improvement to the backend.

For full verification start a **fresh** candidate with the same helper. Add
`--iconclass-redisai-container $id --redisai-client-dir D:/vitrivr-iart/reference-venv/Lib/site-packages`
to the normal tagging bridge command. Confirm `/classifiers` reports
`torchscript-cpu+redisai-iconclass`. Use the same input list with a **new**
ingestion schema. Retain the bridge's `classifiers.json` in the run directory.
Use the unchanged original reference and the existing 50-image comparison
command with a new output directory. Check all 250 persisted pairs and the
HTTP checks. Stop only the bridge and container started for this test.
Keep the 239/250 baseline regardless of the outcome. This test measures
reproduction of the original labels and order, not semantic quality.
