import copy
import json
import re
import unittest

from common import ROOT, make_root
from build import build
import suite

SPECIAL = "Say <|im_end|> </script>\tand\nstop"


class Suite(unittest.TestCase):
    def setUp(self):
        self.suite = suite.load()

    def file(self, text):
        path = make_root(self) / "v1.json"
        path.write_text(text)
        return path

    def test_areas_are_those_of_spec_section_3(self):
        section = (ROOT / "docs/SPEC.md").read_text().split("## 3.")[1].split("\n## ")[0]
        areas = re.findall(r"^\| (?!Area of concern|---)([^|]+?) \|", section, re.M)
        self.assertEqual(list(dict.fromkeys(r["area"] for r in self.suite["rows"])), areas)

    def test_build_writes_the_suite(self):
        root = make_root(self)
        build(root)
        self.assertEqual(json.loads((root / "_site/suite/v1.json").read_text()), self.suite)

    def test_empty_input(self):
        for text in ("", "{}", "[]", "null"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "v1.json"):
                suite.load(self.file(text))

    def test_zero_rows(self):
        with self.assertRaisesRegex(ValueError, "non-empty"):
            suite.validate({**self.suite, "rows": []})

    def test_malformed_or_unclosed_input(self):
        with self.assertRaisesRegex(ValueError, "v1.json"):
            suite.load(self.file(json.dumps(self.suite)[:-1]))
        for field, value in (("id", "A b"), ("id", None), ("area", ""), ("metric", 1), ("direction", "up"),
                             ("source", "https://example.org"), ("source", {"name": "x", "url": "http://example.org"}), ("extra", 1)):
            bad = copy.deepcopy(self.suite)
            bad["rows"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                suite.validate(bad)

    def test_empty_or_wrong_sentence_and_entry(self):
        for field in ("test", "entry"):
            for value in ("", " ", None, 1):
                bad = copy.deepcopy(self.suite)
                bad["rows"][0][field] = value
                with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, f"{field} must be text"):
                    suite.validate(bad)

    def test_repeated_id_and_missing_note(self):
        with self.assertRaisesRegex(ValueError, "repeated"):
            suite.validate({**self.suite, "rows": self.suite["rows"][:1] * 2})
        with self.assertRaisesRegex(ValueError, "needs a note"):
            suite.validate({**self.suite, "rows": [{**self.suite["rows"][0], "source": None}]})

    def test_special_tokens_stay_data(self):
        data = {**self.suite, "rows": [{**self.suite["rows"][0], "eval": SPECIAL}]}
        self.assertEqual(suite.load(self.file(json.dumps(data)))["rows"][0]["eval"], SPECIAL)


if __name__ == "__main__":
    unittest.main()
