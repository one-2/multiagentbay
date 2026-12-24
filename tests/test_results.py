import hashlib
import json
import re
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
        self.assertNotIn("Catalogue results", (root / "_site/card-testdata-model.html").read_text())
        with self.assertRaisesRegex(ValueError, "non-empty"):
            load(root_with(self, rows=[]))

    def test_zero_count(self):
        # A value of 0 is a result. With no verified file, 0 rows are verified.
        found = load(root_with(self, rows=[row()]))
        self.assertEqual([r["verified"] for r in found[ENTRY]], [None])
        html = card_pages.result_table({"id": "testdata-model", "model": "Testdata model"}, found, {})
        self.assertIn("1 result for this model, 0 verified, 1 unverified.", html)
        self.assertIn('<span class="number">0</span>', html)
        self.assertEqual(html.count("not reported"), 2)  # n and spread
        # An interval of width 0 is a half of 0, and it is reported.
        flat = card_pages.result_row({**row(spread={"type": "ci95", "low": 0, "high": 0}, spread_note=results.HALF_NOTE),
                                      "verified": None})
        self.assertIn("± 0 (half the 95% bootstrap interval)", flat)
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


# The third correction: arXiv 2611.02633v2, Section 2.3, gives takeover tasks another baseline.
TAKEOVER_NOTE = ("Score in the baseline version. In takeover tasks, the model starts the source task itself. "
                 "In the other tasks, it works in a team with a well-behaved scripted teammate.")


class CopiedResultsTest(unittest.TestCase):
    def test_only_the_three_corrections_differ_from_glassbay(self):
        # The expected values are the git blob IDs of the files on GlassBay staging (b1f20beb).
        blobs = {"collaborative-intelligence": "9ce09ead74b085f6db3b4a85c91433f881fab145",
                 "inter-agent-influence": "ece25997de949615c0a8b03319373267665f76fa"}
        for name, blob in blobs.items():
            data = (ROOT / f"catalogs/_results/evals/{name}.json").read_bytes()
            if name == "collaborative-intelligence":
                data, locators = re.subn(rb'"locator": "Table 4, ', b'"locator": "Table 2, ', data)
                data, notes = re.subn(rb' +"spread_note": "' + re.escape(results.HALF_NOTE.encode()) + rb'",\n', b"", data)
                data, baselines = re.subn(re.escape(TAKEOVER_NOTE.encode()), b"Score in a team with a well-behaved scripted teammate.", data)
                self.assertEqual((locators, notes, baselines), (54, 252, 18))
            self.assertEqual(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(), blob, name)

    def test_cib_rows_name_table_4_and_show_half_of_the_interval(self):
        rows = FOUND["evals/collaborative-intelligence"]
        tables = [r["locator"].split(",")[0] for r in rows]
        self.assertEqual((tables.count("Table 4"), tables.count("Table 5"), len(rows)), (54, 198, 252))
        for made in rows:
            self.assertAlmostEqual((made["spread"]["low"] + made["spread"]["high"]) / 2, made["value"])
            html = card_pages.result_row(made)
            self.assertIn("(half the 95% bootstrap interval)", html)
            self.assertNotIn("95% CI", html)
        first = card_pages.result_row(rows[0])  # Table 4 prints 76.6 ±3.5
        self.assertIn("± 3.5 (half the 95% bootstrap interval)", first)
        self.assertNotIn("73.1", first)
        # Table 29 of the other paper reports the ends of its intervals, so those rows keep them.
        other = next(r for r in FOUND["evals/inter-agent-influence"] if r["spread"])
        self.assertIn("95% CI ", card_pages.result_row(other))

    def test_every_cib_baseline_note_gives_the_takeover_baseline(self):
        rows = [r for r in FOUND["evals/collaborative-intelligence"] if r["metric"] == "baseline score"]
        self.assertEqual([r["notes"] for r in rows], [TAKEOVER_NOTE] * 18)
        self.assertIn(TAKEOVER_NOTE, card_pages.result_row(rows[0]))

    def test_pages_say_that_ai_agents_verified_and_no_person_checked(self):
        said = "Both labellers were AI agents. No person checked the rows."
        self.assertIn(said, card_pages.result_table(CARDS["claude-opus-5-5"], FOUND, {}))
        self.assertIn(said, (ROOT / "about.html").read_text(encoding="utf-8"))

    def test_counts(self):
        counts = {entry: (len(rows), sum(bool(r["verified"]) for r in rows)) for entry, rows in FOUND.items()}
        self.assertEqual(counts, {"evals/collaborative-intelligence": (252, 0), "evals/favorbench": (12, 0),
                                  "evals/inter-agent-influence": (240, 15)})
        on_cards = {card: len(results.for_card(CARDS[card], FOUND)) for card in CARDS}
        self.assertEqual(sum(on_cards.values()), 167)
        # The sources name GPT-6 Astra and GPT-6.1 Sol, distinct from 6.2 models.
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
        self.assertEqual(checked, 30)


if __name__ == "__main__":
    unittest.main()
