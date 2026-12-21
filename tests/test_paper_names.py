import json
import re
import unittest

from common import ROOT, fixture
from entries import validate_entry

PAPERS = json.loads((ROOT / "tests/fixtures/paper_titles.json").read_text())


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def name_ok(name, title, abstract):
    """A name is the title cut at a word boundary, or only words of the title or abstract."""
    n, t = words(name), words(title)
    return bool(n) and (n == t[:len(n)] or set(n) <= set(t) | set(words(abstract)))


class PaperNames(unittest.TestCase):
    def test_card_names_come_from_the_paper(self):
        for path, paper in PAPERS.items():
            entry = json.loads((ROOT / path).read_text())
            self.assertTrue(name_ok(entry["name"], paper["title"], paper["abstract"]), (path, entry["name"]))

    def test_every_renamed_entry_has_a_status(self):
        for path in (ROOT / "catalogs").glob("*/*.json"):
            entry = json.loads(path.read_text())
            if isinstance(entry, dict) and "aliases" in entry:
                self.assertIn(entry.get("name_status"), ("confirmed", "best_guess"), path.name)

    def test_best_guess_names_have_at_most_six_words(self):
        for path in (ROOT / "catalogs").glob("*/*.json"):
            entry = json.loads(path.read_text())
            if isinstance(entry, dict) and entry.get("name_status") == "best_guess":
                self.assertLessEqual(len(entry["name"].split()), 6, path.name)

    def test_check_rejects_invented_words(self):
        self.assertTrue(name_ok("AgenticPay", "From Chats to Markets: AgenticPay for Negotiation", "x"))
        self.assertTrue(name_ok("From Chats to", "From Chats to Markets: AgenticPay", "x"))
        self.assertFalse(name_ok("SuperPay", "From Chats to Markets: AgenticPay", "x"))
        self.assertFalse(name_ok("", "From Chats", "x"))
        self.assertFalse(name_ok("   ", "From Chats", "x"))
        self.assertFalse(name_ok("0", "From Chats", ""))

    def test_old_name_stays_as_alias(self):
        entry = fixture("evals")
        validate_entry({**entry, "aliases": ["Old name"]}, "evals")
        with self.assertRaisesRegex(ValueError, "name_status"):
            validate_entry({**entry, "name_status": "confirmed"}, "evals")
        with self.assertRaisesRegex(ValueError, "name_status"):
            validate_entry({**entry, "aliases": ["Old"], "name_status": "sure"}, "evals")
        validate_entry({**entry, "aliases": ["Old"], "name_status": "best_guess"}, "evals")
        for bad in ([], [""], ["a", "a"], [entry["name"]], "Old", [1], ["x"] * 6, ["x" * 101]):
            with self.assertRaisesRegex(ValueError, "aliases"):
                validate_entry({**entry, "aliases": bad}, "evals")
