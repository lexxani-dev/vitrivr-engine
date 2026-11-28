# Source-only iART integration publication

Recorded on November 18, 2026, for the separate `feature/iart-integration`
publication branch. The original `team/image` checkout, backup refs and existing
D: evaluation evidence remain outside this worktree's changes. This notice
records the current publication boundary; final commit identifiers and focused
test results belong in the final preparation report.

## Authored integration and external implementation

The source publication contains the independently authored vitrivr integration:
classifier HTTP/API adapters, descriptor/provenance persistence, PostgreSQL
registration, CLIP transport and source mode, query validation, comparison UI,
tests, configuration templates and research/reproduction tools.

No specific copied, translated or adapted original iART implementation was
identified in the saved provenance review. Its checks found no complete pinned
source-file copies and no matching sequence meeting the recorded threshold
across the reviewed historical source blobs. These bounded checks are not proof
that every possible short expression or adaptation is independently authored.

The working system nevertheless executes original code acquired separately:

| Authored wrapper | External execution boundary |
|---|---|
| `services/iart-tagging/serve.py`, `OriginalClassifiers` | Imports the original five classifier plugins and utilities from the pinned D: checkout |
| `services/iart-tagging/torchscript_runtime.py`, `TorchScriptClient` | Provides the narrow runtime interface and executes separately loaded TorchScript graphs |
| `services/iart-comparison/reference.py` | Imports original classifier plugins for independent RedisAI reference execution |
| `services/iart-retrieval/serve.py`, `OriginalClip` | Imports original image/text CLIP plugins and utilities |
| `services/iart-retrieval/reference.py`, `OriginalRetrieval` | Imports original encoders and cosine mapping for independent reference search |
| Setup and asset-verification scripts | Acquire or validate external files rather than embed their bytes in the repository |

The integration is therefore not an independent reimplementation of every
classifier. Original thresholds, label mappings, preprocessing and scoring
remain in the separately acquired original runtime. Model behavior must not be
changed to improve predictions during publication preparation.

## Licensing and distribution boundary

Independent source publication is a separate question from redistribution of
original weights or assets. Unknown model redistribution permission does not
by itself prohibit publishing independently authored integration source. The
previous blanket holds in dated reports described the earlier publication
policy; this notice supersedes that policy interpretation without rewriting
those historical observations.

The pinned indexer revision remains
`4e918250230594c7c09f26ab96cd664b7a392870`. The existing evidence has not established
its applicable source license or the original archive assets' specific terms.
The parent iART GPL-3.0 file and OpenAI CLIP MIT license do not establish every
separate component's license or provenance. Any actual copied/adapted code,
applicable dependency obligations, or future bundle of external source/assets
requires its own assessment. This notice does not grant third-party rights.

Keep all of the following outside the active source publication:

- Original iART checkouts/source archives and model archives.
- Weights, graphs, classifier label/mapping files, Iconclass text embeddings and
  the original CLIP tokenizer asset.
- Datasets/image bytes, generated previews, numerical runtime packets and caches.
- Python environments, installed distributions, compiled artifacts and backups.
- Credentials, private instance configurations and database dumps.

These remain under `D:/vitrivr-iart/` or their existing private locations.
`source-sha256.json` and collection manifests contain provenance, hashes and
identifiers; they do not contain original plugin bodies, weights or image bytes.
The source-only package does not provide an externally redistributable dataset
or a complete public-iART deployment. Required dependency versions, source
revision, asset hashes and runtime limitations remain documented separately.

## Private configuration and reproduction

The three publication templates
`example-configs/docker/schema.json`, `example-configs/iart/schema.json` and
`example-configs/iart-retrieval/schema.json` use the explicit password placeholder
`SET_LOCALLY_DO_NOT_COMMIT`. It is not an environment-variable expansion and is
not a usable database credential. Existing completed D: run configurations are
unchanged and must not be overwritten.

For future reproduction, prepare a **new** D: run, then supply database settings
in its private generated `schema.json` before starting its engine. The following
commands illustrate preparation only; they are not commands executed by this
notice. They require the already authorized external assets, collection and
runtime prerequisites described in the existing verification documents.

```powershell
Set-Location C:/vitrivr/vitrivr-engine-publication
$python = 'D:/vitrivr-iart/reference-venv/Scripts/python.exe'

# Bounded retrieval preparation; no model evaluation is requested here.
$newRun = (& $python -B services/iart-retrieval/evaluate.py --prepare-only).Trim()

# Alternatively, prepare the documented fifty-image production collection:
# $newRun = (& $python -B scripts/iart-t2i-validation/prepare_run.py).Trim()
```

The bounded twelve-image evaluator is a **historical, machine-specific helper**.
Its default collection records external image paths, while its enumerator also
expects the matching repository `example/` layout. That private image tree is
not part of this source-only worktree. Its preparation command therefore is not
a turnkey fresh-clone reproduction command: a compatible authorized external
collection/layout and a built engine distribution must first be available.
No path-resolution repair or new collection is introduced during publication.
The fifty-image helper copies its exact existing source inventory to a new D:
run; it takes no command-line arguments and requires that retained inventory.
Neither command supplies credentials or removes completed-run overwrite guards.

A local operator may populate the new connection from an existing private D:
configuration without printing the password or changing the saved run:

```powershell
$privateSchema = 'D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921/schema.json'
$private = Get-Content -LiteralPath $privateSchema -Raw | ConvertFrom-Json
$privateDefinition = @($private.schemas.PSObject.Properties)[0].Value
$generatedPath = Join-Path $newRun 'schema.json'
$generated = Get-Content -LiteralPath $generatedPath -Raw | ConvertFrom-Json
foreach ($schema in $generated.schemas.PSObject.Properties) {
    $schema.Value.connection = $privateDefinition.connection
}
$generated | ConvertTo-Json -Depth 100 |
    Set-Content -LiteralPath $generatedPath -Encoding utf8
```

Choose the private configuration appropriate to the local deployment. Do not
commit it, display its contents in logs, or copy it back into source templates.
For bounded retrieval the existing evaluator accepts `--run` and `--reference`:

```powershell
# Run only when a new model evaluation is explicitly needed and its independent
# reference has been prepared for this SAME collection. Set $referenceFile to
# that new run's actual reference JSON before invoking this command.
# & $python -B services/iart-retrieval/evaluate.py --run $newRun --reference $referenceFile
```

For the fifty-image workflow, configure the new private D: schema before
starting `demo50.py --run $newRun`; the reference/proxy services and the separate
validator follow the existing [verification sequence](iart-project/verification.md).
Do not reindex or restart completed services merely to inspect saved evidence.

For direct engine use, copy the appropriate schema and ingestion templates to a
new private D: directory, supply its connection settings there, and pass that
private schema path to the installed server launcher. The legacy all-in-one
`scripts/test-iart-tagging.py` reads the repository's tagging template directly
and has no private-schema argument; its historical direct-run example therefore
requires additional local configuration and must not be advertised as working
unchanged with the publication placeholder. No model-independent regression
suite requires the original database password.

## Focused source-only checks and offline build prerequisite

The new worktree's sixteen model-independent Python cases passed: three runtime
adapter tests, nine comparison/tag-search tests and four text transport tests.
They use synthetic inputs and do not rerun original model evaluations. The final
Kotlin/build results and publication commits are recorded separately after the
preparation task completes.

For the offline worktree build, reuse the existing generated API specification
from the original checkout's ignored build cache:

```text
Source: C:/vitrivr/vitrivr-engine/vitrivr-engine-module-fes/build/api-client-spec/openapi_spec.json
Target: C:/vitrivr/vitrivr-engine-publication/vitrivr-engine-module-fes/build/api-client-spec/openapi_spec.json
SHA256: 50777aebc52f089bfef2cceeb61bb5cf9ab8bc10743ac25d6fd1b55ff4f35898
```

The preparation copies this cached file to the new ignored build directory;
it is not a source-publication asset. The initial offline attempt stopped at
the specification-download task. Reusing the verified cache requires excluding
that task explicitly; `--offline` alone does not remove it from the task graph.
A representative focused command is:

```powershell
.\gradlew.bat :vitrivr-engine-module-features:test --tests '*CLIPSourceInputTest' --tests '*CLIPTextInputTest' :vitrivr-engine-server:test --tests '*CLIPQueryValidationTest' :vitrivr-engine-server:installDist --offline --no-daemon -x :vitrivr-engine-module-fes:downloadOpenApiSpec
```

This command's final result is not inferred from the cache copy or initial
failed attempt. Consult the final preparation report for observed completion.

## Archive and inherited history

`codex/tagging-before-iart-2026-11-12` at `862ce68d` preserves the local custom
implementation and its five local experiment stages. The five remote-only
custom-tagging commits are a separate history line; they are preserved by the
publication branch's `origin/team/image` base rather than being falsely claimed
as ancestors of that archive ref. Existing infrastructure and research backups
must remain local and must not be pushed automatically.

A pre-existing tracked PostgreSQL backup at
`demo-data/database/demo-data/database/iart-demo.backup` is being archived to D:
and excluded from the active publication tree. Its preservation receipt and
final removal status must be recorded by the preparation task. The blob remains
in inherited remote history. Consequently, **source-only describes the active
publication tree and newly prepared commits, not a guarantee that every inherited
historical object is source-only or credential-free**. Removing it from the
current tree does not erase its history. No history rewrite is authorized.

Mahdi's independent clustering/image-retrieval branch and unrelated user edits
are not part of this preparation. The descriptor persistence, minimum-attempt
and FES timeout fixes must remain functional and be verified individually in
the final publication branch.

Historical numerical findings, failed experiments and licensing observations
remain in the [project documentation index](iart-project/README.md). No new
accuracy, full public-deployment equivalence, final test result or final commit
identifier is asserted by this notice.
