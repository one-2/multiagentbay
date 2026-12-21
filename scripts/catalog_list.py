"""The entry list of a catalogue page (<catalog>.html) as build-time HTML, so the page shows every entry without script.

The markup matches card() in catalog.js, which replaces the list when the script runs. Entry text is escaped.
"""
from html import escape

from entries import entry_href


def item(entry):
    """One list item: name link, kind and tags, behaviour, and the details block with setup, evidence, limitation and links."""
    meta = " · ".join([entry["kind"], *entry["tags"]])
    parts = "".join(f"<h3>{key}</h3><p>{escape(entry.get(key) or '')}</p>" for key in ("setup", "evidence", "limitation"))
    links = " ".join(f'<a href="{escape(url)}" rel="noopener">{escape(label)}</a>'
                     for label, url in entry["links"].items() if url.startswith("https://"))
    return (f'<li id="{escape(entry["id"])}"><h2><a href="{escape(entry_href(entry["catalog"], entry["id"]))}">{escape(entry["name"])}</a></h2>'
            f'<p class="meta">{escape(meta)}</p><p>{escape(entry["behavior"])}</p>'
            f'<details><summary>Setup, evidence, limitation and links</summary>{parts}<p class="links">{links} </p></details></li>')


def items(group):
    return "".join(item(entry) for entry in group)


def count(group):
    return "No entries yet" if not group else f"{len(group)} {'entry' if len(group) == 1 else 'entries'}"
