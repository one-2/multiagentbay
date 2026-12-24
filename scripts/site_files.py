"""Write robots.txt, sitemap.xml and cards.json (the card index for the MCP server), and copy the MCP server. See docs/SPEC.md.

robots.txt allows all and names the sitemap. The pages keep their noindex meta tag (issue 31, SEO, is on hold).
The sitemap lists every page, llms.txt, the data files and the MCP server file, with absolute URLs.
"""
import json
import shutil
from html import escape
from pathlib import Path

import brand
import cards
import news

MCP_FILE = "multiagentbay_mcp.py"
DATA = ("llms.txt", MCP_FILE, "catalogs.json", "cards.json", "card-values.json", "card-values.csv", "search.json", "changes.atom", "news.rss")


def urls(out):
    """Site paths for the sitemap: pages first (home as ./), then the files. Sorted, so the file is the same on each build."""
    stubs = {f"card-{item['id']}.html" for item in cards.load_removed()}  # redirect pages stay out of the sitemap
    stubs.add(f"news-{news.load()['editions'][0]['date']}.html")  # the newest edition is news.html; its dated copy joins the sitemap when it is older
    pages = sorted(p.name for p in out.glob("*.html") if p.name != "index.html" and p.name not in stubs)
    files = [name for name in DATA if (out / name).exists()]
    files += sorted(p.relative_to(out).as_posix() for folder in ("data", "index", "suite") for p in (out / folder).glob("*") if p.is_file())
    files += sorted(p.relative_to(out).as_posix() for p in (out / "cards").glob("*.json"))
    return ["", *pages, *files]


def write(out, suite_v, model_cards):
    """Call after every page and data file is written."""
    out = Path(out)
    (out / "cards.json").write_text(json.dumps({"suite": f"suite/{suite_v['version']}.json", "cards": [c["id"] for c in model_cards]}) + "\n")
    shutil.copy(Path(__file__).resolve().parent / MCP_FILE, out / MCP_FILE)
    lines = "".join(f"  <url><loc>{escape(brand.SITE + path)}</loc></url>\n" for path in urls(out))
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + lines + "</urlset>\n")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {brand.SITE}sitemap.xml\n")
