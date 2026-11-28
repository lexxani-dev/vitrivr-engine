# Evaluation dataset and public image provenance investigation

This audit was performed on November 16, 2026, without changing existing image
bytes, the production pipeline, previous results or Git history. New numerical
inventories and acquisition evidence are under
`D:/vitrivr-iart/investigation-20261116/data/`.

## The evaluation cohorts are different

The existing target dataset contains exactly fifty images under
`C:/vitrivr/vitrivr-engine/example/demo-images`. It has no duplicate file
SHA256 hashes. The category directories are existing organization, not model
labels or a new candidate vocabulary.

| Existing directory | Images |
|---|---:|
| architecture | 6 |
| iart-demo-10 | 10 |
| landscapes | 10 |
| portraits | 5 |
| religious | 9 |
| still_life | 10 |
| Total | 50 |

The separately preserved public comparison contains seventeen Rijksmuseum
images at
`D:/vitrivr-iart/public-evaluation/captures/20261115_224019_433779/collection/`.
There is **zero exact file-hash overlap** between that cohort and the fifty
images. Consequently, the successful seventeen-image test did not already
evaluate seventeen of these fifty files. Eleven of the fifty images do match
the older twelve-image local retrieval fixture; its remaining image is the
keyboard photo outside `demo-images`.

The fifty-file inventory records stable diagnostic IDs, original paths,
filenames, dimensions, file SHA256, image mode, EXIF orientation and ICC profile
hashes. A 32-hex filename retains its public ID; other files receive
`local_<first24 SHA256 characters>`. These IDs do not affect model behavior.
All existing source files remain in place and unchanged.

## Public embeddings available for ten of fifty images

Ten existing files in `iart-demo-10` have public-looking filenames. Each was
independently confirmed by one normal anonymous `POST /api/get` request with
that exact ID. All ten requests returned HTTP 200 and exactly one finite
512-dimensional `clip_embedding_feature` vector. Their vector norms range
from 1.0000000137 to 1.0000000781. None of those exposed feature records includes
a plugin version, model checksum, preprocessing configuration or creation time.

| Confirmed public ID | Existing local dimensions | Mode |
|---|---:|---|
| `0008b9eed914318f95351ec4fb5c37d9` | 3400 × 1792 | RGB |
| `0c0c9b952d253a0b9c1087e7c862b2f5` | 2046 × 1219 | RGB |
| `2dfc471b152f3389995e7c41fe8e922a` | 1355 × 1128 | RGB |
| `578aa194f79f391c975df64a0c6eb7e2` | 2592 × 3888 | RGB |
| `5e5dfd3bb9aa3c829b921d80d763a027` | 1704 × 2272 | RGB |
| `75b2aae2be9e370582ae3cb78d0e906d` | 3700 × 2474 | RGB |
| `7e1032d4ed0f377b914a39001fb25322` | 646 × 925 | L |
| `8285ee76f9b13a58a27a65db574871cb` | 817 × 1024 | RGB |
| `bbb4a0bf5e0332bea38aeeed854ff99f` | 621 × 820 | RGB |
| `d052115aefc3303594107667aa6a5b81` | 1183 × 1387 | RGB |

For the other forty files, no public image-ID mapping was established from
existing evidence. Their unavailable public comparisons are explicitly listed
in `public-missing-samples.json`, rather than assigned synthetic embeddings,
zero scores or guessed IDs. Some files retain artwork/photographer descriptions,
but those strings alone do not establish a unique public image identifier or
the historical pixels used for an embedding.

A further read-only check scanned all forty images' textual EXIF subfields,
XMP packets, PNG text and JPEG comments, plus 41 existing example, documentation,
configuration and prior build-manifest text files (143,038 bytes). Twelve images
contain descriptive/creator/software text, but no source URL, canonical media
ID or explicit public 32-hex mapping was found for those forty files. Forty-eight
artifact filename contexts were checked without borrowing IDs from unrelated
images; no candidate mapping was established. No scoped artifact was skipped.
The exact fields and file hashes are preserved in `mapping-search.json`. This
bounded search does not establish that a mapping cannot exist elsewhere.

None of these ten IDs occurs in the preserved 1,000-result public white-piano
response. That response therefore provides no actual returned white-piano
rank or score for any of them. An offline cosine calculation using public
stored vectors must be labeled a diagnostic, not an actual public search over
the fifty-image collection.

The normal lookup confirms the identifier, **not identical image bytes**.
Several local files exceed the 1024-pixel rendition used by the separate
public cohort. Furthermore, all ten public lookup records reuse the same
Museu Paulista `6524D - 01` Commons origin link and origin ID, despite differing
object metadata. This anomalous provenance is preserved in the machine-readable
evidence and must not be used to substitute one source image for all ten.
Wikidata metadata CC0 notices do not independently establish image reuse rights.
No additional image bytes were downloaded for these ten records.

## Existing pixel metadata relevant to preprocessing

The fifty images comprise 48 RGB files, one grayscale JPEG and one RGBA PNG
(`portraits_04.png`). Twenty-seven embed ICC profiles. Forty-five have no EXIF
orientation field and five specify orientation 1, so none specifies an EXIF
rotation. Dimensions range from 500 to 3700 pixels in width and 283 to 3888
pixels in height. RGB conversion, alpha handling, grayscale decoding and color
profile behavior can therefore be examined as distinct diagnostic factors;
these facts do not establish that any is the cause of a public mismatch.

There are also fifty UUID-named files under `example/thumbnails`. A reliable
thumbnail-to-original mapping was not established here, so filenames were not
guessed or treated as alternate public IDs.

## Authorized public renditions for the preserved seventeen images

The original seventeen-item rights inventory already independently verifies
matching Rijksmuseum object pages and Public Domain Mark notices. Only those
same seventeen objects were allowed to acquire alternative image renditions.
The cohort was not expanded or selected by resulting embedding agreement.

Three legitimate rendition groups are available, plus the previously cached
museum object previews:

| Rendition | Available | Observed size / bytes | Evidence |
|---|---:|---|---|
| Exact public full media JPEG | 17/17, already preserved | Long edge 1024; 1,339,299 bytes total | Original collection manifest and receipts |
| Public display `preview` / `_m.jpg` | 17/17, HTTP 200 | Short edge 199–200, long edge 224–279; 116,870 bytes total | Captured `/get` preview URLs and new receipts |
| Exact recorded `origin_url` (`=s0`) | 17/17, HTTP 200 | Long edge 2500; 9,311,959 bytes total | Fixed source-acquisition plan and receipts |
| Independent museum object preview | 17/17, previously preserved | Cropped/resized museum views | Prior identity inspection and source URLs |

All source originals are RGB with orientation 1 and embedded ICC profiles.
The new public display previews are RGB and contain neither an EXIF orientation
field nor an ICC profile. The exact source URLs were reused without guessed
variants, authentication or access-control bypasses.

Before original-source acquisition, the plan fixed the seventeen IDs/URLs,
20 MiB per-file and 150 MiB aggregate limits, 30-second timeouts, sequential
requests at two-second intervals, no retries and a stop on HTTP 429. All
requests returned 200; no rate-limit response or retry occurred. The source
payload was well below those limits. No massive collection was requested.

All seventeen original-source images were visually compared with their exact
public cached images in three labeled contact sheets. All depict the same
objects, borders, figures and distinctive paper damage. There were zero
visual mismatches; the sideways boat drawing has the same orientation in both.
This verifies content correspondence, not binary/pixel equivalence or which
rendition was historically indexed.

The current API distinguishes full `path` from display `preview`. A display
thumbnail cannot automatically be treated as the indexed source. Public image
IDs and source URLs do not reveal the deployed ingestion revision, decoder,
resizing time or historical stored-embedding input. Alternative-rendition
inference is isolated diagnostic evidence and must not replace production
preprocessing merely because a score improves.

## Reproducibility and evidence

The isolated helper is `scripts/diagnostics/iart-dataset-audit.py`. Its
`--summarize-existing` mode generates inventories without issuing network
requests. Completed HTTP captures are reused after URL/hash verification;
existing images, evaluation reports and model files are not changed.

Machine-readable outputs under the D: data directory:

- `inventory-50.json` and `inventory-50.csv`: all fifty inputs and missing-data flags.
- `public-embeddings-10.json`: actual public vectors, dimensions, norms and metadata.
- `public-missing-samples.json`: forty unavailable public mappings.
- `mapping-search.json`: textual metadata and scoped existing-artifact search for overlooked mappings.
- `public-id-lookups/<id>/`: exact request, raw response and receipt per confirmed ID.
- `public-preview-inventory.json`: all seventeen captured display preview images.
- `authorized-renditions-17.json`: full/display/museum rendition paths and provenance.
- `source-renditions-17.json`: seventeen original-source image paths, dimensions and hashes.
- `source-renditions/acquisition-plan.json`: acquisition bounds fixed before downloads.
- `source-renditions/identity-inspection.json` and `identity-contact-*.jpg`: visual QA.

Primary public surfaces and existing source audits:

- [Public iART interface](https://www.iart.vision/)
- [Rijksmuseum data and image use information](https://data.rijksmuseum.nl/about/)
- Existing `docs/iart-public-api-audit.md` traces full/preview URLs and the pinned ingestion path.
- Existing `docs/iart-public-data-access.md` records the seventeen per-object rights checks and source-link anomalies.

Production models, thresholds, preprocessing and algorithms remain unchanged.
The numerical evaluation and rendition experiments are reported separately by
the investigation harness. Full public comparison of all fifty images remains
unavailable while forty lack verified public IDs/vectors; no full completion
claim follows from the ten available public records.
