# @author Vajihe Ansari
# @version 1.0.0
"""Offline comparison tests. All records are synthetic, including DB and RedisAI evidence."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import reference
import serve


# @author Vajihe Ansari
# @version 1.0.0
class DatasetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "transport-png").mkdir()
        self.manifest_path = self.root / "manifest.json"
        self.ref_path = self.root / "reference.json"
        self.inventory_path = self.root / "inventory.json"

    def prepare(self, size):
        self.files, self.rows, self.calls = [], [], []
        self.manifest = {"indexer_revision": serve.REVISION, "images": []}
        self.run = {"indexer_revision": serve.REVISION, "schema": "test", "images": []}
        assets = {f"asset-{i}": str(i) for i in range(11)}
        self.ref = {
            "complete": True, "indexer_revision": serve.REVISION, "images": [], "assets": assets,
            "runtime": {
                "kind": "redisai", "image_digest": "test", "redisai_version": "test",
                "source_files_verified": 1,
                "model_info": {name: ["backend", "TORCH", "device", "cpu", "calls", size, "errors", 0]
                               for name in serve.CLASSIFIERS},
            },
        }
        self.inventory_path.write_text(json.dumps({"files": [
            {"path": "models/" + key, "sha256": value} for key, value in assets.items()
        ]}), encoding="utf-8")
        (self.root / "schema.json").write_text('{"schemas":{"test":{}}}', encoding="utf-8")
        for i in range(1, size + 1):
            # Two folders can contain the same basename. The image bytes still differ.
            image = self.root / str(i) / "art.jpg"
            image.parent.mkdir()
            image.write_bytes(f"source-{i}".encode())
            png = self.root / "transport-png" / f"{i:02d}.png"
            png.write_bytes(f"transport-{i}".encode())
            item = {"path": str(image), "retrievableid": f"id-{i}"}
            self.files.append(item)
            self.manifest["images"].append({"path": str(image), "sha256": serve.sha256(image)})
            predictions = {}
            self.run["images"].append({**item, "classifiers": predictions})
            self.ref["images"].append({"filename": image.name, "source_sha256": serve.sha256(image),
                                       "input_sha256": serve.sha256(png), "classifiers": predictions})
            for name in serve.CLASSIFIERS:
                concepts = [] if name == serve.CLASSIFIERS[-1] else [
                    {"label": f"test-{i}", "score": 0.75, "type": "tag"}
                ]
                predictions[name] = {"classifier": name, "indexer_revision": serve.REVISION,
                                     "plugin": name, "version": "1", "count": len(concepts), "concepts": concepts}
                self.calls.append(f"Original iART {name} returned {len(concepts)} concepts for id-{i}")
                for value in concepts:
                    self.rows.append({**item, "classifier": name, "source_revision": serve.REVISION,
                                      "plugin": name, "version": "1", "position": 0, "label": value["label"],
                                      "concept_type": value["type"], "confidence": value["score"]})

    def load(self, expected=None):
        for path, data in [(self.manifest_path, self.manifest), (self.ref_path, self.ref),
                           (self.root / "results.json", self.run)]:
            path.write_text(json.dumps(data), encoding="utf-8")
        (self.root / "engine.log").write_text("\n".join(self.calls), encoding="utf-8")
        with patch.object(serve, "postgres", side_effect=[self.files, self.rows, len(self.rows)]):
            return serve.load_dataset(self.root, self.ref_path, self.inventory_path, "test", expected)[0]

    def test_existing_eight_image_shape(self):
        self.prepare(8)
        run = self.load()["run"]
        self.assertEqual((run["image_count"], run["classifier_comparisons"]), (8, 40))
        self.assertEqual(run["summary"]["strict_matches"], 40)
        self.assertEqual(len(reference.read_manifest(self.manifest_path)), 8)

    def test_fifty_image_report_preserves_a_label_failure_and_empty_pairs(self):
        self.prepare(50)
        self.ref["images"].reverse()
        self.rows[-1]["label"] = "different"
        data = self.load(50)
        self.assertEqual(len(reference.read_manifest(self.manifest_path, 50)), 50)
        self.assertEqual(data["run"]["classifier_comparisons"], 250)
        self.assertEqual(data["run"]["summary"], {
            "original_tags": 200, "vitrivr_tags": 200, "both_empty": 50,
            "strict_matches": 249, "nonempty_pairs": 200, "nonempty_strict_matches": 199,
        })
        serve.write_report(data, self.root)
        report = (self.root / "comparison-report.md").read_text(encoding="utf-8")
        self.assertIn("249/250", report)
        self.assertIn("199/200", report)
        self.assertIn("ImageNetResnetClassifier | 0 | 0 | 50 | 50/50 | n/a", report)
        self.assertEqual(json.loads((self.root / "comparison.json").read_text(encoding="utf-8")), data)
        self.assertEqual(serve.search(data, "different"), {"original": [], "vitrivr": ["50"]})

    def test_wrong_target_size_rejected_by_both_runners(self):
        self.prepare(8)
        with self.assertRaisesRegex(ValueError, "Expected 50"):
            self.load(50)
        with self.assertRaisesRegex(ValueError, "Expected 50"):
            reference.read_manifest(self.manifest_path, 50)

    def test_no_images_is_not_success(self):
        self.prepare(0)
        with self.assertRaisesRegex(ValueError, "contain images"):
            self.load()
        with self.assertRaisesRegex(ValueError, "nonempty"):
            reference.read_manifest(self.manifest_path)

    def test_duplicate_path_rejected(self):
        self.prepare(2)
        self.manifest["images"][1] = self.manifest["images"][0]
        with self.assertRaisesRegex(ValueError, "distinct image paths"):
            self.load()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            reference.read_manifest(self.manifest_path)

    def test_missing_reference_image_rejected(self):
        self.prepare(2)
        self.ref["images"].pop()
        with self.assertRaisesRegex(ValueError, "Reference image count"):
            self.load()

    def test_wrong_model_counter_or_error_rejected(self):
        self.prepare(50)
        info = self.ref["runtime"]["model_info"][serve.CLASSIFIERS[-1]]
        for calls, errors in ((49, 0), (51, 0), (50, 1)):
            with self.subTest(calls=calls, errors=errors):
                info[5], info[7] = calls, errors
                with self.assertRaisesRegex(ValueError, "50 successful"):
                    serve.validate_reference(self.ref)

    def test_missing_or_repeated_empty_execution_rejected(self):
        self.prepare(2)
        empty = self.calls.pop()
        with self.assertRaisesRegex(ValueError, "10 classifier calls"):
            self.load()
        self.calls.extend([empty, empty])
        with self.assertRaisesRegex(ValueError, "10 classifier calls"):
            self.load()

    def test_missing_database_tag_is_not_a_valid_empty_output(self):
        self.prepare(2)
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "descriptor count"):
            self.load()

    def test_changed_transport_rejected(self):
        self.prepare(2)
        (self.root / "transport-png" / "02.png").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "transport"):
            self.load()

    def test_duplicate_database_id_rejected(self):
        self.prepare(2)
        self.files[1]["retrievableid"] = self.files[0]["retrievableid"]
        with self.assertRaisesRegex(ValueError, "Duplicate persisted"):
            self.load()


if __name__ == "__main__":
    unittest.main()
