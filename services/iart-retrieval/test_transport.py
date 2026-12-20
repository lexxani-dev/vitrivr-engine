# @author Vajihe Ansari
# @version 1.0.0
"""Protect the existing vitrivr text content contract and full-sentence input."""

import base64
import unittest
from urllib.parse import parse_qs, urlencode

from serve import decode_data_url


# @author Vajihe Ansari
# @version 1.0.0
class ExistingClipTransportTest(unittest.TestCase):
    def test_existing_textcontent_format_preserves_the_complete_sentence(self):
        text = "a man behind a white piano"
        data = "data:text/plain;charset=utf-8," + base64.b64encode(text.encode("utf-8")).decode("ascii")
        body = urlencode({"data": data})
        value = parse_qs(body)["data"][0]
        self.assertEqual(decode_data_url(value, "text"), text)

    def test_utf8_plus_signs_and_punctuation_survive_form_encoding(self):
        text = "Une mère + son enfant — a woman holding a child."
        data = "data:text/plain;charset=utf-8," + base64.b64encode(text.encode("utf-8")).decode("ascii")
        self.assertEqual(decode_data_url(parse_qs(urlencode({"data": data}))["data"][0], "text"), text)

    def test_standard_base64_text_urls_also_decode(self):
        encoded = base64.b64encode(b"a landscape with mountains and a river").decode("ascii")
        self.assertEqual(decode_data_url("data:text/plain;base64," + encoded, "text"),
                         "a landscape with mountains and a river")

    def test_empty_queries_and_malformed_base64_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            decode_data_url("data:text/plain;charset=utf-8,", "text")
        with self.assertRaisesRegex(ValueError, "base64"):
            decode_data_url("data:text/plain;charset=utf-8,%%%", "text")


if __name__ == "__main__":
    unittest.main()
