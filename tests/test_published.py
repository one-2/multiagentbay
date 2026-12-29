"""Numbers from papers on entry pages (scripts/published.py)."""
import json
import unittest

from common import ROOT, fixture, make_root
import published

ROW = {"model": "M", "variant": "shared; only a", "metric": "score", "higher_is_better": True, "value": "1", "arxiv": "2606.00001",
       "table": 1, "row": 0, "col": 0}


class Published(unittest.TestCase):
    def setUp(self):
        self.entry = fixture("evals")
        self.groups = {"evals": [self.entry]}

    def write(self, text):
        root = make_root(self)
        path = root / "catalogs/_published/evals" / f"{self.entry['id']}.json"
        path.parent.mkdir(parents=True)
        path.write_text(text)
        return root

    def test_empty_input(self):
        self.assertEqual(published.load(make_root(self), self.groups), {})
        for text in ("", "[]"):
            with self.assertRaises(ValueError):
                published.load(self.write(text), self.groups)

    def test_zero_count(self):
        self.assertEqual(published.section([], []), "")
        self.assertIn(">0</td>", published.section([dict(ROW, value="0")], []))

    def test_malformed_and_unclosed_input(self):
        for text in ('[{"model": "M"', '[{"model": "M"}]', json.dumps([dict(ROW, arxiv='1"><x')]), json.dumps([dict(ROW, table=0)])):
            with self.assertRaises(ValueError):
                published.load(self.write(text), self.groups)

    def test_special_tokens_are_escaped(self):
        bad = '<|im_end|></td><script>"'
        html = published.section([dict(ROW, model=bad, variant=bad, metric=bad, value=bad)], [])
        self.assertNotIn("<script>", html)
        self.assertNotIn("<|", html)
        self.assertIn("&lt;|im_end|&gt;", html)

    def test_no_condition_is_lost(self):
        html = published.section([ROW, dict(ROW, variant="shared; only b", higher_is_better=None)], [])
        self.assertEqual(html.count("shared"), 1)
        self.assertIn("only a", html)
        self.assertIn("only b", html)
        self.assertEqual(html.count("higher is better"), 1)

    def test_repository_rows_show_on_their_pages(self):
        files = sorted((ROOT / "catalogs/_published").glob("*/*.json"))
        self.assertEqual(sum(len(json.loads(f.read_text())) for f in files), 153)
        for f in files:
            page = (ROOT / f"_site/entry-{f.parent.name}-{f.stem}.html").read_text()
            self.assertEqual(page.count(published.NOTE), 1)
            self.assertEqual(page.count('<td class="num">'), len(json.loads(f.read_text())))


if __name__ == "__main__":
    unittest.main()
