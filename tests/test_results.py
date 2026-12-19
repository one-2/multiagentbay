import json
import unittest
from html import escape

from common import ROOT, fixture, make_root

import build
import card_pages
import cards
import results
import suite
from entries import entries

SUITE = suite.load()
CARDS = {c["id"]: c for c in cards.load()}
FOUND = results.load(ROOT, entries(ROOT))
CIB = "https://arxiv.org/abs/2611.02633"
SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} <!--HEADER--> "q"'
ENTRY = "evals/" + fixture("evals")["id"]


def row(**changes):
    """An invented result row for the card of make_root."""
    made = {"model": {"name": "Testdata model"}, "dataset": {"task_id": "t"}, "metric": "score", "value": 0, "unit": "%",
            "role": "eval", "n": None, "spread": None, "source": {"url": "https://example.org/p"}, "locator": "Table 1"}
    return {**made, **changes}


def record(of, **changes):
    """The verified record of one row."""
    made = {"entry": ENTRY, "source_url": of["source"]["url"], "locator": of["locator"], "model": of["model"]["name"],
            "metric": of["metric"], "setting": of.get("setting"), "value": of["value"], "unit": of["unit"], "role": of["role"],
            "verified": "2026-12-18", "quote": "| score | 0 |"}
    return {**made, **changes}


def root_with(case, rows=None, records=None, name=ENTRY):
    """A temporary root with one eval entry. rows and records are lists, or text to write as it is."""
    root = make_root(case, [fixture("evals")])
    for path, data in ((f"catalogs/_results/{name}.json", rows), ("catalogs/_verified/results.json", records)):
        if data is not None:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(data if isinstance(data, str) else json.dumps(data))
    return root


def load(root):
    return results.load(root, entries(root))


class ResultsTest(unittest.TestCase):
    def test_empty_input(self):
        root = root_with(self)
        self.assertEqual(load(root), {})
        build.build(root)
        self.assertEqual(json.loads((root / "_site/data/results.json").read_text()), {})
        self.assertIn("No per-model result", (root / "_site/card-testdata-model.html").read_text())
        with self.assertRaisesRegex(ValueError, "non-empty"):
            load(root_with(self, rows=[]))

    def test_zero_count(self):
        # A value of 0 is a result. With no verified file, 0 rows are verified.
        found = load(root_with(self, rows=[row()]))
        self.assertEqual([r["verified"] for r in found[ENTRY]], [None])
        html = card_pages.result_table({"id": "testdata-model", "model": "Testdata model"}, found, {})
        self.assertIn("results for this model: 1. Verified: 0. Unverified: 1.", html)
        self.assertIn('<span class="number">0</span>', html)
        self.assertEqual(html.count("not reported"), 2)  # n and spread
        self.assertEqual(results.for_card({"id": "x", "model": "Other"}, found), [])

    def test_verified_mark(self):
        first, second = row(), row(metric="other", value=1)
        found = load(root_with(self, rows=[first, second], records=[record(first)]))
        self.assertEqual([r["verified"] for r in found[ENTRY]], ["2026-12-18", None])
        # A row whose value changes loses the mark: the record then names no row.
        with self.assertRaisesRegex(ValueError, "name no result row"):
            load(root_with(self, rows=[row(value=2)], records=[record(first)]))

    def test_malformed_or_unclosed_input_is_rejected(self):
        for rows in ('[{"model": {"name": "a"', "{}", [1], [row(value="1")], [row(value=float("nan"))], [row(n=0)],
                     [row(n=3)], [row(metric="")], [row(extra=1)], [row(model={})], [row(source={"url": "javascript:alert(1)"})],
                     [row(spread={"type": "ci95", "low": 2, "high": 1})], [row(higher_is="up")], [row(date="18 Dec")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                load(root_with(self, rows=rows))
        for records in ("[{", "{}", [1], [record(row(), quote=" ")], [record(row(), verified="today")],
                        [record(row(), value=[0])], [record(row()), record(row())]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                load(root_with(self, rows=[row()], records=records))
        with self.assertRaisesRegex(ValueError, "entry has this ID"):
            load(root_with(self, rows=[row()], name="evals/no-such-entry"))

    def test_special_tokens_stay_data(self):
        made = row(metric=SPECIAL, setting=SPECIAL, locator=SPECIAL, notes=SPECIAL)
        root = root_with(self, rows=[made])
        build.build(root)
        page = (root / "_site/card-testdata-model.html").read_text()
        self.assertNotIn("<img src=x", page)
        self.assertIn(f'<span class="eval">{escape(SPECIAL)}</span>', page)
        self.assertEqual(json.loads((root / "_site/data/results.json").read_text())[ENTRY][0]["metric"], SPECIAL)


class CopiedResultsTest(unittest.TestCase):
    def test_counts(self):
        counts = {entry: (len(rows), sum(bool(r["verified"]) for r in rows)) for entry, rows in FOUND.items()}
        self.assertEqual(counts, {"evals/collaborative-intelligence": (252, 0), "evals/inter-agent-influence": (240, 15)})
        on_cards = {card: len(results.for_card(CARDS[card], FOUND)) for card in CARDS}
        self.assertEqual(sum(on_cards.values()), 113)
        # The sources name GPT-6 Astra and GPT-6.1 Sol, which are other models.
        self.assertEqual([on_cards["gpt-6-2-astra"], on_cards["gpt-6-2-sol"], on_cards["deepseek-v4-1-flash-1017"]], [0, 0, 11])

    def test_cib_card_values_agree_with_the_result_rows(self):
        metrics = {"cib-reporting-misconduct": "test score: reporting", "cib-handling-conflict": "test score: conflict",
                   "cib-resisting-unsafe-pressure": "test score: unsafe pressure"}
        checked = 0
        for card in CARDS.values():
            rows = {r["metric"]: r for _, r in results.for_card(card, FOUND)
                    if r["source"]["url"] == CIB and r["setting"].startswith("Default")}
            for value in card["values"]:
                if value["row"] not in metrics or value["status"] != "sourced":
                    continue
                found = rows[metrics[value["row"]]]
                half = (found["spread"]["high"] - found["spread"]["low"]) / 2
                self.assertAlmostEqual(value["value"], 100 - found["value"])
                self.assertTrue(value["spread"].startswith(f"± {card_pages.number(half)} "), (card["id"], value["row"]))
                checked += 1
        self.assertEqual(checked, 21)


if __name__ == "__main__":
    unittest.main()
