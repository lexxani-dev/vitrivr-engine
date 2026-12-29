# @author Vajihe Ansari
# @version 1.0.0
"""Tests for numerical comparison and search semantics, without model changes."""

from copy import deepcopy
import unittest

from serve import ATOL, RTOL, compare, search, summarize, validate_reference


def output(concepts):
    return {"classifier": "original", "plugin": "original", "version": "0.1",
            "indexer_revision": "revision", "concepts": concepts}


def concept(label, score, kind="concept"):
    return {"label": label, "type": kind, "score": score}


# @author Vajihe Ansari
# @version 1.0.0
class ComparisonTest(unittest.TestCase):
    def test_float32_noise_passes_without_hiding_real_score_changes(self):
        reference = output([concept("a", 0.003), concept("b", 0.9)])
        actual = output([concept("a", 0.0030001), concept("b", 0.90001)])
        self.assertTrue(compare(reference, actual)["equivalent"])
        actual["concepts"][0]["score"] = 0.003 + 2 * (ATOL + RTOL * 0.003)
        difference = compare(reference, actual)
        self.assertFalse(difference["equivalent"])
        self.assertEqual(difference["score_differences"][0]["label"], "a")

    def test_label_changes_fail_even_when_scores_are_equal(self):
        difference = compare(output([concept("bust", 0.5)]), output([concept("book", 0.5)]))
        self.assertFalse(difference["equivalent"])
        self.assertEqual(difference["missing_from_vitrivr"][0]["label"], "bust")
        self.assertEqual(difference["additional_in_vitrivr"][0]["label"], "book")

    def test_original_order_is_separate_from_score_ranking(self):
        reference = output([concept("a", 0.3), concept("b", 0.8)])
        actual = output(list(reversed(reference["concepts"])))
        difference = compare(reference, actual)
        self.assertTrue(difference["equivalent"])
        self.assertFalse(difference["strict_match"])
        self.assertFalse(difference["emitted_order_equal"])
        self.assertTrue(difference["score_ranking_equal"])
        self.assertEqual(len(difference["order_differences"]), 2)

    def test_duplicate_labels_and_concept_types_are_not_collapsed(self):
        reference = output([concept("silk", 0.3), concept("silk", 0.4), concept("silk", 0.9, "style")])
        actual = deepcopy(reference)
        actual["concepts"].pop(1)
        difference = compare(reference, actual)
        self.assertFalse(difference["same_labels"])
        self.assertEqual(len(difference["missing_from_vitrivr"]), 1)
        self.assertEqual(difference["original_count"], 3)

    def test_swapped_duplicate_scores_are_order_changes(self):
        reference = output([concept("silk", 0.3), concept("silk", 0.4)])
        actual = output([concept("silk", 0.4), concept("silk", 0.3)])
        difference = compare(reference, actual)
        self.assertTrue(difference["equivalent"])
        self.assertFalse(difference["emitted_order_equal"])
        self.assertTrue(difference["score_ranking_equal"])
        self.assertEqual(len(difference["order_differences"]), 2)

    def test_duplicate_subset_uses_closest_score(self):
        difference = compare(output([concept("a", 0.1), concept("a", 0.9)]), output([concept("a", 0.9)]))
        self.assertTrue(difference["scores_within_tolerance"])
        self.assertEqual(difference["missing_from_vitrivr"][0]["score"], 0.1)

    def test_two_valid_empty_outputs_match_but_provenance_still_matters(self):
        reference = output([])
        self.assertTrue(compare(reference, deepcopy(reference))["equivalent"])
        actual = deepcopy(reference)
        actual["version"] = "different"
        self.assertFalse(compare(reference, actual)["equivalent"])

    def test_one_sided_omissions_stay_in_the_nonempty_denominator(self):
        empty, tagged = output([]), output([concept("portrait", 0.6)])
        stats = summarize([compare(tagged, empty), compare(empty, tagged), compare(empty, empty)])
        self.assertEqual(stats["both_empty"], 1)
        self.assertEqual(stats["nonempty_pairs"], 2)
        self.assertEqual(stats["nonempty_strict_matches"], 0)
        self.assertEqual(stats["strict_matches"], 1)

    def test_ranking_change_inside_tolerance_still_fails_strict_check(self):
        left = output([concept("a", 0.5), concept("b", 0.500001)])
        right = output([concept("a", 0.500001), concept("b", 0.5)])
        result = compare(left, right)
        self.assertTrue(result["equivalent"])
        self.assertTrue(result["emitted_order_equal"])
        self.assertFalse(result["score_ranking_equal"])
        self.assertFalse(result["strict_match"])

    def test_adapter_is_rejected_as_independent_reference(self):
        from serve import REVISION
        with self.assertRaisesRegex(ValueError, "genuine RedisAI"):
            validate_reference({"complete": True, "indexer_revision": REVISION, "runtime": {"kind": "torchscript-cpu"}})
        with self.assertRaisesRegex(ValueError, "must be complete"):
            validate_reference({"complete": False})

    def test_tag_search_matches_each_side_independently_without_semantic_inference(self):
        data = {"images": [
            {"id": "02", "filename": "b.jpg", "original": [output([concept("bust", 0.7)])], "vitrivr": [output([concept("book", 0.9)])]},
            {"id": "01", "filename": "a.jpg", "original": [output([concept("bust sculpture", 0.3)])], "vitrivr": [output([concept("bust", 0.4)])]},
        ]}
        self.assertEqual(search(data, "BUST"), {"original": ["01", "02"], "vitrivr": ["01"]})
        self.assertEqual(search(data, "bust sculpture"), {"original": ["01"], "vitrivr": []})
        self.assertEqual(search(data, "statue"), {"original": [], "vitrivr": []})


if __name__ == "__main__":
    unittest.main()
