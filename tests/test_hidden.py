import json
import unittest

from common import fixture, make_root
from build import build

HIDDEN = {"date": "2026-01-01", "commit": "abc", "ran": "One run.", "failed": ["It stopped."], "notes": "One run only."}


class Hidden(unittest.TestCase):
    def test_hidden_entry_is_only_on_its_own_page(self):
        entry = fixture("evals")
        entry = {**entry, "links": {**entry["links"], "Code": "https://github.com/testdata/testdata"}, "hidden": HIDDEN}
        root = make_root(self, [entry])
        self.assertEqual(build(root)["evals"], 0)
        out = root / "_site"
        page = out / "entry-evals-testdata-evals.html"
        self.assertIn("It stopped.", page.read_text())
        self.assertNotIn(entry["behavior"], page.read_text())
        for name in ("evals.html", "catalogs.json", "data/evals.json", "search.json", "index/evals.tsv"):
            self.assertNotIn("testdata-evals", (out / name).read_text(), name)

    def test_without_the_flag_the_entry_is_back(self):
        root = make_root(self, [fixture("evals")])
        self.assertEqual(build(root)["evals"], 1)
        self.assertIn("testdata-evals", json.dumps(json.loads((root / "_site/catalogs.json").read_text())))


if __name__ == "__main__":
    unittest.main()
