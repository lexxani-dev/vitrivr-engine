# Local original iART / vitrivr comparison

The acceptance criterion is faithful adoption of the original methods and models.
Incorrect original predictions are preserved and documented; they are not a
reason to tune the models, preprocessing, thresholds, scoring or label mappings.

The local demo at `http://127.0.0.1:5070` compares:

- **Original iART:** unmodified pinned classifier plugins, genuine RedisAI and
  ml2rt clients, and a separate real RedisAI server executing the original graphs.
- **vitrivr:** descriptors read from PostgreSQL after the existing eight-image
  `IartClassification` ingestion. These were produced by the local CPU
  TorchScript bridge. They are not substituted reference predictions.

Both use indexer revision `4e918250230594c7c09f26ab96cd664b7a392870` and identical
hashes for all eleven model, mapping and text-embedding assets. The reference
checks the downloaded source archive and 68 original Python/configuration files.
It does not import the new adapter or PyTorch, or consume its saved predictions.

## Run locally

The original tagging assets and completed PostgreSQL test schema must be retained.
For the independent reference setup and bounded forty-call run, follow
[reference_README.md](reference_README.md). Do not repeat inference merely to
restart the UI; the complete reference is already saved on D:.

From `C:/vitrivr/vitrivr-engine`:

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
python services/iart-comparison/serve.py `
  --test-run D:/vitrivr-iart/tests/20261112_194233_406408 `
  --reference D:/vitrivr-iart/comparison/reference.json
```

Open `http://127.0.0.1:5070`. PostgreSQL's existing `vitrivr-postgres` container
must be running when the server starts. The server performs only SELECT queries,
validates the input and asset hashes, and exports a fresh database snapshot at
startup. It binds only to loopback. It does not require a running vitrivr JVM or
recompute models while browsing/searching. Restarting the UI refreshes its
database snapshot; original inference is a separate explicit step.

Generated outputs stay under `D:/vitrivr-iart/comparison/`:

- `reference.json`: complete independent RedisAI predictions and execution evidence.
- `demo/comparison.json`: all original and PostgreSQL values, metadata and diffs.
- `demo/comparison-report.md`: numerical comparison table.
- `demo/review.md`: interpretation, shared errors, limitations and browser checks.

`--export-only` generates the comparison without starting HTTP. Use `--port`
to change the default port. The commands above reopen the original eight-image run.

## Evaluate a larger collection (issue #15)

Both runners use the image count from the ingestion manifest. For a 50-image
trial, use the same fixed list of 50 distinct paths for the whole evaluation.
The existing `scripts/test-iart-tagging.py --images <list.json>` accepts a JSON
array of paths relative to `example/demo-images` and creates an isolated test run.
It requires the Windows engine, the classifier bridge and PostgreSQL. Reuse an
existing matching run when available. A CLIP vector export cannot substitute
for classifier outputs.

For a **new** independent run, follow [the setup instructions](reference_README.md)
with a fresh dedicated RedisAI instance. The example uses port 6381. Point
`$run` at the completed ingestion directory. Save the reference and the report
there to keep the archived comparison intact.

```powershell
$run = Read-Host 'Completed tagging run directory on D:'
& D:/vitrivr-iart/reference-venv/Scripts/python.exe services/iart-comparison/reference.py `
  --manifest "$run/manifest.json" --transport-directory "$run/transport-png" `
  --expected-images 50 --container iart-original-redisai-check2 --port 6381 `
  --output "$run/reference.json"
if ($LASTEXITCODE -ne 0) { throw 'Reference run failed' }
python services/iart-comparison/serve.py --test-run $run --expected-images 50 `
  --reference "$run/reference.json" --output-root "$run/comparison" --export-only
```

For an existing reference, run only the export command with the matching paths.
The optional `--expected-images` rejects a short manifest. Each image requires
five confirmed executions per system, including classifiers returning zero tags.
The report separates pairs empty on both sides from pairs with at least one tag.
One-sided omissions count as failures. Strict agreement requires matching labels,
types, scores within tolerance, provenance, emitted order and score ranking.
Inspect the images to judge the relevance of the labels separately.

## Search and inspection

Search is literal case-insensitive AND matching over each side's own labels,
concept types, classifier/plugin names and filenames. Each result list is ordered
by filename, with explicit result positions. This is a lightweight tag/metadata
inspection tool; it does not reproduce iART's Elasticsearch relevance ranking.
The same matching rule is exposed at `GET /api/search?q=...&classifier=...`.

For example, searching `11H(CECILIA)8` finds the portrait only on the original
side in the tested run. Filtering to `KaggleResnetClassifier` and searching
`abstract` shows the corresponding art classifications. Selecting ImageNet with
an empty query still shows the eight images, with valid empty classifier outputs.

Click an image on either side to inspect all five classifiers, full labels,
original scores and positions. Original emitted order is retained; a separate
descending-score display does not change stored outputs. The inspector marks
original-only labels, vitrivr-only labels, score failures and position changes.
Scores from different classifiers are not merged into a retrieval score.

**Semantic CLIP text-to-image retrieval is unavailable in this demo.** The
existing FES `open_clip_vit_b32` identifier does not establish checkpoint,
tokenizer or preprocessing equivalence to iART's archived image/text pair.
No semantic fallback or retrieval/clustering refactor is introduced. See
[the encoder and licensing audit](LICENSING.md).

## Numerical comparison

Tolerances were fixed before independent results were collected:

```text
abs(vitrivr_score - original_score) <= 1e-6 + 1e-4 * abs(original_score)
```

All labels, concept types and multiplicities must also match. Provenance,
original emitted order and descending-score ranking are checked separately.
Duplicate labels caused by original prefix removal are paired by minimum
absolute score error, retaining their positions. Exact Float32 equality is
reported separately from tolerance equivalence.

The completed independent run produced:

| Classifier | Matching label sets / 8 | Matched scores within tolerance / 8 | Matching emitted order / 8 | Largest matched-score absolute difference |
|---|---:|---:|---:|---:|
| IconclassCLIPClassifier | 7 | 8 | 7 | 9.75e-8 |
| IconclassLSTMClassifier | 8 | 8 | 8 | 7.36e-9 |
| KaggleResnetClassifier | 8 | 8 | 8 | 2.98e-7 |
| IMet2020ResnetClassifier | 8 | 8 | 8 | 1.03e-7 |
| ImageNetResnetClassifier | 8 | 8 | 8 | 0 |

There are 486 concepts on each side and 484 matched label/type occurrences.
Every matched score passes tolerance. **39/40 classifier responses match labels,
provenance and scores within tolerance, and 39/40 retain identical emitted and
descending-score order.** Fourteen comparisons are valid empty outputs; execution
is confirmed by eight RedisAI calls and zero errors per model and the existing
vitrivr extraction logs. Twenty pairs are bit-exact at Float32, including those
fourteen empty pairs. No blanket bit-exact or complete label-equivalence claim is
made.

The exception is `portraits_01.jpg` / IconclassCLIP. Original-only labels are
`11H(CECILIA)` and `11H(CECILIA)8`, each at `0.0026016870979219675`. Vitrivr-only
labels are `11H(CECILIA)4` and `11H(CECILIA)7`, each stored as `0.002601694` in the
PostgreSQL JSON export. Twenty-two shared labels also change emitted position.
All five of these Cecilia labels, including shared `11H(CECILIA)6`, have exactly
identical original text-embedding vectors. This is a tied Top-25 boundary; the
original unsorted `numpy.argpartition` has no stable tie-break. Tiny runtime
differences are consistent with the changed tied subset and partition order.
No stable tie-break, new label selection or threshold change is added to mask it.

## Reproduction limits

- The original compose tag is mutable. The actual RedisAI image digest is pinned
  and recorded, but its creation date is 2024-04-05; it is not proven to be the
  exact historical deployment binary. RedisAI reports its bundled Torch version
  as `NA`.
- The independent clients run in a separate Python 3.11 environment with recorded
  compatible dependencies. Historical Python 3.9 package parity is not claimed.
- Both sides use identical Java-decoded PNG pixels from the same hashed JPEGs.
  This isolates inference/persistence from decoder differences; it does not
  assert Java and native Python JPEG decoding are identical.
- Redis's upload limit is raised to fit the unchanged original CLIP graph.
  Deployment ports, CPU allocation and model transport do not change classifier
  mathematics. Historical GPU scheduling and dynamic batching are not tested.
- The comparison runs original classifier modules, not the entire original
  Django/Elasticsearch/FAISS application stack. Tag-search ranking and semantic
  retrieval are therefore explicitly outside the equivalence claim.
- [Source/model redistribution permissions remain unresolved](LICENSING.md).
  Public downloadability is not an explicit license grant. No push is permitted
  while this user-specified blocker remains open.

The existing descriptor persistence and API retry fixes, Git history, Mahdi's
clustering and image retrieval code, and unrelated local changes are preserved.

## Validation

Run `python -m unittest discover -s services/iart-comparison` for offline tests.
The suite covers tolerance, provenance, missing or duplicate labels, both orders,
classifier calls, image identity, search and report totals. The 8- and 50-image
fixtures use synthetic records with mocked database reads. They run no models.

For the original eight-image run, the frontend passed syntax checking and 25 targeted behavior assertions.
The real browser test exercised eight images per side, original-only tag search,
all five classifier panels, score display order, difference highlighting and
valid empty ImageNet outputs at narrow and desktop layouts.
