import json
import unittest

from common import SPEC, fixture, fixtures, make_root
from build import build

SPECIAL = "Say <|im_end|> </script><img src=x onerror=alert(1)>\tand\nstop"


class Build(unittest.TestCase):
    def test_zero_entries(self):
        root = make_root(self)
        self.assertEqual(build(root), {c: 0 for c in SPEC["catalogs"]})
        out = root / "_site"
        for catalog in SPEC["catalogs"]:
            self.assertEqual((out / f"index/{catalog}.tsv").read_text(), "id\tname\tkind\ttags\tdescription\turl\n")
            self.assertIn(f'data-catalog="{catalog}"', (out / f"{catalog}.html").read_text())
        for name in ("index.html", "catalogs.json", "llms.txt", "catalog.js", "style.css"):
            self.assertTrue((out / name).is_file(), name)

    def test_no_mark_is_left_and_no_page_is_indexable(self):
        root = make_root(self)
        build(root)
        for path in (root / "_site").glob("*.html"):
            text = path.read_text()
            self.assertNotIn("{{", text, path.name)
            self.assertNotIn("<!--", text, path.name)
            self.assertIn('content="noindex"', text, path.name)

    def test_entries_reach_every_output(self):
        root = make_root(self, [group[0] for group in fixtures().values()])
        self.assertEqual(set(build(root).values()), {1})
        data = json.loads((root / "_site/catalogs.json").read_text())
        self.assertEqual(data["entries"]["evals"][0]["id"], "testdata-evals")
        self.assertIn("testdata-evals\t", (root / "_site/index/evals.tsv").read_text())

    def test_special_tokens_stay_data(self):
        entry = {**fixture("evals"), "name": SPECIAL, "behavior": SPECIAL}
        root = make_root(self, [entry])
        build(root)
        self.assertEqual(json.loads((root / "_site/data/evals.json").read_text())["entries"][0]["name"], SPECIAL)
        rows = (root / "_site/index/evals.tsv").read_text().splitlines()
        self.assertEqual((len(rows), len(rows[1].split("\t"))), (2, 6))
        page = (root / "_site/evals.html").read_text()
        self.assertNotIn("<img", page)  # the list holds the text escaped (issue 95)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", page)


if __name__ == "__main__":
    unittest.main()
