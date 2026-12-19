"""The home page hero, Catalogs list and search index."""
import json
import shutil
import subprocess
import unittest

from common import ROOT, SPEC, card_fixture, fixture, fixtures, make_root

import suite
from build import build

SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} <!--FOOTER--> <b'
CATALOGS = SPEC["catalogs"]


def sourced(value):
    return dict(status="sourced", value=value, n=None, spread=None, source="https://example.org/x",
                location="Table 1", date_read="2026-12-19", checked="primary", note=None)


class Home(unittest.TestCase):
    def built(self, entries=(), card=None):
        root = make_root(self, entries)
        if card:
            (root / "cards/testdata-model.json").write_text(json.dumps(card))
        build(root)
        self.root = root
        return root / "_site"

    def items(self, out):
        return json.loads((out / "search.json").read_text())["items"]

    def test_hero_then_search_then_cards_then_catalogs(self):
        home = (self.built() / "index.html").read_text()
        marks = ['<body class="home">', "<h1>Multi<em>Agent</em>Bay</h1>", "Work in progress.", 'id="search-all"',
                 "<h2>Model cards</h2>", '<ul class="cat-list">']
        self.assertEqual(sorted(marks, key=home.index), marks)
        self.assertEqual(home.count("<h1"), 1)
        self.assertNotIn("Most popular", home)

    def test_hero_is_on_the_home_page_only(self):
        out = self.built()
        for path in out.glob("*.html"):
            self.assertEqual('class="hero wrap"' in path.read_text(), path.name == "index.html", path.name)

    def test_zero_count(self):
        out = self.built()
        home = (out / "index.html").read_text()
        self.assertEqual(home.count('<p class="metrics">0 entries</p>'), len(CATALOGS))
        self.assertEqual([item["group"] for item in self.items(out)], ["Model card"])

    def test_every_catalogue_is_listed_and_searchable(self):
        out = self.built([group[0] for group in fixtures().values()])
        home = (out / "index.html").read_text()
        self.assertEqual(home.count('<p class="metrics">1 entry</p>'), len(CATALOGS))
        hrefs = [item["href"] for item in self.items(out)]
        self.assertEqual(hrefs, ["card-testdata-model.html"] + [f"entry-{name}-testdata-{name}.html" for name in CATALOGS])
        for name, spec in CATALOGS.items():
            self.assertIn(f'<a href="{name}.html">', home)
            self.assertIn(spec["title"], home)

    def test_placeholders_are_not_searchable(self):
        card = card_fixture()
        for field in (card["release_date"], card["weights"], *card["values"]):
            field["note"] = "secretnote"
        item = self.items(self.built(card=card))[0]
        self.assertEqual(item["words"], "testdata model testdata-model testdata")
        self.assertNotIn("placeholder", (self.root / "_site/search.json").read_text())
        self.assertIn("0 of", item["text"])

    def test_only_sourced_evals_of_a_card_are_searchable(self):
        rows = suite.load()["rows"]
        card = card_fixture()
        card["weights"] = sourced("closed")
        card["values"][0] = {**card["values"][0], **sourced(73), "unit": "percent"}  # keeps fields a later card format adds
        item = self.items(self.built(card=card))[0]
        self.assertIn(rows[0]["eval"].lower(), item["words"])
        self.assertIn("closed", item["words"])
        self.assertNotIn(rows[-1]["eval"].lower(), item["words"])
        self.assertNotIn("73", item["words"])
        self.assertIn("1 of", item["text"])

    def test_malformed_or_unclosed_input_and_special_tokens_stay_data(self):
        entry = {**fixture("evals"), "name": SPECIAL, "behavior": SPECIAL}
        out = self.built([entry])
        self.assertEqual(self.items(out)[1]["name"], SPECIAL)
        self.assertNotIn("onerror", (out / "index.html").read_text())

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_scripts(self):
        out = self.built([fixture("evals")])
        for args in (["tests/fuzzy_check.js"], ["tests/search_check.js", str(out)]):
            done = subprocess.run(["node", *args], cwd=ROOT, capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
