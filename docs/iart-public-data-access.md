# Public iART image access and bounded evaluation rights

Audit date: November 15, 2026. This note concerns public collection access and
image rights, separately from the unresolved original indexer/model licensing
recorded in `services/iart-comparison/LICENSING.md`.

## What public access establishes

The public homepage at `https://www.iart.vision/` is accessible without signing
in. A direct request to `/robots.txt` returned HTTP 200 with the same HTML SPA
shell as the homepage, not a robots policy. This is neither a usable allow/disallow
policy nor an image-reuse license. The pinned frontend footer links only to TIB's
imprint and privacy statement; it does not publish an image-dataset license.

The public TIB terms URL inspected during this audit returned an access-denied
page protected by Anubis. No challenge or access restriction was bypassed, and no
terms acceptance or account operation was performed. A missing readable policy
must not be represented as explicit permission.

The historical backend defines collection visibility as `V` (Visible), `A`
(Authenticated) and `U` (User), with `U` the default. Its collection list/add/remove
operations require authentication. Its route list contains ordinary search/get
and collection-management endpoints, not an unrestricted public collection-dump
endpoint. These source observations do not prove the current deployment's full
policy, but they establish a clear boundary: use anonymous results that the
public UI actually returns; do not guess private IDs, authenticate unexpectedly,
enumerate another user's collection, or treat a cached media URL as a license.

## Image and metadata rights are distinct

The original iART paper describes openly licensed source collections including
Rijksmuseum and Wikidata. That historical statement is useful provenance, not a
blanket license for every record returned by today's deployment.

| Source of a selected public result | Evidence and evaluation consequence |
|---|---|
| Wikidata metadata | Wikidata's structured data are CC0. That does not establish the copyright/license of an externally linked photograph. Follow the image's source file page. |
| Wikimedia Commons image | Reuse/download is supported subject to the individual file's stated license. Record the actual creator, file-description URL, license URL/version, credit and relevant restrictions. CC BY/CC BY-SA attribution and applicable ShareAlike requirements remain relevant. |
| Rijksmuseum image | Its official data service says most images are downloadable for personal/commercial use when their copyright notice identifies Public Domain or CC0; it also states some items are restricted. Verify the selected object's notice rather than applying that policy to every item. |
| Another provider, missing rights or a restricted object | Public search visibility alone is insufficient. Keep metadata/source links and record the restriction; do not download or redistribute image bytes based solely on the iART result. |

Commons recommends checking each file's rights and distinguishes the original
creator from the uploader. It also notes possible non-copyright restrictions.
Its technical guidance says hotlinking still has the same license obligations
and discourages a live search proxy that repeatedly redirects searches to
Wikimedia. A bounded, cached, one-item-at-a-time evaluation with retained credit
is different from exposing an unbounded scraper or redistributing a dataset.

## Bounded acquisition procedure

The user has authorized a manageable shared collection containing actual public
white-piano results and unrelated controls, not a whole-corpus download. That
authorization sets the task scope; it does not replace source rights.

1. Capture the exact public query, settings, response order, IDs, image/source
   URLs, metadata and timestamp before computing local embeddings.
2. Fix the number of positive-query results and controls, the control query or
   deterministic sampling rule, and any rights-based exclusions in advance.
   Never select or replace images based on how well local rankings match.
3. For each selected public result, retain a rights record: iART ID/rank,
   provider/object or Commons file page, image URL, author/credit, license or
   public-domain statement, evidence URL and retrieval date. Record unknown or
   restrictive rights explicitly. A provider name alone is not a rights record.
4. Download only individually permitted, publicly accessible image renditions,
   sequentially and with a bounded byte/count budget. Honor HTTP errors, access
   controls and rate limits. No account, API key, private collection or large
   archive is needed for this scope. If selected images cannot be cleared,
   report the exclusions and resulting collection size without hiding rank gaps.
5. For numerical fidelity, use the exact iART response's full `path` rendition
   where permitted. Do not silently replace it with `preview` or a larger source
   original: resize/JPEG differences change CLIP input. Record byte SHA256,
   dimensions and whether the bytes are an iART cached rendition. Upstream
   authorship/license information still belongs with that rendition.
6. Store image bytes, rights evidence, raw responses and generated manifests on
   D:. Keep them out of Git and publish no dataset while rights remain unclear.
   Show source/credit/license links alongside the local inspection view.
7. Index exactly the finalized permitted bytes in both local systems. Preserve
   public full-collection ranks separately from ranks within the selected local
   subset. A subset comparison cannot prove full-corpus ranking equivalence.

## Findings for the captured evaluation cohort

The capture `20261115_224019_433779` retained the first 40 records from the
white-piano query and the first 40 unfiltered default results. Before local
inference, the rights check selected the nine independently verified Rijksmuseum
Public Domain records within that fixed query window, at public ranks 2, 3, 10,
15, 17, 20, 22, 26 and 36. It did not extend the query window or filter by visual
relevance or local search agreement.

The unfiltered control window did not establish per-image rights. Before local
inference, the control rule was amended to the first eight distinct Public Domain
records from the normal public empty query with the `origin.name=rijksmuseum`
filter, excluding the query cohort. This produces 17 selected images, not a
representative sample of the full public corpus. The control images were selected
in server order, without semantic or performance filtering.

All 17 selected records include an iART-reported Public Domain Mark 1.0 URI. Each
corresponding museum object page was fetched independently: the object number
matches, and its Copyright property explicitly links “Publiek domein” to Public
Domain Mark 1.0. The museum's image-use policy supports downloading/reusing such
Public Domain images. Source pages, resolved URLs, HTML evidence hashes, credits
and individual rights decisions are preserved on D: in
`public-evaluation/captures/20261115_224019_433779/rights-inventory.json` and
`rights-evidence/`. All large evidence and generated manifests stay outside Git.

The inventory also retains 71 excluded records from the original windows. Artigo
records lacked item-level rights/source URLs. Different Wikidata artworks shared
the same unrelated Museu Paulista origin image URL and ID; different Kenom coins
also shared one origin image URL and ID. Those repeated origins cannot establish
the actual cached image's provenance. A Wikidata CC0 metadata statement cannot
repair that missing image-rights evidence. The exclusions are rights decisions,
not model-quality selections.

The initial rights clearance fetched object metadata pages before image
acquisition. After the collector acquired the 17 exact permitted cached `path`
JPEGs, the identity audit separately fetched the 17 cleared museum `og:image`
previews (892,282 bytes total) for visual inspection. All 17 cached images match
the corresponding museum image content, including distinctive paper damage,
frames and figures. No mismatches were found. The sideways boat drawing remains
sideways in both sources; no correction or image replacement was made.

The source previews use different cropping/resolution/encoding. This establishes
visual source identity, not binary/pixel identity to a museum original. Only the
exact cached iART JPEGs enter local inference; the independent previews remain in
the separate `identity-reference/` folder. The identity report, hashes, dimensions
and three labeled contact sheets are recorded alongside the rights inventory.
The eight controls include related print variants because the predetermined
server order was retained; they were not replaced for greater diversity or
better local agreement. No full collection or large archive was requested. This
inventory is not a blanket clearance of future results or the separately
unresolved model/code licensing.

## Primary evidence

- [Public iART website](https://www.iart.vision/)
- [Public robots endpoint inspected](https://www.iart.vision/robots.txt)
- [Pinned frontend footer](https://github.com/TIBHannover/iart-frontend/blob/4064920bab6501f7ae2d499ecd66f4b13bbd056e/src/components/Footer.vue)
- [Pinned frontend imprint/privacy routes](https://github.com/TIBHannover/iart-frontend/blob/4064920bab6501f7ae2d499ecd66f4b13bbd056e/src/router/index.js)
- [Pinned backend visibility model](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/backend/models.py)
- [Pinned backend collection access checks](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/backend/views/collection.py)
- [Pinned backend route list](https://github.com/TIBHannover/iart-backend/blob/b89b05b6db469eb1a6c6630478d2a939d83e4600/src/iart_backend/backend/urls.py)
- [Original iART paper](https://arxiv.org/abs/2108.01542)
- [Wikidata licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)
- [Commons reuse conditions](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia)
- [Commons technical reuse guidance](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia/technical)
- [Rijksmuseum Collection Online data and image-use policy](https://data.rijksmuseum.nl/about/)
- [Rijksmuseum terms and policy links](https://www.rijksmuseum.nl/en/footer/terms-and-conditions)
