# Verification ledger and Text-to-Image completion gate

This ledger separates measured results from planned work. New runs must use
distinct D: evidence directories and retain original image hashes. No external
normalization or replacement file may substitute for normal production
ingestion when assessing the ICC correction.

## Numerical method

- Embeddings have 512 finite components.
- Component tolerance is unchanged: `abs(observed−reference) <= 1e-6 +
  1e-4×abs(reference)`.
- Record cosine, L2 and maximum absolute component difference in float64.
- Float32 bit-exactness compares recast Float32 bits. Decimal JSON spelling can
  yield tiny nonzero float64 distances while those bits are identical.
- Compare complete returned arrays for ranking equality. Report score/rank ties
  and collection scope explicitly; never reorder for agreement.
- Original text tokenization,77-token context behavior, image preprocessing,
  checkpoint assets and scoring remain unchanged.

For the final fifty images, independent reference versus actual emitted image
features has zero L2/component difference. Against persisted decimal JSON values,
maximum L2 is `3.30820772100782e-8`, maximum component difference is
`2.953033451102982e-8`, and maximum `|cosine−1|` is
`5.551115123125783e-16`; all 50 recast Float32 vectors are identical.

Source/configuration provenance is part of the method. Before-fix replay uses
the archived before schema/ingestion and `860475e8` production source/build.
Current example defaults select source mode, so old preparation helpers alone
do not recreate the historical 41/50 condition. After-fix evidence must identify
the working-tree patch and compiled distribution hashes while no new commit
exists; [IART-016](issues/IART-016-reproduction-versioning.md) records this boundary.

## Verified before the production correction

The following values were reread directly from existing JSON artifacts:

| Dataset/condition | Image-vector result | Full rankings | Maximum cosine-score error |
|---|---:|---:|---:|
| Preserved public 17, identical inference pixels |17/17 Float32 exact|5/5 equal|9.327360400712692e-8|
| Target 50, natural original/Java decoding |41/50 Float32 exact|0/5 equal|0.021835815489098354|
| Target 50, identical-pixel execution control |50/50 Float32 exact|5/5 equal|7.876453930744098e-8|

Primary fifty-image natural evaluation:
`D:/vitrivr-iart/investigation-20261116/evaluation50/20261116_203658_187686`.
Control/cause evidence:
`D:/vitrivr-iart/investigation-20261116/decoder50/20261116_203658_187686`.
Preserved seventeen-image evidence:
`D:/vitrivr-iart/public-evaluation/runs/20261115_225112_002203`.

Ten fifty-image files decode differently; all have embedded ICC profiles. Nine
change the selected model crop/embedding. Lossless ICC-only metadata removal
from separate copies restored native/Java pixels and crops for all ten. This
is confirmed causal evidence, not the selected production fix.

## Current production-correction validation

Selected design: [DEC-006](decisions.md#dec-006--forward-original-encoded-images-for-the-original-iart-field).
Source mode forwards original encoded bytes to the original Python decoder;
default content mode remains unchanged. Current evidence is to be recorded
under `D:/vitrivr-iart/t2i-validation/runs/`.

| Check | Required evidence | Observed post-fix result |
|---|---|---|
| Source integrity | All 50 source hashes match fixed manifest |50/50 original encoded byte hashes observed and preserved |
| Production ingestion | Actual configured enumerator/extractor;50 descriptors |50 descriptors observed in new source-mode run |
| Decoded pixels | Upstream native decoding versus actual forwarded bytes |50/50 reconstructed arrays identical |
| Model input tensors | Original resize/crop arrays and hashes |50/50 original-preprocessing tensors identical |
| Image embeddings |50/50 within fixed tolerance |50/50 Float32 exact; maximum component error 2.953033451102982e-8 |
| Text embeddings | Five original sentences within fixed tolerance |9/9 baseline/edge-case text vectors Float32 exact;9/9 token arrays identical |
| Similarity scores | Baseline and edge-case full results with cosine/L2/component metrics | Nine50-result comparisons; maximum score error 9.594946687174755e-8 |
| Full rankings |5/5 identical complete fifty-image orders | All five baseline orders and all nine tested orders identical |
| Previous successful samples | No loss of earlier successful parity | Fresh source-mode 17/17 Float32 and 5/5 rankings pass; original core hashes preserved |
| Unrelated extractors | Default content transport unchanged, regression checks | Default ImageContent/PNG wire test passes; shared decoder/content factories untouched |

Transport-derived traces must be described accurately. A recorded request-body
proxy demonstrates the actual encoded bytes forwarded; recomputing decoded
arrays from that payload demonstrates its deterministic decoder/model-input
interpretation. Such evidence is not a direct tap into live RedisAI memory.

The new run is
`D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921`. A read-only comparison
of its actual `persisted.json` and independent `reference.json` confirms 50 image
descriptors,50 Float32 bit-exact vectors and the component-error bound above.
This is ordinary configured source-mode ingestion of unchanged encoded files;
it is not the earlier Java-PNG execution control. The first full validation is
`validation/results.json`: all 50 source bytes, decoded arrays and model tensors
match, image vectors are Float32 exact, all nine query/token/vector/order checks
pass and three repeats are deterministic. Fourteen invalid demo/gateway requests
return 400. It also retains two direct engine blank requests returning 500;
[IART-011](issues/IART-011-empty-query-status.md) tracks their separate correction.
The final post-correction record is `validation-v2/results.json`: the same 50/9
numerical results pass and direct engine empty/ASCII-whitespace/NBSP/NEL
requests all return 400. The first 500 responses remain preserved in `validation/`.
Fresh `prior17-regression/results.json` confirms 17 Float32 matches, five full
orders and unchanged original core artifact hashes, maximum score error
`9.327360400712692e-8`. Browser evidence is recorded below.

## Format and input regression matrix

The upstream implementation is the expected decoder, rather than an assumed
global sRGB conversion. Record fixture hashes, modes, expected arrays and
actual transport behavior for every supported case.

| Case | Purpose | Result |
|---|---|---|
| RGB JPEG with non-sRGB ICC | Original failure class and exact-byte transport | Passed original bytes and Float32 production/reference parity |
| RGB JPEG without ICC | Preserve already successful behavior | Passed |
| RGB PNG/other qualified lossless format | Source-format decoding compatibility | Plain/ICC RGB PNG and RGB TIFF passed |
| Grayscale image | Original channel repetition semantics | JPEG/TIFF passed |
| RGBA image | Original alpha-channel handling | RGBA and palette PNG passed |
| CMYK/other supported source color formats | Qualify actual upstream conversion | CMYK JPEG parity passed; original CMY/drop-K quirk retained |
| Invalid/truncated/unsupported codec payload | Do not extrapolate valid-format qualification | Outside the ten-valid-fixture qualification; empty-source negative unit test passes |
| Default content mode | Preserve unrelated extractor behavior | Kotlin default PNG transport test passes |
| Missing source/non-image/transformed-content boundary | Avoid unintended source-mode semantics | Missing source rejected; non-image/terminal skip tests pass; transformed content remains default-mode boundary |

The ten-fixture actual production suite is
`codec-regression-v2/production-results.json`: ten original byte hashes observed,
ten descriptors and ten Float32 matches. `encoded-decode-paths.json` confirms
raw encoded bytes, production BytesIO and the initial filename reference have
identical normalized arrays for all ten fixtures. This does not assume every
imageio codec/plugin will always select the same path. The earlier same-stem ID
collision and failed v1 preparation are preserved under
[IART-012](issues/IART-012-codec-fixture-identities.md).

CMYK qualification means reproduction of the actual upstream first-three-channel
normalization, not a standard CMYK-to-RGB transform; see
[IART-014](issues/IART-014-cmyk-normalization.md).

## Compiled regression suites

The final server distribution build succeeded. JUnit XML was reread directly:

| Suite | Tests | Failures/errors/skips |
|---|---:|---|
| `CLIPSourceInputTest` |6|0/0/0|
| `CLIPTextInputTest` |6|0/0/0|
| `CLIPQueryValidationTest` |4|0/0/0|

The text suite includes four parameterized blank cases (empty, ASCII whitespace,
NBSP, NEL), one loop over all 29 reference Python whitespace codepoints with zero
HTTP calls, and one byte-exact nonblank UTF-8 case with embedded NEL. The server
suite exercises actual Javalin handler responses and preserves unrelated parser
error classification. Source tests protect exact encoded ICC-bearing bytes,
default PNG transport and invalid source/mode boundaries.

Reproduction uses the feature test task with `--tests '*CLIPSourceInputTest'`
and `--tests '*CLIPTextInputTest'`, the server test task with
`--tests '*CLIPQueryValidationTest'`, and `:vitrivr-engine-server:installDist`.
Final D: snapshots contain the XML, command/build record and source/build hashes;
these are distinct from the model-based format/evaluation results.

## End-to-end query and frontend matrix

The retained five queries are:

1. a man behind a white piano
2. a woman holding a child
3. a painting of a religious scene
4. a landscape with mountains and a river
5. an abstract geometric painting

Evaluate ordinary and multi-word descriptions, empty/whitespace input, repeated
sentences, invalid types/limits and representative long/Unicode/punctuation
cases where supported. Preserve original tokenizer limitations rather than
changing the encoder to improve a query.

| Surface | Observation | Result |
|---|---|---|
| Actual engine API | Valid sentence response, full IDs/scores/order | Nine valid/edge-case full results pass against independent reference |
| Original reference API | Independently computed sentence result | Nine live original sentence results/token arrays pass |
| Repeated query | Stable expected result and original ordering | Three repetitions identical |
| Empty/invalid query | Explicit appropriate error; no silent tag fallback | Fourteen demo/gateway and four direct engine blank cases return 400; no tag fallback |
| Frontend | Actual images, IDs, raw scores and correct order | Actual 5092 browser:50 cards per system, matching full order; limit 5 and inspection modal also verified |
| Semantic relevance | Short assessment grounded in displayed images | Relevant child/landscape examples observed; original false positive and partial matches retained |
| Screenshot evidence | Saved local path and query/settings context | `screenshots/text-search-results.jpg`, `image-inspection.jpg`, `blank-query.jpg`; `browser-checks.json` |

Relevance is a separate observation from faithful numerical reproduction.
Original incorrect predictions remain documented. An exact-piano scene absent
from a collection cannot be recovered through software parity alone.

The current original Top-1 assessment is mixed: woman/child and mountain/water
results are relevant; religious-scene and geometric-painting results are partial
matches; the white-piano Top-1 is an unrelated architecture drawing scene. Exact
filenames, scores and interpretation limits are retained in
[IART-013](issues/IART-013-semantic-relevance.md). Technical completion must not
be described as semantic correctness for all five examples.

## Completion decision

**The basic local original-iART Text-to-Image workflow meets the documented
technical completion criteria.** The production ICC correction, normal
fifty-image ingestion, regression suites, valid/invalid/repeated API requests,
actual frontend display and documentation all have observed evidence. This is
not a conclusion from the earlier identical-pixel control alone.

The actual browser query `a woman holding a child` displays 50 cards for each
system, equal full orders and maximum cosine difference 5.585643775285476e-8.
Its inspected `religious_03.jpg` has ID `local_0f9cedc3bce913c370bbe56c`, rank 1
in both, original cosine 0.31171616730340795 and vitrivr cosine 0.3117161114469702.
Landscape limit 5 and modal identity/rank/score correspondence also pass.
Whitespace input produces visible nonempty-query feedback while preserving
clearly labelled previous results rather than substituting another query.

Evidence is beneath the new run: `browser-checks.json` and
`screenshots/{text-search-results,image-inspection,blank-query}.jpg`. Build/source
provenance is captured by `final-working-tree.patch`, `final-source-state.json`,
`runtime-classpath.json`, `runtime-jars/`, `junit-results.json` and XML copies.
`preservation.json`/`final-git-status.txt` record preserved prior work and current
history. The fix remains uncommitted; HEAD alone is not its complete identity.

This completion is qualified: all five queries are not semantically correct;
CMYK retains an original normalization quirk; unsupported/corrupt codecs are
outside the named fixture qualification; generic query DSL failures can still
return 500. Full public-service reproduction is explicitly incomplete: ten of
fifty public vectors are available, forty are unmapped, and deployment
provenance/ranking scope remain unresolved. Licensing/publication and history
reconciliation are separate constraints. Image-to-Image Search was not started.

## Exact fresh-run reproduction sequence

The current run and services already work; these commands are for a future
fresh validation with available ports, not an instruction to overwrite the
completed reference or stop another task's service. Prerequisites are the exact
original assets/runtime from the source/model records, verified implementation
RedisAI 6381/service 5007 and independent reference RedisAI 6382/server 5008. The
verified reuse proof must match their live run identities. Source reconstruction
requires `860475e8`, the preserved earlier 25-file investigation patch
`D:/vitrivr-iart/investigation-20261116/investigation-review.patch`, then the new
run's `final-working-tree.patch`, in an isolated workspace. Model/dataset files
are not redistributed in either patch. Do not reset the active working branch.

Build and prepare from the repository root:

```powershell
$python = 'D:/vitrivr-iart/reference-venv/Scripts/python.exe'
.\gradlew.bat :vitrivr-engine-module-features:test --tests '*CLIPSourceInputTest' --tests '*CLIPTextInputTest'
.\gradlew.bat :vitrivr-engine-server:test --tests '*CLIPQueryValidationTest'
.\gradlew.bat :vitrivr-engine-server:installDist
$newRun = (& $python -B scripts/iart-t2i-validation/prepare_run.py).Trim()
```

`prepare_run.py` takes no arguments and prints a new D: run directory. In separate
terminals, set `$python` and `$newRun` to those same values and start each
long-running service once:

```powershell
& $python -B scripts/iart-t2i-validation/reference50.py --run $newRun --port 5011
```

```powershell
& $python -B scripts/iart-t2i-validation/audit_proxy.py --run $newRun --upstream http://127.0.0.1:5007 --port 5010
```

```powershell
& $python -B scripts/iart-t2i-validation/demo50.py --run $newRun --reference-url http://127.0.0.1:5011 --port 5092
```

After readiness, another terminal executes the actual validation and qualified
format/source regressions:

```powershell
& $python -B scripts/iart-t2i-validation/validate.py --run $newRun --demo-url http://127.0.0.1:5092 --reference-url http://127.0.0.1:5011 --output-subdir validation-final
& $python -B scripts/iart-t2i-validation/codec_regression.py --run $newRun --generate
& $python -B scripts/iart-t2i-validation/codec_regression.py --run $newRun --production
& $python -B scripts/iart-t2i-validation/prior17_regression.py --run $newRun
```

Do not run `reference50.py` with a completed run's `reference.json`: its guard
correctly refuses overwrite. Completed validator output folders are similarly
preserved. Use a fresh run for replay, and inspect the working existing5092 demo
without restarting successful ingestion. Browser steps and screenshots remain
part of the final human-visible validation record.
