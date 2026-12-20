import copy
import json
import os
import re
import shutil
import subprocess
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
        if "row" in field:
            field["sizes"] = []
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

    def test_each_size_is_a_sub_row(self):
        for card in CARDS:
            page = card_pages.card_body(card, SUITE)
            subs = [sub for value in card["values"] for sub in value["sizes"]]
            self.assertEqual(page.count('<tr class="size">'), len(subs))
            for sub in subs:
                self.assertIn(f"{escape(sub['location'])}. Read {sub['date_read']}.", page)
        grid = card_pages.grid_body(CARDS, SUITE)
        keys = {(value["row"], sub["group"], sub["size"]) for card in CARDS for value in card["values"] for sub in value["sizes"]}
        self.assertEqual(grid.count('<tr class="size">'), len(keys))
        for row in re.findall(r"<tr.*?</tr>", grid.split("</thead>")[1].split("<tfoot>")[0]):
            if 'class="area"' not in row:
                self.assertEqual(len(re.findall(r"<td[ >]", row)), len(CARDS))

    def test_pages_define_n(self):
        for html in (card_pages.card_body(CARDS[0], SUITE), card_pages.grid_body(CARDS, SUITE)):
            self.assertIn(card_pages.N_LINE, html)
            for row in SUITE["rows"]:
                self.assertIn(f"n counts: {escape(row['n_counts'])}", html)

    def test_sizes_empty_input_and_none_value_with_sizes(self):
        card = card_with("none")
        self.assertNotIn('class="size"', card_pages.card_body(card, SUITE))
        self.assertNotIn('class="size"', card_pages.grid_body([card], SUITE))
        source = next(sub for c in CARDS for v in c["values"] for sub in v["sizes"])
        card["values"][0]["sizes"] = [source]
        cards.validate(card, SUITE)
        page = card_pages.card_body(card, SUITE)
        self.assertIn("by size, below", page)
        self.assertEqual(page.count('<tr class="size">'), 1)
        self.assertEqual(card_pages.coverage(card, SUITE), (1, 0, AREAS - 1))

    def test_special_tokens_in_sizes_stay_data(self):
        card = copy.deepcopy(CARDS[0])
        sub = next(sub for v in card["values"] for sub in v["sizes"])
        for key in ("group", "location", "unit", "spread", "note"):
            sub[key] = SPECIAL + " <b"
        sub["source"] = 'https://example.org/"onmouseover="x'
        for html in (card_pages.card_body(card, SUITE), card_pages.grid_body([card], SUITE)):
            self.assertIn("&lt;|im_end|&gt;", html)
            for bad in ("<img", "</script>", "<|", "<b", "<!--", '"onmouseover'):
                self.assertNotIn(bad, html)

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

    def test_an_empty_grid_cell_says_why(self):
        grid = card_pages.grid_body(CARDS, SUITE)
        self.assertNotIn("<td></td>", grid)
        blank = [row["id"] for i, row in enumerate(SUITE["rows"])
                 if all(c["values"][i]["status"] == "none" and not c["values"][i]["sizes"] for c in CARDS)]
        self.assertEqual(grid.count("No published value for any model here."), len(blank))
        for card in CARDS:
            page = card_pages.card_body(card, SUITE)
            for target in re.findall(rf'href="card-{card["id"]}\.html#(row-[^"]+)"', grid):
                self.assertIn(f'<tr id="{target}">', page)

    def test_empty_cell_reasons(self):
        card = card_with("none")
        self.assertIn(f'<span class="meta">{card_pages.NO_VALUE}</span>', card_pages.grid_body([card], SUITE))
        self.assertEqual(card_pages.grid_cell(None), f'<td><span class="meta">{card_pages.NO_SIZE}</span></td>')
        sized = next(v for c in CARDS for v in c["values"] if v["status"] == "none" and v["sizes"])
        self.assertIn(card_pages.BY_SIZE, card_pages.grid_cell(sized))
        # Special tokens and an unclosed tag in a card id or row stay data.
        value = dict(sized, row=SPECIAL + " <b", note=SPECIAL)
        cell = card_pages.grid_cell(value, card=SPECIAL + " <b")
        for bad in ("<img", "</script>", "<|", "<b", "<!--"):
            self.assertNotIn(bad, cell)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_grid_pager(self):
        out = make_root(self) / "_site"
        build.build(out.parent, out)
        self.assertIn('<script defer src="grid.js"></script>', (out / "grid.html").read_text())

        def run(models, visible):
            done = subprocess.run(["node", str(ROOT / "tests/grid_check.js"), str(out)], capture_output=True, text=True,
                                  timeout=30, env=dict(os.environ, GRID_CASE=json.dumps({"models": models, "visible": visible})))
            self.assertEqual(done.returncode, 0, done.stderr)
            return json.loads(done.stdout)

        self.assertIsNone(run(None, 2)["first"])  # no grid on the page
        self.assertIsNone(run(0, 2)["first"])  # no model column
        self.assertTrue(run(2, 2)["first"]["hidden"])  # every model fits
        got = run(9, 7)
        self.assertEqual(got["first"], {"hidden": False, "text": "Models 1–7 of 9", "previous": True, "next": False})
        self.assertEqual(got["next"], {"hidden": False, "text": "Models 3–9 of 9", "previous": False, "next": True})
        self.assertEqual(run(9, 1)["next"]["text"], "Model 2 of 9")
        self.assertEqual(got["moves"], [[-54, -54], [0, 0]])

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
