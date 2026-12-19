import copy
import re
import shutil
import unittest
from html import escape

from common import ROOT, make_root

import build
import card_pages
import cards
import suite

SUITE = suite.load()
CARDS = cards.load()
SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} <!--HEADER--> "q"'
AREAS = len(card_pages.areas(SUITE))


def card_with(status):
    """A card with every field and value set to placeholder or none."""
    card = copy.deepcopy(CARDS[0])
    for field in [card["release_date"], card["weights"], *card["values"]]:
        for key in set(field) - {"row"}:
            field[key] = None
        field["status"] = status
    cards.validate(card, SUITE)
    return card


def placeholder_cells(html):
    return re.findall(r'<td class="placeholder"[^>]*>(.*?)</td>', html)


class CardPagesTest(unittest.TestCase):
    def test_empty_input(self):
        self.assertIn("No model cards.", card_pages.grid_body([], SUITE))
        self.assertNotIn(card_pages.DEMO_LINE, card_pages.grid_body([], SUITE))

    def test_zero_count(self):
        card = card_with("none")
        self.assertEqual(card_pages.coverage(card, SUITE), (0, 0, AREAS))
        for html in (card_pages.card_body(card, SUITE), card_pages.grid_body([card], SUITE)):
            self.assertNotIn("placeholder value", html)
            self.assertEqual(placeholder_cells(html), [])
            self.assertNotIn('class="number"', html)
        self.assertIn(f"0 areas with a sourced value, 0 placeholder, {AREAS} no data", card_pages.card_body(card, SUITE))
        # A value of 0 is a result and is shown.
        opus = next(c for c in CARDS if c["id"] == "claude-opus-5-5")
        self.assertIn('<span class="number">0</span>', card_pages.card_body(opus, SUITE))

    def test_placeholder_rules(self):
        card = card_with("placeholder")
        rows = len(SUITE["rows"])
        self.assertEqual(card_pages.coverage(card, SUITE), (0, AREAS, 0))
        for html in (card_pages.card_body(card, SUITE), card_pages.grid_body([card], SUITE)):
            self.assertIn(card_pages.DEMO_LINE, html)
            self.assertEqual(placeholder_cells(html), ["placeholder"] * (len(placeholder_cells(html))))
            self.assertNotIn('class="number"', html)
        self.assertEqual(len(placeholder_cells(card_pages.grid_body([card], SUITE))), rows)

    def test_pages_show_unit_note_and_swarmharm_run_count(self):
        runs = 0
        for card in CARDS:
            page = card_pages.card_body(card, SUITE)
            grid = card_pages.grid_body([card], SUITE)
            for field in [card["release_date"], card["weights"], *card["values"]]:
                if field["note"]:
                    self.assertIn(f"<p>{escape(field['note'])}</p>", page)
            for value in card["values"]:
                if value["status"] not in card_pages.RESULTS:
                    continue
                unit = f'<span class="meta">{escape(value["unit"])}</span>'
                self.assertIn(unit, page)
                self.assertIn(unit, grid)
                if value["row"].startswith("swarmharm-"):
                    runs += 1
                    self.assertIn(f'<td data-label="n">{value["n"]}</td>', page)
                    self.assertIn(f'<span class="meta">n: {value["n"]}</span>', grid)
        self.assertGreater(runs, 0)

    def test_demo_line_only_with_a_placeholder(self):
        card = card_with("none")
        self.assertNotIn(card_pages.DEMO_LINE, card_pages.card_body(card, SUITE))
        card["release_date"]["status"] = "placeholder"
        self.assertIn(card_pages.DEMO_LINE, card_pages.card_body(card, SUITE))

    def test_malformed_or_unclosed_input_and_special_tokens_stay_data(self):
        card = copy.deepcopy(CARDS[0])
        card["model"] = card["developer"] = SPECIAL + " <b"
        value = next(v for v in card["values"] if v["status"] == "sourced")
        value["note"] = value["location"] = value["unit"] = value["spread"] = SPECIAL
        card["release_date"]["note"] = card["weights"]["note"] = SPECIAL
        value["source"] = 'https://example.org/"onmouseover="x'
        for html in (card_pages.card_body(card, SUITE), card_pages.grid_body([card], SUITE)):
            for bad in ("<img", "</script>", "<|", "<b", "<!--", '"onmouseover'):
                self.assertNotIn(bad, html)

    def test_build_writes_pages(self):
        root = make_root(self)
        shutil.copytree(ROOT / "cards", root / "cards", dirs_exist_ok=True)
        (root / "cards/testdata-model.json").unlink()
        out = root / "_site"
        build.build(root, out)
        grid = (out / "grid.html").read_text()
        self.assertIn('<a href="grid.html">Model cards</a>', (out / "index.html").read_text())
        for card in CARDS:
            page = (out / f"card-{card['id']}.html").read_text()
            self.assertIn(f'href="card-{card["id"]}.html"', grid)
            self.assertIn('content="noindex"', page)
            self.assertIn("Coverage: ", page)
            self.assertNotRegex(page.lower(), r"composite|\bgrade:")


if __name__ == "__main__":
    unittest.main()
