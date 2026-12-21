import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from common import ROOT

import entries
import platform_sizes

GROUPS = entries.entries()
SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} "q"'


def entry(ident, agents, name=None, **fields):
    size = {"agents": agents, "source": "https://example.org/paper"}
    size.update(fields)
    return {"id": ident, "name": name or ident, "max_system_size": size}


class PlatformSizesTest(unittest.TestCase):
    def built(self, groups):
        out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out)
        platform_sizes.write(out, "<header></header>", "<footer></footer>", groups, [("sizes-x.html", "Eval X")])
        return (out / platform_sizes.HREF).read_text()

    def chart(self, page):
        return ET.fromstring(re.search(r"<svg .*?</svg>", page, re.S)[0])

    def test_bar_value_equals_the_entry_value(self):
        bars = platform_sizes.bars(GROUPS)
        by_id = {e["id"]: e for e in GROUPS["environments"] if "max_system_size" in e}
        self.assertEqual({bar["id"] for bar in bars}, set(by_id))
        for bar in bars:
            size = by_id[bar["id"]]["max_system_size"]
            self.assertEqual((bar["agents"], bar["source"]), (size["agents"], size["source"]))
            self.assertEqual(bar["resolution"], size.get("llm_to_agent", "unknown"))

    def test_page_shows_the_entry_value_and_links_to_the_entry(self):
        page = self.built(GROUPS)
        self.chart(page)
        for bar in platform_sizes.bars(GROUPS):
            href = f"entry-environments-{bar['id']}.html"
            self.assertIn(f'<a href="{href}"><title>', page)
            self.assertRegex(page, rf'<a href="{href}">.*?class="value[ a-z]*"[^>]*>{bar["agents"]:,}</text>')

    def test_order_is_by_size_largest_first(self):
        sizes = [bar["agents"] for bar in platform_sizes.bars(GROUPS)]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        page = self.built(GROUPS)
        shown = [int(n.replace(",", "")) for n in re.findall(r'class="value[ a-z]*"[^>]*>([\d,]+)</text>', page)]
        self.assertEqual(shown, sizes)

    def test_equal_sizes_are_in_name_order(self):
        names = [bar["name"] for bar in platform_sizes.bars({"environments": [entry("b", 5, "B"), entry("a", 5, "A")]})]
        self.assertEqual(names, ["A", "B"])

    def test_empty_decades_are_labelled_gaps(self):
        page = self.built({"environments": [entry("big", 1_000_000_000), entry("mid", 50), entry("small", 3)]})
        self.assertEqual(len(re.findall(r"none found", page)), 7)
        self.assertIn("100 to 999 agents: none found", page)
        self.assertIn("100,000,000 to 999,999,999 agents: none found", page)
        self.assertNotIn("10 to 99 agents: none found", page)

    def test_current_data_has_the_gap_decades_between_the_bars(self):
        found = platform_sizes.bars(GROUPS)
        decades = {platform_sizes.decade(bar["agents"]) for bar in found}
        gaps = [item for kind, item in platform_sizes.rows(found) if kind == "gap"]
        self.assertEqual(set(gaps), set(range(min(decades), max(decades) + 1)) - decades)
        self.assertEqual(gaps, sorted(gaps, reverse=True))

    def test_empty_input_zero_one_agent_and_missing_fields(self):
        page = self.built({"environments": []})
        self.assertIn("<svg", page)
        page = self.built({})
        self.assertIn("Platforms by system size", page)
        page = self.built({"environments": [entry("one", 1), {"id": "none", "name": "No size"}]})
        self.assertEqual(len(re.findall(r'class="bar"', page)), 1)
        self.assertIn("1 agent, LLM-to-agent", page)
        self.assertNotIn("No size", page)

    def test_special_tokens_are_escaped_and_the_svg_parses(self):
        page = self.built({"environments": [entry("x", 7, SPECIAL, note=SPECIAL)]})
        self.assertNotIn("<img", page)
        self.assertNotIn("<|im_end|>", page)
        self.chart(page)

    def test_unconfirmed_mark_only_when_the_note_says_so(self):
        bars = platform_sizes.bars({"environments": [entry("a", 5, llm_to_agent="1:1", note="Unconfirmed ratio"),
                                                     entry("b", 6, llm_to_agent="1:1")]})
        self.assertEqual({bar["id"]: platform_sizes.label(bar) for bar in bars}, {"a": "1:1?", "b": "1:1"})
        self.assertFalse(any(bar["unconfirmed"] for bar in platform_sizes.bars(GROUPS)))

    def test_page_states_the_limits_and_the_start(self):
        page = self.built(GROUPS)
        self.assertIn("It is not a limit", page)
        self.assertIn("Bars start at 1 agent", page)
        self.assertIn('aria-label="Largest demonstrated', page)
        self.assertNotIn("<script", page.split("<main")[1])

    def test_size_chart_pages_link_to_the_platform_page(self):
        text = (ROOT / "scripts/size_charts.py").read_text()
        self.assertIn("platform_sizes.HREF", text)


if __name__ == "__main__":
    unittest.main()
