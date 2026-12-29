"""Build the model card pages card-<id>.html and the grid page grid.html. See docs/SPEC.md section 4.

The cards are already validated by cards.py. All card text is escaped.
A placeholder value shows the word "placeholder". A none value is empty. No page shows a grade or a composite score.
Each swarm size or team size of a value is a sub-row below its eval row. A grid cell shows the value and the spread;
its popover shows the rest.
A second table shows the per-model results of the catalogue entries for the model, verified or unverified.
"""
import brand
import itertools
import re
import shutil
from html import escape
from urllib.parse import urlparse

import results
from entries import ROOT, entry_href

NAV = '<a href="grid.html">Model cards</a>'
DEMO_LINE = "Demo: placeholder values are not results."
RESULTS = ("sourced", "run")
NOT_REPORTED = "not reported"
# Why a grid cell has no value. The reason comes from the card status; the note on the card page gives the detail.
NO_VALUE = "no published value"
BY_SIZE = "no single value: see sizes"
NO_SIZE = "not reported at this size"
# The definition of n (docs/SPEC.md section 4). It shows as a tip on the n header and on the n label of a popover, not as a paragraph.
N_TIP = "n is the number of measurements behind a value. Each eval says what its n counts. A sub-row gives one swarm size or team size."


def tip(text):
    """A small mark with a tip. It opens on hover, on keyboard focus and on touch (style.css .info). text is plain text."""
    return f'<span class="info" tabindex="0" role="note" aria-label="{escape(text)}" data-tip="{escape(text)}">?</span>'


def heads(names, tips=None):
    """The column header cells of a card table. tips maps a column name to the tip of that column."""
    tips = tips or {}
    return "".join(f"<th scope='col'>{name}{tip(tips[name]) if name in tips else ''}</th>" for name in names)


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


def card_notes(card, suite_v, changed=None):
    """Three lines from the card data: the tests, who ran them, the limits. The last date read stands for the last change."""
    values = card["values"]
    got = [v for v in values if v["status"] in RESULTS]
    if not got:
        return ""
    ran = sum(v["status"] == "run" for v in got)
    dates = sorted(v["date_read"] for v in got if v.get("date_read"))
    last = f" Last read {escape(dates[-1])}." if dates else ""
    last += f" Values last changed {escape(changed)}." if changed else ""
    no_n = sum(v["n"] is None for v in got)
    return ('<ul class="meta notes">'
            f'<li>Tests: {len(got)} of {len(suite_v["rows"])} evals have a value.</li>'
            f'<li>Who ran them: {ran} run by MultiAgentBay, {len(got) - ran} copied from a published source.{last}</li>'
            f'<li>Limits: n is not reported for {no_n} of {len(got)} values. <a href="about.html">About this data</a></li></ul>')


def value_counts(cards):
    """One line for the grid: the values (one for each eval of each card) with a source, with no data, and placeholders.
    A value with results by size has a source. This is the About rule, so the About page counts the same values."""
    values = [v for card in cards for v in card["values"]]
    sourced = sum(v["status"] in RESULTS or bool(v["sizes"]) for v in values)
    placeholder = sum(v["status"] == "placeholder" for v in values)
    held = f", {placeholder} placeholder" if placeholder else ""
    return f"{len(values)} values: {sourced} with a source, {len(values) - sourced - placeholder} no data{held}"


def has_placeholder(card):
    return any(field["status"] == "placeholder" for field in [card["release_date"], card["weights"], *card["values"]])


PAPER_HOSTS = ("arxiv.org", "openreview.net", "doi.org", "aclanthology.org")
CODE_HOSTS = ("github.com", "gitlab.com")
DEVELOPER_HOSTS = ("anthropic.com", "openai.com", "google.dev", "deepmind.google", "meta.com", "meta.ai", "deepseek.com", "claude.com",
                   "kimi.com", "moonshot.ai", "z.ai", "x.ai", "mistral.ai")


def source_label(url):
    """What a source link is, from its host: Paper, Code, Model page or Dataset (Hugging Face), Developer page, or Web page."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host == "huggingface.co" or host.endswith(".huggingface.co"):
        first = parsed.path.strip("/").split("/")[0]
        return "Dataset" if first == "datasets" else "Web page" if first == "spaces" else "Model page"
    for label, hosts in (("Paper", PAPER_HOSTS), ("Code", CODE_HOSTS), ("Developer page", DEVELOPER_HOSTS)):
        if any(host == h or host.endswith("." + h) for h in hosts):
            return label
    return "Web page"


def link(field):
    """Source link of a sourced or run field, with its location as the title."""
    if field["status"] not in RESULTS:
        return ""
    label = "run log" if field["status"] == "run" else source_label(field["source"])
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
    if row.get("size_metric"):
        metric += f". Team-size sub-rows: {row['size_metric']}"
    return (f'<span class="eval">{escape(row["eval"])}</span><span class="meta">{escape(metric)}</span>'
            f'<span class="meta">n counts: {escape(row["n_counts"])}</span>')


def cell(label, content, kind=""):
    """A table cell. The n cell holds a tip mark that only the mobile layout shows (it has no header row)."""
    kind = f' class="{kind}"' if kind else ""
    title = f' title="{N_TIP}"' if label == "n" else ""
    if label == "n":
        content += tip(N_TIP).replace('class="info"', 'class="info n-tip"')
    return f'<td{kind} data-label="{label}"{title}>{content}</td>'


def size_label(sub):
    """Swarm size or team size, then the experiment."""
    unit = sub["size_unit"] if sub["size"] != 1 else sub["size_unit"][:-1]
    return f'<span class="eval">{sub["size"]} {unit}</span><span class="meta">{escape(sub["group"])}</span>'


def shown_spread(value):
    """The spread of a value. When it is null: the spread note of the card, or "not reported"."""
    return value.get("spread_note", NOT_REPORTED) if value["spread"] is None else value["spread"]


def result_cells(value):
    """Value, n, spread, source and status cells of a sourced or run value."""
    shown = f'<span class="number">{number(value["value"])}</span><span class="meta">{escape(value["unit"])}</span>'
    n = NOT_REPORTED if value["n"] is None else str(value["n"])
    spread = shown_spread(value)
    source = (f'{link(value)}<details class="where"><summary>Location</summary>'
              f'<p>{escape(value["location"])}. Read {escape(value["date_read"])}.</p></details>')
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
    source = (f'<a href="{escape(row["source"]["url"])}">{source_label(row["source"]["url"])}</a>'
              f'<details class="where"><summary>Locator</summary><p>{escape(row["locator"])}</p></details>')
    status = f"verified {escape(row['verified'])}" if row["verified"] else "unverified"
    cells = [cell("Value", f'<span class="number">{number(row["value"])}</span><span class="meta">{escape(row["unit"])}</span>'),
             cell("n", escape(n)), cell("Spread", escape(spread or NOT_REPORTED)), cell("Source", source), cell("Status", status)]
    return f'<tr><th scope="row">{head}</th>{"".join(cells)}</tr>'


KEY_CHECKS = ('<details class="key"><summary>What Checked, Verified and Unverified mean</summary><ul>'
              "<li>Checked: the card records a reading of the source URL on the date shown. Nobody repeated the measurement. "
              "Not checked: the value is copied from a report card.</li>"
              "<li>Verified: two AI labellers matched the row to the paper text. No person checked the rows.</li>"
              "<li>Unverified: there is no such record.</li></ul></details>")


def result_heads(first):
    """The header of a table of catalogue results. The Status tip says what verified means."""
    return heads((first, "Value", "n", "Spread", "Source", "Status"), {"n": N_TIP, "Status": VERIFIED_LINE})


def result_table(card, found, names):
    """The per-model results of the catalogue entries for one card, grouped by entry. names is {entry: name}."""
    rows = results.for_card(card, found)
    if not rows:  # an empty section does not show
        return ""
    intro = "<h2>Catalogue results</h2>"
    verified = sum(bool(row["verified"]) for _, row in rows)
    note_text = results.ALIASES.get(card["id"], (None, None, ""))[2]
    intro += (f'<p class="meta">{len(rows)} result{'' if len(rows) == 1 else 's'} for this model, {verified} verified, {len(rows) - verified} unverified. '
              f"Not card values. "
              f'{escape(note_text)} <a href="data/results.json">All results as JSON</a></p>')
    head = result_heads("Result")
    groups = "".join(
        f'<tbody><tr class="area"><th colspan="6" scope="colgroup">'
        f'<a href="{escape(entry_href(*entry.split("/")))}">{escape(names.get(entry, entry))}</a></th></tr>'
        + "".join(result_row(row) for found_entry, row in rows if found_entry == entry) + "</tbody>"
        for entry in dict.fromkeys(entry for entry, _ in rows))
    return intro + f'<table class="card"><thead><tr>{head}</tr></thead>{groups}</table>'


def earlier_note(card):
    """One line on the card of an earlier model: it is off the frontier list, and why. Empty for a frontier card."""
    note = card.get("archived")
    if not note:
        return ""
    successor = f" Successor: {escape(note['successor'])}." if note.get("successor") else ""
    return (f'<p class="meta earlier">Earlier model, not on the frontier list since {escape(note["date"])}. '
            f'{escape(note["reason"])}{successor} The values below stay as read. '
            f'<a href="earlier-models.html">Earlier models</a></p>')


def card_body(card, suite_v, found=None, names=None, changed=None):
    """The card page. With found (results.load), the per-model results of the catalogue entries follow the card."""
    extra = "" if found is None else result_table(card, found, names or {})
    values = {value["row"]: value for value in card["values"]}
    facts = [("Developer", escape(card["developer"])), ("Release date", fact(card["release_date"])),
             ("Weights", fact(card["weights"])),
             ("Suite", f'{escape(card["suite"]["version"])}, {escape(card["suite"]["date"])}')]
    head = heads(("Eval", "Value", "n", "Spread", "Source", "Status"), {"n": N_TIP})
    groups = "".join(
        f'<tbody><tr class="area"><th colspan="6" scope="colgroup">{escape(area)}</th></tr>'
        + "".join(card_row(row, values[row["id"]]) for row in rows) + "</tbody>"
        for area, rows in areas(suite_v))
    demo = f'<p class="demo">{DEMO_LINE}</p>' if has_placeholder(card) else ""
    return (f'<h1>{escape(card["model"])}</h1>{demo}{earlier_note(card)}'
            f'<dl class="facts">{"".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in facts)}</dl>'
            f'<p class="meta">{coverage_line(card, suite_v)}</p>{card_notes(card, suite_v, changed)}{KEY_CHECKS if any(v["status"] in RESULTS or v["sizes"] for v in card["values"]) else ""}'
            f'<table class="card"><thead><tr>{head}</tr></thead>{groups}</table>{extra}'
            f'<p><a href="grid.html">All models</a> · <a href="cards/{escape(card["id"])}.json">Card as JSON</a></p>')


DIRECTIONS = {"lower": "lower is better", "higher": "higher is better", "neither": "no better direction",
              None: "direction not stated"}
UNIT_UNSTATED = "direction not stated for this measure"


def filled(fields):
    return [field for field in fields if field and field["status"] in RESULTS]


def shown_n(n):
    return f"n {NOT_REPORTED}" if n is None else f"n = {n}"


def spread_kind(spread):
    """What a spread is: the text in brackets at its end, or None."""
    found = re.search(r" \(([^()]*)\)$", spread or "")
    return found[1] if found else None


def differences(fields):
    """The parts of the values of one row that differ, so the row label cannot give them: n, unit, spread."""
    found = filled(fields)
    differ = {key for key in ("n", "unit") if len({field[key] for field in found}) > 1}
    if len({spread_kind(field["spread"]) for field in found if field["spread"] is not None}) > 1:
        differ.add("spread")
    return differ


def row_facts(fields):
    """n and spread of the values of one row, for the row label."""
    found = filled(fields)
    if not found:
        return []
    differ = differences(fields)
    facts = ["n differs, see each value" if "n" in differ else shown_n(found[0]["n"])]
    spreads = [field["spread"] for field in found if field["spread"] is not None]
    kinds = list(dict.fromkeys(kind for kind in map(spread_kind, spreads) if kind))
    if not spreads:
        noted = any("spread_note" in field for field in found)
        facts.append("spread not in the card, see each value" if noted else f"spread {NOT_REPORTED}")
    elif kinds:
        facts.append("spread: " + " or ".join(kinds))
    return facts


def shared_unit(fields):
    """The one unit of the values of a row, or None."""
    units = {field["unit"] for field in filled(fields)}
    return units.pop() if len(units) == 1 else None


def sub_direction(row, unit, row_unit):
    """The direction of a size sub-row in unit. It is that of the eval row when the sub-row has the unit of the row or
    the measure that the suite names for sub-rows. None means not stated."""
    return row["direction"] if unit is not None and unit in (row_unit, row.get("size_metric")) else None


def goodness(fields, direction):
    """For each value of one row: 0 (worst) to 1 (best). None means no shade. No shade when the direction is not
    stated, when the units differ or when the values are all the same."""
    numbers = [field["value"] for field in filled(fields)]
    if direction not in ("lower", "higher") or shared_unit(fields) is None or len(set(numbers)) < 2:
        return [None] * len(fields)
    low, high = min(numbers), max(numbers)

    def good(field):
        if not filled([field]):
            return None
        part = (field["value"] - low) / (high - low)
        return 1 - part if direction == "lower" else part

    return [good(field) for field in fields]


def popup(pop, title, context, items, extra=""):
    """A native popover: it opens by mouse, keyboard or touch, also without JavaScript. All arguments are HTML."""
    items = "".join(f"<div><dt>{key}</dt><dd>{value}</dd></div>" for key, value in items)
    return (f'<div popover id="{pop}" class="pop" role="dialog" aria-label="{title}">'
            f'<p class="pop-title">{title}</p><p class="meta">{context}</p><dl>{items}</dl>'
            f'<p class="pop-foot">{extra}<button type="button" popovertarget="{pop}" popovertargetaction="hide">Close</button></p></div>')


def opener(pop, content, kind):
    return f'<button type="button" class="{kind}" popovertarget="{pop}">{content}</button>'


def empty_cell(reason):
    return f'<td><span class="meta">{reason}</span></td>'


def grid_cell(value, card=None, pop="pop", title="", context="", n_counts="", differ=(), good=None, row=""):
    """One model in one row: the value, the spread under it, and a popover with all of the value.
    value is None for a size that the card does not report. card is the id of the card page of the model, row the
    id of the suite row.
    pop is the id of the popover, title and context (both HTML) head it. differ names what the cell must show."""
    if value is None:
        return empty_cell(NO_SIZE)
    if value["status"] == "placeholder":
        if card and value["note"]:
            anchor = f"#row-{escape(row)}" if row else ""
            page = f'<a href="card-{escape(card)}.html{anchor}">Card page</a>'
            return (f'<td class="placeholder">{opener(pop, "placeholder", "val")}'
                    f'{popup(pop, title, context, [("Note", escape(value["note"]))], page)}</td>')
        return '<td class="placeholder">placeholder</td>'
    anchor = f"#row-{escape(row)}" if row else ""
    page = f'<a href="card-{escape(card)}.html{anchor}">Card page</a>' if card else ""
    note_item = [("Note", escape(value["note"]))] if value["note"] else []
    if value["status"] == "none":
        reason = BY_SIZE if value.get("sizes") else NO_VALUE
        if not (card and value["note"]):
            return empty_cell(reason)
        shown = f'<span class="meta">{reason}</span>'
        return f'<td>{opener(pop, shown, "val")}{popup(pop, title, context, note_item, page)}</td>'
    spread = value["spread"]
    under = ""
    if spread is not None:
        under = f'<span class="meta">{escape(spread if "spread" in differ else spread.split(" (")[0])}</span>'
    if "n" in differ:
        under += f'<span class="meta">{shown_n(value["n"])}</span>'
    if "unit" in differ:
        under += f'<span class="meta">{escape(value["unit"])}</span>'
    if value["status"] == "run":
        under += '<span class="meta">run</span>'
    state = value["status"]
    if value["checked"] == "dataset":
        under += '<span class="meta">not checked at the source</span>'
        state += ", copied from the report card, not checked at the source"
    shade = ""
    if good is not None:
        best = " best" if good == 1 else ""
        shade = f' class="shade{best}" style="--good:{good:.3f}"'
        if best:
            under += '<span class="visually-hidden">best value</span>'
    items = [("Value", f'{number(value["value"])} {escape(value["unit"])}'),
             (f"n{tip(N_TIP)}", NOT_REPORTED if value["n"] is None else str(value["n"])),
             *([("n counts", escape(n_counts))] if n_counts else []),
             ("Spread", escape(shown_spread(value))),
             ("Source", link(value)), ("Location", escape(value["location"])), ("Read", escape(value["date_read"])),
             ("Status", state), *note_item]
    shown = f'<span class="number">{number(value["value"])}</span>{under}'
    return f'<td{shade}>{opener(pop, shown, "val")}{popup(pop, title, context, items, page)}</td>'


def eval_label(row, fields, category, pop, extra="", entries=()):
    """Eval name, what the eval does, n, unit, direction, category and entry page of one grid row. The name opens what
    the row measures and the source. entries holds the "<catalog>/<id>" of the entry pages that the build writes: a row
    without such a page has no entry link."""
    unit = shared_unit(fields)
    measure = unit or ("unit differs, see each value" if filled(fields) else row["metric"] or "metric not chosen")
    facts = " · ".join(escape(fact) for fact in [*row_facts(fields), measure, DIRECTIONS[row["direction"]]])
    test = escape(row.get("test", ""))
    items = [*([("Test", test)] if test else []),
             ("Metric", escape(row["metric"] or "not chosen")), ("Direction", DIRECTIONS[row["direction"]])]
    if row.get("size_metric"):
        items.append(("Team-size sub-rows", escape(row["size_metric"])))
    source = row["source"]
    if source:
        items.append(("Eval", f'<a href="{escape(source["url"])}">{escape(source["name"])}</a>'))
    if row.get("note"):
        items.append(("Note", escape(row["note"])))
    detail = f'<span class="meta">n counts: {escape(row["n_counts"])}</span>'
    does = f'<span class="meta does">{test}</span>' if test else ""
    about = ""
    if row.get("entry") in entries:
        about = (f'<a class="about" href="{escape(entry_href(*row["entry"].split("/")))}">About this eval'
                 f'<span class="visually-hidden">: {escape(row["eval"])}, {escape(row["metric"] or "")}</span></a>')
    return (f'<th scope="row">{opener(pop, escape(row["eval"]), "name")}{does}<span class="meta">{facts}</span>'
            f'<span class="cat">{escape(category)}</span>{extra}{about}'
            f'{popup(pop, escape(row["eval"]), escape(category), items, detail)}</th>')


def size_head(row, sub, fields, row_unit):
    """Label of a sub-row: size, experiment, n and spread, and the measure when it is not that of the eval row."""
    facts = row_facts(fields)
    unit = shared_unit(fields)
    if unit is None:
        facts.append("unit differs, see each value")
    elif unit != row_unit:
        facts += [unit, UNIT_UNSTATED if sub_direction(row, unit, row_unit) is None else DIRECTIONS[row["direction"]]]
    return (f'<th scope="row"><span class="parent meta">{escape(row["eval"])}</span>{size_label(sub)}'
            f'<span class="meta">{" · ".join(escape(fact) for fact in facts)}</span></th>')


def grid_line(row, category, values, cards, number_pop, entries=(), chart=None):
    """One eval row and its sub-rows: one for each experiment and size that any card has.
    Each row is shaded on its own, so it compares the models at one size."""
    found = [v[row["id"]] for v in values]
    unit = shared_unit(found)

    def cells(fields, direction, size=""):
        differ = differences(fields)
        return "".join(
            grid_cell(value, card=card["id"], pop=number_pop(), title=escape(card["model"]),
                      context=escape(row["eval"]) + size, n_counts=row["n_counts"], differ=differ, good=good,
                      row=row["id"])
            for value, card, good in zip(fields, cards, goodness(fields, direction)))

    blank = ""
    if all(value["status"] == "none" and not value["sizes"] for value in found):
        blank = '<span class="meta">No published value for any model here.</span>'
    if chart:
        blank += f'<a class="meta" href="{escape(chart)}">Chart by size</a>'
    name = escape(row["eval"])
    out = [f'<tr data-cat="{category[0]}" data-name="{name}">{eval_label(row, found, category[1], number_pop(), blank, entries)}'
           f'{cells(found, row["direction"])}</tr>']
    by_model = [{(sub["group"], sub["size"]): sub for sub in value["sizes"]} for value in found]
    groups = list(dict.fromkeys(group for by_key in by_model for group, _ in by_key))
    keys = sorted({key for by_key in by_model for key in by_key}, key=lambda key: (groups.index(key[0]), key[1]))
    for key in keys:
        subs = [by_key.get(key) for by_key in by_model]
        sub = next(filter(None, subs))
        # A sub-row with a measure that the suite does not name has no stated direction, so it has no shade.
        direction = sub_direction(row, shared_unit(subs), unit)
        size = f' · {sub["size"]} {escape(sub["size_unit"])} · {escape(sub["group"])}'
        out.append(f'<tr class="size" data-cat="{category[0]}" data-name="{name}">{size_head(row, sub, subs, unit)}'
                   f'{cells(subs, direction, size)}</tr>')
    return "".join(out)


def has_value(field):
    """True when the card has a sourced or run value for the eval, or for a team size or swarm size of it."""
    return field["status"] in RESULTS or any(sub["status"] in RESULTS for sub in field["sizes"])


COUNT_RULE = ("An eval counts when the card has a sourced or run value for it, or for one of its team sizes or swarm sizes. "
              "A placeholder does not count. The count is not a score.")


def tally_cell(card, area, have, lack, pop):
    """One model in one category: how many evals of the category have a value. No average, no composite."""
    total = len(have) + len(lack)
    items = [(f"Evals with a value ({len(have)})", escape("; ".join(have)) or "none"),
             (f"Evals without ({len(lack)})", escape("; ".join(lack)) or "none"), ("Counted", COUNT_RULE)]
    page = f'<a href="card-{escape(card["id"])}.html">Card page</a>'
    shown = f'<span class="tally">{len(have)} of {total}</span><span class="meta">evals with a value</span>'
    return f'<td>{opener(pop, shown, "val")}{popup(pop, escape(card["model"]), escape(area), items, page)}</td>'


def category_rows(groups, cards, values, number_pop):
    """One row for each category: the count of its evals that have a value, for each model. Hidden until the reader
    presses Categories, so a page without JavaScript shows the evals only."""
    out = []
    for key, (area, rows) in enumerate(groups):
        cells = ""
        for card, by_row in zip(cards, values):
            have = [row["eval"] for row in rows if has_value(by_row[row["id"]])]
            lack = [row["eval"] for row in rows if not has_value(by_row[row["id"]])]
            cells += tally_cell(card, area, have, lack, number_pop())
        out.append(f'<tr class="catrow" data-cat="{key}" data-name="{escape(area)}" hidden>'
                   f'<th scope="row"><span class="cat">{escape(area)}</span><span class="meta">{len(rows)} eval{"" if len(rows) == 1 else "s"}</span></th>{cells}</tr>')
    return "".join(out)


# Each control has a tip (data-tip). grid.js shows it on hover and focus, and changes the tip of a control that has two states.
TOOLS = ('<div class="tools" hidden>'
         '<label>Search <input type="search" data-act="search" placeholder="Name" autocomplete="off" spellcheck="false" '
         'data-tip="Show only the evals whose name has these words"></label>'
         '<label>Category <select data-act="category" data-tip="Show the evals of one category"><option value="">All categories</option>{}</select></label>'
         '<label>Developer <select data-act="dev" data-tip="Show only the models of one developer"><option value="">All developers</option>{}</select></label>'
         '<label>Model <select data-act="pick" data-tip="Choose the model to show when the models are collapsed, and to mark when they are all shown">{}</select></label>'
         '<button type="button" data-act="cats" aria-pressed="false" data-tip="Show one row for each category in place of the evals" '
         'data-tip-on="Show the evals again">Categories</button>'
         '<button type="button" data-act="flip" aria-pressed="false" data-tip="Swap the rows and the columns">Transpose</button>'
         '<button type="button" data-act="full" data-tip="Fill the window with the table" data-tip-on="Back to the page (Esc)">Full screen</button>'
         '<span class="found" role="status"></span></div>')
KEY = ("Stronger shade is better within a row; bold is best. No shade: direction not stated, or all values equal.")


def grid_body(cards, suite_v, entries=(), charts=None, exported=None):
    if not cards:
        return "<h1>Model cards</h1><p>No model cards.</p>"
    head = "".join(f'<th scope="col" data-dev="{escape(c["developer"])}"><a href="card-{escape(c["id"])}.html">{escape(c["model"])}</a></th>'
                   for c in cards)
    values = [{value["row"]: value for value in card["values"]} for card in cards]
    pops = itertools.count()
    groups = areas(suite_v)
    rows = "".join(grid_line(row, (key, area), values, cards, lambda: f"pop-{next(pops)}", entries,
                             (charts or {}).get(row["id"]))
                   for key, (area, found) in enumerate(groups) for row in found)
    rows += category_rows(groups, cards, values, lambda: f"pop-{next(pops)}")
    options = "".join(f'<option value="{key}">{escape(area)}</option>' for key, (area, _) in enumerate(groups))
    models = "".join(f'<option value="{i}">{escape(c["model"])}</option>' for i, c in enumerate(cards))
    devs = "".join(f'<option value="{escape(d)}">{escape(d)}</option>' for d in sorted({c["developer"] for c in cards}))
    earlier = (exported or len(cards)) - len(cards)
    export = f' ({len(cards) + earlier} models, with {earlier} earlier)' if earlier else ""
    cover = "".join(f"<td>{' / '.join(map(str, coverage(c, suite_v)))}</td>" for c in cards)
    demo = f'<p class="demo">{DEMO_LINE}</p>' if any(map(has_placeholder, cards)) else ""
    return (f"<h1>Model cards</h1>{demo}"
            f'<p class="meta">Suite {escape(suite_v["version"])}, {escape(suite_v["date"])} · {len(cards)} models · {value_counts(cards)} · '
            f'Export: <a href="card-values.csv" download>CSV</a> · <a href="card-values.json" download>JSON</a>{export} · '
            f'<a href="earlier-models.html">Earlier models</a></p>'
            f'<div class="frame">{TOOLS.format(options, devs, models)}<p class="meta">{KEY}</p>'
            f'<div class="scroll" tabindex="0" role="region" aria-label="Model grid"><table class="grid">'
            f'<thead><tr><th scope="col"><span class="corner">Eval</span></th>{head}</tr></thead><tbody>{rows}</tbody>'
            f'<tfoot><tr><th scope="row">Areas: sourced / placeholder / no data</th>{cover}</tr></tfoot></table></div></div>')


def document(title, body, header, footer, description, script=""):
    script = f'\n  <script defer src="{script}"></script>' if script else ""
    return f"""<!doctype html>
<html lang="en-AU">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
  <meta name="robots" content="noindex">
  <title>{escape(title)} · MultiAgentBay</title>
  <meta name="description" content="{escape(description)}">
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


def earlier_body(earlier, removed, suite_v):
    """The page of earlier models: archived cards (data and page kept) and removed cards (redirect only)."""
    def kept(card):
        note = card["archived"]
        shown = sum(1 for v in card["values"] if v["status"] in RESULTS or v.get("sizes"))
        successor = escape(note["successor"]) if note.get("successor") else "none"
        return (f'<tr><th scope="row"><a href="card-{escape(card["id"])}.html">{escape(card["model"])}</a></th>'
                f'<td data-label="Developer">{escape(card["developer"])}</td>'
                f'<td data-label="Evals with a value">{shown} of {len(suite_v["rows"])}</td>'
                f'<td data-label="Successor">{successor}</td><td data-label="Archived">{escape(note["date"])}</td>'
                f'<td data-label="Reason">{escape(note["reason"])}</td></tr>')

    def gone(item):
        return (f'<tr><th scope="row">{escape(item["model"])}</th>'
                f'<td data-label="Release date">{escape(item["release_date"]["value"] or "unknown")}</td>'
                f'<td data-label="Weights">{escape(item["weights"]["value"] or "unknown")}</td>'
                f'<td data-label="Removed">{escape(item["date"])}</td><td data-label="Reason">{escape(item["reason"])}</td></tr>')
    kept_table = (f'<table class="card"><thead><tr>{heads(("Model", "Developer", "Evals with a value", "Successor", "Archived", "Reason"))}'
                  f'</tr></thead><tbody>{"".join(map(kept, earlier))}</tbody></table>') if earlier else "<p>None.</p>"
    gone_table = (f'<table class="card"><thead><tr>{heads(("Model", "Release date", "Weights", "Removed", "Reason"))}</tr></thead>'
                  f'<tbody>{"".join(map(gone, removed))}</tbody></table>') if removed else "<p>None.</p>"
    return ("<h1>Earlier models</h1>"
            '<p class="meta">These models are not on the frontier list. The rule is in the spec, section 4d. '
            '<a href="grid.html">Frontier model cards</a></p>'
            "<h2>Archived: card page and data kept</h2>" + kept_table +
            "<h2>Removed: no published value</h2><p class=\"meta\">The page of each removed card redirects here. A card returns when a published value exists.</p>" + gone_table)


def redirect_page(item):
    """A page at the old address of a removed card. It sends the reader to earlier-models.html."""
    return f"""<!doctype html>
<html lang="en-AU">
<head>
  <meta charset="utf-8">
  <meta name="robots" content="noindex">
  <meta http-equiv="refresh" content="0; url=earlier-models.html">
  <link rel="canonical" href="{brand.SITE}earlier-models.html">
  <title>{escape(item["model"])} · MultiAgentBay</title>
  <meta name="description" content="The card of {escape(item["model"])} is removed.">
</head>
<body>
<p>The card of {escape(item["model"])} is removed. See <a href="earlier-models.html">Earlier models</a>.</p>
</body>
</html>
"""


def write(out, header, footer, suite_v, cards, found=None, names=None, charts=None, removed=(), changed=None):
    """cards holds every card. The grid shows the frontier cards. Each card, archived or not, keeps its page."""
    for name in ("cards.css", "grid.js"):
        shutil.copy(ROOT / name, out / name)
    shown = [card for card in cards if "archived" not in card]
    (out / "grid.html").write_text(document("Model cards", grid_body(shown, suite_v, names or (), charts, len(cards)), header, footer,
                                            "Frontier models against multi-agent evals, with sourced values.", "grid.js"))
    (out / "earlier-models.html").write_text(document(
        "Earlier models", earlier_body([c for c in cards if "archived" in c], list(removed), suite_v), header, footer,
        "Model cards of earlier models that are not on the frontier list."))
    for card in cards:
        (out / f"card-{card['id']}.html").write_text(document(card["model"], card_body(card, suite_v, found, names, (changed or {}).get(card["id"])), header, footer,
                                                          f'Model card of {card["model"]} by {card["developer"]}: multi-agent eval results.'))
    for item in removed:
        (out / f"card-{item['id']}.html").write_text(redirect_page(item))
