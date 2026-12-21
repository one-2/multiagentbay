"""Pages show their content without script (issue 95). The build writes the lists as HTML; the script only adds tools."""
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from common import ROOT, SPEC, fixture, fixtures, make_root
from build import build

SPECIAL = "Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}}"


def main_text(page):
    """The visible text of <main>, with tags and the items of a needs-js element left out."""
    body = re.search(r"<main.*?</main>", page, re.S).group(0)
    body = re.sub(r"<(aside|label|form)[^>]*needs-js.*?</\1>", "", body, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip()


class NoScript(unittest.TestCase):
    def test_every_catalogue_page_lists_all_entries(self):
        root = make_root(self, [group[0] for group in fixtures().values()])
        build(root)
        for catalog in SPEC["catalogs"]:
            page = (root / f"_site/{catalog}.html").read_text()
            entry = fixture(catalog)
            self.assertEqual(page.count("<li id="), 1, catalog)
            self.assertIn(f'<a href="entry-{catalog}-{entry["id"]}.html">{entry["name"]}</a>', page)
            self.assertIn("1 entry", page)
            self.assertNotIn("Loading", page)
            self.assertNotIn("needs JavaScript", page)

    def test_zero_entries_say_so(self):
        root = make_root(self)
        build(root)
        page = (root / "_site/evals.html").read_text()
        self.assertIn("No entries yet", page)
        self.assertEqual(page.count("<li id="), 0)

    def test_entry_text_stays_data(self):
        entry = {**fixture("evals"), "name": SPECIAL, "behavior": SPECIAL, "setup": SPECIAL, "evidence": "Some evidence.", "tags": ["a<b"]}
        root = make_root(self, [entry])
        build(root)
        page = (root / "_site/evals.html").read_text()
        self.assertNotIn("<img", page)
        self.assertNotIn("<|im_end|>", page)
        self.assertIn("{{TITLE}}", page)  # a mark in entry text is not filled in

    def test_controls_need_script_and_every_page_has_text(self):
        root = make_root(self, [group[0] for group in fixtures().values()])
        build(root)
        for path in sorted((root / "_site").glob("*.html")):
            page = path.read_text()
            self.assertIn('classList.add("js")', page, path.name)
            for control in ('id="theme-toggle"', 'id="density-toggle"', 'class="menu-btn'):
                for tag in re.findall(r"<[^>]*" + re.escape(control) + r"[^>]*>", page):
                    self.assertIn("needs-js", tag, (path.name, control))
            for name, marks in (("index.html", ('search-all needs-js',)), ("evals.html", ('class="sidebar needs-js"', 'namefilter needs-js'))):
                if path.name == name:
                    for mark in marks:
                        self.assertIn(mark, page)
            self.assertGreater(len(main_text(page)), 200 if path.name != "training.html" else 50, path.name)
        self.assertIn("html:not(.js) .needs-js", (ROOT / "style.css").read_text())

    @unittest.skipUnless(os.environ.get("NO_SCRIPT_BROWSER") == "1" and shutil.which("node"),
                         "set NO_SCRIPT_BROWSER=1 and NODE_PATH to a folder with Playwright to run the browser check")
    def test_pages_in_a_browser_without_script(self):
        """Home, cards, lists, an entry, news and About at 390 and 1280 px with JavaScript off. Not run in CI."""
        out = make_root(self) / "_site"
        build(ROOT, out)
        done = subprocess.run(["node", str(ROOT / "tests/no_script_check.js"), str(out)], capture_output=True, text=True, timeout=240)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
