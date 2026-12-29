"""robots.txt and sitemap.xml (issue 95)."""
import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

from common import SPEC, card_fixture, fixtures, make_root
from build import build
import brand
import site_files

NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


class SiteFiles(unittest.TestCase):
    def built(self, entries=()):
        root = make_root(self, entries)
        build(root)
        return root / "_site"

    def locs(self, out):
        return [e.text for e in ET.parse(out / "sitemap.xml").getroot().iter(NS + "loc")]

    def test_robots_allows_all_and_names_the_sitemap(self):
        text = (self.built() / "robots.txt").read_text()
        self.assertEqual(text.splitlines(), ["User-agent: *", "Allow: /", "", f"Sitemap: {brand.SITE}sitemap.xml"])
        self.assertNotIn("Disallow: /", text)

    def test_sitemap_lists_pages_entries_llms_and_data(self):
        out = self.built([group[0] for group in fixtures().values()])
        locs = self.locs(out)
        want = [brand.SITE, "llms.txt", "catalogs.json", "card-values.json", "data/results.json", "multiagentbay_mcp.py", "news.html", "about.html",
                "cards/testdata-model.json", "suite/v1.json"]
        want += [f"{catalog}.html" for catalog in SPEC["catalogs"]] + [f"data/{catalog}.json" for catalog in SPEC["catalogs"]]
        want += [f"entry-{catalog}-testdata-{catalog}.html" for catalog in SPEC["catalogs"]]
        for path in want:
            self.assertIn(path if path.startswith("http") else brand.SITE + path, locs, path)
        self.assertNotIn(brand.SITE + "card-testdata-model.html", locs)  # every value of this card is a placeholder
        self.assertEqual(len(locs), len(set(locs)))
        self.assertNotIn(brand.SITE + "index.html", locs)
        for loc in locs:
            self.assertTrue(loc.startswith(brand.SITE), loc)
            if loc != brand.SITE:
                self.assertTrue((out / loc[len(brand.SITE):]).is_file(), loc)  # every listed file exists

    def test_zero_entries_still_lists_the_pages(self):
        locs = self.locs(self.built())
        self.assertIn(brand.SITE + "training.html", locs)
        self.assertFalse([l for l in locs if l.startswith(brand.SITE + "entry-")])

    def test_entry_text_cannot_break_the_xml(self):
        out = self.built()
        text = (out / "sitemap.xml").read_text()
        self.assertEqual(len(re.findall("<loc>", text)), len(self.locs(out)))

    def page(self, html, skip=(), index=True):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        (folder / "a.html").write_text(html)
        site_files.head(folder, set(skip), index)
        return (folder / "a.html").read_text()

    def test_production_build_allows_indexing_with_one_tag_each(self):
        root = make_root(self, [group[0] for group in fixtures().values()])
        build(root, index=True)
        locs = self.locs(root / "_site")
        for path in (root / "_site").glob("*.html"):
            top = path.read_text().split("</head>")[0]
            # Every value of the test card is a placeholder, so its card page and the grid show placeholders.
            self.assertEqual("noindex" in top, path.name in ("card-testdata-model.html", "grid.html"), path.name)
            for mark in ("<title>", 'name="description"', 'rel="canonical"', 'property="og:title"', 'property="og:description"'):
                self.assertEqual(top.count(mark), 1, f"{path.name} {mark}")
        self.assertIn(brand.SITE + "about.html", locs)

    def test_one_placeholder_beside_a_sourced_value_keeps_noindex(self):
        root = make_root(self)
        card = card_fixture()
        card["values"][0].update(status="sourced", value=1, n=10, unit="%", source="https://example.org/a", location="Table 1",
                                 date_read="2026-01-01", checked="primary")
        (root / "cards/testdata-model.json").write_text(json.dumps(card))
        build(root, index=True)
        out = root / "_site"
        locs = self.locs(out)
        for name in ("card-testdata-model.html", "grid.html"):
            self.assertIn('content="noindex"', (out / name).read_text(), name)
            self.assertNotIn(brand.SITE + name, locs)
        self.assertIn(brand.SITE + "about.html", locs)

    def test_empty_page_gets_only_the_fixed_tags(self):
        text = self.page("")
        self.assertIn(f'href="{brand.SITE}a.html"', text)
        self.assertNotIn("og:title", text)

    def test_zero_values_keep_noindex_and_stay_out_of_the_sitemap(self):
        card = {"id": "x", "values": [{"status": "placeholder", "sizes": []}]}
        self.assertEqual(site_files.unlisted([card], []), {"card-x.html"})
        self.assertEqual(site_files.unlisted([{"id": "y", "values": []}], []), {"card-y.html"})
        meta = '<meta name="robots" content="noindex">'
        self.assertIn(meta, self.page(f"<head>{meta}</head>", skip=["a.html"]))
        self.assertIn(meta, self.page(f"<head>{meta}</head>", index=False))
        self.assertNotIn(meta, self.page(f"<head>{meta}</head>"))

    def test_unclosed_head_tags_do_not_fail(self):
        text = self.page('<head><title>open<meta name="description" content="open')
        self.assertNotIn("og:title", text)
        self.assertNotIn("og:description", text)

    def test_special_tokens_stay_escaped(self):
        entry = dict(fixtures()["evals"][0], behavior='<|im_start|> "</head>" {{TITLE}} \\1 ' + "word " * 60)
        root = make_root(self, [entry])
        build(root, index=True)
        top = (root / "_site" / f"entry-evals-{entry['id']}.html").read_text().split("</head>")[0]
        self.assertIn(f'property="og:description" content="{escape(entry["name"])}: &lt;|im_start|&gt; &quot;&lt;/head&gt;', top)
        self.assertNotIn("<|im_start|>", top)

    def test_noindex_meta_stays_without_the_production_flag(self):
        out = self.built()
        for path in out.glob("*.html"):
            self.assertIn('content="noindex"', path.read_text(), path.name)


if __name__ == "__main__":
    unittest.main()
