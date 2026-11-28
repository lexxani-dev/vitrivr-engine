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
