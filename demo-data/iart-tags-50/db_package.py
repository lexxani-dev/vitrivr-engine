"""Portable, non-overwriting iART demo restore and verification helpers.

Author: Vajihe Ansari
Version: 1.0.0 (package tooling, independent of original classifier versions)
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import uuid

TAG_FIELDS = ['descriptorid', 'retrievableid', 'label', 'confidence', 'classifier',
              'plugin', 'version', 'concept_type', 'source_revision', 'position']
IMAGE_FIELDS = ['retrievableid', 'type', 'descriptorid', 'relative_path', 'size', 'sha256']
TAG_CSV_FIELDS = TAG_FIELDS + ['confidence_f32_hex']


def schema_identifier(value):
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', value) or value == 'public' or value.startswith(('pg_', 'information_schema')):
        raise ValueError('Use a new, non-system lowercase schema name (maximum 63 characters).')
    return '"' + value + '"'


def portable_path(value):
    p = PurePosixPath(value)
    if not value or '\\' in value or ':' in value or '\x00' in value or p.is_absolute() or any(x in ('.', '..', '') for x in value.split('/')):
        raise ValueError('Image mapping must be a confined POSIX relative path.')
    return p


def canonical_uuid(value):
    if str(uuid.UUID(value)) != value:
        raise ValueError('Non-canonical UUID in package.')


def read_csv(path, fields):
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != fields:
            raise ValueError('Unexpected CSV columns: ' + path.name)
        rows = list(reader)
    if any(None in r or any(v is None or '\x00' in v for v in r.values()) for r in rows):
        raise ValueError('Incomplete or invalid CSV row: ' + path.name)
    return rows


def load_package(root):
    root = Path(root)
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('format_version') != 1 or manifest.get('image_count') != 50 or manifest.get('tag_count') != 2494:
        raise ValueError('Unsupported package manifest or collection size.')
    for name in ('images.csv', 'iarttags.csv'):
        data = (root / name).read_bytes()
        entry = manifest['files'][name]
        if hashlib.sha256(data).hexdigest() != entry['sha256'] or len(data) != entry['bytes']:
            raise ValueError('Package checksum mismatch: ' + name)
    images = read_csv(root / 'images.csv', IMAGE_FIELDS)
    tags = read_csv(root / 'iarttags.csv', TAG_CSV_FIELDS)
    if len(images) != manifest['image_count'] or len(tags) != manifest['tag_count']:
        raise ValueError('Unexpected row counts.')
    ids, file_ids, paths, hashes = set(), set(), set(), set()
    for image in images:
        for k in ('retrievableid', 'descriptorid'):
            canonical_uuid(image[k])
        portable_path(image['relative_path'])
        if not re.fullmatch(r'[a-f0-9]{64}', image['sha256']) or int(image['size']) < 0 or len(image['type']) > 255:
            raise ValueError('Invalid image metadata.')
        for value, seen in [(image['retrievableid'], ids), (image['descriptorid'], file_ids),
                            (image['relative_path'], paths), (image['sha256'], hashes)]:
            if value in seen:
                raise ValueError('Duplicate image ID, descriptor, path or content hash.')
            seen.add(value)
    tag_ids = set()
    for tag in tags:
        canonical_uuid(tag['descriptorid'])
        canonical_uuid(tag['retrievableid'])
        if tag['descriptorid'] in tag_ids or tag['retrievableid'] not in ids:
            raise ValueError('Duplicate tag ID or orphan tag.')
        tag_ids.add(tag['descriptorid'])
        score = float(tag['confidence'])
        if not math.isfinite(score) or struct.pack('!f', score).hex() != tag['confidence_f32_hex']:
            raise ValueError('Confidence decimal does not preserve the source float32 bits.')
        if int(tag['position']) < 0 or any(len(tag[k]) > 255 for k in ('classifier', 'plugin', 'version', 'concept_type', 'source_revision')):
            raise ValueError('Invalid tag position or provenance.')
    if classifier_counts(tags) != manifest['classifier_counts']:
        raise ValueError('Classifier counts differ from the manifest.')
    return manifest, images, tags


def classifier_counts(tags):
    return {c: {'tags': sum(t['classifier'] == c for t in tags),
                'images': len({t['retrievableid'] for t in tags if t['classifier'] == c})}
            for c in sorted({t['classifier'] for t in tags})}


def mapped_files(images, images_root=None, engine_images_root=None):
    root = Path(images_root).resolve(strict=True) if images_root is not None else None
    engine_root = None
    if engine_images_root is not None:
        engine_root = PurePosixPath(engine_images_root)
        if root is None or not engine_root.is_absolute() or '..' in engine_root.parts or '\\' in engine_images_root or ':' in engine_images_root or '\x00' in engine_images_root:
            raise ValueError('An absolute POSIX engine mount root requires a verified local --images-root.')
    files = []
    for image in images:
        relative = portable_path(image['relative_path'])
        if root is not None:
            path = root.joinpath(*relative.parts).resolve(strict=True)
            if not path.is_relative_to(root) or not path.is_file():
                raise ValueError('Image path escapes the supplied root or is not a file.')
            if path.stat().st_size != int(image['size']) or hashlib.sha256(path.read_bytes()).hexdigest() != image['sha256']:
                raise ValueError('Existing image bytes do not match mapping: ' + image['relative_path'])
            value = (engine_root / relative).as_posix() if engine_root is not None else path.as_posix()
        else:
            value = relative.as_posix()
        if len(value) > 255:
            raise ValueError('Resolved image path exceeds engine varchar(255) storage.')
        files.append({'descriptorid': image['descriptorid'], 'retrievableid': image['retrievableid'],
                      'path': value, 'size': int(image['size'])})
    return files


def add_arguments(parser):
    parser.add_argument('--schema', required=True, help='New isolated destination schema; existing schemas are never overwritten.')
    parser.add_argument('--package-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--images-root', type=Path, help='Existing authorized demo-images root; verifies all SHA256 values before import.')
    parser.add_argument('--engine-images-root', help='Optional absolute POSIX mount root seen by a containerized engine; requires --images-root.')
    parser.add_argument('--docker-container', help='Use psql already installed in this running container.')
    parser.add_argument('--psql', default='psql', help='Native psql executable when not using Docker.')
    parser.add_argument('--database', default='postgres')
    parser.add_argument('--username', help='Defaults to libpq settings; Docker defaults to postgres.')
    parser.add_argument('--host')
    parser.add_argument('--port', type=int)


def query(args, sql):
    if args.docker_container:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', args.docker_container):
            raise ValueError('Invalid Docker container name.')
        cmd = ['docker', 'exec', '-i', '-e', 'PGCLIENTENCODING=UTF8', args.docker_container, 'psql']
    else:
        cmd = [args.psql]
    if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', args.database):
        raise ValueError('Provide a database name, not a credential-bearing URI.')
    cmd += ['-X', '-qAt', '-v', 'ON_ERROR_STOP=1', '-d', args.database]
    username = args.username or ('postgres' if args.docker_container else None)
    for flag, value in [('-U', username), ('-h', args.host), ('-p', args.port)]:
        if value is not None:
            cmd += [flag, str(value)]
    env = os.environ.copy()
    env['PGCLIENTENCODING'] = 'UTF8'
    result = subprocess.run(cmd, input=sql.encode('utf-8'), capture_output=True, env=env)
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', errors='replace').strip())
    return result.stdout.decode('utf-8').strip()


def quoted_data(text):
    while True:
        marker = '$iart_' + uuid.uuid4().hex + '$'
        if marker not in text:
            return marker + text + marker


def json_data(rows):
    return quoted_data(json.dumps(rows, ensure_ascii=True, separators=(',', ':')))


def import_sql(schema, manifest, images, tags, files):
    s = schema_identifier(schema)
    retrievables = [{'retrievableid': r['retrievableid'], 'type': r['type']} for r in images]
    tag_rows = [{k: (int(t[k]) if k == 'position' else t[k]) for k in TAG_FIELDS} for t in tags]
    sql = f'''BEGIN;
CREATE SCHEMA {s};
CREATE TABLE {s}.retrievable (retrievableid uuid PRIMARY KEY, type varchar(255) NOT NULL);
CREATE TABLE {s}.descriptor_file (
 descriptorid uuid PRIMARY KEY, retrievableid uuid NOT NULL REFERENCES {s}.retrievable(retrievableid) ON UPDATE RESTRICT ON DELETE CASCADE,
 path varchar(255) NOT NULL, size bigint NOT NULL);
CREATE TABLE {s}.descriptor_iarttags (
 descriptorid uuid PRIMARY KEY, retrievableid uuid NOT NULL REFERENCES {s}.retrievable(retrievableid) ON UPDATE RESTRICT ON DELETE CASCADE,
 label text NOT NULL, confidence real NOT NULL, classifier varchar(255) NOT NULL, plugin varchar(255) NOT NULL,
 version varchar(255) NOT NULL, concept_type varchar(255) NOT NULL, source_revision varchar(255) NOT NULL, position integer NOT NULL);
CREATE TABLE {s}.relationships (
 "subjectId" uuid NOT NULL REFERENCES {s}.retrievable(retrievableid) ON UPDATE RESTRICT ON DELETE CASCADE,
 predicate varchar(255) NOT NULL,
 "objectId" uuid NOT NULL REFERENCES {s}.retrievable(retrievableid) ON UPDATE RESTRICT ON DELETE CASCADE,
 PRIMARY KEY ("subjectId", predicate, "objectId"));
CREATE INDEX ON {s}.descriptor_file(retrievableid);
CREATE INDEX ON {s}.descriptor_iarttags(retrievableid);
CREATE INDEX ON {s}.relationships("subjectId");
CREATE INDEX ON {s}.relationships(predicate);
CREATE INDEX ON {s}.relationships("objectId");
INSERT INTO {s}.retrievable SELECT * FROM json_populate_recordset(NULL::{s}.retrievable, {json_data(retrievables)}::json);
INSERT INTO {s}.descriptor_file SELECT * FROM json_populate_recordset(NULL::{s}.descriptor_file, {json_data(files)}::json);
INSERT INTO {s}.descriptor_iarttags SELECT * FROM json_populate_recordset(NULL::{s}.descriptor_iarttags, {json_data(tag_rows)}::json);
'''
    checks = f'''BEGIN
 IF (SELECT count(*) FROM {s}.retrievable) <> 50 OR (SELECT count(*) FROM {s}.descriptor_file) <> 50
 OR (SELECT count(*) FROM {s}.descriptor_iarttags) <> 2494 THEN RAISE EXCEPTION 'Unexpected restore counts'; END IF;
 IF EXISTS (SELECT 1 FROM {s}.descriptor_iarttags d JOIN json_to_recordset({json_data(tags)}::json)
 AS e(descriptorid uuid,confidence_f32_hex text) USING(descriptorid)
 WHERE encode(float4send(d.confidence),'hex') <> e.confidence_f32_hex) THEN RAISE EXCEPTION 'Confidence bits changed'; END IF;
 IF (SELECT count(*) FROM {s}.descriptor_iarttags WHERE strpos(lower(label),'abstract') > 0) <> 160
 OR (SELECT count(DISTINCT retrievableid) FROM {s}.descriptor_iarttags WHERE strpos(lower(label),'abstract') > 0) <> 33
 THEN RAISE EXCEPTION 'Unexpected abstract search result'; END IF;
END;'''
    return sql + 'DO ' + quoted_data(checks) + ';\nCOMMIT;\n'


def verify(args, manifest, images, tags, files):
    s = schema_identifier(args.schema)
    sql = f'''BEGIN READ ONLY;
SELECT json_build_object(
 'images',(SELECT json_agg(row_to_json(r)) FROM {s}.retrievable r),
 'files',(SELECT json_agg(row_to_json(f)) FROM {s}.descriptor_file f),
 'tags',(SELECT json_agg(row_to_json(t)) FROM (SELECT descriptorid,retrievableid,label,confidence::text AS confidence,
 classifier,plugin,version,concept_type,source_revision,position,encode(float4send(confidence),'hex') AS confidence_f32_hex FROM {s}.descriptor_iarttags) t),
 'relationships',(SELECT count(*) FROM {s}.relationships),
 'orphan_tags',(SELECT count(*) FROM {s}.descriptor_iarttags d LEFT JOIN {s}.retrievable r USING(retrievableid) WHERE r.retrievableid IS NULL),
 'abstract',(SELECT json_build_object('images',count(DISTINCT retrievableid),'matching_tags',count(*)) FROM {s}.descriptor_iarttags WHERE strpos(lower(label),'abstract') > 0));
COMMIT;'''
    actual = json.loads(query(args, sql))
    expected_images = {i['retrievableid']: {'retrievableid': i['retrievableid'], 'type': i['type']} for i in images}
    if {r['retrievableid']: r for r in (actual['images'] or [])} != expected_images or len(actual['images'] or []) != len(images):
        raise ValueError('Restored retrievable IDs/types differ.')
    if {r['descriptorid']: r for r in (actual['files'] or [])} != {r['descriptorid']: r for r in files} or len(actual['files'] or []) != len(files):
        raise ValueError('Restored file IDs/paths/sizes differ.')
    expected_tags = {t['descriptorid']: {k: (int(v) if k == 'position' else v) for k, v in t.items() if k != 'confidence'} for t in tags}
    actual_tags = {t['descriptorid']: {k: v for k, v in t.items() if k != 'confidence'} for t in (actual['tags'] or [])}
    if actual_tags != expected_tags or len(actual['tags'] or []) != len(tags):
        raise ValueError('Restored tag IDs, values, order positions, provenance or float32 bits differ.')
    if actual['relationships'] != 0 or actual['orphan_tags'] != 0 or actual['abstract'] != manifest['expected_abstract']:
        raise ValueError('Unexpected relationships, orphan tags or abstract query results.')
    if classifier_counts(actual['tags']) != manifest['classifier_counts']:
        raise ValueError('Restored classifier counts differ.')
    return {'schema': args.schema, 'images': len(images), 'file_descriptors': len(files), 'tags': len(tags),
            'confidence_float32_bits_verified': len(tags), 'all_ids_labels_provenance_positions_match': True,
            'abstract': actual['abstract'], 'orphan_tags': 0, 'classifier_counts': manifest['classifier_counts'],
            'image_hashes_verified': len(images) if args.images_root is not None else 0}
