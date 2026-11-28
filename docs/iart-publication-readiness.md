# iART publication readiness — November 18, 2026

**Decision: preserve the completed implementation; do not publish the current
branch yet.** Licensing remains unresolved, the branch diverges, and its history
contains superseded experiments. No push, commit, staging, fetch, integration,
history rewrite, deletion or production change was performed by this audit.

## Git state and ownership

- Branch: `team/image`; HEAD: `860475e84ee1f007f6a545a1454b163a3df01fc7`.
- `origin`: `https://github.com/vajiheeee/vitrivr-engine.git`;
  `upstream`: `https://github.com/vitrivr/vitrivr-engine.git`.
- Read-only `ls-remote` confirms origin's branch remains
  `7c34d60e1553d1ec76b0a54ba7527f65b9691412`; **18 local-only / 5 remote-only**.
  Common ancestor: `b523a23059295402b61713432398746bb6fe779e`.
- At audit start: **0 staged, 6 tracked unstaged, 129 untracked files**.
  This report adds one untracked file. Ignored audit metadata is stored separately.
- The 18 local-only commits carry author `Codex` and implement the user's work;
  all 5 remote-only commits carry author `Vajihe Ansari`. Author metadata is an
  attribution aid, not an independent copyright clearance.
- Mahdi's `b58f10bb3df1916d31d0727a87a7dec82aafb666`, on
  `origin/codex/clip-clustering`, adds `CLIPKMeansClusterer.kt`. It is absent from
  this branch's ancestry/tree. No Mahdi changes are selected or modified.

The six tracked dirty files are:

```text
example-configs/iart-retrieval/ingestion.json
example-configs/iart-retrieval/schema.json
vitrivr-engine-module-features/src/main/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIP.kt
vitrivr-engine-module-features/src/main/kotlin/org/vitrivr/engine/module/features/feature/external/implementations/clip/CLIPExtractor.kt
vitrivr-engine-server/src/main/kotlin/org/vitrivr/engine/server/api/rest/handlers/Query.kt
vitrivr-engine-server/src/main/kotlin/org/vitrivr/engine/server/api/rest/handlers/FetchExportData.kt
```

The final file is the preserved user edit (`".jpg"` to `"jpg"`), excluded from
this publication scope. The other five belong to the completed ICC/blank-query
work. The 129 untracked files comprise 36 further completed implementation/test/
documentation files, 25 prior investigation files, and 68 unrelated/local files.

## Exact publication inventory

The companion inventory records **every path, full commit hash, per-commit
changed path, status and classification**, including 136 implementation/research/
report path entries and all unrelated worktree entries:

`D:/vitrivr-iart/publication-audit/2026-11-18/inventory.json`.

“Content-safe candidate” means no restricted embedded content was identified;
it does **not** lift the licensing, dependency, integration or approval gates.
**No existing unpublished commit is approved for direct push.** Selecting a
commit's patch differs from publishing that commit and all its ancestors.

### Independent infrastructure

| Commit | Exact file / purpose |
|---|---|
| `8a3057030a3284c17fe8ba4092dee09119656329` | `vitrivr-engine-core/src/main/kotlin/org/vitrivr/engine/core/features/AbstractBatchedExtractor.kt`: `DescriptorWriter`, lazy writer and `writer.addAll(descriptors)` |
| `a154e2bd9b89cc853728dcbfb821fef0873214e3` | `vitrivr-engine-module-fes/src/main/kotlin/org/vitrivr/engine/base/features/external/api/AbstractApi.kt`: at least one attempt for single/batched requests |
| `a4c0c2ee71185a0d864a9e6a08fae9a524d77d38` | `vitrivr-engine-module-fes/src/main/kotlin/org/vitrivr/engine/base/features/external/common/FesExtractor.kt`: correct timeout-parameter lookup |

These are content-safe independent fixes, already ancestors of both local and
remote `team/image`; do not duplicate them in the fork's publication. **Recommend
separate small upstream submissions**, after checking the current official
target branch and running relevant focused tests there. Cached `origin/main`
does not contain them; no current official upstream source comparison was made.
Do not infer upstream absence from the fork's cached refs.

### All 18 unpublished commits

Full hashes and exact file lists are in the inventory. Abbreviations below are
unique in this repository.

| Commit | Scope | Publication treatment |
|---|---|---|
| `6b8f176e` | Candidate vocabulary/caption experiment | Historical/local-only |
| `85481afe` | Two-image vocabulary/evaluation tools | Historical/local-only |
| `055edc9c` | Generated experiment report/results | Historical/local-only |
| `6429368a` | Qwen/semantic generator/diversity experiment | Historical/local-only |
| `862ce68d` | Obsolete semantic configuration | Historical/local-only |
| `61a7dbc1` | Remove obsolete active components | Content-safe cleanup selection |
| `f9849778` | Original tagging runtime/setup/adapter | Authored wrapper; external-runtime licensing hold |
| `f7a472f2` | Descriptor/API/analyser/extractor/PG registration and tagging configs | Content-safe selection candidate |
| `52a2d9ba` | PostgreSQL tagging parity test | Content-safe selection candidate |
| `6e674e31` | Independent RedisAI classifier reference/setup | Authored wrapper; external-runtime licensing hold |
| `c93e28a0` | Tagging comparison backend/UI/tests | Content-safe selection candidate |
| `6a949161` | Milestone/coordination documentation | Content-safe selection candidate |
| `da7c5988` | Original CLIP pair acquisition/bridge/reference | Authored wrapper; external-runtime licensing hold |
| `81aa9d1d` | Sentence retrieval config/collection/evaluation | Content-safe selection candidate |
| `9df585f6` | Semantic comparison mode/demo | Content-safe selection candidate |
| `c20f4c58` | Public API/rights audit and bounded collection tools | Content-safe selection candidate |
| `7e72a8ea` | Public-subset reference/evaluation/diagnostics | Content-safe selection candidate |
| `860475e8` | Three-way comparison backend/UI/report | Content-safe selection candidate |

The first five remain preserved locally. `61a7dbc1` removes their active files,
including `SemanticImageGenerator.kt`, `DiverseTagSelection.kt`, obsolete
caption/model test scripts, `example-configs/semantic-tagging/**` and
`example-configs/tagging-evaluation/**`. It does not erase their historical
objects. Do not republish them as the active implementation or assume a later
deletion removes publication obligations.

The exact active file families eligible for selection are the inventory's
content-safe entries: iART descriptor/FES/PG integration; `example-configs/iart/`
and `iart-retrieval/`; the four `services/iart-{tagging,comparison,retrieval,public-comparison}/`
directories; their four setup/test scripts; CLIP source-mode/typed text validation;
the three `CLIP*Test.kt` files; investigation/validation tools; and project reports.
These families are bounded by the explicit path manifest, not permission to
stage a directory wholesale. Runtime-dependent files remain held as explained above.

Uncommitted completed work is identified by the preserved **41-file** source
snapshot at `D:/vitrivr-iart/t2i-validation/runs/20261116_213107_123921/final-source-state.json`:
6 production/configuration files, 3 Kotlin tests, 8 validation-tool files and
24 documentation files. The separate prior investigation contains 25 files.
All 66 current files match their saved successful-state hashes.

## Publication safety and exact licensing blockers

1. **Pinned indexer source:** no explicit applicable grant was found for
   `4e918250230594c7c09f26ab96cd664b7a392870`. Fresh official checks find
   `license=null`, no LICENSE/COPYING/NOTICE paths in its complete 101-entry
   tree, and no license field in pinned package metadata. The parent iART
   repository has GPL-3.0; that alone does not establish this separate
   submodule's terms. Obtain an applicable source license or written clarification,
   including adaptation/distribution and notice obligations. Sources:
   [indexer metadata](https://api.github.com/repos/TIBHannover/iart-indexer),
   [pinned tree](https://api.github.com/repos/TIBHannover/iart-indexer/git/trees/4e918250230594c7c09f26ab96cd664b7a392870?recursive=1),
   [parent license](https://github.com/TIBHannover/iart/blob/main/LICENSE).
2. **Original model archive:** the retained archive/inventory contains no license
   notices establishing rights for graphs/weights, classifier mappings, labels or
   text embeddings. The [installer's download link](https://raw.githubusercontent.com/TIBHannover/iart/main/install.sh)
   is not asset-specific permission. [OpenAI CLIP's MIT license](https://github.com/openai/CLIP/blob/main/LICENSE)
   does not establish every iART archive asset's provenance/terms. Record the
   applicable permissions, attribution and downstream-license requirements before
   lifting the hold. Do not apply the parent GPL label indiscriminately.
3. **Image rights:** the 17-image public subset has per-image Public Domain
   evidence; the user's 50-image set has no general redistribution clearance.
   Keep image bytes and generated previews local. Identifiers, hashes, scripts,
   rights evidence and concise findings are publication candidates.

No complete pinned-upstream text-file copy or long source-sequence match was
found across the unpublished history; 36 unique source blobs were checked for
eight consecutive substantive upstream Python lines exceeding 240 characters.
This bounded scan is not proof of independent authorship. Reviewed adapters
dynamically import original source from D:; **no vendored classifier/tokenizer
was found in Git**. Their external dependency does not itself prove the wrappers
are copied code. The user's licensing-before-publication requirement still holds.

History scanning covered **82 distinct changed blobs / 608,902 bytes** across all
18 commits. Largest blob: `services/iart-comparison/static/app.js`, 33,560 bytes.
No weights, archives, image binaries, database dumps, compiled binaries or caches
were found in that unpublished range. No new private-key/token/credential-URL
pattern was found. Plaintext PostgreSQL development passwords remain in example
schemas and historical evaluation config; they equal the pre-existing common-base
example value. This is not a “credential-free” certification. Keep actual instance
configuration private and confirm example values are not reused deployment secrets.
The earlier `055d9815` database-password commit is common/public ancestry, not a
new local-only commit; credentials must be considered across history, not just HEAD.

**Must remain outside publication:** `D:/vitrivr-iart/sources/**`, original model
archives, `D:/vitrivr-iart/models/**` (all classifier weights, mappings, labels,
Iconclass embeddings, CLIP pair and BPE asset), environments/caches, downloaded
datasets, evaluation output, generated screenshots, database backups and
`build/**`. Also exclude `example/**`, `instance/**`, root Word/PDF/lock files,
and the existing `FetchExportData.kt` edit. Unrelated binary documents were not
certified safe by inspecting their contents; they are excluded. Text-only
`source-sha256.json` and `collection.json` are provenance/input manifests, not
embedded weights or image datasets.

Preserve, but do not automatically publish, these refs/backups:

- `codex/tagging-before-iart-2026-11-12` → `862ce68d`.
- `codex/iart-tagging-complete-2026-11-13` → `c93e28a0`.
- `build/tagging-versions/2026-11-12-infrastructure-baseline.zip`; its saved
  SHA256 and both protected infrastructure hashes still match.

## Remote integration risks

The remote-only commits are `8cc33a60`, `508ba9e5`, `a9b9d069`, `57f4b5cf`,
`7c34d60e`: old five-topic evaluation and caption/candidate-pool work, not Mahdi's
clustering work. Read-only conflict analysis confirms conflicts in:

```text
example-configs/docker/schema.json
vitrivr-engine-module-fes/src/main/kotlin/org/vitrivr/engine/base/features/external/implementations/classification/ImageClassification.kt
vitrivr-engine-module-fes/src/main/kotlin/org/vitrivr/engine/base/features/external/implementations/classification/ImageClassificationExtractor.kt
```

There is also a semantic risk of reviving `evaluate-five-topics.ps1` and its
ingestion registration. A merge would carry all local experiments and held
runtime history. A direct push is non-fast-forward. Recommend a **separate
curated publication branch/worktree based on the current remote**, with reviewed
net changes and explicit conflict resolution, while leaving `team/image` and
all backups intact. This avoids rewriting the preserved local branch. It does
not remove already-public remote history or independently clear its contents.

## Documentation, tests and remaining technical work

Reused successful evidence without rerunning models: 50/50 Float32-exact image
vectors; 9/9 text vectors/token arrays/full rankings; maximum cosine-score error
`9.594946687174755e-8`; 10 format fixtures; fresh 17-image regression; 16 Kotlin
tests; API edge cases and actual browser comparison. Original errors/limitations
remain in the reports. The 41-file source snapshot, prior 25 investigation files,
JUnit/JSON/browser records, protected files and infrastructure ZIP are preserved.

Reproduction is documented in [verification](iart-project/verification.md),
[validation](iart-text-to-image-validation.md), setup/service READMEs and model
inventories. Essential publication gaps are **an approved source/asset acquisition
and license/notice contract**, an approved distributable collection or retrieval
manifest for outside evaluators, and a final publication commit-to-evidence map.
Current exact replay requires the local D: assets and original-source/runtime
proofs; code publication alone does not supply those prerequisites. The historical
licensing report also contains dated pre-retrieval observations: retain it as
history and use the current documentation index for the completed state.

No new basic-pipeline defect was established by this audit. Technical integration
still requires resolving the three conflicts, committing the current fixes/tests,
and checking focused tests after integration. Existing CMYK/semantic/77-token,
generic malformed-DSL error and ANN-index limitations remain documented; this
audit does not expand the tested behavior or claim full public-site equivalence.

## Proposed commits and commands — approval required, not executed

| Group | Proposed message |
|---|---|
| Separate upstream infrastructure patches | `Persist batched descriptors through the field writer`; `Ensure FES requests receive at least one attempt`; `Read the configured FES timeout parameter` |
| Remote obsolete-production cleanup | `Remove superseded caption and candidate tagging configuration` |
| Original tagging integration | `Integrate original iART classifiers with persisted provenance` |
| Tagging validation/demo | `Add independent iART tagging comparison and persistence checks` |
| Original semantic retrieval | `Add matched original iART sentence-to-image retrieval` |
| ICC correction and its tests | `Preserve original encoded images for configured CLIP ingestion` |
| Blank-input correction and its tests | `Return a client error for blank CLIP text queries` |
| Retrieval validation/demos | `Add production retrieval regression and comparison tools` |
| Documentation | `Document reproduction, numerical validation and publication constraints` |

Split ICC and blank-query **hunks** in `CLIP.kt`; whole-file staging would combine
the fixes. Keep test coverage with its corresponding fix. Do not recreate the
already-shared infrastructure commits on the fork branch.

After licensing clearance and explicit integration approval, the recommended
workflow begins as follows (the approved-path patch is a future reviewed artifact,
not a file claimed to exist now):

```powershell
git fetch origin
git worktree add -b codex/iart-publication C:/vitrivr/vitrivr-engine-publication origin/team/image
Set-Location C:/vitrivr/vitrivr-engine-publication
git apply --check D:/vitrivr-iart/publication-audit/approved-publication.patch
git apply D:/vitrivr-iart/publication-audit/approved-publication.patch
# Resolve only reviewed conflicts; select exact paths/hunks per group.
# git add -- <explicit reviewed paths> ; git add -p -- <shared files>
git diff --cached --check
git diff --cached --stat
# git commit -m '<approved group message>'
git log --oneline origin/team/image..HEAD
git diff --stat origin/team/image...HEAD
# After final review and separate explicit push approval only:
git push --dry-run origin HEAD:refs/heads/codex/iart-publication
git push origin HEAD:refs/heads/codex/iart-publication
```

Inspect every outgoing commit/tree, not only the final diff. Never use
`git add .`, `push --all`, `--mirror` or force-push. Do not push backup refs.
If preservation of all local experiment commits in the published branch is
required instead, obtain a separate reviewed reconciliation decision; the curated
branch recommendation intentionally retains them locally rather than publishing
their ancestry. **Wait for approval before any integration or publication.**
