"""The home page parts that are not the card grid: hero, Catalogs list and search index. Layout follows GlassBay index.html.

The search index holds no placeholder value (docs/SPEC.md section 4). All text in the HTML is escaped here.
"""
from html import escape

import agent_index
import card_pages

SEARCH = '''    <section id="search" class="wrap">
      <form class="tabsearch search-all" role="search">
        <label class="visually-hidden" for="search-all">Search model cards and all catalogues</label>
        <input type="search" id="search-all" name="q" placeholder="Search model cards and all catalogues" autocomplete="off">
      </form>
      <noscript><p>Search needs JavaScript. Read <a href="catalogs.json">catalogs.json</a>.</p></noscript>
      <div id="search-results"></div>
    </section>'''

MARK = ('<svg class="hero-mark" viewBox="0 0 32 32" width="420" height="420" aria-hidden="true"><mask id="hero-mark">'
        '<rect width="32" height="32" fill="#fff"/><g fill="none" stroke="#000" stroke-width="2.6" stroke-linecap="round">'
        '<path d="M8 12c2-1.8 4-1.8 6 0s4 1.8 6 0 3-1.4 4-1"/><path d="M8 17c2-1.8 4-1.8 6 0s4 1.8 6 0 3-1.4 4-1"/>'
        '<path d="M8 22c2-1.8 4-1.8 6 0s4 1.8 6 0 3-1.4 4-1"/></g></mask>'
        '<rect x="3" y="3" width="26" height="26" rx="7" fill="currentColor" mask="url(#hero-mark)"/></svg>')


def hero(spec, groups, cards):
    """Name, short statement, work-in-progress note and the entry counts."""
    counts = [("Model cards", len(cards))] + [(s["title"], len(groups[name])) for name, s in spec.items()]
    stats = "".join(f"<div><dt>{escape(title)}</dt><dd>{count}</dd></div>" for title, count in counts)
    return f'''<section class="hero wrap" aria-label="Introduction">
      <div class="hero-text">
        <p class="eyebrow">Multi-agent safety, catalogued</p>
        <h1>Multi<em>Agent</em>Bay</h1>
        <p class="statement">Model cards on the multi-agent behaviour of frontier models.</p>
        <p class="note">Work in progress. Labels can be wrong. Check the source before you rely on an entry.</p>
        <p class="actions"><a class="button" href="#model-cards">Browse the model cards</a> <a class="quiet" href="#catalogs">Catalogs</a></p>
      </div>
      <div class="mascot">{MARK}</div>
      <dl class="stats" aria-label="Summary">{stats}</dl>
    </section>'''


def catalog_list(spec, groups):
    """One item for each catalogue: link, entry count and summary."""
    items = []
    for name, s in spec.items():
        count = len(groups[name])
        items.append(f'<li><a href="{name}.html"><span aria-hidden="true">{s.get("emoji", "")}</span> {escape(s["title"])}</a>'
                     f'<p class="metrics">{count} {"entry" if count == 1 else "entries"}</p>'
                     f'<p class="summary">{escape(s["summary"])}</p></li>')
    return "".join(items)


def card_item(card, suite_v):
    """One search result for a model card. It holds names only: no value, note or placeholder field.
    An eval is searchable only when the card has a sourced or run result for it."""
    rows = {row["id"]: row for row in suite_v["rows"]}
    found = [rows[v["row"]] for v in card["values"] if v["status"] in card_pages.RESULTS or v.get("sizes")]
    words = [card["model"], card["id"], card["developer"]]
    words += [card[key]["value"] for key in ("release_date", "weights") if card[key]["status"] in card_pages.RESULTS]
    words += [row[key] for row in found for key in ("area", "eval")]
    areas = len({row["area"] for row in found})
    return {"name": card["model"], "group": "Model card", "href": f"card-{card['id']}.html",
            "text": f"{card['developer']}. {areas} of {len(card_pages.areas(suite_v))} areas with a sourced value.",
            "words": " ".join(map(str, words)).lower()}


def entry_item(entry, catalog, title):
    """One search result for a catalogue entry. It links to the entry on its catalogue page."""
    details = entry.get("details") or {}
    words = [entry["name"], entry["id"], entry.get("base_model"), *(details.get("other_models") or []),
             entry.get("kind"), *(entry.get("tags") or []), entry.get("behavior")]
    return {"name": entry["name"], "group": title, "href": f"{catalog}.html#{entry['id']}",
            "text": agent_index.describe(entry.get("behavior")),
            "words": " ".join(str(w) for w in words if w).lower()}


def search_index(spec, groups, cards, suite_v):
    """Model cards first, then the entries in catalogue order. A tie in the search keeps this order."""
    return {"items": [card_item(card, suite_v) for card in cards]
            + [entry_item(entry, name, s["title"]) for name, s in spec.items() for entry in groups[name]]}
