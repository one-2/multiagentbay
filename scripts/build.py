"""Validate every entry, the eval suite and the model cards, and build the static site into _site/. Adapted from GlassBay scripts/build.py.

The build makes no network calls. It reads catalogs/, suite/ and cards/ and publishes nothing.
Usage: python3 scripts/build.py, then python3 -m http.server --directory _site 8000
"""
import json
import shutil
from html import escape
from pathlib import Path

import agent_index
import card_pages
import cards
import suite
import news
from entries import ROOT, SPEC, entries

ASSETS = ("style.css", "catalog.js", "llms.txt")


def page(template, **values):
    """Fill {{NAME}} marks. HEADER and FOOTER are markup from this repository. Every other value is escaped."""
    text = (ROOT / template).read_text()
    for name, value in values.items():
        raw = name in ("HEADER", "FOOTER", "LIST")
        mark = f"<!--{name}-->" if raw else "{{" + name + "}}"
        text = text.replace(mark, value if raw else escape(value))
    return text


def build(root=ROOT, out=None):
    """Build from root/catalogs into out (default root/_site). Return {catalog: entry count}."""
    out = Path(out or Path(root) / "_site")
    groups = entries(root)
    suite_v = suite.load()
    model_cards = cards.load(Path(root) / "cards", suite_v)
    if out.exists():
        shutil.rmtree(out)
    (out / "data").mkdir(parents=True)
    for name in ASSETS:
        shutil.copy(ROOT / name, out / name)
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
        write(f"data/{name}.json", {"spec": spec[name], "entries": group})
    agent_index.write(groups, out)

    nav = "".join(f'<a href="{name}.html">{escape(s["title"])}</a>' for name, s in spec.items()) + '<a href="news.html">News</a>'
    nav += card_pages.NAV
    header = (ROOT / "header.html").read_text().replace("<!--NAV-->", nav)
    footer = (ROOT / "footer.html").read_text()
    for name, s in spec.items():
        (out / f"{name}.html").write_text(page("catalog.html", HEADER=header, FOOTER=footer, CATALOG=name, TITLE=s["title"], DESCRIPTION=s["summary"]))
    items = "".join(f'<li><a href="{name}.html">{escape(s["title"])}</a> <span class="count">{len(groups[name])}</span><p>{escape(s["summary"])}</p></li>'
                    for name, s in spec.items())
    news.write(out, header, footer)
    (out / "index.html").write_text(page("index.html", HEADER=header, FOOTER=footer, LIST=items))
    card_pages.write(out, header, footer, suite_v, model_cards)
    return {name: len(group) for name, group in groups.items()}


if __name__ == "__main__":
    counts = build()
    print("Built _site/: " + ", ".join(f"{name} {n}" for name, n in counts.items()))
