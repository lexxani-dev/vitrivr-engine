# @author Vajihe Ansari
# @version 1.0.0
"""Keep issue #23 evaluation independent and strict on both runtime paths."""

import unittest
from probe_iconclass import ICON, compare_runs
from serve import REVISION, verify_separate_runtime


def output(ids):
    # Equal scores, including the last three slots. Label and position still matter.
    tags = [{"type": "concept", "label": str(i), "score": 0.003} for i in ids]
    return {"classifier": ICON, "plugin": "iconclass_clip_classifier", "version": "0.1",
            "indexer_revision": REVISION, "count": len(tags), "concepts": tags}


def run(ids, embedding="vector"):
    return {"result": output(ids), "input_sha256": "png", "input": "crop", "embedding": embedding}


# @author Vajihe Ansari
# @version 1.0.0
class ProbeTest(unittest.TestCase):
    def setUp(self):
        self.ids = list(range(25))
        self.images = [{"input_sha256": "png", "filename": "test", "source_sha256": "image",
                        "classifiers": {ICON: output(self.ids)}}]

    def test_equal_scores_cannot_hide_a_cutoff_change(self):
        changed = self.ids[:-2] + [26, 27]
        stats = compare_runs(self.images, [run(changed)], [run(changed)])
        self.assertEqual(stats["candidate_strict"], 0)
        self.assertEqual(stats["candidate_same_labels"], 0)
        self.assertEqual(len(stats["details"][0]["candidate"]["missing_from_vitrivr"]), 2)
        self.assertEqual(stats["remaining"], ["test"])

    def test_tied_order_changes_are_still_failures(self):
        stats = compare_runs(self.images, [run(self.ids)], [run(self.ids[::-1])])
        self.assertEqual(stats["candidate_strict"], 0)
        self.assertEqual(stats["candidate_same_labels"], 1)
        self.assertEqual(stats["regressions"], ["test"])

    def test_recovery_requires_actual_candidate_output(self):
        stats = compare_runs(self.images, [run(self.ids[::-1])], [run(self.ids, "new")])
        self.assertEqual(stats["same_graph_inputs"], 1)
        self.assertEqual(stats["same_embeddings"], 0)
        self.assertEqual((stats["control_strict"], stats["candidate_strict"]), (0, 1))

    def test_mismatched_png_rejected(self):
        with self.assertRaisesRegex(ValueError, "different PNG"):
            compare_runs(self.images, [run(self.ids)], [dict(run(self.ids), input_sha256="changed")])

    def test_same_reference_runtime_or_different_image_is_rejected(self):
        ref = dict(container_id="a", redis_run_id="b", image_digest="sha256:example")
        candidate = dict(container_id="c", redis_run_id="d", image="image@sha256:example")
        verify_separate_runtime(candidate, ref)
        for override in (dict(container_id="a"), dict(redis_run_id="b"), dict(image="wrong")):
            with self.assertRaises(ValueError):
                verify_separate_runtime({**candidate, **override}, ref)


if __name__ == "__main__":
    unittest.main()
