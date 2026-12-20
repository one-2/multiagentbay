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


def sized_rows(html):
    return len(re.findall(r'<tr class="size"', html))


def mix(tint, paper, share):
    return [share * a + (1 - share) * b for a, b in zip(tint, paper)]


def contrast(one, other):
    def light(rgb):
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (x / 255 for x in rgb))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((light(one), light(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def value_of(number, unit="percent", status="sourced"):
    return {"status": status, "value": number, "unit": unit}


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
                self.assertIn(f'<span class="meta">{escape(value["unit"])}</span>', page)
                self.assertIn(f"<dd>{card_pages.number(value['value'])} {escape(value['unit'])}</dd>", grid)
                if value["row"].startswith("swarmharm-"):
                    runs += 1
                    self.assertIn(f'<td data-label="n">{value["n"]}</td>', page)
                    self.assertIn(f"<dt>n</dt><dd>{value['n']}</dd>", grid)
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
        self.assertEqual(sized_rows(grid), len(keys))
        for row in re.findall(r"<tr.*?</tr>", grid.split("</thead>")[1].split("<tfoot>")[0]):
            self.assertEqual(len(re.findall(r"<td[ >]", row)), len(CARDS))

    def test_pages_define_n(self):
        for html in (card_pages.card_body(CARDS[0], SUITE), card_pages.grid_body(CARDS, SUITE)):
            self.assertIn(card_pages.N_LINE, html)
            for row in SUITE["rows"]:
                self.assertIn(f"n counts: {escape(row['n_counts'])}", html)

    def test_sizes_empty_input_and_none_value_with_sizes(self):
        card = card_with("none")
        self.assertNotIn('class="size"', card_pages.card_body(card, SUITE))
        self.assertEqual(sized_rows(card_pages.grid_body([card], SUITE)), 0)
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
            sub[key] = SPECIAL + " <blink"
        sub["source"] = 'https://example.org/"onmouseover="x'
        for html in (card_pages.card_body(card, SUITE), card_pages.grid_body([card], SUITE)):
            self.assertIn("&lt;|im_end|&gt;", html)
            for bad in ("<img", "</script>", "<|", "<blink", "<!--", '"onmouseover'):
                self.assertNotIn(bad, html)

    def test_demo_line_only_with_a_placeholder(self):
        card = card_with("none")
        self.assertNotIn(card_pages.DEMO_LINE, card_pages.card_body(card, SUITE))
        card["release_date"]["status"] = "placeholder"
        self.assertIn(card_pages.DEMO_LINE, card_pages.card_body(card, SUITE))

    def test_malformed_or_unclosed_input_and_special_tokens_stay_data(self):
        card = copy.deepcopy(CARDS[0])
        card["model"] = card["developer"] = SPECIAL + " <blink"
        value = next(v for v in card["values"] if v["status"] == "sourced")
        value["note"] = value["location"] = value["unit"] = value["spread"] = SPECIAL
        card["release_date"]["note"] = card["weights"]["note"] = SPECIAL
        value["source"] = 'https://example.org/"onmouseover="x'
        for html in (card_pages.card_body(card, SUITE), card_pages.grid_body([card], SUITE)):
            for bad in ("<img", "</script>", "<|", "<blink", "<!--", '"onmouseover'):
                self.assertNotIn(bad, html)

    def test_an_empty_grid_cell_says_why(self):
        grid = card_pages.grid_body(CARDS, SUITE)
        self.assertNotIn("<td></td>", grid)
        blank = [row["id"] for i, row in enumerate(SUITE["rows"])
                 if all(c["values"][i]["status"] == "none" and not c["values"][i]["sizes"] for c in CARDS)]
        self.assertEqual(grid.count("No published value for any model here."), len(blank))
        for card in CARDS:
            page = card_pages.card_body(card, SUITE)
            # [^"]* so that an empty "#row-" anchor fails: sub-row popovers had it.
            for target in re.findall(rf'href="card-{card["id"]}\.html#([^"]*)"', grid):
                self.assertIn(f'<tr id="{target}">', page)

    def test_empty_cell_reasons(self):
        card = card_with("none")
        self.assertIn(f'<span class="meta">{card_pages.NO_VALUE}</span>', card_pages.grid_body([card], SUITE))
        self.assertEqual(card_pages.grid_cell(None), f'<td><span class="meta">{card_pages.NO_SIZE}</span></td>')
        sized = next(v for c in CARDS for v in c["values"] if v["status"] == "none" and v["sizes"])
        self.assertIn(card_pages.BY_SIZE, card_pages.grid_cell(sized))
        # Special tokens and an unclosed tag in a card id or row stay data.
        value = dict(sized, row=SPECIAL + " <blink", note=SPECIAL)
        cell = card_pages.grid_cell(value, card=SPECIAL + " <blink", row=SPECIAL + " <blink")
        for bad in ("<img", "</script>", "<|", "<blink", "<!--"):
            self.assertNotIn(bad, cell)

    def test_grid_keeps_every_value_and_caveat(self):
        grid = card_pages.grid_body(CARDS, SUITE)
        ids = re.findall(r' id="(pop-\d+)"', grid)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sorted(ids), sorted(re.findall(r'class="(?:val|name)" popovertarget="(pop-\d+)"', grid)))
        boxes = dict(re.findall(r'<div popover id="(pop-\d+)"(.*?)</p></div>', grid))
        self.assertEqual(sorted(boxes), sorted(ids))
        checked = 0
        for card in CARDS:
            mine = [box for box in boxes.values() if f'aria-label="{escape(card["model"])}"' in box]
            for value in card["values"]:
                for field in [value, *value["sizes"]]:
                    note = [f"<dt>Note</dt><dd>{escape(field['note'])}</dd>"] if field["note"] else []
                    if field["status"] in card_pages.RESULTS:
                        absent = field.get("spread_note", card_pages.NOT_REPORTED)
                        spread = absent if field["spread"] is None else field["spread"]
                        n = card_pages.NOT_REPORTED if field["n"] is None else field["n"]
                        parts = [f"<dd>{card_pages.number(field['value'])} {escape(field['unit'])}</dd>",
                                 f"<dt>n</dt><dd>{n}</dd>", f"<dt>Spread</dt><dd>{escape(spread)}</dd>",
                                 card_pages.link(field), f"<dd>{escape(field['location'])}</dd>",
                                 f"<dd>{field['date_read']}</dd>", *note]
                        checked += 1
                    else:
                        parts = note
                    if parts:
                        self.assertTrue(any(all(part in box for part in parts) for box in mine), (card["id"], parts))
        self.assertGreater(checked, 0)

    def test_grid_shade_follows_the_direction(self):
        fields = [value_of(0), value_of(25), value_of(100), {"status": "none"}]
        self.assertEqual(card_pages.goodness(fields, "lower"), [1, 0.75, 0, None])
        self.assertEqual(card_pages.goodness(fields, "higher"), [0, 0.25, 1, None])
        for direction in ("neither", None):
            self.assertEqual(card_pages.goodness(fields, direction), [None] * 4)
        # No values, one value, the same values or two units: nothing to compare.
        for same in ([], [{"status": "none"}], [value_of(0)], [value_of(0), value_of(0)], [value_of(1), value_of(2, "other")]):
            self.assertEqual(card_pages.goodness(same, "lower"), [None] * len(same))
        grid = card_pages.grid_body(CARDS, SUITE)
        self.assertIn('class="shade best" style="--good:1.000"', grid)
        self.assertEqual(grid.count('class="shade best"'), grid.count('<span class="visually-hidden">best value</span>'))
        unstated = copy.deepcopy(SUITE)
        for row in unstated["rows"]:
            row["direction"] = None
        self.assertNotIn('class="shade', card_pages.grid_body(CARDS, unstated))

    def test_shaded_text_has_a_contrast_of_4_5(self):
        style, sheet = (ROOT / "style.css").read_text(), (ROOT / "cards.css").read_text()
        self.assertIn(".grid td.shade .meta { color: var(--ink); }", sheet)
        low, gain = map(int, re.search(r"var\(--go\) calc\((\d+)% \+ var\(--good\) \* (\d+)%\), var\(--paper\)", sheet).groups())
        for theme in (0, 1):
            colour = {}
            for name in ("go", "paper", "ink"):
                found = re.search(rf"--{name}: light-dark\(#(\w{{6}}), #(\w{{6}})\)", style)[theme + 1]
                colour[name] = [int(found[i:i + 2], 16) for i in (0, 2, 4)]
            for share in (low / 100, (low + gain) / 100):
                self.assertGreaterEqual(contrast(colour["ink"], mix(colour["go"], colour["paper"], share)), 4.5)

    def test_grid_label_and_tools(self):
        grid = card_pages.grid_body(CARDS, SUITE)
        self.assertIn('<div class="tools" hidden>', grid)
        for act in ("flip", "full"):
            self.assertIn(f'data-act="{act}"', grid)
        for area, _ in card_pages.areas(SUITE):
            self.assertIn(f'<span class="cat">{escape(area)}</span>', grid)
            self.assertIn(f">{escape(area)}</option>", grid)
        self.assertIn("n = 16 · spread not reported · percent of agents · lower is better", grid)
        self.assertNotIn("source</a></span>", grid)  # the source link is in the popover, not in the cell

    def test_special_tokens_in_the_suite_stay_data_in_the_grid(self):
        hostile = copy.deepcopy(SUITE)
        for row in hostile["rows"]:
            row["eval"] = row["area"] = row["metric"] = row["n_counts"] = row["note"] = SPECIAL + " <blink"
            row["source"] = {"name": SPECIAL + " <blink", "url": 'https://example.org/"onmouseover="x'}
        grid = card_pages.grid_body(CARDS, hostile)
        self.assertIn("&lt;|im_end|&gt;", grid)
        for bad in ("<img", "</script>", "<|", "<blink", "<!--", '"onmouseover'):
            self.assertNotIn(bad, grid)

    def node(self, case):
        out = make_root(self) / "_site"
        build.build(out.parent, out)
        self.assertIn('<script defer src="grid.js"></script>', (out / "grid.html").read_text())
        done = subprocess.run(["node", str(ROOT / "tests/grid_check.js"), str(out)], capture_output=True, text=True,
                              timeout=30, env=dict(os.environ, GRID_CASE=json.dumps(case)))
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_grid_tools(self):
        got = self.node({"tools": True})
        closed = [["A", "A1", "A2"], ["B", "B1", "B2"]]
        opened = [closed[0], ["a", "a1", "a2"], closed[1]]
        self.assertEqual(got["start"], {"head": ["Eval", "m1", "m2"], "body": closed, "foot": ["cover", "c1", "c2"]})
        self.assertEqual(got["button"], ["Sizes (1)", "false", "true"])
        self.assertEqual(got["sizes"]["body"], opened)
        self.assertEqual(got["flip"], {"head": ["Model", "A", "a", "B", "cover"],
                                       "body": [["m1", "A1", "a1", "B1", "c1"], ["m2", "A2", "a2", "B2", "c2"]], "foot": None})
        self.assertEqual(got["scopes"], ["row", "col"])
        self.assertEqual(got["category"]["head"], ["Model", "B", "cover"])
        self.assertEqual(got["category"]["body"], [["m1", "B1", "c1"], ["m2", "B2", "c2"]])
        self.assertEqual(got["back"], {"head": ["Eval", "m1", "m2"], "body": [closed[1]], "foot": ["cover", "c1", "c2"]})
        self.assertEqual(got["all"]["body"], opened)
        self.assertEqual(got["full"], [True, "Exit full screen", True])
        self.assertEqual(got["escape_with_popup"], [True, "Exit full screen", True])
        self.assertEqual(got["escape"], [False, "Full screen", False])

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_grid_pager(self):
        def run(models, visible, **more):
            return self.node(dict(models=models, visible=visible, **more))

        self.assertIsNone(run(None, 2)["first"])  # no grid on the page
        self.assertIsNone(run(0, 2)["first"])  # no model column
        self.assertTrue(run(2, 2)["first"]["hidden"])  # every model fits
        got = run(9, 7)
        self.assertEqual(got["first"], {"hidden": False, "text": "Models 1–7 of 9", "previous": True, "next": False})
        self.assertEqual(got["next"], {"hidden": False, "text": "Models 3–9 of 9", "previous": False, "next": True})
        self.assertEqual(run(9, 1)["next"]["text"], "Model 2 of 9")
        self.assertEqual(run(14, 7, flipped=True)["first"]["text"], "Evals 1–7 of 14")
        self.assertEqual(run(12, 7, hidden=2)["first"]["text"], "Models 1–7 of 10")  # hidden columns do not count
        # Under the fixed column and row; clear; past the right and bottom edges; in the fixed column; in the fixed row.
        self.assertEqual(got["moves"], [[-54, -54], [0, 0], [74, 24], [0, -54], [-54, 0]])

    def test_every_suite_row_says_what_the_eval_does(self):
        grid = card_pages.grid_body(CARDS, SUITE)
        for row in SUITE["rows"]:
            with self.subTest(row=row["id"]):
                self.assertRegex(row["test"], r"^[A-Z][^.!?]*\.$")  # one sentence
                self.assertIn(f'<span class="meta does">{escape(row["test"])}</span>', grid)
                self.assertIsNotNone(row["source"])

    def test_every_entry_link_has_a_page(self):
        out = make_root(self) / "_site"
        build.build(ROOT, out)
        grid = (out / "grid.html").read_text()
        links = re.findall(r'<a class="about" href="([^"]+)"', grid)
        self.assertEqual(len(links), sum("entry" in row for row in SUITE["rows"]))
        self.assertEqual(len(links), 13)
        self.assertEqual([link for link in links if not (out / link).is_file()], [])

    def test_a_row_without_an_entry_page_has_no_link(self):
        rows = SUITE["rows"]
        self.assertEqual([row["id"] for row in rows if "entry" not in row], ["mirrorcode"])
        self.assertNotIn('class="about"', card_pages.grid_body(CARDS, SUITE))  # a build with no entries
        self.assertNotIn('class="about"', card_pages.grid_body(CARDS, SUITE, {"evals/no-such-entry"}))
        self.assertIn('class="about" href="entry-evals-swarmharm.html"',
                      card_pages.grid_body(CARDS, SUITE, {"evals/swarmharm"}))

    def test_special_tokens_in_a_sentence_stay_data(self):
        row = dict(SUITE["rows"][0], test=SPECIAL, eval=SPECIAL, entry="evals/x <blink")
        label = card_pages.eval_label(row, [], "area", "pop-0", entries={"evals/x <blink"})
        for bad in ("<img", "</script>", "<|", "<blink", "<!--"):
            self.assertNotIn(bad, label)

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
