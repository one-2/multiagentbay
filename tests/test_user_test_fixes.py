"""Fixes from the simulated user test (issue 109): start list, About, footer, link labels, key, text size."""
import re
import tempfile
import unittest
from pathlib import Path

from common import ROOT, card_fixture, make_root

import build
import card_pages
import suite

SUITE = suite.load()


class SourceLabel(unittest.TestCase):
    def test_labels_by_host(self):
        for url, want in (("https://arxiv.org/abs/2611.02633", "Paper"), ("https://github.com/one-2/x", "Code"),
                          ("https://huggingface.co/org/model", "Model page"), ("https://huggingface.co/datasets/org/d", "Dataset"),
                          ("https://platform.claude.com/docs/en/models/x", "Developer page"),
                          ("https://www.anthropic.com/claude", "Developer page"), ("https://swarmharm.com/", "Web page")):
            self.assertEqual(card_pages.source_label(url), want)

    def test_empty_malformed_and_look_alike_hosts_are_web_page(self):
        for url in ("", "not a url", "https://", "https://notarxiv.org/abs/1", "https://evil.example/arxiv.org",
                    "https://arxiv.org.evil.example/", "https://example.org/<|im_end|>"):
            self.assertEqual(card_pages.source_label(url), "Web page", url)


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "_site"
        build.build(ROOT, cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page(self, name):
        return (self.out / name).read_text()

    def test_home_start_list_links_exist(self):
        home = self.page("index.html")
        start = home.split('id="start"')[1].split("</section>")[0]
        links = re.findall(r'href="([^"#]+)"', start)
        self.assertTrue(3 <= len(links) <= 5, links)
        for href in links:
            self.assertTrue((self.out / href).exists(), href)
        self.assertIn("multi-agent system is a group of AI agents", start)

    def test_about_and_footer_route_corrections_to_github_and_hold_no_contact(self):
        for name in ("about.html", "index.html"):
            self.assertIn("https://github.com/one-2/multiagentbay/issues", self.page(name))
        about = self.page("about.html")
        self.assertIn("GlassBay", about)
        self.assertIn("MultiAgentBay sets no licence", about)
        for name in ("about.html", "index.html", "grid.html"):
            self.assertNotIn("mailto:", self.page(name))
            self.assertNotRegex(self.page(name), r"[\w.+-]+@[\w-]+\.[\w.]+")

    def test_card_page_labels_links_and_has_the_key(self):
        html = self.page("card-gemini-4-neon.html")
        self.assertNotIn(">source</a>", html)
        self.assertRegex(html, r">(Paper|Developer page|Web page)</a>")
        for word in ("Checked", "Verified", "Unverified"):
            self.assertIn(word, html.split('class="key"')[1].split("</details>")[0])

    def test_card_with_no_values_has_no_key(self):
        card = card_fixture()
        self.assertNotIn('class="key"', card_pages.card_body(card, SUITE))

    def test_no_css_font_size_under_12px(self):
        small = []
        for css in ROOT.glob("*.css"):
            for decl in re.findall(r"font(?:-size)?:([^;}]*)", css.read_text()):
                for size in re.findall(r"(?<![\w.-])(\d*\.?\d+)(rem|em|px)\b", decl.split("/")[0]):
                    value = float(size[0]) * (1 if size[1] == "px" else 16)
                    if value < 12:
                        small.append((css.name, decl.strip()))
        self.assertEqual(small, [])


if __name__ == "__main__":
    unittest.main()
