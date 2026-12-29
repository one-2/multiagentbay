"""Validate every entry, the eval suite and the model cards, the per-model results, and build the static site into _site/. Adapted from GlassBay scripts/build.py.

The build makes no network calls. It reads catalogs/, suite/ and cards/ and publishes nothing.
Usage: python3 scripts/build.py, then python3 -m http.server --directory _site 8000
"""
import json
import os
import shutil
from html import escape
from pathlib import Path

import about
import agent_index
import brand
import catalog_list
import card_pages
import cards
import changes
import entry_pages
import export
import home
import metrics
import suite
import news
import published
import results
import site_files
import platform_sizes
import size_charts
from entries import ROOT, SPEC, entries

ASSETS = ("style.css", "catalog.js", "params-slider.js", "fuzzy.js", "search.js", "llms.txt")


def page(template, **values):
    """Fill {{NAME}} marks. HEADER, FOOTER, SEARCH and LIST are markup that is safe already. Every other value is escaped."""
    text = (ROOT / template).read_text()
    for name, value in values.items():
        raw = name in ("HEADER", "FOOTER", "SEARCH", "LIST")
        mark = f"<!--{name}-->" if raw else "{{" + name + "}}"
        text = text.replace(mark, value if raw else escape(value))
    return text


def navigation(spec):
    """Header navigation: Model cards, the Catalogs menu (one link per catalogue, in spec order), News, About."""
    lists = "".join(f'<a href="{name}.html">{escape(s["title"])}</a>' for name, s in spec.items())
    menu = ('<div class="menu"><a href="catalogs.html">Catalogs</a>'
            '<button type="button" class="menu-btn needs-js" aria-expanded="false" aria-label="Catalogs pages"></button>'
            f'<div class="menu-list" hidden>{lists}</div></div>')
    return card_pages.NAV + menu + '<a href="news.html">News</a><a href="about.html">About</a>'


def current(header, href, value="page"):
    """The header with aria-current on the navigation link to href."""
    return header.replace(f'<a href="{href}">', f'<a href="{href}" aria-current="{value}">')


def build(root=ROOT, out=None, index=False):
    """Build from root/catalogs into out (default root/_site). index allows search engines. Return {catalog: entry count}."""
    out = Path(out or Path(root) / "_site")
    groups = entries(root)
    near = metrics.related(groups)
    groups = metrics.attach(groups, metrics.load(root))
    suite_v = suite.load()
    model_cards = cards.load(Path(root) / "cards", suite_v)
    removed = cards.load_removed(Path(root) / "cards-removed.json")
    on_grid = cards.frontier(model_cards)
    found = results.load(root, groups)
    if out.exists():
        shutil.rmtree(out)
    (out / "data").mkdir(parents=True)
    for name in ASSETS:
        shutil.copy(ROOT / name, out / name)
    for name in brand.FILES:
        shutil.copy(brand.FOLDER / name, out / name)
    spec = SPEC["catalogs"]

    def write(path, value):
        (out / path).write_text(json.dumps(value, ensure_ascii=False) + "\n")

    (out / "suite").mkdir()
    write(f"suite/{suite_v['version']}.json", suite_v)
    (out / "cards").mkdir()
    for card in model_cards:
        write(f"cards/{card['id']}.json", card)
    write("catalogs.json", {"version": SPEC["version"], "spec": spec, "entries": groups})
    for name, group in groups.items():
        write(f"data/{name}.json", {"spec": spec[name], "enums": SPEC["shared_enums"], "entries": group})
    write("data/results.json", found)
    agent_index.write(groups, out)
    write("search.json", home.search_index(spec, groups, model_cards, suite_v))

    top = (ROOT / "header.html").read_text().replace("<!--NAV-->", navigation(spec))
    top = top.replace("<!--MARK-->", brand.mark("brand-mark", 22))
    header = top.replace("<!--HERO-->\n", "")  # only the home page has the hero
    footer = (ROOT / "footer.html").read_text()
    for name, s in spec.items():
        (out / f"{name}.html").write_text(page("catalog.html", HEADER=current(header, f"{name}.html"), FOOTER=footer,
                                               CATALOG=name, TITLE=s["title"], DESCRIPTION=s["summary"],
                                               COUNT=catalog_list.count(groups[name]), LIST=catalog_list.items(groups[name])))
    items = "".join(f'<li><h2><a href="{name}.html">{escape(s["title"])}</a> <span class="count">{len(groups[name])}</span></h2><p>{escape(s["summary"])}</p></li>'
                    for name, s in spec.items())
    (out / "catalogs.html").write_text(page("catalogs.html", HEADER=current(header, "catalogs.html"), FOOTER=footer, LIST=items))
    news.write(out, current(header, "news.html"), footer)
    charts = size_charts.write(out, current(header, "grid.html", "true"), footer, suite_v, on_grid)
    platform_sizes.write(out, current(header, "catalogs.html", "true"), footer, groups,
                         [(charts[row["id"]], row["eval"]) for row in suite_v["rows"] if row["id"] in charts])
    card_pages.write(out, current(header, "grid.html", "true"), footer, suite_v, model_cards, found,
                     {f"{catalog}/{e['id']}": e["name"] for catalog, group in groups.items() for e in group}, charts, removed, changes.last_changed(root))
    entry_pages.write(out, lambda name: current(header, f"{name}.html", "true"), footer, groups, found, model_cards, near, published.load(root, groups))
    entry_pages.write_hidden(out, lambda name: current(header, f"{name}.html", "true"), footer, entries(root, hidden=True))
    export.write(out, suite_v, model_cards)
    changes.write(out, current(header, "changes.html"), footer, root, suite_v, model_cards)
    (out / "about.html").write_text(page("about.html", HEADER=current(header, "about.html"), FOOTER=footer,
                                         **about.counts(groups, model_cards, suite_v, found)))
    # The home page: hero, search, the model cards text with a link to grid.html, then Catalogs.
    (out / "index.html").write_text(page("index.html", HEADER=top.replace("<!--HERO-->", home.hero(spec, groups, on_grid)),
                                         FOOTER=footer, SEARCH=home.SEARCH, LIST=home.catalog_list(spec, groups)))
    # Icons and the social card go in the head of every page, after all pages are written.
    for path in out.glob("*.html"):
        path.write_text(path.read_text().replace("</head>", brand.HEAD + "</head>", 1))
    site_files.write(out, suite_v, model_cards, removed, index)
    return {name: len(group) for name, group in groups.items()}


if __name__ == "__main__":
    counts = build(index=os.environ.get("SITE_INDEX") == "1")  # set only by the production deploy
    print("Built _site/: " + ", ".join(f"{name} {n}" for name, n in counts.items()))
