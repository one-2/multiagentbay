"""Build sizes-<eval row>.html: card values against swarm size or team size, as static SVG. See docs/SPEC.md section 4b.

A page has one section for each experiment and one panel for each model. A panel shows the line of its model and,
behind it, the lines of the other models of the experiment. A line joins two measured sizes that are next to each
other on the axis, so it breaks where a model has no value and where the two values are measured over different sets
("series" of the sub-row). A range bar is drawn only for a spread that the card
gives as the lowest and highest run. All card text is escaped.
"""
import math
import re
import shutil
from html import escape

import card_pages
import platform_sizes
from card_pages import NOT_REPORTED, number
from entries import ROOT

WIDTH, HEIGHT = 320, 184
LEFT, RIGHT, TOP, BOTTOM = 62, 302, 10, 126
SIZE_Y, VALUE_Y, N_Y = 143, 160, 175
RANGE = re.compile(r"(\d+(?:\.\d+)?) to (\d+(?:\.\d+)?) \(lowest and highest run\)")
SIZE_WORDS = {"agents": "swarm size", "teammates": "team size"}
JOINED = ("Each panel shows one model in colour. Grey lines are the other models of the same experiment. "
          "A line joins measured sizes only: nothing between two points is measured. The size axis is logarithmic.")


def charts(row, cards):
    """The experiments of one eval row that have values at 2 or more sizes, in the order of first use.
    Each is (experiment, unit, size unit, [(card, {size: sub-row})]). The row needs a chart when there is one."""
    found = {}
    for card in cards:
        for value in card["values"]:
            if value["row"] != row["id"]:
                continue
            for sub in value["sizes"]:
                models = found.setdefault((sub["group"], sub["unit"], sub["size_unit"]), {})
                models.setdefault(card["id"], (card, {}))[1][sub["size"]] = sub
    return [(*key, list(models.values())) for key, models in found.items()
            if len({size for _, points in models.values() for size in points}) > 1]


def href(row):
    return f"sizes-{row['id']}.html"


def unit_of(sub_unit, count):
    """"agents" or "agent"."""
    return sub_unit if count != 1 else sub_unit[:-1]


def scale(sizes, unit, models):
    """(x of a size, y of a value, ticks of the value axis). Sizes are on a log scale. Values start at 0.
    A percent axis ends at 100."""
    low, high = math.log2(sizes[0]), math.log2(sizes[-1])
    values = [sub["value"] for _, points in models for sub in points.values()]
    values += [float(end) for _, points in models for sub in points.values() for end in span(sub) or ()]
    top = max(values)
    if unit.startswith("percent") and top <= 100:
        top = 100
    top = top or 1

    def x(size):
        return round(LEFT + 8 + (math.log2(size) - low) / (high - low) * (RIGHT - LEFT - 8), 1)

    def y(value):
        return round(BOTTOM - value / top * (BOTTOM - TOP), 1)

    return x, y, (0, top / 2, top)


def span(sub):
    """(lowest, highest) run of a sub-row, or None when the card gives no such spread."""
    found = RANGE.fullmatch(sub["spread"] or "")
    return (float(found[1]), float(found[2])) if found else None


def lines(sizes, points, x, y, kind):
    """One polyline for each run of 2 or more sizes of the axis that the model has next to each other and that are
    measured over the same set."""
    runs, run, series = [], [], None
    for size in [*sizes, None]:
        sub = points.get(size)
        if sub is None or sub.get("series") != series:
            if len(run) > 1:
                runs.append(run)
            run = []
        if sub is not None:
            run.append(f"{x(size)},{y(sub['value'])}")
            series = sub.get("series")
    return "".join(f'<polyline class="{kind}" points="{" ".join(run)}"/>' for run in runs)


def shown_n(sub):
    return NOT_REPORTED if sub["n"] is None else str(sub["n"])


def spoken(sub, size):
    """All facts of one point, for the tooltip and the label of the chart."""
    spread = f", spread {sub['spread']}" if sub["spread"] is not None else ""
    series = f", {sub['series']}" if "series" in sub else ""
    return (f"{size} {unit_of(sub['size_unit'], size)}: {number(sub['value'])} {sub['unit']}, "
            f"n = {shown_n(sub)}{spread}{series}")


def panel_svg(model, sizes, models, points, unit, size_unit):
    """The chart of one model: axes, grey lines of all models, the line of this model, then size, value and n."""
    x, y, ticks = scale(sizes, unit, models)
    percent = "%" if unit.startswith("percent") else ""
    out = [f'<line class="grid-line" x1="{LEFT}" y1="{y(tick)}" x2="{RIGHT}" y2="{y(tick)}"/>'
           f'<text class="tick" x="{LEFT - 8}" y="{y(tick) + 4}" text-anchor="end">{number(tick)}{percent}</text>'
           for tick in ticks]
    out += [lines(sizes, other, x, y, "other") for _, other in models if other is not points]
    out.append(lines(sizes, points, x, y, "model"))
    for size in sizes:
        out.append(f'<text class="tick" x="{x(size)}" y="{SIZE_Y}" text-anchor="middle">{size}</text>')
        sub = points.get(size)
        if sub is None:
            continue
        ends = span(sub)
        if ends:
            top, bottom = y(ends[1]), y(ends[0])
            out.append(f'<path class="range" d="M{x(size)} {top}V{bottom}M{round(x(size) - 4, 1)} {top}h8'
                       f'M{round(x(size) - 4, 1)} {bottom}h8"/>')
        short_n = "nr" if sub["n"] is None else sub["n"]
        out.append(f'<circle class="point" cx="{x(size)}" cy="{y(sub["value"])}" r="4">'
                   f"<title>{escape(model)}, {escape(spoken(sub, size))}</title></circle>"
                   f'<text class="value" x="{x(size)}" y="{VALUE_Y}" text-anchor="middle">{number(sub["value"])}</text>'
                   f'<text class="tick" x="{x(size)}" y="{N_Y}" text-anchor="middle">{short_n}</text>')
    heads = ((SIZE_Y, size_unit), (VALUE_Y, "value"), (N_Y, "n"))
    out += [f'<text class="tick" x="0" y="{at}">{escape(text)}</text>' for at, text in heads]
    label = f"{model}. " + ". ".join(spoken(points[size], size) for size in sizes if size in points)
    return (f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{escape(label)}">'
            f'{"".join(out)}</svg>')


def table(row, sizes, models, size_unit, caption):
    """The numbers of one experiment: one row for each model and one column for each size."""
    head = "".join(f'<th scope="col">{size} {escape(unit_of(size_unit, size))}</th>' for size in sizes)
    body = []
    for card, points in models:
        cells = []
        for size in sizes:
            sub = points.get(size)
            if sub is None:
                cells.append(f'<td><span class="meta">{card_pages.NO_SIZE}</span></td>')
                continue
            extra = f'<span class="meta">n = {shown_n(sub)}</span>'
            if "series" in sub:
                extra += f'<span class="meta">{escape(sub["series"])}</span>'
            if sub["spread"] is not None:
                extra += f'<span class="meta">{escape(sub["spread"])}</span>'
            if sub["status"] == "run":
                extra += '<span class="meta">run</span>'
            if sub["checked"] == "dataset":
                extra += '<span class="meta">not checked at the source</span>'
            cells.append(f'<td><a class="number" href="{escape(sub["source"])}" title="{escape(sub["location"])}">'
                         f'{number(sub["value"])}</a>{extra}</td>')
        page = f'card-{card["id"]}.html#row-{row["id"]}'
        body.append(f'<tr><th scope="row"><a href="{escape(page)}">{escape(card["model"])}</a></th>{"".join(cells)}</tr>')
    return (f'<details class="numbers"><summary>Table of the same numbers</summary>'
            f'<div class="wide" tabindex="0" role="region" aria-label="{escape(caption)}"><table>'
            f'<thead><tr><th scope="col">Model</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'
            f'<p class="meta">Each value links to its source. A model name links to its card page, '
            f"which gives the location of each value.</p></details>")


def series_note(sizes, models, size_unit):
    """Why lines break, when the values of one experiment are measured over 2 or more sets. Otherwise ""."""
    found, notes = {}, {}
    for size in sizes:
        for _, points in models:
            sub = points.get(size)
            if sub is None or "series" not in sub:
                continue
            found.setdefault(sub["series"], {})[size] = None
            if sub["note"]:
                notes[f"{size} {unit_of(size_unit, size)}: {sub['note']}"] = None
    if len(found) < 2:
        return ""
    sets = "; ".join(f"{series} at {', '.join(map(str, at))} {unit_of(size_unit, max(at))}" for series, at in found.items())
    cards_say = "".join(f" Card note at {note}" for note in notes)
    return f" The values are over different sets: {sets}. No line joins two sets.{cards_say}"


def spread_text(subs):
    """What the page says about the spread of the values of one experiment."""
    spreads = [sub for sub in subs if sub["spread"] is not None]
    if any(map(span, spreads)):
        return "A vertical bar goes from the lowest to the highest run, where the card gives them."
    if spreads:
        return "The spread of each value is in the table."
    notes = dict.fromkeys(sub["spread_note"] for sub in subs if "spread_note" in sub)
    return " ".join(["The cards give no spread for these values.", *notes, "This page draws no interval."])


def section(row, chart, row_unit, anchor):
    """One experiment: the measure, the panels and the table."""
    group, unit, size_unit, models = chart
    sizes = sorted({size for _, points in models for size in points})
    direction = card_pages.sub_direction(row, unit, row_unit)
    measure = f"{unit} · {card_pages.DIRECTIONS[direction]}"
    note = spread_text([sub for _, points in models for sub in points.values()])
    note += series_note(sizes, models, size_unit)
    panels = "".join(
        f'<figure><figcaption><a href="card-{escape(card["id"])}.html#row-{escape(row["id"])}">{escape(card["model"])}</a>'
        f'<span class="meta">{escape(measure)}</span></figcaption>'
        f'{panel_svg(card["model"], sizes, models, points, unit, size_unit)}</figure>'
        for card, points in models)
    return (f'<section aria-labelledby="{anchor}"><h2 id="{anchor}">{escape(group)}</h2>'
            f"<p>Measure: {escape(measure)}. {escape(note)}</p>"
            f'<div class="panels">{panels}</div>{table(row, sizes, models, size_unit, f"Numbers: {group}")}</section>')


def body(row, found, row_unit, pages):
    """pages is [(row, experiments)] of every eval with a chart, for the links between them."""
    words = list(dict.fromkeys(SIZE_WORDS[size_unit] for _, _, size_unit, _ in found))
    title = f"{row['eval']}: value by {' and '.join(words)}"
    others = "".join(
        f'<li><a href="{escape(href(other))}"{" aria-current=\"page\"" if other is row else ""}>'
        f'{escape(other["eval"])}</a></li>' for other, _ in pages)
    others += f'<li><a href="{platform_sizes.HREF}">Platforms by system size</a></li>'
    source = row["source"]
    link = f' Eval: <a href="{escape(source["url"])}">{escape(source["name"])}</a>.' if source else ""
    sections = "".join(section(row, chart, row_unit, f"experiment-{i}") for i, chart in enumerate(found))
    return title, (f'<div class="sizes-page"><p><a href="grid.html">Model cards</a></p>'
                   f"<h1>{escape(title)}</h1><p>{JOINED}</p>"
                   f"<p>n counts: {escape(row['n_counts'])}{link}</p>"
                   f'<p>All values: <a href="card-values.csv" download>CSV</a> · <a href="card-values.json" download>JSON</a></p>'
                   f'{sections}<nav aria-label="Charts by size"><h2>Charts by size</h2><ul>{others}</ul></nav></div>')


def write(out, header, footer, suite_v, cards):
    """Write one page for each eval row with a chart. Return {eval row id: file name}."""
    pages = [(row, charts(row, cards)) for row in suite_v["rows"]]
    pages = [(row, found) for row, found in pages if found]
    shutil.copy(ROOT / "sizes.css", out / "sizes.css")
    for row, found in pages:
        row_unit = card_pages.shared_unit([value for card in cards for value in card["values"] if value["row"] == row["id"]])
        title, html = body(row, found, row_unit, pages)
        page = card_pages.document(title, html, header, footer,
                                   f"{title}: model values at each team or swarm size, with sources.")
        (out / href(row)).write_text(page.replace("</head>", '  <link rel="stylesheet" href="sizes.css">\n</head>', 1))
    return {row["id"]: href(row) for row, _ in pages}
