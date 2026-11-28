# Completed iART tagging milestone preservation and push audit

Audit date: November 13, 2026. This records local repository state before the M1
semantic text-to-image work. **No push is authorized:** upstream source/model
licensing remains unresolved.

## Preserved milestone and history

The completed tagging and comparison milestone ends at
`c93e28a0ae1b0078a21b43961b9ab318a89b3903` on `team/image`.
Local milestone branch `codex/iart-tagging-complete-2026-11-13` also points at
that exact commit, preserving the accepted tagging boundary independently of
new text retrieval commits.
The earlier implementation is preserved by local branch
`codex/tagging-before-iart-2026-11-12`, pointing at
`862ce68df2863fc61835f3292437ae41228fa7b7`, and remains in the branch's ancestry.
No reset, history rewrite or obsolete-model restoration is required.

The initial remote-tracking ref was stale. A read-only remote check and fetch
on November 13, 2026 established that `origin/team/image` now points at
`7c34d60e1553d1ec76b0a54ba7527f65b9691412`. Its common ancestor with the local
tagging milestone is `b523a23059295402b61713432398746bb6fe779e`.
**The histories diverge: eleven local-only commits and five remote-only
commits at the tagging boundary.** Fetching updated the remote-tracking ref;
it did not merge, reset, rebase or change the working branch.
The remote head was rechecked on November 15, 2026 and remained `7c34d60e`.

The eleven local-only commits are:

| Commit | Purpose |
|---|---|
| `6b8f176e` | Earlier configurable vocabulary experiment |
| `85481afe` | Earlier isolated two-image evaluation |
| `055edc9c` | Earlier semantic tag results |
| `6429368a` | Earlier local vision-model experiment |
| `862ce68d` | Earlier semantic configuration documentation |
| `61a7dbc1` | Remove obsolete dynamic tagging experiments |
| `f9849778` | Original iART runtime with external CPU assets |
| `f7a472f2` | Persist original concepts and classifier provenance |
| `52a2d9ba` | Bounded original-output/PostgreSQL parity test |
| `6e674e31` | Independent real RedisAI reference |
| `c93e28a0` | Local comparison demo and numerical checks |

The first five are historical experiments superseded by the later cleanup, not
the active tagging architecture. The six later commits are the accepted original
iART tagging and comparison work.

The freshly fetched remote-only commits are:

| Commit | Purpose |
|---|---|
| `8cc33a60` | Add automatic five-topic evaluation pipeline |
| `508ba9e5` | Register five-topic image evaluation pipeline |
| `a9b9d069` | Add automatic five-topic accuracy evaluation |
| `57f4b5cf` | Add configurable candidate pool parameter for dynamic tagging |
| `7c34d60e` | Merge caption candidates with configurable OpenCLIP candidate pool |

These remote commits change `evaluate-five-topics.ps1`,
`example-configs/docker/ingestion-image-eval.json`,
`example-configs/docker/schema.json`, `ImageClassification.kt` and
`ImageClassificationExtractor.kt`. The schema and two classification source
files overlap the completed local tagging cleanup. The remote candidate/caption
approach must not be silently restored over the accepted original-iART methods.

A normal push of the current divergent local history would be rejected as
non-fast-forward. Before any future push, the two histories need explicit,
reviewable reconciliation that preserves their commits and the accepted local
tagging behavior. No force push, reset, merge, rebase or cherry-pick is performed
by this audit. Licensing resolution and user push approval are additional
conditions, not substitutes for reconciling the divergence. Remote state must
be checked again when an actual push is being prepared.

The accepted tagging changes include the original-iART bridge/setup, classifier
API/analyser/extractor, `IartLabelDescriptor`, PostgreSQL provider registration,
tagging configuration/documentation, bounded parity test, independent RedisAI
runner/setup, and the local comparison UI/tests. The cleanup also deletes the
obsolete Qwen/caption/vocabulary/diversity experiment components and evaluation
artifacts. These deletions belong to the completed tagging history and must not
be dropped accidentally when preparing a later push.

Semantic retrieval commits must be new commits after this boundary and clearly
describe retrieval scope. Do not amend completed tagging commits to include
text retrieval changes.

## Independent infrastructure backup

The independent backup exists at:

```text
C:/vitrivr/vitrivr-engine/build/tagging-versions/2026-11-12-infrastructure-baseline.zip
```

It is 4,458 bytes and has SHA256:

```text
0cb4869922df329f92a140891d345cc12fb7ea566ab41a05ccb94c28e504e5dd
```

Its two source entries and preservation manifest were inspected. The archived
source bytes match the current protected baseline exactly:

| File | SHA256 |
|---|---|
| `AbstractBatchedExtractor.kt` | `0625dd3911935d1ae276b737b10e1c1ffbe00253647ac4b81bc4fafafd6a9542` |
| `AbstractApi.kt` | `fce2ffcf1247891c5b37acb334f113f87172490371067bdc280140d14b62d77d` |

The persistence fix includes `DescriptorWriter`, the lazy field writer and
`writer.addAll(descriptors)`. The retry fix ensures at least one attempt in both
single and batched analysis. Their commits, `8a305703` and `a154e2bd`, are already
ancestors of both local HEAD and freshly fetched `origin/team/image`; they do not need
to be re-created as new retrieval commits. Preserve the ZIP independently; it
is an ignored local backup, not a generated archive to add to Git.

## Files outside eventual source pushes

Do not stage original model weights, caches, Python environments, source
downloads, datasets, transport PNGs, generated reports, screenshots or runtime
configuration from D:. Do not stage unrelated local documents, `example/`,
`instance/`, Word lock files, or the user's existing uncommitted
`FetchExportData.kt` edit as part of tagging or retrieval commits.

The local backup branch is preserved; a future push of `team/image` does not
require separately publishing that backup ref. Mahdi's clustering branch and
image-to-image retrieval work are independent; this task does not merge or
modify them. Recheck the final scoped Git diff and remote state after licensing
is resolved and the user explicitly approves a push.
