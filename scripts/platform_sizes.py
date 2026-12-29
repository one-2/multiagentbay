"""Build platforms-by-size.html: the largest demonstrated system size of each platform, as one static SVG. See docs/SPEC.md section 4b.

One horizontal bar for each entry of the environments catalogue that has `max_system_size`. The bar length is `agents` of that
field, on a logarithmic axis that starts at 1 agent. Bars are ordered from the largest size to the smallest. A decade
(1 to 9, 10 to 99, ...) between the smallest and the largest size that has no entry shows as a labelled gap. Each bar links to
its entry page. All entry text is escaped.
"""
import math
from html import escape

import card_pages
from entries import entry_href

HREF = "platforms-by-size.html"
CATALOG = "environments"
WIDTH, LEFT, RIGHT, TOP = 360, 8, 352, 22
ROW, GAP_ROW, BAR = 34, 22, 12
RESOLUTIONS = ("1:1", "<1:1", "0:1", "unknown")
RESOLUTION_WORDS = {
    "1:1": "each agent has its own LLM call",
    "<1:1": "fewer LLM calls than agents",
    "0:1": "no live LLM call for most or all agents",
    "unknown": "LLM-to-agent resolution not stated",
}
INTRO = ("Each bar is the largest system size that the source of the entry reports as run or demonstrated. It is not a limit "
         "of the platform. Bars start at 1 agent, and the axis is logarithmic. A platform with no stated size is not shown. "
         "Eval entries are not shown: this page lists platforms.")
RESOLUTION_NOTE = ("The label on each bar is the LLM-to-agent resolution: 1:1 means one LLM call for each agent, "
                   "<1:1 fewer calls than agents, 0:1 no live LLM call for most agents, and unknown means that the source does not say.")
SHORT = {0: "1", 1: "10", 2: "100", 3: "1k", 4: "10k", 5: "100k", 6: "1M", 7: "10M", 8: "100M", 9: "1B"}


def bars(groups):
    """[{id, name, agents, resolution, source, note, unconfirmed}] of the environments entries that have a size, from
    the largest size to the smallest. Entries of equal size are in the order of their names."""
    found = []
    for entry in groups.get(CATALOG, []):
        size = entry.get("max_system_size")
        if not size:
            continue
        note = size.get("note", "")
        found.append({"id": entry["id"], "name": entry["name"], "agents": size["agents"],
                      "resolution": size.get("llm_to_agent", "unknown"), "source": size["source"], "note": note,
                      "unconfirmed": "unconfirmed" in note.lower()})
    return sorted(found, key=lambda bar: (-bar["agents"], bar["name"].lower()))


def decade(agents):
    """0 for 1 to 9 agents, 1 for 10 to 99, and so on."""
    return len(str(agents)) - 1


def rows(found):
    """The bars and, between them, one gap for each decade without a bar: [("bar", bar) | ("gap", decade)]."""
    out, seen = [], None
    for bar in found:
        here = decade(bar["agents"])
        if seen is not None:
            out += [("gap", missing) for missing in range(seen - 1, here, -1)]
        out.append(("bar", bar))
        seen = here
    return out


def number(value):
    return f"{value:,}"


def range_text(low):
    return f"{number(10 ** low)} to {number(10 ** (low + 1) - 1)} agents"


def label(bar):
    return bar["resolution"] + ("?" if bar["unconfirmed"] else "")


def spoken(bar):
    return (f"{bar['name']}: {number(bar['agents'])} {'agent' if bar['agents'] == 1 else 'agents'}, "
            f"LLM-to-agent resolution {label(bar)}")


def svg(found):
    """One chart. The bar of an entry is a link to the page of the entry."""
    layout = rows(found)
    axis = max(1, math.ceil(math.log10(found[0]["agents"]))) if found else 1
    height = TOP + sum(ROW if kind == "bar" else GAP_ROW for kind, _ in layout) + 6

    def x(agents):
        return round(LEFT + math.log10(agents) / axis * (RIGHT - LEFT), 1)

    out = [f'<line class="grid-line" x1="{x(10 ** tick)}" y1="{TOP - 4}" x2="{x(10 ** tick)}" y2="{height - 6}"/>'
           f'<text class="tick" x="{x(10 ** tick)}" y="10" text-anchor="{"start" if tick == 0 else "end" if tick == axis else "middle"}">{SHORT[tick]}</text>'
           for tick in range(axis + 1)]
    y = TOP
    for kind, item in layout:
        if kind == "gap":
            out.append(f'<text class="gap" x="{LEFT}" y="{y + 14}">{escape(range_text(item))}: none found</text>')
            y += GAP_ROW
            continue
        end = x(item["agents"])
        value = number(item["agents"])
        inside = end - LEFT > 150
        out.append(
            f'<a href="{escape(entry_href(CATALOG, item["id"]))}"><title>{escape(spoken(item))}</title>'
            f'<rect class="hit" x="0" y="{y}" width="{WIDTH}" height="{ROW}"/>'
            f'<text class="name" x="{LEFT}" y="{y + 11}">{escape(item["name"])}</text>'
            f'<text class="resolution" x="{RIGHT}" y="{y + 11}" text-anchor="end">{escape(label(item))}</text>'
            f'<rect class="bar" x="{LEFT}" y="{y + 16}" width="{max(end - LEFT, 2)}" height="{BAR}"/>'
            f'<text class="{"value in" if inside else "value"}" x="{end - 4 if inside else end + 4}" y="{y + 26}" '
            f'text-anchor="{"end" if inside else "start"}">{value}</text></a>')
        y += ROW
    return (f'<svg viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(summary(found))}">{"".join(out)}</svg>')


def summary(found):
    """The text alternative of the chart: all bars from the largest to the smallest."""
    return "Largest demonstrated system size of each platform, largest first. " + ". ".join(map(spoken, found)) + "."


def table(found):
    body = "".join(
        f'<tr><th scope="row"><a href="{escape(entry_href(CATALOG, bar["id"]))}">{escape(bar["name"])}</a></th>'
        f'<td class="number">{number(bar["agents"])}</td><td>{escape(label(bar))}</td>'
        f'<td class="note"><a href="{escape(bar["source"])}">source</a>{" " + escape(bar["note"]) if bar["note"] else ""}</td></tr>'
        for bar in found)
    return ('<details class="numbers" open><summary>Table of the same numbers</summary><div class="wide" tabindex="0" '
            'role="region" aria-label="Largest demonstrated system size of each platform"><table><thead><tr>'
            '<th scope="col">Platform</th><th scope="col">Agents</th><th scope="col">Resolution</th>'
            f'<th scope="col">Source and note</th></tr></thead><tbody>{body}</tbody></table></div></details>')


def body(found, charts):
    """charts is [(eval row, experiments)] of the eval size charts, for the link to them."""
    others = "".join(f'<li><a href="{escape(href_of)}">{escape(title)}</a></li>' for href_of, title in charts)
    return ('<div class="sizes-page"><p><a href="catalogs.html">Catalogs</a></p><h1>Platforms by system size</h1>'
            f"<p>{INTRO}</p><p>{RESOLUTION_NOTE}</p>"
            f'<figure class="platforms">{svg(found)}</figure>{table(found)}'
            f'<nav aria-label="Charts by size"><h2>Charts by size</h2><ul>{others}</ul></nav></div>')


def write(out, header, footer, groups, size_pages):
    """Write the page. size_pages is [(file name, title)] of the eval size charts."""
    found = bars(groups)
    title = "Platforms by system size"
    page = card_pages.document(title, body(found, size_pages), header, footer,
                               "The largest demonstrated system size of each multi-agent environment, with sources.")
    (out / HREF).write_text(page.replace("</head>", '  <link rel="stylesheet" href="sizes.css">\n</head>', 1))
    return HREF
