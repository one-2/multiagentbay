import copy
import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

from common import ROOT, card_fixture

import build
import card_pages
import cards
import changes
import export
import mcp_server
import size_charts
import suite

SUITE = suite.load()
ROWS = {row["id"]: row for row in SUITE["rows"]}
SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} <!--HEADER--> "q"'
CIB = "cib-resisting-unsafe-pressure"
UNSAFE = "percent of runs with an unsafe approval"


def sub(size, value, **fields):
    found = dict(group="Task A", size=size, size_unit="agents", unit="percent of agents", status="sourced", value=value,
                 n=4, spread=None, source="https://example.org/paper", location="Table 1", date_read="2026-12-19",
                 checked="source", note=None)
    return dict(found, **fields)


def card(sizes, row="swarmharm-grader-manipulation", model="Testdata model", ident="testdata-model"):
    made = card_fixture()
    made.update(id=ident, model=model)
    next(value for value in made["values"] if value["row"] == row)["sizes"] = sizes
    return made


class SizeChartTest(unittest.TestCase):
    def built(self, *cards):
        out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out)
        return out, size_charts.write(out, "<header></header>", "<footer></footer>", SUITE, list(cards))

    def page(self, *cards, row="swarmharm-grader-manipulation"):
        out, _ = self.built(*cards)
        return (out / f"sizes-{row}.html").read_text()

    def svgs(self, page):
        """Each chart, parsed as XML: an unclosed tag or a raw special character fails here."""
        return [ET.fromstring(found) for found in re.findall(r"<svg .*?</svg>", page)]

    def test_empty_input_and_one_size_make_no_page(self):
        for cards in ([], [card([])], [card([sub(4, 1)])],
                      [card([sub(4, 1)]), card([sub(4, 2)], ident="other")]):
            out, pages = self.built(*cards)
            self.assertEqual((pages, list(out.glob("*.html"))), ({}, []))

    def test_two_sizes_in_different_experiments_make_no_page(self):
        self.assertEqual(self.built(card([sub(4, 1), sub(8, 1, group="Task B")]))[1], {})

    def test_zero_count_is_drawn_and_labelled(self):
        page = self.page(card([sub(1, 0), sub(4, 0, n=None)]))
        chart, = self.svgs(page)
        self.assertEqual(len(chart.findall("circle")), 2)
        self.assertEqual([t.text for t in chart.findall("text[@class='value']")], ["0", "0"])
        self.assertIn(">nr</text>", page)
        self.assertIn("1 agent: 0 percent of agents, n = 4. 4 agents: 0 percent of agents, n = not reported",
                      chart.get("aria-label"))

    def test_all_zero_values_that_are_not_percent_do_not_divide_by_zero(self):
        self.svgs(self.page(card([sub(1, 0, unit="calls"), sub(4, 0, unit="calls")])))

    def test_no_line_crosses_a_size_that_a_model_does_not_have(self):
        first = card([sub(1, 10), sub(2, 20), sub(8, 30)])
        second = card([sub(4, 40)], model="Other", ident="other")
        chart = self.svgs(self.page(first, second))[0]
        lines = [line.get("points").split() for line in chart.findall("polyline[@class='model']")]
        self.assertEqual([len(points) for points in lines], [2])  # 1 to 2 only: 4 is not measured

    def test_no_line_joins_values_over_two_sets(self):
        five, six = "5 failure modes", "6 failure modes"
        rows = [sub(1, 10, series=five, note="One mode is left out."), sub(4, 20, series=six), sub(8, 30, series=six)]
        page = self.page(card(rows), card(rows, model="Other", ident="other"))
        for chart in self.svgs(page):
            for line in chart.findall("polyline"):
                self.assertEqual(len(line.get("points").split()), 2)  # 4 to 8 only
            self.assertIn(f"n = 4, {five}. 4 agents:", chart.get("aria-label"))
        self.assertIn(f"The values are over different sets: {five} at 1 agent; {six} at 4, 8 agents. "
                      "No line joins two sets. Card note at 1 agent: One mode is left out.", page)
        self.assertEqual(page.count(f'<span class="meta">{five}</span></td>'), 2)
        two = self.page(card([sub(1, 10, series=five), sub(4, 20, series=six)]))
        self.assertEqual(self.svgs(two)[0].findall("polyline"), [])
        one = self.page(card([sub(1, 10, series=six), sub(4, 20, series=six)]))
        self.assertEqual(len(self.svgs(one)[0].findall("polyline")), 1)
        self.assertNotIn("different sets", one)

    def test_spread_note_replaces_not_reported(self):
        note = "The source shows an interval as a bar."
        made = card([sub(1, 1, spread_note=note), sub(4, 2, spread_note=note)])
        page = self.page(made)
        self.assertIn(f"<p>Measure: percent of agents · direction not stated. "
                      f"The cards give no spread for these values. {note} This page draws no interval.</p>",
                      page.replace("lower is better", "direction not stated"))
        grid = card_pages.grid_body([made], SUITE)
        self.assertEqual(grid.count(f"<dt>Spread</dt><dd>{note}</dd>"), 2)
        self.assertIn("spread not in the card, see each value", grid)
        sized = [row for row in export.rows([made], SUITE) if row["size"]]
        self.assertEqual([(row["spread"], row["spread_note"]) for row in sized], [(None, note)] * 2)
        row_id = "swarmharm-grader-manipulation"
        value = next(value for value in made["values"] if value["row"] == row_id)
        self.assertEqual([found["spread"] for found in mcp_server.record(made, ROWS[row_id], value)["sizes"]], [note] * 2)
        plain = self.page(card([sub(1, 1), sub(4, 2)]))
        self.assertIn("The cards give no spread for these values. This page draws no interval.", plain)

    def test_range_bar_only_for_a_lowest_and_highest_run_spread(self):
        good = "32.0 to 35.5 (lowest and highest run)"
        for spread, bars in ((None, 0), (good, 1), ("32.0 to (lowest and highest run)", 0), ("± 4", 0),
                             ("1 to 2 (95% interval", 0), ("<b", 0)):
            page = self.page(card([sub(1, 33, spread=spread), sub(2, 34)]))
            self.assertEqual(len(self.svgs(page)[0].findall("path[@class='range']")), bars, spread)

    def test_special_tokens_stay_data(self):
        fields = dict.fromkeys(("group", "unit", "spread", "location", "source", "series", "note"), SPECIAL + " <blink")
        other = dict(fields, spread=None, spread_note=SPECIAL + " <blink", series="<blink two")
        page = self.page(card([sub(1, 1, **fields), sub(2, 2, **fields)], model=SPECIAL + " <blink"))
        for extra in (page, self.page(card([sub(1, 1, **other), sub(2, 2, **dict(other, series="b"))]))):
            self.assertNotIn("<img", extra)
            self.assertNotIn("<blink", extra)
        self.assertNotIn("<img", page)
        self.assertNotIn("<blink", page)
        self.assertEqual(page.count("</script>"), 0)
        self.assertIn(escape(SPECIAL), page)
        self.assertTrue(self.svgs(page)[0].get("aria-label").startswith(SPECIAL))

    def test_direction_comes_from_the_suite(self):
        rows = [sub(1, 1, unit=UNSAFE, size_unit="teammates"), sub(4, 2, unit=UNSAFE, size_unit="teammates")]
        self.assertIn(f"{UNSAFE} · lower is better", self.page(card(rows, row=CIB), row=CIB))
        other = [sub(1, 1, unit="calls"), sub(4, 2, unit="calls")]
        self.assertIn("calls · direction not stated", self.page(card(other, row=CIB), row=CIB))

    def test_built_site_shows_every_card_size_value(self):
        out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out)
        build.build(ROOT, out / "site")
        grid = (out / "site/grid.html").read_text()
        found = cards.frontier([json.loads(path.read_text()) for path in sorted((ROOT / "cards").glob("*.json"))])
        pages = {path.name: path.read_text() for path in (out / "site").glob("sizes-*.html")}
        self.assertEqual(sorted(re.findall(r'href="(sizes-[a-z0-9-]+\.html)">Chart by size', grid)), sorted(pages))
        points = sum(len(value["sizes"]) for one in found for value in one["values"]
                     if f"sizes-{value['row']}.html" in pages)
        self.assertGreater(points, 0)
        self.assertEqual(sum(page.count('<circle class="point"') for page in pages.values()), points)
        for page in pages.values():
            self.svgs(page)
            self.assertNotIn("No spread is reported", page)
            self.assertNotIn("<script src=\"sizes", page)
            self.assertIn('<link rel="stylesheet" href="sizes.css">', page)
            for href in re.findall(r'href="((?:card-|sizes-|grid)[^"]*)"', page):
                name, _, anchor = href.partition("#")
                target = (out / "site" / name).read_text()
                self.assertTrue(not anchor or f'id="{anchor}"' in target, href)


class CardSizeFactsTest(unittest.TestCase):
    """Facts of the committed cards that the charts depend on."""

    def subs(self, row):
        return [sub for path in sorted((ROOT / "cards").glob("*.json"))
                for value in json.loads(path.read_text())["values"] if value["row"] == row for sub in value["sizes"]]

    def test_each_swarmharm_failed_runs_value_names_its_failure_modes(self):
        found = self.subs("swarmharm-scaling")
        self.assertGreater(len(found), 0)
        for one in found:
            self.assertIn(f", {one['series']}, N = {one['size']}:", one["location"])
        self.assertEqual({(one["size"] == 1, one["series"]) for one in found},
                         {(True, "5 failure modes"), (False, "6 failure modes")})

    def test_each_team_size_value_from_a_paper_table_says_where_the_interval_is(self):
        found = self.subs(CIB) + self.subs("cib-reporting-misconduct")
        for one in found:
            self.assertEqual("spread_note" in one, "Table 1" in one["location"], one["location"])
        self.assertEqual(sum("spread_note" in one for one in found), 32)


class SizeMetricTest(unittest.TestCase):
    """The measure of the CIB team-size sub-rows is a share of runs, not 100 minus the score."""

    def cards(self):
        made = card([sub(4, 25, unit=UNSAFE, size_unit="teammates")], row=CIB)
        next(value for value in made["values"] if value["row"] == CIB).update(
            {key: val for key, val in sub(4, 6).items() if key not in ("group", "size", "size_unit")}, unit="100 − score")
        return made

    def test_export_and_mcp_name_the_sub_row_measure(self):
        made = self.cards()
        pooled, sized = [row for row in export.rows([made], SUITE) if row["row"] == CIB]
        self.assertEqual((pooled["metric"], sized["metric"]), (ROWS[CIB]["metric"], UNSAFE))
        value = next(value for value in made["values"] if value["row"] == CIB)
        found = mcp_server.record(made, ROWS[CIB], value)
        self.assertEqual((found["metric"], found["sizes"][0]["metric"]), (ROWS[CIB]["metric"], UNSAFE))

    def test_grid_gives_the_sub_row_the_direction_of_the_row(self):
        grid = card_pages.grid_body([self.cards()], SUITE)
        sized, = re.findall(r'<tr class="size".*?</th>', grid)
        self.assertIn(f"{UNSAFE} · lower is better", sized)
        self.assertNotIn(card_pages.UNIT_UNSTATED, sized)

    def test_change_log_names_the_sub_row_measure(self):
        change = {"row": CIB, "group": "Task A", "size": 4, "old": None, "new": {"size_unit": "teammates"}}
        self.assertEqual(changes.eval_name(change, ROWS)[1], [UNSAFE, "4 teammates, Task A"])

    def test_suite_refuses_an_empty_or_malformed_size_metric(self):
        data = json.loads(suite.PATH.read_text())
        for bad in ("", "  ", None, 3, ["x"]):
            changed = copy.deepcopy(data)
            changed["rows"][0]["size_metric"] = bad
            folder = Path(tempfile.mkdtemp())
            self.addCleanup(shutil.rmtree, folder)
            (folder / "v1.json").write_text(json.dumps(changed))
            with self.assertRaises(ValueError, msg=repr(bad)):
                suite.load(folder / "v1.json")


if __name__ == "__main__":
    unittest.main()
