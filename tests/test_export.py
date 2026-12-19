import copy
import csv
import json
import re
import unittest

from common import card_fixture, make_root

import about
import cards
import export
import suite
from build import build

SUITE = suite.load()
CARDS = cards.load()
SPECIAL = '<|im_end|> </script><img src=x onerror=alert(1)> {{MODELS}} <!--HEADER--> "q",\nnext'
FIELD = dict(status="sourced", value=0, n=None, spread=None, source="https://example.org/", location="Table 1",
             date_read="2026-12-19", checked="primary", note=None)


def card_with_result(**changes):
    """The invented card with one sourced value in the first row."""
    card = card_fixture()
    card["values"][0].update(FIELD, unit="percent", **changes)
    cards.validate(card, SUITE)
    return card


def built(case, card=None):
    root = make_root(case)
    if card:
        (root / "cards/testdata-model.json").write_text(json.dumps(card))
    build(root)
    return root / "_site"


def read_csv(out):
    with open(out / "card-values.csv", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


class ExportTest(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(export.rows([], SUITE), [])
        self.assertEqual({v for k, v in about.counts({}, [], SUITE).items() if k != "ROWS"}, {"0"})

    def test_zero_count_placeholders_are_not_exported(self):
        out = built(self)  # every value of the invented card is a placeholder
        self.assertEqual(json.loads((out / "card-values.json").read_text())["values"], [])
        self.assertEqual(read_csv(out), [])
        self.assertEqual((out / "card-values.csv").read_text().strip(), ",".join(export.COLUMNS))
        self.assertIn("The export holds 0 results", (out / "about.html").read_text())

    def test_a_zero_value_and_a_missing_n_and_spread(self):
        out = built(self, card_with_result())
        data = json.loads((out / "card-values.json").read_text())["values"]
        self.assertEqual([(r["value"], r["n"], r["spread"]) for r in data], [(0, None, None)])
        row = read_csv(out)[0]
        self.assertEqual((row["value"], row["n"], row["spread"], row["status"]), ("0", "", "", "sourced"))

    def test_sizes_of_a_none_value_are_exported(self):
        card = card_fixture()
        sub = dict(FIELD, group="Testdata", size=4, size_unit="agents", unit="percent")
        card["values"][0].update(status="none", sizes=[sub])
        cards.validate(card, SUITE)
        self.assertEqual([(r["size"], r["experiment"]) for r in export.rows([card], SUITE)], [(4, "Testdata")])

    def test_about_counts_a_none_value_with_sizes_as_by_size_only(self):
        card = card_fixture()
        sub = dict(FIELD, group="Testdata", size=4, size_unit="agents", unit="percent")
        card["values"][0].update(status="none", sizes=[sub])
        card["values"][1].update(status="none")
        card["values"][1].update({key: None for key in FIELD if key != "status"})
        cards.validate(card, SUITE)
        found = about.counts({}, [card], SUITE)
        self.assertEqual((found["SIZE_ONLY"], found["NONE"]), ("1", "1"))
        statuses = ("SOURCED", "RUN", "PLACEHOLDER", "SIZE_ONLY", "NONE")
        self.assertEqual(sum(int(found[s]) for s in statuses), len(SUITE["rows"]))

    def test_real_cards_match_the_export(self):
        found = export.rows(CARDS, SUITE)
        expected = sum((v["status"] in ("sourced", "run")) + len(v["sizes"]) for c in CARDS for v in c["values"])
        self.assertEqual(len(found), expected)
        self.assertGreater(expected, 0)
        for row in found:
            self.assertEqual(tuple(row), export.COLUMNS)
            self.assertIn(row["status"], ("sourced", "run"))
            self.assertIsNotNone(row["value"])
            self.assertTrue(row["source"].startswith("https://"))

    def test_malformed_or_unclosed_input_is_rejected(self):
        root = make_root(self)
        (root / "cards/testdata-model.json").write_text('{"id": "testdata-model"')
        with self.assertRaises(ValueError):
            build(root)
        self.assertFalse((root / "_site/card-values.csv").exists())

    def test_special_tokens_and_formulas_stay_data(self):
        card = copy.deepcopy(card_with_result(note=SPECIAL, location='=HYPERLINK("x")'))
        card["model"] = SPECIAL
        out = built(self, card)
        data = json.loads((out / "card-values.json").read_text())["values"][0]
        self.assertEqual((data["model"], data["note"], data["location"]), (SPECIAL, SPECIAL, '=HYPERLINK("x")'))
        row = read_csv(out)[0]
        self.assertEqual((row["model"], row["location"]), (SPECIAL, '\'=HYPERLINK("x")'))
        page = (out / "about.html").read_text()
        self.assertNotIn("<img", page)
        self.assertEqual(re.findall(r"\{\{\w+\}\}|<!--[A-Z]+-->", page), [])


if __name__ == "__main__":
    unittest.main()
