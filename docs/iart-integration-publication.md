# Source-only iART publication preparation

Prepared November 18, 2026. Worktree: `C:/vitrivr/vitrivr-engine-publication`.
Branch: `feature/iart-integration`; verified base:
`7c34d60e1553d1ec76b0a54ba7527f65b9691412` (`origin/team/image`).

**The final source-only implementation is prepared and focused regressions pass.**
No push, force-push, history rewrite or original `team/image` modification occurred.
The branch intentionally has no configured upstream, avoiding an accidental
push to the original remote branch. User review/approval remains required.

## Prepared implementation commits

The following implementation commits precede this completion-documentation commit.
The final HEAD and complete commit ledger are recorded in the D: preparation
receipt; the documentation commit can also be identified using `git log`.

| Commit | Purpose |
|---|---|
| `bc79cb370ce6461e269df6a0ef5610640460e3ad` | Remove superseded custom tagging and five-topic evaluation |
| `6fe46eaeba0804632383e3f8ed87670febac5d68` | Integrate original iART classifiers with persisted provenance |
| `3ddae842fe9aff27fc204050f120ce4e6db8c56f` | Add independent tagging reference and comparison checks |
| `fe035f2774321c7bdc568dc73f546c871f2be208` | Add original matched CLIP sentence retrieval and comparison |
| `1d8b275c7355cc9c36d8abbd10bbec007d304466` | Add bounded public iART retrieval comparison tools |
| `8d1bde6313215cb0846ba011256eeb9f34de39e2` | Preserve original encoded images for configured CLIP ingestion |
| `92c76f6dd74517ceddaf2a0f2680d9fb34a91d2e` | Return a client error for blank CLIP text queries |
| `05329e436105504fe4749470ad9eeb38a1e70267` | Preserve retrieval regression tools and scientific project documentation |
| `73e75f2f411a81a1eb08975cd76b0c35e94f5a1c` | Prepare source-only packaging and private runtime configuration |

Tagging and sentence retrieval remain separate commits. ICC transport and blank
validation are separate commits with their corresponding tests. All five original
classifiers, provenance/persistence, tag search, matched CLIP sentence retrieval,
comparison demos and research documentation are retained. Official classifiers,
model assets, preprocessing, thresholds, scoring and ranking are unchanged.

## Archived implementation and preserved history

- `codex/tagging-before-iart-2026-11-12` remains exactly
  `862ce68df2863fc61835f3292437ae41228fa7b7`. It includes the complete local
  custom implementation and all five local experiment stages, including
  BLIP/BLIP2/ViT-GPT2 scripts, Qwen/diversity code, candidate configuration and results.
- The five remote-only experiments are not ancestors of that fixed archive ref.
  All five remain ancestors of this publication branch through its verified base.
- Existing `build/tagging-versions/2026-11-12-v1-862ce68d/tagging-v1.zip` passed
  12/12 manifest/hash and archived-source comparisons. SHA256:
  `5698167017220e218553cd5a9cf11835104ff779bb4153cbf0fed2c62dc8b2db`.
- Independent infrastructure ZIP remains unchanged, SHA256:
  `0cb4869922df329f92a140891d345cc12fb7ea566ab41a05ccb94c28e504e5dd`.
- A verified complete Git bundle additionally preserves original local, archive,
  tagging-milestone, remote-image and Mahdi clustering refs at
  `D:/vitrivr-iart/publication-preparation/2026-11-18/preserved-history.bundle`.
- Original branch/HEAD and all 136 recorded dirty/untracked file hashes are
  unchanged. This includes the user's `FetchExportData.kt` edit. Mahdi's
  `origin/codex/clip-clustering` remains `b58f10bb3df1916d31d0727a87a7dec82aafb666`.
  No backup ref is selected for publication.

## Removed obsolete active functionality

The cleaned classification files match the cached original vitrivr generic
baseline (normalized text). Original `classes`, `threshold`, `top_k`, zero-shot
classification and generic caption APIs remain available; they predate the
custom experiments and are not the obsolete candidate-generation additions.

The active publication tree excludes custom caption/candidate-pool orchestration,
BLIP/BLIP2/ViT-GPT2 experiment scripts, Qwen semantic generation, diversity selection,
custom vocabulary configurations/results and the five-topic evaluation script,
ingestion configuration and registration. The final source/configuration scan
found zero obsolete model/candidate/evaluation identifiers. Historical reports
retain those names and their scientific findings deliberately.
No experiment-exclusive Gradle dependency existed to remove; original generic
and final iART runtime dependencies are retained.

## Infrastructure fixes — individually verified

All three commits are ancestors of the final publication branch. Each final file
matches its corresponding fix commit after line-ending normalization.

| Commit | File | Verified behavior |
|---|---|---|
| `8a3057030a3284c17fe8ba4092dee09119656329` | `AbstractBatchedExtractor.kt` | `DescriptorWriter`, lazy field writer and `writer?.addAll(descriptors)` retained |
| `a154e2bd9b89cc853728dcbfb821fef0873214e3` | `AbstractApi.kt` | `retries.coerceAtLeast(1)` retained in both single and batched analysis |
| `a4c0c2ee71185a0d864a9e6a08fae9a524d77d38` | `FesExtractor.kt` | `ExternalFesAnalyser.TIMEOUT_MS_PARAMETER_NAME` lookup retained |

Exact paths and final LF-normalized hashes are in the D: source-verification
receipt. These independent fixes were not recreated or reverted during cleanup.

## Source-only provenance and packaging

The [current source-only notice](iart-source-only-publication.md) distinguishes
independently authored integration/wrappers from external original plugins and
models loaded at runtime. Focused review identified no specific copied,
translated or adapted original iART implementation in the retained authored
sections. This is bounded evidence, not a universal proof of authorship.
Unknown model-redistribution permissions do not automatically block publication
of independent source. External source/asset permissions and dependency
obligations remain separate; no original source or assets are vendored here.

New example schemas contain a clear private-configuration placeholder rather than
the former local demo password. Existing D: runtime schemas were not changed.
Private configuration and historical/machine-specific evaluator requirements are
documented. New ignore rules exclude local input/model/environment/backup files.

A pre-existing 22,085-byte tracked database-backup copy was moved from the NEW
worktree to `D:/vitrivr-iart/publication-preparation/2026-11-18/preserved-iart-demo.backup`;
its hash matches the untouched copy in the original checkout. The active
publication tree excludes it. **Its blob and prior demo configuration remain in
already-published inherited remote history.** This task does not sanitize or
rewrite that history, and cannot certify all inherited history as source-only
or credential-free. Newly introduced publication blobs contain no model assets,
image datasets, database backups, caches or compiled binaries.

## Focused regression results

| Suite | Tests | Result |
|---|---:|---|
| Synthetic TorchScript adapter boundary | 3 | Pass |
| Tagging comparison and tag-search semantics | 9 | Pass |
| Sentence/base64/UTF-8 transport | 4 | Pass |
| Kotlin CLIP source transport | 6 | Pass |
| Kotlin blank-text/UTF-8 validation | 6 | Pass |
| Actual HTTP query-handler validation | 4 | Pass |
| **Total** | **32** | **Zero failures/errors/skips** |

The server distribution installation also succeeded. Full model evaluations were
not repeated: previous 50-image parity, nine complete rankings, ten format
fixtures and seventeen-image regression evidence remain preserved. The production
and test source files match the successful implementation, apart from the
intentional example credential placeholders and new publication documentation.

The first fresh-worktree offline build stopped at the existing FES OpenAPI
network-download task. The exact successful cached spec was reused (SHA256
`50777aebc52f089bfef2cceeb61bb5cf9ab8bc10743ac25d6fd1b55ff4f35898`), skipping
only that download task. No build/production source was changed. The generator
emitted existing Windows reference-resolution/deprecation warnings; compilation,
16 Kotlin tests and installDist nevertheless succeeded in 2m33s.

```powershell
.\gradlew.bat :vitrivr-engine-module-features:test --tests '*CLIPSourceInputTest' --tests '*CLIPTextInputTest' :vitrivr-engine-server:test --tests '*CLIPQueryValidationTest' :vitrivr-engine-server:installDist --offline --no-daemon -x :vitrivr-engine-module-fes:downloadOpenApiSpec
```

## Preparation findings and reproduction boundary

| Record | Observation / response | Status |
|---|---|---|
| PUB-001 | Fresh offline build requires the existing cached FES OpenAPI spec; exact hash and command recorded, no build rewrite | Focused build passes |
| PUB-002 | Database backup already exists in inherited public history; preserve outside active tree and do not claim historical erasure | Active-tree exclusion complete; inherited-history limitation remains |
| PUB-003 | Example credentials must remain private; placeholders replace demo password and private D: configuration is documented | Source packaging complete; private setup required for new live runs |
| PUB-004 | Fixed local archive does not include divergent remote experiments | Local ZIP/ref verified; remote five retained in branch ancestry and Git bundle |

Evidence directory:
`D:/vitrivr-iart/publication-preparation/2026-11-18/` contains source verification,
JUnit XML, Python/build results, cache provenance, preserved backup/bundle and
final Git/source-state receipts. Original historical reports remain unchanged.
The source-only branch is ready for review; no push has been performed.
