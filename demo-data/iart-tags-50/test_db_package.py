"""Focused offline safety tests for the portable iART database package.

Author: Vajihe Ansari
Version: 1.0.0
"""
import argparse
import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock
import uuid

import db_package as package
import import_demo

PACKAGE = Path(__file__).resolve().parent


class PortableDemoPackageTest(unittest.TestCase):
    """Verify portable restore safeguards without executing SQL.

    Author: Vajihe Ansari
    Version: 1.0.0
    """

    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.images, cls.tags = package.load_package(PACKAGE)

    def image(self, content=b'artwork', relative='collection/work.jpg'):
        return {
            'retrievableid': str(uuid.UUID(int=1)), 'type': 'SOURCE:IMAGE',
            'descriptorid': str(uuid.UUID(int=2)), 'relative_path': relative,
            'size': str(len(content)), 'sha256': hashlib.sha256(content).hexdigest(),
        }

    def tag(self, label='a stored label'):
        return {
            'descriptorid': str(uuid.UUID(int=3)), 'retrievableid': str(uuid.UUID(int=1)),
            'label': label, 'confidence': '0.5', 'classifier': 'IconclassCLIPClassifier',
            'plugin': 'original_plugin', 'version': '0.1', 'concept_type': 'concept',
            'source_revision': 'original_revision', 'position': '0',
            'confidence_f32_hex': struct.pack('!f', 0.5).hex(),
        }

    def copy_package(self, destination):
        for name in ('images.csv', 'iarttags.csv', 'manifest.json'):
            shutil.copyfile(PACKAGE / name, destination / name)

    def refresh_checksum(self, root, filename):
        path = root / filename
        manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
        manifest['files'][filename] = {
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'bytes': path.stat().st_size,
        }
        (root / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')

    def args(self, **overrides):
        values = dict(docker_container=None, psql='psql', database='postgres',
                      username=None, host=None, port=None)
        values.update(overrides)
        return argparse.Namespace(**values)

    def test_existing_package_has_expected_rows_and_source_float32_bits(self):
        self.assertEqual((50, 2494), (len(self.images), len(self.tags)))
        self.assertEqual(2494, len({tag['descriptorid'] for tag in self.tags}))
        for tag in self.tags:
            self.assertEqual(tag['confidence_f32_hex'], struct.pack('!f', float(tag['confidence'])).hex())
        matched = [tag for tag in self.tags if 'abstract' in tag['label'].lower()]
        self.assertEqual(160, len(matched))
        self.assertEqual(33, len({tag['retrievableid'] for tag in matched}))

    def test_portable_paths_preserve_category_directories(self):
        self.assertEqual('architecture/architecture_01.jpg', package.portable_path('architecture/architecture_01.jpg').as_posix())
        self.assertEqual('art/École.jpg', package.portable_path('art/École.jpg').as_posix())

    def test_windows_absolute_unc_and_traversal_paths_are_rejected(self):
        invalid = ['', '.', '..', '../art.jpg', 'a/../art.jpg', 'a/./art.jpg',
                   '/absolute/art.jpg', 'a//art.jpg', 'a/', './art.jpg',
                   'C:/images/art.jpg', r'C:\images\art.jpg', r'\\server\art.jpg',
                   '//server/art.jpg', r'collection\art.jpg', 'art\x00.jpg']
        for value in invalid:
            with self.subTest(path=value), self.assertRaises(ValueError):
                package.portable_path(value)

    def test_only_new_non_system_lowercase_schema_identifiers_are_accepted(self):
        self.assertEqual('"iart_demo_50"', package.schema_identifier('iart_demo_50'))
        self.assertEqual('"' + 'a' * 63 + '"', package.schema_identifier('a' * 63))
        for value in ['', 'public', 'pg_test', 'information_schema', 'information_schema_custom',
                      'UPPER', '1demo', 'a' * 64, 'a.b', 'a-b', 'a b', 'demo; DROP SCHEMA public',
                      'demo"', '../demo', 'demo\x00']:
            with self.subTest(schema=value), self.assertRaises(ValueError):
                package.schema_identifier(value)

    def test_csv_checksum_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_package(root)
            path = root / 'iarttags.csv'
            path.write_bytes(path.read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                package.load_package(root)

    def test_mismatched_source_float_bits_are_rejected_even_with_new_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.copy_package(root)
            tags = package.read_csv(root / 'iarttags.csv', package.TAG_CSV_FIELDS)
            tags[0]['confidence_f32_hex'] = '00000000' if tags[0]['confidence_f32_hex'] != '00000000' else '3f000000'
            with (root / 'iarttags.csv').open('w', encoding='utf-8', newline='') as target:
                writer = csv.DictWriter(target, fieldnames=package.TAG_CSV_FIELDS, lineterminator='\n')
                writer.writeheader()
                writer.writerows(tags)
            self.refresh_checksum(root, 'iarttags.csv')
            with self.assertRaisesRegex(ValueError, 'float32 bits'):
                package.load_package(root)

    def test_quoted_data_avoids_an_embedded_dollar_marker(self):
        first, second = uuid.UUID(int=0), uuid.UUID(int=1)
        hostile = "O'Keeffe; $iart_" + first.hex + "$ $$; DROP SCHEMA public;--"
        with mock.patch.object(package.uuid, 'uuid4', side_effect=[first, second]):
            quoted = package.quoted_data(hostile)
        marker = '$iart_' + second.hex + '$'
        self.assertEqual(marker + hostile + marker, quoted)

    def test_hostile_quotes_dollars_unicode_and_newlines_round_trip_as_json_data(self):
        value = "École d'O'Keeffe\n$$; DROP SCHEMA public;-- \\ $iart_00000000000000000000000000000000$"
        quoted = package.json_data([{'label': value}])
        match = re.fullmatch(r'(?P<marker>\$iart_[0-9a-f]{32}\$)(?P<body>.*)(?P=marker)', quoted, re.DOTALL)
        self.assertIsNotNone(match)
        self.assertEqual([{'label': value}], json.loads(match.group('body')))

    def test_import_sql_is_atomic_fresh_schema_only_and_never_overwrites(self):
        images = [self.image()]
        sql = package.import_sql('iart_unit_demo', {}, images, [self.tag()], package.mapped_files(images))
        self.assertTrue(sql.startswith('BEGIN;\nCREATE SCHEMA "iart_unit_demo";'))
        self.assertTrue(sql.endswith('COMMIT;\n'))
        self.assertNotIn('IF NOT EXISTS', sql.upper())
        # Foreign-key actions are structural declarations, not data-changing statements.
        statements = sql.upper().replace('ON UPDATE RESTRICT ON DELETE CASCADE', '')
        self.assertNotRegex(statements, r'\b(DROP|TRUNCATE|UPDATE|UPSERT|DELETE)\b')

    def test_import_sql_preserves_real_type_foreign_keys_and_float_bit_check(self):
        images = [self.image()]
        sql = package.import_sql('iart_unit_demo', {}, images, [self.tag()], package.mapped_files(images))
        self.assertIn('confidence real NOT NULL', sql)
        self.assertIn("encode(float4send(d.confidence),'hex')", sql)
        self.assertIn('ON UPDATE RESTRICT ON DELETE CASCADE', sql)
        self.assertIn('PRIMARY KEY ("subjectId", predicate, "objectId")', sql)
        blocks = re.findall(r'(?P<marker>\$iart_[0-9a-f]{32}\$)(?P<body>.*?)(?P=marker)', sql, re.DOTALL)
        self.assertEqual(1, sum(body.rstrip().endswith('END;') for _, body in blocks))

    def test_relative_file_mapping_requires_no_image_copy_or_database(self):
        image = self.image()
        self.assertEqual([{'descriptorid': image['descriptorid'], 'retrievableid': image['retrievableid'],
                           'path': 'collection/work.jpg', 'size': 7}], package.mapped_files([image]))

    def test_existing_matching_image_uses_local_resolved_path(self):
        image = self.image()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / image['relative_path']
            target.parent.mkdir()
            target.write_bytes(b'artwork')
            files = package.mapped_files([image], root)
            self.assertEqual(target.resolve().as_posix(), files[0]['path'])
            self.assertEqual(image['descriptorid'], files[0]['descriptorid'])

    def test_wrong_existing_image_is_rejected_by_hash_even_with_same_size(self):
        image = self.image()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / image['relative_path']
            target.parent.mkdir()
            target.write_bytes(b'wrong!!')
            with self.assertRaisesRegex(ValueError, 'bytes do not match'):
                package.mapped_files([image], root)

    def test_missing_image_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                package.mapped_files([self.image()], Path(directory))

    def test_resolved_path_outside_verified_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root.parent / 'outside-image.jpg'
            with mock.patch.object(type(root), 'resolve', side_effect=[root, outside]):
                with self.assertRaisesRegex(ValueError, 'escapes'):
                    package.mapped_files([self.image()], root)

    def test_container_engine_mount_is_used_after_local_image_verification(self):
        image = self.image()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / image['relative_path']
            target.parent.mkdir()
            target.write_bytes(b'artwork')
            files = package.mapped_files([image], root, '/opt/demo-images')
            self.assertEqual('/opt/demo-images/collection/work.jpg', files[0]['path'])
            self.assertEqual(image['descriptorid'], files[0]['descriptorid'])

    def test_engine_mount_requires_verified_images_and_an_absolute_confined_posix_root(self):
        with self.assertRaises(ValueError):
            package.mapped_files([self.image()], None, '/opt/demo-images')
        with tempfile.TemporaryDirectory() as directory:
            for value in ['relative', '../images', '/opt/../images', 'C:/images', r'C:\images', '/opt/\x00images']:
                with self.subTest(root=value), self.assertRaises(ValueError):
                    package.mapped_files([self.image()], Path(directory), value)

    def test_missing_images_fail_before_any_database_subprocess(self):
        with tempfile.TemporaryDirectory() as directory:
            argv = ['import_demo.py', '--schema', 'iart_unit_demo', '--images-root', directory]
            with mock.patch.object(sys, 'argv', argv), mock.patch.object(import_demo, 'query') as query:
                with self.assertRaises(FileNotFoundError):
                    import_demo.main()
                query.assert_not_called()

    def test_wrong_images_fail_before_any_database_subprocess(self):
        first = self.images[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / first['relative_path']
            path.parent.mkdir(parents=True)
            path.write_bytes(b'not the retained image')
            argv = ['import_demo.py', '--schema', 'iart_unit_demo', '--images-root', directory]
            with mock.patch.object(sys, 'argv', argv), mock.patch.object(import_demo, 'query') as query:
                with self.assertRaisesRegex(ValueError, 'bytes do not match'):
                    import_demo.main()
                query.assert_not_called()

    def test_invalid_schema_fails_before_reading_package_or_database(self):
        with mock.patch.object(sys, 'argv', ['import_demo.py', '--schema', 'public']), \
             mock.patch.object(import_demo, 'load_package') as load, \
             mock.patch.object(import_demo, 'query') as query:
            with self.assertRaises(ValueError):
                import_demo.main()
            load.assert_not_called()
            query.assert_not_called()

    def test_cli_has_no_password_argument(self):
        parser = argparse.ArgumentParser()
        package.add_arguments(parser)
        flags = {flag for action in parser._actions for flag in action.option_strings}
        self.assertNotIn('--password', flags)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            parser.parse_args(['--schema', 'iart_unit_demo', '--password', 'not-a-credential'])
        self.assertEqual(2, caught.exception.code)

    def test_credential_bearing_database_uri_is_rejected_before_subprocess(self):
        args = self.args(database='postgresql://user:example@localhost/db')
        with mock.patch.object(package.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'credential-bearing URI'):
                package.query(args, 'SELECT 1;')
            run.assert_not_called()

    def test_native_psql_receives_utf8_and_stop_on_error_without_password_flags(self):
        with mock.patch.object(package.subprocess, 'run', return_value=mock.Mock(returncode=0, stdout=b'1\n')) as run:
            self.assertEqual('1', package.query(self.args(), "SELECT 'École';"))
            command = run.call_args.args[0]
            self.assertIn('ON_ERROR_STOP=1', command)
            self.assertNotIn('--password', command)
            self.assertEqual('UTF8', run.call_args.kwargs['env']['PGCLIENTENCODING'])
            self.assertEqual("SELECT 'École';".encode('utf-8'), run.call_args.kwargs['input'])

    def test_docker_exec_explicitly_sets_utf8_inside_the_container(self):
        with mock.patch.object(package.subprocess, 'run', return_value=mock.Mock(returncode=0, stdout=b'1\n')) as run:
            package.query(self.args(docker_container='demo-postgres'), 'SELECT 1;')
            command = run.call_args.args[0]
            self.assertEqual(['docker', 'exec', '-i', '-e', 'PGCLIENTENCODING=UTF8', 'demo-postgres', 'psql'], command[:7])
            self.assertIn('ON_ERROR_STOP=1', command)


if __name__ == '__main__':
    unittest.main()
