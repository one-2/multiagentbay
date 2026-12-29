"""Numbers from papers on entry pages (scripts/published.py)."""
import json
import unittest

from common import ROOT, fixture, make_root
import published

ROW = {"model": "M", "variant": "shared; only a", "metric": "score", "higher_is_better": True, "value": "1", "arxiv": "2606.00001",
       "tabular_index": 1, "caption": "Scores.", "row": 0, "col": 0}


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
        for text in ('[{"model": "M"', '[{"model": "M"}]', json.dumps([dict(ROW, arxiv='1"><x')]), json.dumps([dict(ROW, tabular_index=-1)])):
            with self.assertRaises(ValueError):
                published.load(self.write(text), self.groups)

    def test_special_tokens_are_escaped(self):
        bad = '<|im_end|></td><script>"'
        html = published.section([dict(ROW, model=bad, variant=bad, metric=bad, value=bad, caption=bad.replace("_", ""))], [])
        self.assertNotIn("<script>", html)
        self.assertNotIn("<|", html)
        self.assertIn("&lt;|im_end|&gt;", html)

    def test_caption_is_the_locator(self):
        long = "Net income ($) of each firm, e.g. A vs. B, in " + "many " * 40
        for caption, shown in (
                ("", ""), ("  ", ""), ("Scores of all models. More text.", "Scores of all models."),
                ("Mean score per model", "Mean score per model"),
                (long[:200], long[:200].rsplit(" ", 1)[0] + "…"),
                ("Actions counts all calls \\textbf{per", "Actions counts all calls…"),
                ("Score of $x_i$ runs.", ""), ("\\textbf{Scores} of all models.", ""),
                ("Cost (in \\$) per run.", "")):
            self.assertEqual(published.locator(caption), shown, caption)
        html = published.section([dict(ROW, caption="A <b> & c.")], [])
        self.assertIn("Table caption: A &lt;b&gt; &amp; c.</p>", html)
        empty = published.section([dict(ROW, caption="")], [])
        self.assertNotIn("Table caption", empty)
        self.assertNotIn("Table 1", html + empty)
        self.assertIn('href="https://arxiv.org/abs/2606.00001"', empty)

    def test_no_condition_is_lost(self):
        html = published.section([ROW, dict(ROW, variant="shared; only b", higher_is_better=None)], [])
        self.assertEqual(html.count("shared"), 1)
        self.assertIn("only a", html)
        self.assertIn("only b", html)
        self.assertEqual(html.count("higher is better"), 1)

    def test_repository_rows_show_on_their_pages(self):
        files = sorted((ROOT / "catalogs/_published").glob("*/*.json"))
        self.assertEqual(sum(len(json.loads(f.read_text())) for f in files), 409)
        for f in files:
            page = (ROOT / f"_site/entry-{f.parent.name}-{f.stem}.html").read_text()
            self.assertEqual(page.count(published.NOTE), 1)
            self.assertEqual(page.count('<td class="num">'), len(json.loads(f.read_text())))


if __name__ == "__main__":
    unittest.main()
