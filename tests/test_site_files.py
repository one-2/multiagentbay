"""robots.txt and sitemap.xml (issue 95)."""
import re
import unittest
import xml.etree.ElementTree as ET

from common import SPEC, fixtures, make_root
from build import build
import brand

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
                "card-testdata-model.html", "cards/testdata-model.json", "suite/v1.json"]
        want += [f"{catalog}.html" for catalog in SPEC["catalogs"]] + [f"data/{catalog}.json" for catalog in SPEC["catalogs"]]
        want += [f"entry-{catalog}-testdata-{catalog}.html" for catalog in SPEC["catalogs"]]
        for path in want:
            self.assertIn(path if path.startswith("http") else brand.SITE + path, locs, path)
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

    def test_noindex_meta_stays(self):
        out = self.built()
        for path in out.glob("*.html"):
            self.assertIn('content="noindex"', path.read_text(), path.name)


if __name__ == "__main__":
    unittest.main()
