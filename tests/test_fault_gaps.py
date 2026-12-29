"""Tests for faults that the other tests did not notice (mutation check, 2026-12-24).

Each test fails on one deliberate fault in the code and passes on correct code.
"""
import tempfile
import re
import unittest
from html import unescape
from pathlib import Path

from common import ROOT, card_fixture, fixture, fixtures
from entries import entries, validate_entry

import about
import card_pages
import cards
import export
import mcp_server
import results
import suite
from build import build

SUITE = suite.load()
FIELD = dict(status="sourced", value=1, n=None, spread=None, source="https://example.org/", location="Table 1",
             date_read="2026-12-19", checked="primary", note=None, unit="percent")


def result(model="Testdata model", url="https://example.org/p", verified=None):
    return {"model": {"name": model}, "dataset": {"task_id": "t"}, "metric": "score", "value": 0, "unit": "%", "role": "eval",
            "n": None, "spread": None, "source": {"url": url}, "locator": "Table 1", "verified": verified}


class AboutCounts(unittest.TestCase):
    def test_every_number_matches_a_hand_count(self):
        """Faults: a swapped mark, an inverted test, rows counted for sub-rows."""
        card = card_fixture()
        sub_a = dict(FIELD, group="G", size=2, size_unit="agents", n=None, spread=None)
        sub_b = dict(FIELD, group="G", size=4, size_unit="agents", n=None, spread="1 (sd)")
        card["values"][0].update(FIELD)                                        # sourced, primary, no n, no spread (3 of the 4 results have no n and 3 have no spread)
        card["values"][1].update(FIELD, status="run", checked="dataset", n=5, spread=None)
        card["values"][2].update(status="none", sizes=[sub_a, sub_b])          # none with two sub-rows
        card["values"][3].update(status="none")                                # none, no sub-rows
        for value in card["values"][3:4]:
            value.update({key: None for key in FIELD if key != "status"})
        cards.validate(card, SUITE)
        per_model = {"evals/x": [result(verified="2026-12-18"), result(), result(model="Other model")]}
        found = about.counts({}, [card], SUITE, per_model)
        rows = len(SUITE["rows"])
        expected = {"MODELS": 1, "VALUES": rows, "SOURCED": 1, "RUN": 1, "PLACEHOLDER": rows - 4, "NONE": 1, "SIZE_ONLY": 1,
                    "SIZES": 2, "RESULTS": 4, "PRIMARY": 3, "DATASET": 1, "NO_N": 3, "NO_SPREAD": 3,
                    "PER_MODEL": 3, "PER_MODEL_ENTRIES": 1, "PER_MODEL_VERIFIED": 1, "PER_MODEL_UNVERIFIED": 2,
                    "PER_MODEL_CARDS": 2, "PER_MODEL_CARDS_VERIFIED": 1}
        self.assertEqual({key: found[key] for key in expected}, {key: str(n) for key, n in expected.items()})


class Labels(unittest.TestCase):
    def test_result_row_says_verified_only_with_a_record(self):
        """Fault: an unverified result row labelled verified."""
        self.assertIn("unverified", card_pages.result_row(result()))
        shown = card_pages.result_row(result(verified="2026-12-18"))
        self.assertIn("verified 2026-12-18", shown)
        self.assertNotIn("unverified", shown)

    def test_a_row_says_n_differs_when_two_values_have_different_n(self):
        """Fault: the n and unit difference needs three distinct values instead of two."""
        a, b = dict(FIELD, n=5, spread=None), dict(FIELD, n=6, spread=None)
        self.assertEqual(card_pages.differences([a, b]), {"n"})
        self.assertEqual(card_pages.differences([a, dict(b, n=5, unit="count")]), {"unit"})
        self.assertEqual(card_pages.differences([a, dict(b, n=5)]), set())


class Links(unittest.TestCase):
    def test_every_internal_link_and_anchor_of_the_built_site_exists(self):
        """Faults: a link to the wrong card JSON file, an anchor that no heading carries."""
        out = tempfile.TemporaryDirectory()  # not ROOT/_site: the deploy job uploads that folder
        self.addCleanup(out.cleanup)
        site = Path(out.name).resolve() / "_site"
        build(ROOT, site)
        ids = {}
        broken = []
        for page in site.rglob("*.html"):
            text = page.read_text(encoding="utf-8")
            ids[page] = set(re.findall(r'\bid="([^"]*)"', text))
            for href in re.findall(r'<a [^>]*?href="([^"]*)"', text):
                href = unescape(href)
                if re.match(r"[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("//"):
                    continue
                target, _, fragment = href.partition("#")
                path = (page.parent / target).resolve() if target else page
                path = path / "index.html" if path.is_dir() else path
                if not path.is_file() or site.resolve() not in path.parents:
                    broken.append((page.name, href))
                elif fragment and path.suffix == ".html":
                    ids.setdefault(path, set(re.findall(r'\bid="([^"]*)"', path.read_text(encoding="utf-8"))))
                    if fragment not in ids[path]:
                        broken.append((page.name, href))
        self.assertEqual(broken[:10], [])


class Validation(unittest.TestCase):
    def test_a_lookalike_host_is_not_huggingface_or_alphaxiv(self):
        """Fault: a host check by suffix."""
        entry = fixture("evals")
        for label, url in (("Hugging Face", "https://evilhuggingface.co/x"), ("AlphaXiv", "https://evilwww.alphaxiv.org/abs/2611.00001")):
            with self.assertRaises(ValueError, msg=url):
                validate_entry({**entry, "links": {**entry["links"], label: url}}, "evals")

    def test_the_word_limit_is_200_words_in_all(self):
        """Fault: a limit that is ten times too high. 200 words pass and 201 fail."""
        entry = fixture("evals")
        words = lambda e: sum(len(e[k].split()) for k in ("name", "behavior", "setup", "evidence", "limitation"))
        pad = 200 - words(entry)
        self.assertGreaterEqual(pad, 0)
        validate_entry({**entry, "behavior": entry["behavior"] + " word" * pad}, "evals")
        with self.assertRaises(ValueError):
            validate_entry({**entry, "behavior": entry["behavior"] + " word" * (pad + 1)}, "evals")

    def test_entry_names_differ_within_a_catalogue(self):
        """Fault in data: an entry copied under a new id."""
        for catalog, group in entries().items():
            names = [e["name"].casefold() for e in group]
            self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [], catalog)


class Results(unittest.TestCase):
    def test_a_card_gets_only_results_of_its_own_model(self):
        """Faults: a prefix match on the model name, an alias that ignores the source URL."""
        found = {"evals/x": [result("GPT-6.2 Sol"), result("GPT-6")]}
        self.assertEqual([r["model"]["name"] for _, r in results.for_card({"id": "gpt-6", "model": "GPT-6"}, found)], ["GPT-6"])
        url, name, _ = results.ALIASES["deepseek-v4-1-flash-1017"]
        card = {"id": "deepseek-v4-1-flash-1017", "model": "DeepSeek V4.1 Flash 1017"}
        found = {"evals/x": [result(name, url), result(name, "https://example.org/other")]}
        self.assertEqual([r["source"]["url"] for _, r in results.for_card(card, found)], [url])


class Outputs(unittest.TestCase):
    def test_every_formula_start_is_quoted_in_the_csv(self):
        """Fault: one start character dropped from the list."""
        for start in ("=", "+", "-", "@", "\t", "\r"):
            self.assertEqual(export.csv_cell(start + "1"), "'" + start + "1")
        self.assertEqual(export.csv_cell("a=1"), "a=1")
        self.assertEqual(export.csv_cell(0), 0)

    def test_get_entry_needs_the_whole_id(self):
        """Fault: an id that only occurs inside another id."""
        data = {"entries": fixtures()}
        with self.assertRaises(ValueError):
            mcp_server.call(data, "get_entry", {"catalog": "evals", "id": "testdata"})
        self.assertEqual(mcp_server.call(data, "get_entry", {"catalog": "evals", "id": "testdata-evals"})["id"], "testdata-evals")

    def test_a_run_value_with_no_n_or_spread_says_not_reported(self):
        """Fault: only sourced values get the words, run values show null."""
        card = card_fixture()
        row = SUITE["rows"][0]
        out = mcp_server.record(card, row, dict(FIELD, status="run", sizes=[]))
        self.assertEqual((out["n"], out["spread"]), ("not reported", "not reported"))


if __name__ == "__main__":
    unittest.main()
