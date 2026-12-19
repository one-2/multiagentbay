"""The entry pages: entry-<catalog>-<id>.html."""
import json
import unittest
from html import escape

from common import ROOT, SPEC, fixture, fixtures, make_root

import card_pages
import entry_pages
from build import build
from entries import entries, entry_href
from test_navigation import parse

SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> <!--FOOTER--> <b'
ENTRY = fixture("evals")["id"]


def row(**changes):
    return {"model": {"name": "Testdata model"}, "dataset": {"task_id": "t"}, "metric": "testdata metric", "value": 5,
            "unit": "%", "role": "eval", "n": None, "spread": None, "source": {"url": "https://example.org/p"},
            "locator": "Table 1", **changes}


def built(case, items, rows=None):
    root = make_root(case, items)
    if rows is not None:
        (root / "catalogs/_results/evals").mkdir(parents=True)
        (root / f"catalogs/_results/evals/{ENTRY}.json").write_text(json.dumps(rows))
    build(root)
    return root / "_site"


class EntryPages(unittest.TestCase):
    def test_zero_entries(self):
        self.assertEqual(list(built(self, []).glob("entry-*.html")), [])

    def test_one_page_for_each_entry(self):
        out = built(self, [group[0] for group in fixtures().values()])
        self.assertEqual(sorted(p.name for p in out.glob("entry-*.html")),
                         sorted(entry_href(c, f"testdata-{c}") for c in SPEC["catalogs"]))
        for path in out.glob("entry-*.html"):
            parse(path)

    def test_zero_results(self):
        page = (built(self, [fixture("evals")]) / entry_href("evals", ENTRY)).read_text()
        self.assertIn("No per-model result for this entry.", page)
        self.assertNotIn("<table", page)

    def test_result_shows_n_spread_mark_and_card_link(self):
        made = [row(), row(value=6, n=3, n_unit="runs", spread={"type": "ci95", "low": 4, "high": 8})]
        page = (built(self, [fixture("evals")], made) / entry_href("evals", ENTRY)).read_text()
        for text in ("Per-model results: 2. Verified: 0. Unverified: 2.", "Both labellers were AI agents. No person checked the rows.",
                     "not reported", "3 runs", "95% CI 4 to 8", "Table 1", "unverified", '<a href="card-testdata-model.html">Testdata model</a>'):
            self.assertIn(text, page)

    def test_malformed_input_and_special_tokens_stay_data(self):
        entry = {**fixture("evals"), "name": SPECIAL, "behavior": SPECIAL, "evidence": SPECIAL, "tags": [SPECIAL[:50]]}
        out = built(self, [entry], [row(metric=SPECIAL, model={"name": SPECIAL}, setting=SPECIAL, locator=SPECIAL)])
        path = out / entry_href("evals", ENTRY)
        parse(path)
        page = path.read_text()
        self.assertNotIn("<img src=x", page)
        self.assertEqual(page.count('<footer class="wrap">'), 1)
        self.assertIn(f"<h1>{escape(SPECIAL)}</h1>", page)


class RealEntries(unittest.TestCase):
    def test_every_field_value_reaches_the_page(self):
        for catalog, group in entries(ROOT).items():
            for entry in group:
                page = entry_pages.entry_body(entry, SPEC["catalogs"][catalog]["title"], [], [])
                values = [entry[k] for k in ("name", "behavior", "setup", "evidence", "limitation")]
                values += list(entry["links"].values()) + [v for v in entry["details"].values() if isinstance(v, str)]
                values += [v for v in (entry.get("source") or {}).values() if isinstance(v, str)]
                for value in values:
                    self.assertIn(escape(value), page, (catalog, entry["id"]))

    def test_cib_page_shows_half_intervals_and_no_ends(self):
        rows = [{**r, "verified": None} for r in json.loads((ROOT / "catalogs/_results/evals/collaborative-intelligence.json").read_text())]
        page = entry_pages.result_section(rows, [])
        self.assertEqual(page.count("(half the 95% bootstrap interval)"), 252)
        self.assertNotIn("95% CI", page)
        self.assertIn(card_pages.VERIFIED_LINE, page)


if __name__ == "__main__":
    unittest.main()
