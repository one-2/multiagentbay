"""Second list of issue 109: developer filter, three lines on a card, export count, earlier-models text."""
import copy
import re
import unittest

from common import card_fixture

import card_pages
import suite

SUITE = suite.load()


def card(name, developer, **extra):
    c = copy.deepcopy(card_fixture())
    c.update(id=name, model=name, developer=developer, **extra)
    return c


class Part2(unittest.TestCase):
    def test_developer_filter_lists_each_developer_once(self):
        grid = card_pages.grid_body([card("a", "Acme"), card("b", "Beta"), card("c", "Acme")], SUITE)
        self.assertEqual(re.findall(r'<option value="([^"]+)">\1</option>', grid).count("Acme"), 1)
        self.assertEqual(grid.count('data-dev="Acme"'), 2)

    def test_card_has_three_lines(self):
        one = card("a", "Acme")
        one["values"][0].update(status="sourced", value=1.0, unit="%", source="https://example.org/", location="Table 1", checked="primary", date_read="2026-12-19")
        html = card_pages.card_body(one, SUITE)
        self.assertIn("Last read 2026-12-19", html)
        self.assertNotIn('class="meta notes"', card_pages.card_body(card("b", "Acme"), SUITE))  # no value, no lines
        notes = re.search(r'<ul class="meta notes">(.*?)</ul>', html, re.S)[1]
        self.assertEqual(re.findall(r"<li>(Tests|Who ran them|Limits):", notes), ["Tests", "Who ran them", "Limits"])

    def test_export_count_is_on_the_page(self):
        two = [card("a", "Acme"), card("b", "Beta")]
        self.assertIn("(3 models, with 1 earlier)", card_pages.grid_body(two, SUITE, exported=3))
        self.assertNotIn("with 0 earlier", card_pages.grid_body(two, SUITE, exported=2))

    def test_earlier_models_text_is_small(self):
        body = card_pages.earlier_body([], [], SUITE)
        self.assertNotIn("<p>The page of each removed", body)
