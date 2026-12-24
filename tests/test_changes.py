"""The change log page and Atom feed, built from a temporary git repository."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

from common import ROOT, card_fixture, make_root

import changes
from build import build

ATOM = "{http://www.w3.org/2005/Atom}"
SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} <!--FOOTER--> & "q" \x00\x0b <b'
CARD = "cards/testdata-model.json"


def git(root, *args):
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false",
                "-c", "core.hooksPath=/dev/null")
    subprocess.run(["git", "-C", str(root), *identity, *args], check=True, capture_output=True)


def commit(root, message="change"):
    git(root, "add", "-A", "cards")
    git(root, "commit", "--allow-empty", "-m", message)


def sourced(value, **other):
    return dict(status="sourced", value=value, unit="percent of agents", n=4, spread=None,
                source="https://example.org/a", location="Table 1", date_read="2026-12-19", checked="primary", note=None,
                **other)


def size(value, group="Experiment A", agents=8):
    return sourced(value, group=group, size=agents, size_unit="agents")


def edit(root, change):
    """Apply change(card) to the card file of root."""
    card = json.loads((root / CARD).read_text())
    change(card)
    (root / CARD).write_text(json.dumps(card))


def put(index, value, sizes=()):
    def change(card):
        row = card["values"][index]["row"]
        card["values"][index] = dict(value, row=row, sizes=list(sizes))
    return change


def empty(index):
    none = dict(status="none", value=None, unit=None, n=None, spread=None, source=None, location=None,
                date_read=None, checked=None, note=None)
    return put(index, none)


class Repo(unittest.TestCase):
    def repo(self, start=None):
        """A git checkout with one committed card. start(card) changes the card before the first commit."""
        root = make_root(self)
        git(root, "init", "-b", "main")
        if start:
            edit(root, start)
        commit(root, "start")
        return root

    def built(self, root):
        with contextlib.redirect_stderr(io.StringIO()):
            build(root)
        page = (root / "_site/changes.html").read_text()
        feed = ET.parse(root / "_site/changes.atom").getroot()  # raises for XML that is not well formed
        return page, feed, feed.findall(ATOM + "entry")


class Log(Repo):
    def test_added_changed_and_removed(self):
        root = self.repo()
        edit(root, put(0, sourced(6)))
        commit(root)
        edit(root, put(0, sourced(9) | {"source": "https://example.org/b"}))
        commit(root)
        edit(root, empty(0))
        commit(root)
        found = changes.history(root)
        self.assertEqual([changes.summary(c["changes"]) for c in found], ["1 removed", "1 changed", "1 added"])
        removed, changed, added = (c["changes"][0] for c in found)
        self.assertEqual((added["old"], added["new"]["value"]), (None, 6))
        self.assertEqual((changed["old"]["value"], changed["new"]["value"]), (6, 9))
        self.assertEqual((removed["old"]["value"], removed["new"]), (9, None))
        self.assertEqual(changes.source(removed), "https://example.org/b")
        page, _, entries = self.built(root)
        for text in ("Testdata model", "no value", "6 percent of agents", "9 percent of agents",
                     'href="https://example.org/b"', "card-testdata-model.html#row-"):
            self.assertIn(text, page)
        self.assertEqual(len(entries), 3)
        self.assertIn("Old: 6 percent of agents, n: 4. New: 9 percent of agents, n: 4.", entries[1].find(ATOM + "content").text)

    def test_wording_changes_are_not_listed(self):
        root = self.repo(put(0, sourced(6) | {"spread": "1 to 2 (old words)"}, [size(5)]))

        def reword(card):
            value = card["values"][0]
            value.update(note="New note.", location="Table 2", source="https://example.org/c", date_read="2026-12-20",
                         checked="dataset", spread="1 to 2 (new words)", status="run")
            value["sizes"][0].update(note="Also new.", group="Experiment A, renamed")

        edit(root, reword)
        commit(root, "wording")
        self.assertEqual([changes.summary(c["changes"]) for c in changes.history(root)], ["2 added"])

    def test_n_spread_unit_and_facts_are_values(self):
        root = self.repo(put(0, sourced(6)))
        for patch in ({"n": 8}, {"spread": "1 to 2"}, {"unit": "percent of runs"}):
            edit(root, lambda card: card["values"][0].update(patch))
            commit(root)
        edit(root, lambda card: card.update(weights={k: v for k, v in sourced("open").items() if k != "unit"}))
        commit(root)
        found = changes.history(root)
        self.assertEqual([changes.summary(c["changes"]) for c in found], ["1 added", "1 changed", "1 changed", "1 changed", "1 added"])
        self.assertEqual(found[0]["changes"][0]["row"], "weights")
        self.assertIn("Weights", self.built(root)[0])

    def test_one_commit_with_many_values_is_one_entry(self):
        root = self.repo()

        def many(card):
            for index in (0, 1, 2):
                put(index, sourced(index), [size(1, agents=2), size(2, agents=4)])(card)

        edit(root, many)
        commit(root)
        page, _, entries = self.built(root)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].find(ATOM + "content").text.count("<li>"), 9)
        self.assertIn("9 added", entries[0].find(ATOM + "title").text)
        self.assertEqual(page.count("<tr><th scope=\"row\">"), 9)

    def test_a_merge_is_one_entry_on_the_first_parent_history(self):
        root = self.repo()
        git(root, "checkout", "-b", "side")
        for index in (0, 1):
            edit(root, put(index, sourced(1)))
            commit(root)
        git(root, "checkout", "main")
        git(root, "merge", "--no-ff", "-m", "merge", "side")
        self.assertEqual([changes.summary(c["changes"]) for c in changes.history(root)], ["2 added"])

    def test_a_deleted_card_is_removed_values(self):
        root = self.repo(put(0, sourced(6)))
        (root / CARD).unlink()
        other = card_fixture() | {"id": "other", "model": "Other model"}
        (root / "cards/other.json").write_text(json.dumps(other))
        commit(root)
        page, _, entries = self.built(root)
        self.assertIn("1 removed", entries[0].find(ATOM + "title").text)
        self.assertNotIn("card-testdata-model.html", page)

    def test_cards_without_sizes(self):
        root = self.repo()

        def first_format(card):
            put(0, sourced(6))(card)
            for value in card["values"]:
                del value["sizes"]

        card = json.loads((root / CARD).read_text())
        first_format(card)
        (root / CARD).write_text(json.dumps(card))
        commit(root)
        edit(root, lambda card: [value.setdefault("sizes", []) for value in card["values"]])
        commit(root)
        self.assertEqual([changes.summary(c["changes"]) for c in changes.history(root)], ["1 added"])

    def test_empty_input(self):
        self.assertEqual(changes.values({}), {})
        self.assertEqual(changes.compare({}, {}), [])
        self.assertIn("No card value changes", changes.body([], {}, set()))
        self.assertEqual(ET.fromstring(changes.feed([], {}, set()).encode()).findall(ATOM + "entry"), [])

    def test_zero_changes(self):
        root = self.repo()
        page, _, entries = self.built(root)
        self.assertEqual(entries, [])
        self.assertIn("No card value changes in the history.", page)

    def test_malformed_or_unclosed_card_in_history(self):
        root = self.repo(put(0, sourced(6)))
        good = (root / CARD).read_text()
        for broken in ('{"id": "testdata-model', "[]", '{"id": "x", "model": "x", "values": [{}]}'):
            (root / CARD).write_text(broken)
            commit(root)
        (root / CARD).write_text(good)
        edit(root, lambda card: card["values"][0].update(value=7))
        commit(root)
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            found = changes.history(root)
        self.assertEqual([changes.summary(c["changes"]) for c in found], ["1 changed", "1 added"])
        self.assertEqual(errors.getvalue().count("skipped " + CARD), 3)

    def test_special_tokens_stay_data(self):
        root = self.repo()

        def special(card):
            card["model"] = SPECIAL
            put(0, sourced(6) | {"unit": SPECIAL, "spread": SPECIAL}, [size(1, group=SPECIAL)])(card)

        edit(root, special)
        commit(root)
        page, _, entries = self.built(root)
        content = entries[0].find(ATOM + "content").text
        for text in (page, content):
            self.assertNotIn("<img", text)
            self.assertIn("&lt;|im_end|&gt;", text)
        main = page[page.index("<main"):page.index("</main>")]
        self.assertNotIn("<!--", main)
        self.assertNotIn("<script", main)


class Missing(Repo):
    def test_shallow_clone_stops_the_build(self):
        root = self.repo(put(0, sourced(6)))
        commit(root, "second")
        clone = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, clone)
        subprocess.run(["git", "clone", "--depth", "1", root.as_uri(), str(clone)], check=True, capture_output=True)
        with self.assertRaisesRegex(changes.HistoryError, "shallow"):
            build(clone)
        self.assertFalse((clone / "_site/changes.html").exists())

    def test_values_without_history_stop_the_build(self):
        root = make_root(self)
        git(root, "init", "-b", "main")
        git(root, "commit", "--allow-empty", "-m", "no cards yet")
        edit(root, put(0, sourced(6)))
        with self.assertRaisesRegex(changes.HistoryError, "Commit the cards"):
            build(root)

    def test_a_folder_that_is_not_a_checkout_says_so(self):
        page, _, entries = self.built(make_root(self))
        self.assertEqual(entries, [])
        self.assertIn("This build has no git history", page)


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.footer, self.in_footer = [], [], False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.in_footer = self.in_footer or tag == "footer"
        if tag == "link" and attrs.get("type") == "application/atom+xml":
            self.links.append(attrs["href"])
        if tag == "a" and self.in_footer:
            self.footer.append(attrs["href"])


class Site(unittest.TestCase):
    def test_the_repository_has_a_log_and_the_page_links_the_feed(self):
        out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out)
        build(ROOT, out / "site")
        text = (out / "site/changes.html").read_text()
        page = Head()
        page.feed(text)
        self.assertEqual(page.links, ["changes.atom"])
        self.assertIn('<a href="changes.atom">Atom feed</a>', text)
        self.assertIn("changes.html", page.footer)
        self.assertIn('<td data-label="New value">', text)
        self.assertTrue(ET.parse(out / "site/changes.atom").getroot().findall(ATOM + "entry"))

    def test_ci_fetches_the_full_history(self):
        workflow = (ROOT / ".github/workflows/check.yml").read_text()
        self.assertEqual(workflow.count("actions/checkout@"), workflow.count("fetch-depth: 0"))


    def test_scheduled_deploy_syncs_then_tests_and_pull_requests_do_not_sync(self):
        workflow = (ROOT / ".github/workflows/check.yml").read_text()
        validate, deploy = workflow.split("  deploy:")
        self.assertIn("schedule:", workflow)
        self.assertNotIn("news.py sync", validate)
        self.assertLess(deploy.index("news.py sync"), deploy.index("scripts/build.py"))
        self.assertLess(deploy.index("scripts/build.py"), deploy.index("unittest discover"))
        self.assertLess(deploy.index("unittest discover"), deploy.index("upload-pages-artifact"))
        self.assertIn('"$EVENT" = "schedule" ]; then exit 1', deploy)


if __name__ == "__main__":
    unittest.main()
