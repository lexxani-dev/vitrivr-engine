# Original iART image tagging in vitrivr

`schema.json` and `ingestion.json` configure the five original classifiers from
[`TIBHannover/iart-indexer`](https://github.com/TIBHannover/iart-indexer/tree/4e918250230594c7c09f26ab96cd664b7a392870),
at the revision referenced by [iART](https://github.com/TIBHannover/iart).
The `IartClassification` analyser calls the local original-classifier bridge.
Existing FES/OpenCLIP analysers remain available independently.

## Install and run

From `C:/vitrivr/vitrivr-engine`, with Python 3.11 and the existing
`vitrivr-postgres` Docker service available:

```powershell
.\scripts\setup-iart-tagging.ps1 -Root D:/vitrivr-iart
```

The setup script resumes downloads, verifies archive structure, extracts the
original source and eleven required model/mapping/embedding assets, writes a
SHA256 inventory, and installs the local CPU environment. It preserves existing
files and fails if an existing extracted file differs from its archive member.
Models, source downloads, environments and caches stay on D:.

Start the bridge as described in
[the service instructions](../../services/iart-tagging/README.md#local-deployment).
It listens on `http://127.0.0.1:5006`. Start PostgreSQL using the existing local
deployment; the example uses its existing `postgres` database and local demo
credentials. Adjust these credentials for another environment.

For the bounded end-to-end test:

```powershell
python scripts/test-iart-tagging.py
```

This builds the installed engine, starts it on a free local port, creates a new
PostgreSQL schema, and ingests exactly eight existing art images. It then compares
each of the forty classifier responses against the persisted descriptors. A
custom bounded set can be supplied with `--images D:/path/to/manifest.json`, a
JSON array of paths relative to `example/demo-images`. `--skip-build` reuses the
already installed engine. There is no implicit 50-image test.

All test manifests, runtime configurations, PNG transport images, logs, complete
JSON outputs, database rows and reports are stored under
`D:/vitrivr-iart/tests/<timestamp>/`. Test schemas are retained for inspection.
The runner stops its own engine process after ingestion and leaves PostgreSQL
and the bridge running. It does not reset an existing schema or dataset.

The standalone `ingestion.json` is a general deployment example and enumerates
the configured image directory when run directly. Use the bounded test runner
for validation. The Docker example configuration also uses the new `iarttags`
field; its unrelated fields and retrieval settings are preserved.

## Classifier behavior

The bridge imports the unmodified external classifier and image utility modules,
checks their source fingerprints, and loads the assets from the original
`models_cpu.tar.gz` linked in iART's installation script. The pinned indexer's
CPU `config.json` supplies these settings:

| Classifier | Threshold | Original selection and labels |
|---|---:|---|
| IconclassCLIPClassifier | >= 0.001 | 25 candidates from the original text embeddings; scaled softmax; original unsorted argpartition order; full Iconclass code, keywords and description |
| IconclassLSTMClassifier | >= 0.001 | Original sequence decoding, exponentiated log probability and hierarchy pruning; full Iconclass label |
| KaggleResnetClassifier | > 0.4 | Original style and genre heads and mapping row order |
| IMet2020ResnetClassifier | > 0.25 | Original attribute mapping, with the configured prefix removal |
| ImageNetResnetClassifier | > 0.5 | Original ImageNet class-index mapping |

Input channel normalization, resizing and cropping remain in the original
utilities/plugins; graph-level normalization remains inside the archived
TorchScript graphs. In particular, the original `min_dim=244` helper only
upscales small images. IconclassCLIP then crops the central 224 x 224 pixels,
which can exclude much of a large artwork. The `multicrop` configuration flag
does not activate additional crops in the pinned plugins. These original
behaviors have not been tuned for the validation images.

There is no caption model, generated candidate pool, manually curated tag
vocabulary, diversity selection, merged score, or additional Top-5 truncation.
No filename or dataset category is passed to inference. The filenames in the
test runner select test inputs only.

## Storage and provenance

The `iarttags` field uses `IartLabelDescriptor`. PostgreSQL stores each original
concept in `descriptor_iarttags` with these attributes:

| Attribute | Meaning |
|---|---|
| label | Complete original label stored as TEXT, including long Iconclass descriptions |
| confidence | Original protobuf Float32 score, stored as REAL |
| classifier | Original classifier class name |
| plugin | Original snake-case plugin name |
| version | Original plugin version, currently `0.1` |
| concept_type | Original concept/style/genre type |
| source_revision | Pinned indexer revision |
| position | Original emitted position within that classifier's response |

Scores from different classifiers have different meanings and should not be
compared as one calibrated ranking. Empty responses are valid if nothing passes
the original threshold. The test verifies every classifier was called, even
when it returned no descriptors.

The inherited `AbstractBatchedExtractor` writer persists these descriptors. Its
existing `DescriptorWriter` / `writer.addAll(descriptors)` fix is retained, as is
the separate `AbstractApi` retry fix. Old `tags` tables are not deleted or
migrated automatically; `iarttags` is a separate field with richer provenance.
This change does not alter clustering or image/text retrieval implementations.

## Runtime differences and licensing

The original classifiers' RedisAI tensor/model calls are adapted to local CPU
PyTorch 2.5.1 TorchScript execution. The original graphs, preprocessing, label
mapping, thresholding and postprocessing remain unchanged. RedisAI transport,
dynamic batching and GPU scheduling are not reproduced. The database parity
test proves preservation through the vitrivr boundary; it does not establish
numerical parity with a historical RedisAI/PyTorch build. JPEG decoding can
also differ between Java ImageIO and iART's Python decoder. The parity test
uses Java-decoded PNG transport for both calls to isolate persistence.

The parent iART repository declares GPL-3.0. The separate pinned indexer
checkout contains no license file or explicit package license; the downloaded
CPU model archive contains no license notices. The parent's license cannot
establish the separate submodule's or model assets' redistribution terms.
No original classifier source, learned weights, label datasets or text
embeddings are included in this repository. They remain external dependencies
on D:. Their redistribution permissions remain unresolved and need upstream
clarification before packaging them for distribution.

The setup inventory records the actual archive and asset hashes, missing assets
and discovered notices in `D:/vitrivr-iart/sha256-inventory.json`. The tested CPU
archive has SHA256
`91d75a39c501cb8106e54bdf1e201ddff0410a395f0f2fe511ac9192c65a553c`.

Semantic accuracy is separate from execution and persistence correctness.
Original classifiers can emit incorrect identities, inferred materials or
geographic attributes, and ImageNet may emit nothing on artwork at its original
threshold. Review the complete test report and images before using these tags
as ground truth. Changing such behavior would require a separate, explicit
decision about departures from the original iART implementation.

The isolated tagging example uses API port 7072; the team Docker API retains port 7071.
