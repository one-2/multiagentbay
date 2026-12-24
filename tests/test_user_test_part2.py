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


class Review(unittest.TestCase):
    def test_value_counts_add_up(self):
        a = card("a", "Acme")
        a["values"][0].update(status="none", sizes=[])
        a["values"][1].update(status="none", sizes=[{"size": 1}])
        for v in a["values"][2:]:
            v.update(status="none", sizes=[])
        line = card_pages.value_counts([a])
        total = len(a["values"])
        self.assertIn(f"{total} values:", line)
        self.assertNotIn("placeholder", line)  # none here, so the line does not say "0 placeholder"
        self.assertEqual(sum(map(int, re.findall(r"(\d+) (?:with|no)", line))), total)

    def test_last_changed_shows_only_with_a_date(self):
        one = card("a", "Acme")
        one["values"][0].update(status="sourced", value=1.0, unit="%", source="https://example.org/", location="T1",
                                checked="primary", date_read="2026-12-19")
        self.assertIn("Values last changed 2026-12-24.", card_pages.card_body(one, SUITE, changed="2026-12-24"))
        self.assertNotIn("Values last changed", card_pages.card_body(one, SUITE))

    def test_last_changed_is_empty_without_history(self):
        import tempfile
        import changes
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(changes.last_changed(root), {})
        self.assertRegex(next(iter(changes.last_changed(changes.ROOT).values()), "2000-01-01"), r"^\d{4}-\d\d-\d\d$")

    def test_text_edit_keeps_the_date_and_a_value_change_moves_it(self):
        import json
        import os
        import subprocess
        import tempfile
        from pathlib import Path
        import changes
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cards").mkdir()

            def commit(day, note, value):
                field = {"row": "r1", "status": "sourced", "value": value, "unit": "%", "n": 4, "spread": None, "note": note}
                text = json.dumps({"id": "m", "model": "M", "values": [field]}, indent=note and 2 or None)
                (root / "cards/m.json").write_text(text)
                env = {**os.environ, "GIT_COMMITTER_DATE": f"{day}T12:00:00Z", "GIT_AUTHOR_DATE": f"{day}T12:00:00Z"}
                subprocess.run(["git", "-C", tmp, "add", "-A"], check=True, env=env)
                subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", day], check=True, env=env)
            subprocess.run(["git", "-C", tmp, "init", "-q"], check=True)
            commit("2026-12-01", "a", 1.0)
            self.assertEqual(changes.last_changed(root), {"m": "2026-12-01"})  # a new card counts from its first day
            commit("2026-12-10", "b", 1.0)  # text and format only
            self.assertEqual(changes.last_changed(root), {"m": "2026-12-01"})
            commit("2026-12-20", "b", 2.0)  # one value
            self.assertEqual(changes.last_changed(root), {"m": "2026-12-20"})
