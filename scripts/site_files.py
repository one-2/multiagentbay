"""Write robots.txt, sitemap.xml and cards.json (the card index for the MCP server), and copy the MCP server. See docs/SPEC.md.

robots.txt allows all and names the sitemap. head() adds the canonical URL and the Open Graph tags to every page (issue 31).
The templates hold a noindex meta tag. head() removes it only for the production build (index=True), so every other copy
of the site stays out of search. A redirect page, a card page without a real value and every page that shows a placeholder
value keep it in production too.
The sitemap lists every indexable page, llms.txt, the data files and the MCP server file, with absolute URLs.
"""
import json
import re
import shutil
from html import escape
from pathlib import Path

import brand
import news

NOINDEX = re.compile(r'[ \t]*<meta name="robots" content="noindex">\n?')
PLACEHOLDER = re.compile(r'class="(?:placeholder|demo)"')  # a placeholder cell or fact, or the demo line

MCP_FILE = "multiagentbay_mcp.py"
DATA = ("llms.txt", MCP_FILE, "catalogs.json", "cards.json", "card-values.json", "card-values.csv", "search.json", "changes.atom", "news.rss")


def unlisted(model_cards, removed):
    """Pages that stay noindex in production: redirect pages of removed cards, and card pages without a real value."""
    empty = [card["id"] for card in model_cards
             if not any(v["status"] in ("sourced", "run") or v.get("sizes") for v in card["values"])]
    return {f"card-{key}.html" for key in [item["id"] for item in removed] + empty}


def head(out, skip, index=False):
    """Add the canonical URL and the Open Graph tags to every page. With index, remove noindex from the pages that are not in skip
    and show no placeholder value. Return skip plus the pages that show one."""
    skip = set(skip)
    for path in Path(out).glob("*.html"):
        top, end, rest = path.read_text().partition("</head>")
        if PLACEHOLDER.search(rest):
            skip.add(path.name)
        if index and path.name not in skip:
            top = NOINDEX.sub("", top)
        found = re.search(r'<link rel="canonical" href="([^"]*)">', top)
        url = found[1] if found else escape(brand.SITE + ("" if path.name == "index.html" else path.name))
        tags = "" if found else f'  <link rel="canonical" href="{url}">\n'
        # The title and the description are escaped already.
        title = re.search(r"<title>(.*?)</title>", top, re.S)
        description = re.search(r'<meta name="description" content="([^"]*)">', top)
        for name, value in (("type", "website"), ("site_name", "MultiAgentBay"), ("url", url),
                            ("title", title and title[1]), ("description", description and description[1])):
            if value:
                tags += f'  <meta property="og:{name}" content="{value}">\n'
        path.write_text(top + tags + end + rest)
    return skip


def urls(out, skip):
    """Site paths for the sitemap: pages first (home as ./), then the files. Sorted, so the file is the same on each build."""
    stubs = set(skip)
    stubs.add(f"news-{news.load()['editions'][0]['date']}.html")  # the newest edition is news.html; its dated copy joins the sitemap when it is older
    pages = sorted(p.name for p in out.glob("*.html") if p.name != "index.html" and p.name not in stubs)
    files = [name for name in DATA if (out / name).exists()]
    files += sorted(p.relative_to(out).as_posix() for folder in ("data", "index", "suite") for p in (out / folder).glob("*") if p.is_file())
    files += sorted(p.relative_to(out).as_posix() for p in (out / "cards").glob("*.json"))
    return ["", *pages, *files]


def write(out, suite_v, model_cards, removed=(), index=False):
    """Call after every page and data file is written."""
    out = Path(out)
    skip = head(out, unlisted(model_cards, removed), index)
    (out / "cards.json").write_text(json.dumps({"suite": f"suite/{suite_v['version']}.json", "cards": [c["id"] for c in model_cards]}) + "\n")
    shutil.copy(Path(__file__).resolve().parent / MCP_FILE, out / MCP_FILE)
    lines = "".join(f"  <url><loc>{escape(brand.SITE + path)}</loc></url>\n" for path in urls(out, skip))
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + lines + "</urlset>\n")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {brand.SITE}sitemap.xml\n")
