# Original iART dependencies: licensing and retrieval provenance audit

Reviewed on 2026-11-12. The independent reference and vitrivr must use indexer
revision `4e918250230594c7c09f26ab96cd664b7a392870` and the same archived assets.
This audit records the available evidence; it does not establish permissions that
upstream has not stated.

## Licensing status: unresolved; do not push

The user's requirement makes resolution of licensing blockers a condition of
pushing this work. That condition has not yet been satisfied. Keeping original
source and models outside Git avoids redistributing those files in a code push,
but does not itself resolve their licensing.

| Component | Evidence | Status |
|---|---|---|
| vitrivr-engine | Existing repository `LICENSE`: MIT | Existing project license; no change |
| Parent iART repository | Explicit GPL-3.0 license file | Identified for the parent repository |
| Separate pinned iart-indexer submodule | No LICENSE/COPYING/NOTICE path in the complete 101-entry pinned tree; no license field in pyproject.toml or license statement in README; GitHub repository license metadata is null | An explicit grant covering this separate source has not been found |
| Original CPU model archive | Installation script supplies its download link; complete archive scan finds no LICENSE/COPYING/NOTICE member | Rights for the distributed graphs, weights, label mappings and text embeddings have not been established |
| Original CLIP software | OpenAI CLIP repository has an MIT license | This does not by itself establish terms or provenance for every iART archive asset |

Further checks found no entries in the indexer's GitHub issue or release
collections and no history at `LICENSE` or `LICENSE.md`. Those observations are
limited to the public repository; they cannot establish whether a grant exists
elsewhere. No maintainer has been contacted and no issue or message has been
posted. The parent GPL file is not an explicit statement that its separate
submodule and every model archive are covered.

An upstream clarification needs to identify the applicable license or permission
for the pinned indexer source and each model/label/embedding asset, including any
attribution, redistribution and downstream-license requirements. An explicit
grant or applicable existing license is needed to close the blocker. We must not
label the blocker resolved merely because files are publicly downloadable or
the local demo runs. GitHub's own documentation distinguishes public viewing and
forking from an explicit software license.

The currently inspected archive is 2,052,221,907 bytes with SHA256
`91d75a39c501cb8106e54bdf1e201ddff0410a395f0f2fe511ac9192c65a553c`.
Asset hashes and notice findings are recorded on D: in
`D:/vitrivr-iart/sha256-inventory.json`. No original source, learned weights,
mapping datasets or embeddings are included in this comparison UI directory.

## Semantic retrieval: checkpoint equivalence is not established

The pinned original CPU configuration uses a separate matching pair for semantic
retrieval. The original archive contains these members:

| Original archive member | Bytes |
|---|---:|
| models/clip_image/clip_image.pt | 605657540 |
| models/clip_text/clip_text.pt | 605656553 |
| models/clip_text/bpe_simple_vocab_16e6.txt.gz | 1356917 |

These are different paths from the tagging classifier's
`iconclass_clip/clip_image.pt` and precomputed Iconclass text embeddings.
Only the eleven tagging assets were extracted during the tagging integration;
the semantic retrieval pair was not installed as part of that task.

The original `feature/clip_image.py` plugin (version `0.4`) uses the configured
original resize helper, a 224-pixel center crop, the archived graph, and final L2
normalization. The original `image_text/clip_text.py` supplies the original BPE
tokenizer, 77-token context and final L2 normalization. Their outputs, distance
measure and ranking must all be matched to compare semantic retrieval faithfully.

The existing FES container's image identifier is
`faberf/featureextractionserver:open_clip_vit_b32-latest`; the existing local
tagging configuration also names `open_clip_vit_b32`. This identifies a model
family but does not establish identical checkpoint weights, training data,
tokenizer, normalization or preprocessing to iART's archived pair. The existing
`CLIP` analyser delegates to another external service; its Kotlin wrapper does
not establish those asset identities either. No image-to-image or clustering
code was changed for this audit.

The lightweight comparison should therefore label its immediate search as
**full-text matching over classifier tags/metadata**. It must not describe that
search as CLIP semantic text-to-image retrieval or claim that its result ordering
reproduces iART's Elasticsearch ranking. Semantic comparison remains unavailable
until the original matching encoder pair is deployed and independently checked
on both sides. This avoids starting a separate retrieval refactor during the
tagging comparison.

## Primary evidence

- [Parent iART GPL-3.0 license](https://github.com/TIBHannover/iart/blob/main/LICENSE)
- [Parent's pinned indexer submodule](https://api.github.com/repos/TIBHannover/iart/contents/indexer)
- [Complete pinned indexer tree](https://api.github.com/repos/TIBHannover/iart-indexer/git/trees/4e918250230594c7c09f26ab96cd664b7a392870?recursive=1)
- [Pinned package metadata](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/pyproject.toml)
- [Indexer repository metadata](https://api.github.com/repos/TIBHannover/iart-indexer)
- [Indexer LICENSE history](https://api.github.com/repos/TIBHannover/iart-indexer/commits?path=LICENSE)
- [Indexer LICENSE.md history](https://api.github.com/repos/TIBHannover/iart-indexer/commits?path=LICENSE.md)
- [Indexer issues](https://api.github.com/repos/TIBHannover/iart-indexer/issues?state=all)
- [Indexer releases](https://api.github.com/repos/TIBHannover/iart-indexer/releases)
- [Original CPU asset installation script](https://github.com/TIBHannover/iart/blob/main/install.sh)
- [Original CPU configuration](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/config.json)
- [Original image feature plugin](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/feature/clip_image.py)
- [Original text feature plugin](https://github.com/TIBHannover/iart-indexer/blob/4e918250230594c7c09f26ab96cd664b7a392870/src/iart_indexer/plugins/image_text/clip_text.py)
- [OpenAI CLIP license](https://github.com/openai/CLIP/blob/main/LICENSE)
- [GitHub documentation on repository licensing](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
