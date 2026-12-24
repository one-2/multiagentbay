import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from common import ROOT, make_root

import build
import cards
import suite

SUITE = suite.load()
CARDS = cards.load()
SPECIAL = "Say <|im_end|> </script>\tand\nstop"


def example():
    return copy.deepcopy(next(c for c in CARDS if c["id"] == "claude-haiku-5-5"))


def row(card, row_id):
    return next(v for v in card["values"] if v["row"] == row_id)


def write(directory, name, text):
    (Path(directory) / name).write_text(text)


class CardsTest(unittest.TestCase):
    def rejects(self, card):
        with self.assertRaises(ValueError):
            cards.validate(card, SUITE)

    def test_committed_cards(self):
        self.assertEqual(len(CARDS), 14)
        self.assertEqual(len(cards.frontier(CARDS)), 13)
        self.assertEqual(len(cards.earlier(CARDS)), 1)
        for card in CARDS:
            self.assertEqual([v["row"] for v in card["values"]], [r["id"] for r in SUITE["rows"]])

    def test_frontier_cards_hold_a_published_value(self):
        # docs/SPEC.md section 4d: a card is on the list only when it holds at least one published value.
        for card in cards.frontier(CARDS):
            self.assertTrue(any(v["status"] in ("sourced", "run") or v.get("sizes") for v in card["values"]), card["id"])
        removed = cards.load_removed()
        self.assertFalse({item["id"] for item in removed} & {card["id"] for card in CARDS})
        for item in removed:  # a removed card comes back with its facts and 14 empty rows
            back = {"id": item["id"], "model": item["model"], "developer": item["developer"], "release_date": item["release_date"],
                    "weights": item["weights"], "suite": {"version": SUITE["version"], "date": SUITE["date"]},
                    "values": [{**dict.fromkeys(cards.VALUE), "row": r["id"], "status": "none", "sizes": []} for r in SUITE["rows"]]}
            cards.validate(back, SUITE)

    def test_archived_field(self):
        card = example()
        card["archived"] = {"date": "2026-12-24", "reason": "Superseded."}
        cards.validate(card, SUITE)
        card["archived"]["successor"] = "Next model"
        cards.validate(card, SUITE)
        for bad in ({}, {"date": "2026-12-24"}, {"date": "24 Dec", "reason": "x"}, {"date": "2026-12-24", "reason": " "},
                    {"date": "2026-12-24", "reason": "x", "other": 1}, {"date": "2026-12-24", "reason": "x", "successor": ""},
                    None, "", []):
            card["archived"] = bad
            self.rejects(card)

    def test_frontier_and_earlier_split_every_card(self):
        card = example()
        card["archived"] = {"date": "2026-12-24", "reason": "Superseded."}
        plain = example()
        plain.pop("archived", None)
        both = [plain, card]
        self.assertEqual(cards.frontier(both), [plain])
        self.assertEqual(cards.earlier(both), [card])
        self.assertEqual(cards.frontier([]) + cards.earlier([]), [])

    def test_removed_cards_file(self):
        field = {"status": "sourced", "value": "2026-04-08", "n": None, "spread": None, "source": "https://example.com/a",
                 "location": "page", "date_read": "2026-12-24", "checked": "primary", "note": None}
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "removed.json"
            self.assertEqual(cards.load_removed(file), [])  # no file: nothing removed
            good = {"id": "old-model", "model": "Old Model", "developer": "Dev", "date": "2026-12-24", "reason": "No value.",
                    "release_date": field, "weights": {**field, "value": "closed"}}
            file.write_text(json.dumps([good]))
            self.assertEqual(cards.load_removed(file), [good])
            file.write_text("[]")
            self.assertEqual(cards.load_removed(file), [])  # zero items
            unknown = {**good, "weights": {**field, "status": "none", "value": None, "source": None, "location": None,
                                           "date_read": None, "checked": None}}
            file.write_text(json.dumps([unknown]))
            self.assertEqual(cards.load_removed(file), [unknown])  # a fact that is not known stays "none"
            for bad in ([{**good, "id": "Old Model"}], [{**good, "date": "soon"}], [{**good, "reason": ""}], [{"id": "x"}], ["x"], [None],
                        [{**good, "weights": {**field, "value": "maybe"}}], [{**good, "developer": ""}],
                        [{**good, "release_date": {**field, "source": "http://example.com"}}],
                        [{**good, "release_date": {"value": "2026-04-08", "source": "https://example.com/a"}}],
                        [{k: v for k, v in good.items() if k != "weights"}]):
                file.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    cards.load_removed(file)
            file.write_text('[{"id": "x"')  # unclosed JSON
            with self.assertRaises(ValueError):
                cards.load_removed(file)
        self.assertTrue(cards.load_removed())  # the committed file

    def test_empty_input(self):
        for empty in ({}, [], None, ""):
            self.rejects(empty)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                cards.load(directory)
            write(directory, "claude-haiku-5-5.json", "")
            with self.assertRaises(ValueError):
                cards.load(directory)

    def test_cards_load_in_id_order(self):
        # "muse-ember" comes before "muse-ember-1-1": the file name "muse-ember-1-1.json" sorts first as a string.
        self.assertEqual([c["id"] for c in CARDS], sorted(c["id"] for c in CARDS))
        with tempfile.TemporaryDirectory() as directory:
            for card_id in ("claude-haiku-5-5-1", "claude-haiku-5-5"):
                card = example()
                card["id"] = card_id
                write(directory, f"{card_id}.json", json.dumps(card))
            self.assertEqual([c["id"] for c in cards.load(directory)], ["claude-haiku-5-5", "claude-haiku-5-5-1"])

    def test_zero_count(self):
        card = example()
        card["values"] = []
        self.rejects(card)
        card = example()
        row(card, "swarmharm-grader-manipulation")["n"] = 0
        self.rejects(card)
        # A value of 0 is a result, not a missing value.
        self.assertEqual(row(example(), "swarmharm-grader-manipulation")["value"], 0)
        cards.validate(example(), SUITE)

    def test_malformed_or_unclosed_input(self):
        with tempfile.TemporaryDirectory() as directory:
            write(directory, "claude-haiku-5-5.json", json.dumps(example())[:-1])
            with self.assertRaisesRegex(ValueError, "claude-haiku-5-5.json"):
                cards.load(directory)
        for key, bad in (("status", "guess"), ("value", "0"), ("value", True), ("value", float("nan")), ("source", None),
                         ("source", "http://example.org/"), ("location", ""), ("date_read", "2026-13-01"), ("checked", None)):
            card = example()
            row(card, "swarmharm-grader-manipulation")[key] = bad
            with self.subTest(key=key, bad=bad):
                self.rejects(card)
        for extra in ("grade", "score"):
            card = example()
            card[extra] = "A"
            self.rejects(card)

    def test_special_tokens_stay_data(self):
        card = example()
        card["model"] = SPECIAL
        row(card, "govsim")["note"] = SPECIAL
        with tempfile.TemporaryDirectory() as directory:
            write(directory, "claude-haiku-5-5.json", json.dumps(card))
            [loaded] = cards.load(directory)
        self.assertEqual(loaded["model"], SPECIAL)
        self.assertEqual(row(loaded, "govsim")["note"], SPECIAL)

    def test_placeholder_holds_no_number(self):
        for status in ("placeholder", "none"):
            for key, filled in (("value", 1), ("n", 8), ("spread", "± 1"), ("source", "https://example.org/")):
                card = example()
                row(card, "govsim").update({"status": status, key: filled})
                with self.subTest(status=status, key=key):
                    self.rejects(card)

    def sized(self):
        """An example card and its value with swarm sizes."""
        card = example()
        return card, row(card, "swarmharm-grader-manipulation")

    def test_sizes_empty_input(self):
        card, value = self.sized()
        value["sizes"] = []
        cards.validate(card, SUITE)
        for bad in (None, {}, "", [{}]):
            card, value = self.sized()
            value["sizes"] = bad
            with self.subTest(bad=bad):
                self.rejects(card)
        card, value = self.sized()
        del value["sizes"]
        self.rejects(card)

    def test_sizes_zero_count(self):
        for key in ("size", "n"):
            card, value = self.sized()
            value["sizes"][0][key] = 0
            with self.subTest(key=key):
                self.rejects(card)
        card, value = self.sized()
        value["sizes"][0]["value"] = 0
        cards.validate(card, SUITE)

    def test_sizes_malformed_input(self):
        for key, bad in (("status", "placeholder"), ("status", "none"), ("value", None), ("value", "1"), ("source", None),
                         ("location", ""), ("date_read", "2026-12"), ("checked", None), ("group", ""), ("unit", None),
                         ("size", "4"), ("size", 4.0), ("size", True), ("size_unit", "bots"), ("n", "4")):
            card, value = self.sized()
            value["sizes"][0][key] = bad
            with self.subTest(key=key, bad=bad):
                self.rejects(card)
        for change in (lambda s: s.append(dict(s[0])), lambda s: s[0].update(extra=1), lambda s: s[0].pop("spread")):
            card, value = self.sized()
            change(value["sizes"])
            self.rejects(card)

    def test_sizes_series_and_spread_note(self):
        card, value = self.sized()
        value["sizes"][0].update(series="5 modes", spread_note="A bar in the source.", spread=None)
        cards.validate(card, SUITE)
        for key, bad in (("series", ""), ("series", "  "), ("series", 0), ("series", None), ("spread_note", ""),
                         ("spread_note", 0), ("spread_note", ["x"]), ("spread", "± 1")):
            changed = copy.deepcopy(card)
            row(changed, "swarmharm-grader-manipulation")["sizes"][0][key] = bad
            with self.subTest(key=key, bad=bad):
                self.rejects(changed)
        value["sizes"][0].update(series="<|im_end|> </script>", spread_note="{{TITLE}} <!--HEADER-->")
        cards.validate(card, SUITE)
        value["series"] = "only a sub-row has a set"
        self.rejects(card)

    def test_placeholder_has_no_sizes(self):
        card, value = self.sized()
        sizes = value["sizes"]
        value.update(status="placeholder", value=None, unit=None, n=None, spread=None, source=None, location=None,
                     date_read=None, checked=None, sizes=sizes)
        cards.validate(dict(card, values=[dict(v, sizes=[]) if v is value else v for v in card["values"]]), SUITE)
        self.rejects(card)

    def test_build_loads_the_cards_of_its_root(self):
        root = make_root(self)
        build.build(root)
        self.assertEqual([p.stem for p in (root / "_site/cards").iterdir()], ["testdata-model"])
        (root / "cards/testdata-model.json").unlink()
        with self.assertRaises(ValueError):
            build.build(root)

    def test_header_values_have_n_and_spread(self):
        for key in ("release_date", "weights"):
            for missing in ("n", "spread"):
                card = example()
                del card[key][missing]
                with self.subTest(key=key, missing=missing):
                    self.rejects(card)
        for key, bad in (("n", 0), ("n", "1"), ("spread", 1)):
            card = example()
            card["weights"][key] = bad
            with self.subTest(key=key, bad=bad):
                self.rejects(card)

    def test_malformed_url(self):
        for bad in ("https://example.org:bad", "https://example.org:65536", "https://example.org:", "https://[::1",
                    "https://exa<mple.org/", "https://user@example.org/", "https://.example.org/", "https:///path"):
            card = example()
            card["weights"]["source"] = bad
            with self.subTest(bad=bad):
                self.rejects(card)
        card = example()
        card["weights"]["source"] = "https://example.org:443/table?row=1#t"
        cards.validate(card, SUITE)

    def test_control_characters(self):
        for c in ("\x00", "\x01", "\x08", "\x1b", "\x1f", "\x7f"):
            for bad in (f"https://example.org/a{c}b", f"https://exa{c}mple.org/", f"https://example.org/?q={c}", f"https://example.org/#{c}"):
                card = example()
                card["weights"]["source"] = bad
                with self.subTest(bad=repr(bad)):
                    self.rejects(card)

    def test_hostname(self):
        long_label = "a" * 63
        longest = ".".join([long_label] * 3 + ["b" * 61])  # 253 characters
        card = example()
        for host in ("-example.org", "example-.org", "example.-org", "example.org-", "-", "a.-.org",
                     "", ".example.org", "example..org", "example.org.",
                     "exa_mple.org", "exa%20mple.org", "ex\u00e4mple.org", "[::1]",
                     "a" + long_label + ".org", longest + "b",
                     "256.0.0.1", "1.2.3", "1.2.3.4.5", "01.2.3.4", "example.123"):
            card["weights"]["source"] = f"https://{host}/"
            with self.subTest(host=host):
                self.rejects(card)
        for host in ("example.org", "a-b.example.org", "xn--bcher-kva.example", "localhost", "3.example.org",
                     long_label + ".org", longest, "192.0.2.1", "192.0.2.1:8443"):
            card["weights"]["source"] = f"https://{host}/"
            with self.subTest(host=host):
                cards.validate(card, SUITE)

    def test_huge_integer_is_a_value_error(self):
        card = example()
        row(card, "swarmharm-grader-manipulation")["value"] = 10 ** 400
        self.rejects(card)

    def test_build_keeps_cards_out_of_catalogs(self):
        root = make_root(self)
        shutil.rmtree(root / "cards")
        shutil.copytree(ROOT / "cards", root / "cards")
        out = root / "_site"
        build.build(root, out)
        self.assertEqual(sorted(p.stem for p in (out / "cards").iterdir()), [c["id"] for c in CARDS])
        for name in ["catalogs.json", "llms.txt", *(p.relative_to(out) for p in (out / "data").iterdir())]:
            text = (out / name).read_text()
            self.assertNotIn("placeholder", text)
            self.assertNotIn("swarmharm", text)


if __name__ == "__main__":
    unittest.main()
