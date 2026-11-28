# Isolated iART discrepancy investigation

These are diagnostic experiments, not a production embedding implementation.
They import the preserved original verification/plugins, use explicit bounded
collections, and write generated evidence only to
`D:/vitrivr-iart/investigation-20261116/`. They do not modify model files,
production source/configuration, original images, previous runs or Git history.

The consolidated scientific report is
`docs/iart-embedding-mismatch-investigation.md`. Supplementary reports cover
upstream history, model distributions and data provenance.

## Existing evidence

- Target dataset: fifty original user-supplied images in `example/demo-images`.
  `data/inventory-50.json` fixes IDs, paths, hashes, dimensions and public
  availability. Forty public mappings are explicitly unavailable.
- Fifty-image primary run:
  `D:/vitrivr-iart/investigation-20261116/evaluation50/20261116_203658_187686`.
  This uses native original decoding versus actual vitrivr ingestion/query REST.
- Same-pixel control and ICC causal test:
  `decoder50/20261116_203658_187686/`.
- Prior seventeen-image fixture remains at
  `D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203`.
- All additional original/preview/model assets stay on D:. None belongs in Git.

## Environment and verification

The existing reference virtual environment is
`D:/vitrivr-iart/reference-venv`. `common.original_reference()` verifies the
original source archive, original asset hashes, genuine RedisAI container/run
identity and continuity with the existing reference on port5008 before using
the original plugin model keys on RedisAI6382. It has its own image entries and
does not consume implementation vectors. Vitrivr uses its independent original
model service on5007/RedisAI6381 and an isolated PostgreSQL schema.

The existing built vitrivr distribution and PostgreSQL are prerequisites.
No production rebuilding/refactoring was required. The original model audit
uses the existing separate Torch virtual environment on D:, plus an isolated
native-CUDA container from the already cached FES image. Model-diagnostic
helpers and exact acquisition/runtime receipts are under
`services/iart-investigation/` and the D: `models/` directory.

## Commands used

The following records the performed workflow. Completed experiments refuse to
overwrite their final results. Do not repeat them into the same evidence
directory or restart the completed implementation. For a new reproduction,
choose a separate D: output namespace in an isolated copy of these diagnostic
helpers, preserve exact input manifests/assets and retain all earlier evidence.

```powershell
$iartPython = 'D:/vitrivr-iart/reference-venv/Scripts/python.exe'
$investigation = 'D:/vitrivr-iart/investigation-20261116'
$fiftyRun = "$investigation/evaluation50/20261116_203658_187686"

& $iartPython -B scripts/iart-investigation/preprocessing.py
& $iartPython -B scripts/iart-investigation/evaluate50.py --prepare "$investigation/data/inventory-50.json"
# Use the new run path printed by --prepare, rather than overwriting $fiftyRun.
& $iartPython -B scripts/iart-investigation/evaluate50.py --run $fiftyRun
& $iartPython -B scripts/iart-investigation/decoder50.py --run $fiftyRun
& $iartPython -B scripts/iart-investigation/renditions.py --source-manifest "$investigation/data/source-renditions-17.json"
& $iartPython -B scripts/iart-investigation/source_icc.py
& $iartPython -B scripts/iart-investigation/public50_variants.py
& $iartPython -B scripts/iart-investigation/ranking.py
& $iartPython -B scripts/iart-investigation/ranking_public10_variants.py
& $iartPython -B scripts/iart-investigation/export_summary.py
```

Dataset acquisition/metadata audit is separately isolated in
`scripts/diagnostics/iart-dataset-audit.py`; its summarize-existing mode reuses
the recorded captures without external requests. The metadata-mapping search is
`scripts/diagnostics/iart-mapping-search.py`. Exact bounded request plans and
receipts were saved before acquisition. No unknown-rights images were added,
and there was no retry of a429 or access-control bypass.

## Interpretation

- Primary native-decoder results and identical-pixel controls are separate.
  A control pass does not erase natural end-to-end failures.
- Historical resizing, interpolation, ICC conversion and cache simulation are
  explicitly named diagnostic counterfactuals, not production tuning.
- Tensor hashes describe contiguous raw array bytes plus separate shape/dtype.
  Representative224×224 inputs are saved as lossless PNG and NPY.
- Embedding metrics use float64 cosine/L2/component arithmetic. Float32 bit
  equality compares recast Float32 bits; JSON decimal spellings may differ.
- Fixed tolerance remains `1e-6 + 1e-4 × abs(reference component)`.
- Public stored-image projections use the same saved original text vectors and
  original cosine mapper over exactly matched candidate IDs. They are not live
  public searches or verification of the public text encoder/runtime.
- Actual captured public ranks retain their original returned-list positions.
  Local/cohort ranks do not establish full public-collection equivalence.
- CPU-emulated GPU graphs and native-CUDA graph tests are explicitly separate;
  archived graphs, state tensors, dtypes and original files stay unchanged.

No commits or pushes are performed by these helpers. Original model/code
redistribution permissions remain unresolved.
