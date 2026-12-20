"""Build the model card pages card-<id>.html and the grid page grid.html. See docs/SPEC.md section 4.

The cards are already validated by cards.py. All card text is escaped.
A placeholder value shows the word "placeholder". A none value is empty. No page shows a grade or a composite score.
Each swarm size or team size of a value is a sub-row below its eval row.
A second table shows the per-model results of the catalogue entries for the model, verified or unverified.
"""
import shutil
from html import escape

import results
from entries import ROOT, entry_href

NAV = '<a href="grid.html">Model cards</a>'
DEMO_LINE = "Demo: placeholder values are not results."
RESULTS = ("sourced", "run")
NOT_REPORTED = "not reported"
# Why a grid cell has no value. The reason comes from the card status; the note on the card page gives the detail.
NO_VALUE = "no published value"
BY_SIZE = "no single value: see sizes below"
NO_SIZE = "not reported at this size"
N_LINE = "n is the number of measurements behind a value. Each eval says what its n counts. A sub-row gives one swarm size or team size."


def number(value):
    return str(int(value)) if value == int(value) else str(value)


def areas(suite_v):
    """[(area, [suite rows])] in the order of first use."""
    groups = {}
    for row in suite_v["rows"]:
        groups.setdefault(row["area"], []).append(row)
    return list(groups.items())


def coverage(card, suite_v):
    """(sourced, placeholder, no data) counts of areas. An area counts once, by its best value."""
    values = {value["row"]: "sourced" if value["sizes"] else value["status"] for value in card["values"]}
    counts = [0, 0, 0]
    for _, rows in areas(suite_v):
        statuses = [values[row["id"]] for row in rows]
        if any(s in RESULTS for s in statuses):
            counts[0] += 1
        elif "placeholder" in statuses:
            counts[1] += 1
        else:
            counts[2] += 1
    return tuple(counts)


def coverage_line(card, suite_v):
    sourced, placeholder, none = coverage(card, suite_v)
    return f"Coverage: {sourced} areas with a sourced value, {placeholder} placeholder, {none} no data."


def has_placeholder(card):
    return any(field["status"] == "placeholder" for field in [card["release_date"], card["weights"], *card["values"]])


def link(field):
    """Source link of a sourced or run field, with its location as the title."""
    if field["status"] not in RESULTS:
        return ""
    label = "run log" if field["status"] == "run" else "source"
    return f'<a href="{escape(field["source"])}" title="{escape(field["location"])}">{label}</a>'


def note(field):
    """The note of a field, closed until selected."""
    if not field["note"]:
        return ""
    return f'<details><summary>Note</summary><p>{escape(field["note"])}</p></details>'


def fact(field):
    """Release date or weights in the card header."""
    if field["status"] == "placeholder":
        return '<span class="placeholder">placeholder</span>' + note(field)
    if field["status"] == "none":
        return note(field)
    return f"{escape(field['value'])} ({link(field)})" + note(field)


def row_label(row):
    """Eval name, metric and direction."""
    metric = row["metric"] or "metric not chosen"
    if row["direction"] == "lower":
        metric += " (lower is better)"
    return (f'<span class="eval">{escape(row["eval"])}</span><span class="meta">{escape(metric)}</span>'
            f'<span class="meta">n counts: {escape(row["n_counts"])}</span>')


def cell(label, content, kind=""):
    kind = f' class="{kind}"' if kind else ""
    return f'<td{kind} data-label="{label}">{content}</td>'


def size_label(sub):
    """Swarm size or team size, then the experiment."""
    unit = sub["size_unit"] if sub["size"] != 1 else sub["size_unit"][:-1]
    return f'<span class="eval">{sub["size"]} {unit}</span><span class="meta">{escape(sub["group"])}</span>'


def result_cells(value):
    """Value, n, spread, source and status cells of a sourced or run value."""
    shown = f'<span class="number">{number(value["value"])}</span><span class="meta">{escape(value["unit"])}</span>'
    n = NOT_REPORTED if value["n"] is None else str(value["n"])
    spread = NOT_REPORTED if value["spread"] is None else value["spread"]
    source = f'{link(value)}<span class="meta">{escape(value["location"])}. Read {escape(value["date_read"])}.</span>'
    state = value["status"]
    if value["checked"] == "dataset":
        state += '<span class="meta">copied from the report card, not checked at the source</span>'
    return [cell("Value", shown), cell("n", n), cell("Spread", escape(spread)), cell("Source", source), cell("Status", state)]


def card_row(row, value):
    status = value["status"]
    head = f'<th scope="row">{row_label(row)}{note(value)}</th>'
    if status in RESULTS:
        cells = result_cells(value)
    else:
        word = "placeholder" if status == "placeholder" else ""
        shown = '<span class="meta">by size, below</span>' if value["sizes"] else word
        cells = [cell("Value", shown, word), cell("n", ""), cell("Spread", ""), cell("Source", ""), cell("Status", word)]
    subs = "".join(
        f'<tr class="size"><th scope="row">{size_label(sub)}{note(sub)}</th>{"".join(result_cells(sub))}</tr>'
        for sub in value["sizes"])
    return f'<tr id="row-{escape(row["id"])}">{head}{"".join(cells)}</tr>{subs}'


VERIFIED_LINE = ("Verified means that two labellers matched the row to the paper text. Both labellers were AI agents. "
                 "No person checked the rows.")


def result_row(row, lead=None):
    """One per-model result of a catalogue entry. A missing n or spread is "not reported".
    lead is the HTML that names the row. The default is the metric."""
    meta = [row.get("setting")]
    if row.get("higher_is") in ("better", "worse"):
        meta.append(f"higher is {row['higher_is']}")
    head = (lead or f'<span class="eval">{escape(row["metric"])}</span>') + "".join(f'<span class="meta">{escape(m)}</span>' for m in meta if m)
    half_only = row.get("spread_note") == results.HALF_NOTE  # the spread cell says what this note says
    notes = " ".join(row[key] for key in ("notes", "spread_note") if row.get(key) and row[key] != results.HALF_NOTE)
    head += note({"note": notes or None})
    n = NOT_REPORTED if row.get("n") is None else f"{row['n']} {row['n_unit']}"
    spread = row.get("spread")
    if spread and half_only:
        spread = f"± {number(round((spread['high'] - spread['low']) / 2, 6))} (half the 95% bootstrap interval)"
    elif spread:
        kind = "95% CI" if spread["type"] == "ci95" else spread["type"]
        spread = f"{kind} {number(spread['low'])} to {number(spread['high'])}"
    source = (f'<a href="{escape(row["source"]["url"])}">source</a>'
              f'<span class="meta">{escape(row["locator"])}</span>')
    status = f"verified {escape(row['verified'])}" if row["verified"] else "unverified"
    cells = [cell("Value", f'<span class="number">{number(row["value"])}</span><span class="meta">{escape(row["unit"])}</span>'),
             cell("n", escape(n)), cell("Spread", escape(spread or NOT_REPORTED)), cell("Source", source), cell("Status", status)]
    return f'<tr><th scope="row">{head}</th>{"".join(cells)}</tr>'


def result_table(card, found, names):
    """The per-model results of the catalogue entries for one card, grouped by entry. names is {entry: name}."""
    rows = results.for_card(card, found)
    intro = "<h2>Catalogue results</h2>"
    if not rows:
        return intro + "<p>No per-model result in the catalogue entries names this model.</p>"
    verified = sum(bool(row["verified"]) for _, row in rows)
    note_text = results.ALIASES.get(card["id"], (None, None, ""))[2]
    intro += (f"<p>Per-model results for this model: {len(rows)}. Verified: {verified}. Unverified: {len(rows) - verified}. "
              f"{VERIFIED_LINE} These rows are not card values. "
              f'{escape(note_text)} <a href="data/results.json">All results as JSON</a></p>')
    head = "".join(f"<th scope='col'>{name}</th>" for name in ("Result", "Value", "n", "Spread", "Source", "Status"))
    groups = "".join(
        f'<tbody><tr class="area"><th colspan="6" scope="colgroup">'
        f'<a href="{escape(entry_href(*entry.split("/")))}">{escape(names.get(entry, entry))}</a></th></tr>'
        + "".join(result_row(row) for found_entry, row in rows if found_entry == entry) + "</tbody>"
        for entry in dict.fromkeys(entry for entry, _ in rows))
    return intro + f'<table class="card"><thead><tr>{head}</tr></thead>{groups}</table>'


def card_body(card, suite_v, found=None, names=None):
    """The card page. With found (results.load), the per-model results of the catalogue entries follow the card."""
    extra = "" if found is None else result_table(card, found, names or {})
    values = {value["row"]: value for value in card["values"]}
    facts = [("Developer", escape(card["developer"])), ("Release date", fact(card["release_date"])),
             ("Weights", fact(card["weights"])),
             ("Suite", f'{escape(card["suite"]["version"])}, {escape(card["suite"]["date"])}')]
    head = "".join(f"<th scope='col'>{name}</th>" for name in ("Eval", "Value", "n", "Spread", "Source", "Status"))
    groups = "".join(
        f'<tbody><tr class="area"><th colspan="6" scope="colgroup">{escape(area)}</th></tr>'
        + "".join(card_row(row, values[row["id"]]) for row in rows) + "</tbody>"
        for area, rows in areas(suite_v))
    demo = f'<p class="demo">{DEMO_LINE}</p>' if has_placeholder(card) else ""
    return (f'<h1>{escape(card["model"])}</h1>{demo}'
            f'<dl class="facts">{"".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts)}</dl>'
            f"<p>{coverage_line(card, suite_v)}</p><p>{N_LINE}</p>"
            f'<table class="card"><thead><tr>{head}</tr></thead>{groups}</table>{extra}'
            f'<p><a href="grid.html">All models</a> · <a href="cards/{escape(card["id"])}.json">Card as JSON</a></p>')


def empty_cell(reason):
    return f'<td><span class="meta">{reason}</span></td>'


def grid_cell(value, source=False, card=None):
    """One model in one row. With source, the cell also links to the source (sub-rows).
    value is None for a size that the card does not report. card is the id of the card page that says why."""
    if value is None:
        return empty_cell(NO_SIZE)
    if value["status"] == "none":
        reason = BY_SIZE if value.get("sizes") else NO_VALUE
        if card and value["note"]:
            reason = f'<a href="card-{escape(card)}.html#row-{escape(value["row"])}">{reason}</a>'
        return empty_cell(reason)
    if value["status"] == "placeholder":
        return '<td class="placeholder">placeholder</td>'
    n = NOT_REPORTED if value["n"] is None else value["n"]
    spread = NOT_REPORTED if value["spread"] is None else value["spread"].split(" (")[0]
    extra = ""
    if value["status"] == "run" or source:
        extra += f'<span class="meta">{link(value)}</span>'
    if value["checked"] == "dataset":
        extra += '<span class="meta">not checked at the source</span>'
    return (f'<td><span class="number">{number(value["value"])}</span>'
            f'<span class="meta">{escape(value["unit"])}</span>'
            f'<span class="meta">n: {n}</span><span class="meta">spread: {escape(str(spread))}</span>{extra}</td>')


def grid_sizes(row, values):
    """The sub-rows of one eval row: one for each experiment and size that any card has."""
    found = [{(sub["group"], sub["size"]): sub for sub in v[row["id"]]["sizes"]} for v in values]
    groups = list(dict.fromkeys(group for by_key in found for group, _ in by_key))
    keys = sorted({key for by_key in found for key in by_key}, key=lambda key: (groups.index(key[0]), key[1]))
    out = []
    for key in keys:
        head = size_label(next(by_key[key] for by_key in found if key in by_key))
        cells = "".join(grid_cell(by_key.get(key), source=True) for by_key in found)
        out.append(f'<tr class="size"><th scope="row">{head}</th>{cells}</tr>')
    return "".join(out)


def grid_row(row, values, cards):
    """One eval row. A row with no value on any card says so below the eval name."""
    found = [v[row["id"]] for v in values]
    blank = ""
    if all(value["status"] == "none" and not value["sizes"] for value in found):
        blank = '<span class="meta">No published value for any model here.</span>'
    cells = "".join(grid_cell(value, card=c["id"]) for value, c in zip(found, cards))
    return f'<tr><th scope="row">{row_label(row)}{blank}</th>{cells}</tr>'


def grid_body(cards, suite_v):
    if not cards:
        return "<h1>Model cards</h1><p>No model cards.</p>"
    head = "".join(f'<th scope="col"><a href="card-{escape(c["id"])}.html">{escape(c["model"])}</a></th>' for c in cards)
    values = [{value["row"]: value for value in card["values"]} for card in cards]
    groups = "".join(
        f'<tbody><tr class="area"><th colspan="{len(cards) + 1}" scope="colgroup"><span>{escape(area)}</span></th></tr>'
        + "".join(grid_row(row, values, cards) + grid_sizes(row, values) for row in rows) + "</tbody>"
        for area, rows in areas(suite_v))
    cover = "".join(f"<td>{' / '.join(map(str, coverage(c, suite_v)))}</td>" for c in cards)
    demo = f'<p class="demo">{DEMO_LINE}</p>' if any(map(has_placeholder, cards)) else ""
    return (f"<h1>Model cards</h1>{demo}"
            f'<p>Suite {escape(suite_v["version"])}, {escape(suite_v["date"])}. {len(cards)} models. '
            f"Select a model name for its sources and notes. Spread is as reported by the source; the card page says what it is. "
            f"{N_LINE}</p>"
            f'<p>Export of sourced and run values: <a href="card-values.csv" download>CSV</a> · '
            f'<a href="card-values.json" download>JSON</a></p>'
            f'<div class="scroll" tabindex="0" role="region" aria-label="Model grid"><table class="grid">'
            f'<thead><tr><th scope="col">Eval</th>{head}</tr></thead>{groups}'
            f'<tfoot><tr><th scope="row">Areas: sourced / placeholder / no data</th>{cover}</tr></tfoot></table></div>')


def document(title, body, header, footer, script=""):
    script = f'\n  <script defer src="{script}"></script>' if script else ""
    return f"""<!doctype html>
<html lang="en-AU">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="robots" content="noindex">
  <title>{escape(title)} · MultiAgentBay</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="cards.css">{script}
</head>
<body>
{header}
<main id="main" class="wrap">{body}</main>
{footer}
</body>
</html>
"""


def write(out, header, footer, suite_v, cards, found=None, names=None):
    for name in ("cards.css", "grid.js"):
        shutil.copy(ROOT / name, out / name)
    (out / "grid.html").write_text(document("Model cards", grid_body(cards, suite_v), header, footer, "grid.js"))
    for card in cards:
        (out / f"card-{card['id']}.html").write_text(document(card["model"], card_body(card, suite_v, found, names), header, footer))
