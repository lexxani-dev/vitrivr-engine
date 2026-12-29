# Restoration verification

Verified on 2026-12-29 using PostgreSQL 18 and existing stored evaluation results. Author: Vajihe Ansari. Documentation version: 1.0.0.

| Check | Result |
|---|---|
| Existing source collection | 50 image IDs, 50 file descriptors, 2,494 tags |
| Source image mapping | 50 distinct relative paths and 50 distinct image SHA-256 values |
| Restore without image files | PASS: all IDs, labels, provenance, positions and file metadata match |
| Restore with existing verified images | PASS: all 50 SHA-256 values and sizes verified before mutation |
| Confidence restoration | PASS: every one of 2,494 PostgreSQL float32 bit patterns matches source |
| `abstract` query in each restored schema | PASS: 33 distinct images, 160 matching tag rows |
| Classifier counts | PASS: exactly the five counts in manifest.json |
| Orphan tags | 0 |
| Retry import into an existing schema | Refused; all destination table fingerprints unchanged |
| Missing images with --images-root | Refused before destination schema creation |
| Original source schema | All four table counts/fingerprints identical before and after export/restoration |
| Temporary validation schemas | Two independently named schemas created for these checks, then only those owned schemas removed |
| Windows checkout | CSV bytes/checksums preserved with core.autocrlf=true; package loads successfully |
| Offline tooling regressions | 24/24 passed, including execution from the portable checkout |

Source schema: `iart_test_issue23_e2e_20261219_live01`. Restoration used fresh isolated tables and never changed the source. No inference, ingestion, model download, image copying or model/threshold modification occurred.

The confidence CSV column is the PostgreSQL decimal representation; the additional `confidence_f32_hex` records original `float4send` bytes. The importer stores confidence as `real` and checks those bits before commit. The read-only verifier also compares every tag descriptor ID, image ID, label and provenance field, preserving the original per-classifier position rather than reranking by confidence.

CSV files disable Git text conversion through package-local `.gitattributes`; this preserves checksums and any label line endings across platforms. The manifest checksums were verified against both staged Git blobs and an actual Windows checkout with autocrlf enabled.

These are live **database restoration and tag-query checks**, not mocked PostgreSQL tests. The 24 tooling tests use isolated files and mocked transport. A complete engine/Docker/UI deployment, semantic/image retrieval and clustering were not rerun or claimed. The package does not contain embeddings or raw image bytes. Earlier model agreement does not imply semantic correctness of every stored tag.

Reproduce using the README import and verification commands against a new schema. Local execution logs and private machine-specific runtime paths are intentionally excluded from this package.
