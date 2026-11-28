# iART integration with the university team branch

Integration date: November 28, 2026. This is the current integration record for
`https://github.com/lexxani-dev/vitrivr-engine`, target branch `team/image`.
It supersedes the integration assumptions in the dated personal-fork publication
reports without rewriting their historical findings.

## Source identities and scope

| Item | Identity |
|---|---|
| Verified actual team base | `e5ed4bdbd5b74861aec27c73913f9bb85a66bb6c` |
| New local integration branch | `codex/iart-team-integration-20261128` |
| New worktree | `C:/vitrivr/vitrivr-engine-team-integration` |
| Reviewed source-only implementation | `feature/iart-integration`, `a1b6cb13d9f56346bf7855bd93e74df1927d7911` |
| Existing original checkout | `C:/vitrivr/vitrivr-engine`, `team/image`; preserved separately |
| Existing publication checkout | `C:/vitrivr/vitrivr-engine-publication`; preserved separately |

The new branch starts at the actual team tip. It transfers reviewed source
changes rather than merging or cherry-picking the personal fork's ancestry.
Consequently, the 62 inherited personal-fork commits from the earlier proposed
PR are not introduced as outgoing integration history. Existing branches,
archive refs and original research evidence remain preserved.

The prepared source delta contains 123 additions absent from the actual team
base. These are scoped source, tests, protocol wrappers, configuration examples
and documentation. Existing-file changes require explicit additive reconciliation;
the prepared tree is not copied over the team's tree wholesale.

## Preserving team functionality

The team implementation is the baseline, not a competing implementation to
replace. The intent is to preserve the following components byte-for-byte except
where an explicitly documented integration addition is necessary:

- Image-to-image retrieval and the team FES `DenseEmbedding` implementation.
- CLIP k-means clustering, clustering REST API and its documentation.
- Dockerfiles, compose setup, default Docker/FES ingestion and query configuration.
- Existing REST routes, startup wiring and thumbnail-export lookup fix.
- Original generic zero-shot classification and generic caption APIs.

The two generic classification files in the prepared tree are already equivalent
to the team's original versions after line-ending normalization. Their original
`classes`, `threshold` and `top_k` behavior is legitimate generic functionality;
it is not the superseded custom candidate-pool/caption workflow.

The team's default Docker ingestion must not be replaced by the prepared
personal-path example or made dependent on the optional iART services. The
reviewed registration additions are the `IartClassification` service entry and
the `IartLabelDescriptor` PostgreSQL registration. The typed blank-input catch
is scoped to the existing query handler and does not replace team REST routes.
Exact comparisons confirm all 20 team-contribution paths remain unchanged; the detailed preservation receipt is saved on D:.

## Embedding and service boundaries

| Field/service | Role | Compatibility boundary |
|---|---|---|
| Team `clip` | Existing FES `DenseEmbedding` image/text retrieval and clustering | Preserve the team's checkpoint, field, cosine semantics and configuration |
| iART `iartclip` | Original matched iART image/text encoder pair | Separate field and original assets; 512 dimensions alone do not establish checkpoint equivalence |
| iART `iarttags` | Five original classifiers and provenance-aware descriptors | Original labels, preprocessing, thresholds and scores |
| Model service `5006` | Optional original-classifier bridge | Separately acquired external source/assets on D: |
| Model service `5007` | Optional original matched CLIP bridge | Separately acquired external source/assets on D: |
| Team Docker API host `7071` | Existing team deployment | Reserved and unchanged |
| New tagging example API `7072` | Local opt-in iART tagging example | Avoid collision with the team API |
| New retrieval example API `7073` | Local opt-in iART semantic example | Avoid collision with the team API |

Do not combine vectors from different checkpoints merely because dimensions
match. The original iART models, algorithms, parameters, thresholds,
preprocessing and ranking behavior are not tuned during this integration.

ICC correction remains opt-in through `imageInput=source`: original encoded
image bytes reach the original iART decoder. Default decoded-content CLIP
transport and unrelated extractors retain their existing behavior. Blank-query
validation rejects the original upstream whitespace cases without modifying
valid text. Tag-based search and semantic sentence retrieval remain distinct.

## Infrastructure reconciliation

| Component | Selected resolution | Final verification |
|---|---|---|
| `AbstractBatchedExtractor.kt` | Preserve the team's single batch persistence operation; never add a second per-retrievable write | Team source unchanged; 3 persistence regressions pass |
| `FesExtractor.kt` | Preserve team context-to-field-to-default fallbacks and corrected timeout lookup | Team source unchanged; 7 configuration regressions pass |
| `AbstractApi.kt` | Retain the minimum-attempt guard for single and batched requests | Two coerceAtLeast(1) guards; 7 request-attempt regressions pass |

The historical fixes `8a305703`, `a154e2bd` and `a4c0c2ee` describe independent
infrastructure requirements. Their behavior must be preserved alongside the
team's improvements; retaining both persistence call sites would duplicate
writes rather than preserve two contributions. Focused tests must check the
combined behavior, not infer correctness from conflict markers disappearing.

## Superseded experiments and source-only provenance

Custom caption-derived/static-vocabulary additions, BLIP/BLIP2/ViT-GPT2 test
pipelines, Qwen generation, custom candidate pools, diversity selection and
five-topic experiments remain archived rather than active. They are not
reintroduced by inheriting the personal fork's history. Team generic
classification configuration is retained.

The archive ref `codex/tagging-before-iart-2026-11-12` remains at `862ce68d`.
It preserves the local experimental line; the divergent remote experiments
remain separately preserved in their original history and existing backups.
No archive branch is selected for publication.

The reviewed Kotlin integration, transport adapters, comparison UI, tests and
setup wrappers are independently authored publication candidates. Existing
bounded provenance checks identified no specific copied, translated or adapted
original iART implementation in these authored sections; this is not a universal
proof of authorship. Actual original plugins and models are loaded externally
at runtime, so the complete running system is not an independent reimplementation
of every original classifier.

External iART source, graphs, weights, mappings, label files, embeddings,
tokenizer assets, datasets, private configuration, caches and backups stay on
D: or in preserved local storage. New iART example schemas contain credential
placeholders. No external assets are vendored into this source integration.
Unclear asset-redistribution permissions do not automatically prohibit
publishing independent source. Applicable external dependency permissions,
notices and actual redistribution remain separate questions.

The team repository already has inherited example/development configuration and
historical objects. Do not claim that a scoped source-only integration certifies
all inherited history as credential-free. Final outgoing-history and backup
reachability checks must distinguish already-public team objects from newly
introduced objects. Backup handling and final findings are recorded below by
the integration task.

## Verification and scientific limits

Previously completed original-iART evidence is reused: 50/50 Float32 image-vector
parity, nine matching text/token/full-ranking comparisons, ten format fixtures
and the seventeen-image regression. These are existing independent-reference
results, not newly rerun combined-team evaluations.

| Verification surface | Method | Observed combined result |
|---|---|---|
| New branch ancestry and scoped outgoing history | Compare against the verified actual team base | Team tip is an ancestor; 72 old personal-fork/preparation commits excluded |
| Team source/configuration preservation | Exact file comparisons and reviewed additive changes | All 20 team-contribution paths unchanged; additive iART registration only |
| Descriptor persistence and fallback/minimum-attempt behavior | Focused regression tests | 17/17 pass |
| iART adapter/tag search/sentence transport | Existing lightweight tests | 16/16 Python tests pass; synthetic models/outputs, no learned assets |
| CLIP source/blank query and API handling | Existing Kotlin regression suites | 16/16 pass, including actual embedded HTTP query handling |
| Image-to-image/FES and clustering compatibility | Focused combined tests and available environment | 11/11 pass: actual clustering/handler, synthetic vectors, loopback FES protocol |
| Live original classifiers and full public-site equivalence | Not inferred from unit tests or old parity runs | Not newly exercised by this preparation |

Mocked protocol tests, in-process API tests, synthetic embedding clustering,
actual live-service checks and full end-to-end model runs must be labelled
separately in the final results. No semantic-accuracy improvement or complete
public deployment reproduction is claimed. Unavailable services/assets should
be reported as limitations, not silently counted as passing integration.

## Final integration receipt

**Combined source integration is complete locally.** All 44 focused Kotlin tests
and 16 Python tests pass (60 total, zero final failures/errors/skips). The server
and all dependent modules compile, and the server distribution is installed.
The final report/index commit follows the implementation commits below; its
exact SHA is recorded in the final D: state/commit ledger.

| Implementation commit | Purpose |
|---|---|
| `d0e2f8af4c8d819e4fcb489a34a5f91b49c7b4d9` | Retain minimum FES attempts with team configuration fallbacks |
| `94d2161b3c345439a302a6794102054029274c35` | Integrate original iART tagging alongside team FES pipelines |
| `8ba817c93b8872611416a1d2fff5dde8c643e1b3` | Add original tagging reference and tag-search comparison |
| `15dc2f6c29ee4f42b651341489a30ce7f923b852` | Add isolated original CLIP sentence retrieval and comparison |
| `436e5ab6919c2ac0de37c704d3830d0c40144ff6` | Preserve original image bytes for optional iART CLIP ingestion |
| `0cee99d2e6310a9517d5b193514c5da495d3a599` | Validate blank iART text without changing team query endpoints |
| `733ad7f0209549467f75b0304f558bc94cd258f6` | Add bounded public iART comparison and provenance tools |
| `d389bf06420ab092c59f2cae524ebe2143c28bdb` | Preserve scientific tooling and exclude local execution assets |
| `6cc16dd538157e0c6d560c01d96e7e361b07b1bb` | Verify team persistence, FES routing and clustering coexistence |

### What was actually exercised

- Three actual batching/persistence tests use a recording writer, not PostgreSQL.
- Seven configuration tests exercise the real FES extractor fallback precedence.
- Seven attempt tests exercise the actual single/batched retry control flow.
- Four tests run the unchanged clustering algorithm on synthetic embeddings.
- Four tests invoke the real clustering HTTP handler through embedded Javalin,
  including `clip`/`iartclip` isolation; descriptor storage is in memory.
- Three tests exercise the actual team DenseEmbedding image/text and mixed-batch
  routing through a loopback asynchronous FES protocol stub. They do not prove
  live model accuracy or PostgreSQL nearest-neighbour behavior.
- The previous 16 Kotlin iART transport/query tests and 16 synthetic Python
  adapter/tag-search/transport tests pass in the new team-based worktree.

Docker's daemon pipe was unavailable. Team PostgreSQL (5434), local PostgreSQL
(5432), team FES (8889), and team API (7071) were unreachable in bounded TCP
checks. Original model/comparison services were also unreachable. No Docker
services or learned models were started. Therefore live Docker/FES/PostgreSQL,
new classifier inference, and live image-to-image ranking were not exercised.
The previous independent original-iART numerical evaluations are preserved and
reused as earlier evidence, not relabelled as a new combined end-to-end pass.

The default Docker stack remains the team's stack. Optional iART examples use
7072/7073 and separately acquired services/assets; iART is not silently added to
the default Docker ingestion pipeline. Deploying an iART bridge from inside a
container also requires a reachable host address in private configuration;
container loopback is not the host's loopback. Checkpoints/fields remain distinct.

### Build and test reproduction

The offline build reuses the exact existing FES OpenAPI spec (SHA256
`50777aebc52f089bfef2cceeb61bb5cf9ab8bc10743ac25d6fd1b55ff4f35898`)
at `vitrivr-engine-module-fes/build/api-client-spec/openapi_spec.json`, skipping
only its network download task. No build configuration was modified. Existing
Windows OpenAPI-reference and deprecation warnings are retained in the logs.

```powershell
.\gradlew.bat :vitrivr-engine-core:test --tests '*AbstractBatchedExtractorPersistenceTest' :vitrivr-engine-module-fes:test --tests '*FesExtractorConfigurationTest' --tests '*AbstractApiMinimumAttemptTest' --tests '*TeamDenseEmbeddingCompatibilityTest' :vitrivr-engine-module-features:test --tests '*CLIPSourceInputTest' --tests '*CLIPTextInputTest' --tests '*CLIPKMeansCompatibilityTest' :vitrivr-engine-server:test --tests '*CLIPQueryValidationTest' --tests '*ClusteringCompatibilityTest' :vitrivr-engine-server:installDist --offline --no-daemon -x :vitrivr-engine-module-fes:downloadOpenApiSpec
```

The first combined invocation passed 36 Kotlin tests and compiled/installed the
server, but server discovery rejected a new test's `@AfterEach` return type.
The fixture was corrected to return Unit before it was committed; the final
server-only rerun passed all eight HTTP tests. Original failure XML/logs remain
on D:. Production code was not changed to satisfy that harness correction.

### Source/history safety and preservation

The reviewed outgoing source objects are text only: no original iART source,
model weights, label/embedding assets, image datasets, generated binaries,
backups or private configuration are introduced. New example JSON passwords are
placeholders. Pattern checks found no new private-key/access-token/credential
URL matches. This is a scoped check, not a guarantee about every inherited team
object or proof of authorship. Model/dependency permissions remain documented
separately; independent source publication does not redistribute those assets.

The inherited team database-backup copy was moved ONLY from this new worktree
to `D:/vitrivr-iart/team-integration/2026-11-28/preserved-team-iart-demo.backup`
after hash verification. Original checkout copies, existing backups and the
already-published team history remain intact. No new database-backup object is
introduced; the active source-only tree excludes that copy. No teammate code or
Docker configuration references that backup path.

Both existing worktrees and all their recorded dirty/untracked file hashes
remain unchanged. The archive branch remains `862ce68d`, and original ZIPs and
previous numerical artifacts were not modified. All old local/remote branch
refs remain unchanged. The new branch has no upstream configured. No push,
force-push, PR, reset, rebase or history rewrite was performed.

### New integration findings

| Record | Finding and selected response | Status |
|---|---|---|
| INT-001 | Descriptor writes overlap semantically; retain one team batch write rather than add both implementations | Team source retained; 3 tests pass |
| INT-002 | Preserve team FES fallback chains; add only missing minimum attempts | Team fallback source retained; 14 tests pass |
| INT-003 | Prepared iART API port collided with team host 7071; isolate new examples 7072/7073 | Configuration-only correction, team Docker unchanged |
| INT-004 | New HTTP fixture lifecycle returned Javalin, preventing discovery; return Unit | Test-only fix; all 8 server tests pass, initial evidence retained |
| INT-005 | Live services unavailable; distinguish algorithm/protocol/HTTP checks from live model/database integration | Remaining deployment verification limitation |

### Durable artifacts and remaining risks

Evidence directory: `D:/vitrivr-iart/team-integration/2026-11-28/`.
It contains this full report, Git status and commit ledger, source/history safety
and teammate-preservation manifests, JUnit XML, Python/build logs, environment
observations, the preserved backup and verified Git bundles. The final bundle
contains the completed branch and full reachable history. A reviewed PR body and
exact publication commands are prepared there but not executed.

Remaining verification is a live combined Docker/FES/PostgreSQL and model-backed
smoke test when those services are available. Historical original-model semantic
limitations, incomplete public-iART provenance/coverage, and external asset
redistribution conditions remain as previously documented. Before publication,
recheck the team tip; the final check in this task still returned `e5ed4bdb`.
The proposed personal-fork branch was absent at verification time.

## Proposed publication commands — not executed

After the completed branch has been reviewed and publication explicitly approved:

```powershell
git -C C:/vitrivr/vitrivr-engine-team-integration push --dry-run https://github.com/vajiheeee/vitrivr-engine.git codex/iart-team-integration-20261128:refs/heads/feature/iart-team-integration
git -C C:/vitrivr/vitrivr-engine-team-integration push https://github.com/vajiheeee/vitrivr-engine.git codex/iart-team-integration-20261128:refs/heads/feature/iart-team-integration
```

Pull request source: `vajiheeee/vitrivr-engine:feature/iart-team-integration`.
Pull request target: `lexxani-dev/vitrivr-engine:team/image`.

A proposed CLI command, also requiring separate approval, is:

```powershell
gh pr create --repo lexxani-dev/vitrivr-engine --base team/image --head vajiheeee:feature/iart-team-integration --title "Integrate original iART tagging and semantic retrieval" --body-file D:/vitrivr-iart/team-integration/2026-11-28/pull-request-body.md
```

The PR body file has been prepared on D: for review; no PR command has been executed. Never force-push, publish backup refs, reset an
existing branch or rewrite preserved research history. Reverify the target tip
before publication; new teammate commits require another integration review.
