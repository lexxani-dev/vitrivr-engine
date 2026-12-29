# Portable iART tag demo for Mahdi

Author: Vajihe Ansari. Package/tooling version: 1.0.0.

This package restores the existing 50-image evaluation IDs and **2,494 persisted iART tags** into a **new isolated PostgreSQL schema**. It contains generated predictions and an image mapping, not a full database backup. No inference or ingestion is required.

It preserves every retrievable ID, tag descriptor ID, file descriptor ID, label, confidence, classifier, plugin, version, concept_type, source_revision and original position. Confidence is restored to PostgreSQL `real` and checked against the original float32 bits. Labels include the original models' incorrect/irrelevant predictions; the export does not improve or curate them.

## Contents

| File | Purpose |
|---|---|
| `images.csv` | 50 IDs/types, file descriptor IDs, category-relative paths, byte sizes and image SHA-256 values |
| `iarttags.csv` | 2,494 original tags; `confidence_f32_hex` is verification metadata, not an extra engine column |
| `manifest.json` | CSV checksums, counts, original indexer revision and expected search results |
| `import_demo.py` | Atomic import into a new schema; refuses any existing schema |
| `verify_demo.py` | Read-only comparison of every restored record against this package |
| `db_package.py` | Shared validation, transport and engine-compatible table definitions |
| `test_db_package.py` | Small tooling regressions, without models or database writes |
| `VERIFICATION.md` | Recorded restoration results and scope |

Raw images, embeddings, model weights, original model label-mapping assets, private settings, credentials and personal file paths are excluded. The image mapping keeps paths such as `architecture/architecture_01.jpg` and `iart-demo-10/<image>.jpg`, relative to your existing `demo-images` root. All 50 images have different SHA-256 values. Image/model licensing is not granted by this package; use your existing authorized copies. No image downloads are performed.

## Import

Requirements: Python 3.10+ and either an existing native `psql` executable or `psql` in an already running PostgreSQL container. No pip dependencies or model services. PostgreSQL 12+ is expected; live restoration was checked on PostgreSQL 18. Tag-only SQL restoration does not require pgvector. Running the engine still requires its normal existing PostgreSQL/pgvector setup.

Run from the repository root. Choose a **new** schema name:

```sh
python -B demo-data/iart-tags-50/import_demo.py --docker-container vitrivr-postgres --database postgres --username postgres --schema iart_demo_mahdi
```

This works without raw image access: it restores relative image paths and enables tag inspection/search. To verify and use your existing image files with an engine running on the same host:

```sh
python -B demo-data/iart-tags-50/import_demo.py --docker-container vitrivr-postgres --database postgres --username postgres --schema iart_demo_mahdi_images --images-root ./example/demo-images
```

Every file must match its SHA-256 and size **before any database mutation**. Local absolute paths are generated only in your destination database; they are not in the distributed package. If the engine runs inside Docker, specify its actual image mount path separately:

```sh
python -B demo-data/iart-tags-50/import_demo.py --docker-container vitrivr-postgres --schema iart_demo_mahdi_container --images-root ./example/demo-images --engine-images-root /demo-images
```

Here `/demo-images` is an example of the mount seen by the engine, not a mount created by this script. It must match your existing deployment. Use the same image-root flags when verifying. Long resolved paths exceeding the engine's varchar(255) file-path column are rejected.

For native PostgreSQL, omit `--docker-container`:

```sh
python -B demo-data/iart-tags-50/import_demo.py --host localhost --port 5432 --database postgres --username postgres --schema iart_demo_mahdi
```

Use your existing libpq authentication (`PGSERVICE`, `PGPASSFILE`, or your normal local authentication). There is no password flag and no credentials file in this package. Docker mode uses `psql` inside the specified container. No roles, grants, extensions or global server settings are changed.

**Existing schemas are never overwritten**, even if they contain this same collection. The script uses `CREATE SCHEMA` in one transaction, without DROP, TRUNCATE, DELETE, UPSERT or `IF NOT EXISTS`. Counts, confidence bits and the expected abstract result are checked before commit; a full read-only record comparison follows. A failed operation does not reset or restore other schemas. Pick another new schema if you want another independent import.

The original IDs are intentionally preserved in isolated tables. Do not copy these rows into Mahdi's existing active collection or remap his IDs automatically. Match existing artwork bytes through `relative_path` and SHA-256 when coordinating collections.

## Verify and search

```sh
python -B demo-data/iart-tags-50/verify_demo.py --docker-container vitrivr-postgres --database postgres --username postgres --schema iart_demo_mahdi
```

Expected: 50 images, 50 file descriptors, 2,494 tags, 2,494 bit-exact confidence values, no orphan tags, and `abstract` = **33 distinct images / 160 matching tag rows**. This command only reads the destination schema.

Equivalent SQL (replace the schema name with your chosen new schema):

```sql
SELECT count(DISTINCT retrievableid) AS images, count(*) AS matching_tags
FROM iart_demo_mahdi.descriptor_iarttags
WHERE strpos(lower(label), 'abstract') > 0;
```

The restored tables are `retrievable`, `descriptor_file`, `descriptor_iarttags` and an empty `relationships` table. They match the engine's UUID keys, foreign keys, column types and required indexes. To use the native query API, point your **local** engine schema configuration to the imported schema and register its existing `file` and `iarttags` fields. Keep connection settings/credentials in your local configuration. Do not run init/index/ingestion on this already-restored schema.

The shared team branch at `58d431af` already includes native TEXT tag search. With an engine configured for `iart_demo_mahdi`, send:

```http
POST /api/iart_demo_mahdi/query
Content-Type: application/json

{"inputs":{"text":{"type":"TEXT","data":"abstract"}},"operations":{"search":{"field":"iarttags","inputs":{"q":"text"},"parameters":{"limit":"100"}}},"output":"search"}
```

Read all matching labels from `retrievables[].tagMatches`; the legacy flat descriptor map can retain only one value per key. Result ordering is deterministic UUID order. Search `score=0` is separate from original classifier confidence. This is case-insensitive literal **tag-label** search, not semantic text-to-image retrieval or metadata/filename search. Optional canonical classifier filters and smaller limits follow `docs/iart-native-tag-search.md`.

## Expected classifier coverage

| Classifier | Tags | Images with nonempty tags |
|---|---:|---:|
| IconclassCLIPClassifier | 1210 | 50 |
| IconclassLSTMClassifier | 54 | 36 |
| KaggleResnetClassifier | 37 | 31 |
| IMet2020ResnetClassifier | 1192 | 50 |
| ImageNetResnetClassifier | 1 | 1 |

This schema has tags, not classifier execution-status records. Missing tags for an individual classifier cannot establish execution failure. The original verified evaluation includes successful empty outputs.

This is a **tag-only demo**, without `clip`/`iartclip` embeddings, semantic retrieval, image-to-image retrieval or clustering assignments. It does not merge or alter Mahdi's existing fields or functionality. Restoring it does not prove a complete Docker/engine/UI deployment; the recorded checks distinguish database restoration from the earlier engine/API evidence.

Run the small tooling tests with:

```sh
python -B -m unittest discover -s demo-data/iart-tags-50 -p test_db_package.py -v
```
