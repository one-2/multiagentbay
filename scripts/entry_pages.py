"""Build one page for each catalogue entry: entry-<catalog>-<id>.html. See docs/SPEC.md section 4a.

The content follows the full view of GlassBay entry.html (catalogs.js). The build writes static HTML, as for the card pages.
The entries are already validated by entries.py. All entry text is escaped. A field with no value is not shown,
except licence and check date. The results table holds every per-model result row of the entry.
"""
from html import escape
from urllib.parse import urlsplit

import card_pages
import metrics
import published
import results
from entries import SPEC, entry_href

# The rows of an entry are named after what one row is, as in GlassBay.
ROWS_NAME = {"evals": "Prompts", "incidents": "Records"}
# Who checked: GlassBay about.html and catalogs.js at 3775ae3e. An entry with no check date gets no line.
CHECK_LINE = "The check date is the date an AI agent compared the entry with its source. No person reviewed the entry."
# Before the CHECK_LINE of an entry with drafted_by local-model (issue 65).
DRAFT_LINE = "A local AI model screened the source and wrote a first draft, which an AI agent edited."
LABELS = {"hf_id": "Hugging Face ID", "hf_benchmark": "Hugging Face benchmark", "run_source": "Run details source",
          "organisation": "Institution", "published": "Release date"}
# The platform fields of issue 74, in page order. Each row of the block carries its source link.
PLATFORM = (("built_on", "Built on"), ("execution", "Execution"), ("system_type", "System type"),
            ("validated_on", "Validated on"), ("max_system_size", "Largest system"), ("cost", "Cost"))


def label(key):
    return LABELS.get(key) or key.replace("_", " ").capitalize()


def shown(value):
    """A field value as escaped text. A list is joined, an object gives "key: value" parts."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, list):
        return ("; " if any(isinstance(v, dict) for v in value) else ", ").join(map(shown, value))
    if isinstance(value, dict):
        return ", ".join(f"{escape(label(k).lower())}: {shown(v)}" for k, v in value.items() if v is not None)
    return escape(str(value))


def anchor(url, text):
    return f'<a href="{escape(url)}">{escape(text)}</a>'


def source_link(url):
    return anchor(url, urlsplit(url).hostname or url)


def platform_value(key, value):
    """One platform field as escaped HTML: the value, its note and its source link."""
    if key == "built_on":
        parts = []
        for item in value:
            ref = item.get("entry_id")
            name = anchor(entry_href(*ref.split("/")), item["name"]) if ref else escape(item["name"])
            parts.append(f'{name} ({source_link(item["source"])})')
        return "; ".join(parts)
    if key == "max_system_size":
        main = f'{value["agents"]:,} agents'
        if "llm_to_agent" in value:
            main += f', LLM to agent ratio {value["llm_to_agent"]}'
        main = escape(main)
    elif key == "cost":
        main = escape(value["text"])
        if "usd_per_run" in value:
            main += escape(f' (USD {value["usd_per_run"]:g} per run)')
    else:
        main = escape(", ".join(v.replace("-", " ") for v in value["values"]))
    note = f' <span class="meta">{escape(value["note"])}</span>' if value.get("note") else ""
    return f'{main}{note} ({source_link(value["source"])})'


def platform_block(entry):
    """The Platform facts block, or nothing when the entry sets none of the platform fields."""
    rows = "".join(f"<div><dt>{name}</dt><dd>{platform_value(key, entry[key])}</dd></div>"
                   for key, name in PLATFORM if key in entry)
    return f'<h2>Platform facts</h2><dl class="fields">{rows}</dl>' if rows else ""


COMPACT = 5  # a group of more than this many related entries with the same reason folds into one details element


def counts_block(entry):
    """Repository stars and paper citations, each with its source link and date read. A link with no value says so. Nothing for an entry with neither link."""
    got, rows = entry.get("metrics") or {}, []
    repo, paper = metrics.repo_of(entry), metrics.paper_of(entry)
    for key, label, name, url, text in (
            ("stars", "Repository stars", repo, f"https://github.com/{repo}", "no value read"),
            ("citations", "Paper citations", paper, f"https://www.semanticscholar.org/arxiv/{paper}", "no value read")):
        if not name:
            continue
        value = got.get(key)
        if value:
            shared = (f'; this {"repository holds" if key == "stars" else "paper is the source of"} {value["shared_by"]} entries'
                      if value["shared_by"] > 1 else "")
            if value.get("folder"):
                shared = "; whole repository; this entry is a folder in it" + shared
            body = (f'{value["value"]:,} <span class="meta">({escape(metrics.SHORT[value["source"]])}, read {escape(value["read"])}{shared}; '
                    f'{anchor(url, name)})</span>')
        else:
            body = f'<span class="meta">{text} ({anchor(url, name)})</span>'
        rows.append(f"<div><dt>{label}</dt><dd>{body}</dd></div>")
    if not rows:
        return ""
    return ('<h2>Stars and citations</h2><dl class="fields">' + "".join(rows) + "</dl>"
            '<p class="meta">Stars belong to the code repository, not to this entry alone. Citations belong to the paper.</p>')


def related_block(refs, names):
    """Links to the entries that share the code repository, framework or harness. refs is [(ref, [reason])]. Reasons come from recorded fields."""
    if not refs:
        return ""
    groups = {}
    for ref, reasons in refs:
        groups.setdefault(tuple(reasons), []).append(ref)
    single = "".join(f'<li>{anchor(metrics.href(ref), names[ref])} <span class="meta">({escape("; ".join(reasons))})</span></li>'
                     for ref, reasons in refs if len(groups[tuple(reasons)]) <= COMPACT)
    folded = "".join(
        f'<details class="related-group"><summary>{len(members)} entries: {escape("; ".join(reasons))}</summary><ul class="related">'
        + "".join(f'<li>{anchor(metrics.href(ref), names[ref])}</li>' for ref in members) + '</ul></details>'
        for reasons, members in groups.items() if len(members) > COMPACT)
    return (f'<h2>Related entries</h2><p class="meta">Entries that record the same code repository, framework or harness. '
            f'The links come from the GitHub links, built on and harness fields.</p>'
            + (f'<ul class="related">{single}</ul>' if single else "") + folded)


def facts(entry):
    """[(name, HTML)] for every field of the entry that the page does not show elsewhere."""
    catalog, details = entry["catalog"], entry["details"]
    spec = SPEC["catalogs"][catalog]
    out = [("Entry type", shown(entry["type"])), ("Type", escape(f'{entry["kind"]}: {spec["kinds"][entry["kind"]]}'))]
    group = next((g for g in spec.get("kind_groups") or [] if entry["kind"] in g["kinds"]), None)
    if group:
        mit = f"MIT AI Risk Repository {group['mit']}, " if group.get("mit") else ""
        out.append(("Risk group", escape(mit + group["name"])))
    if entry["params"]:
        out.append(("Parameters", shown(entry["params"])))
    if entry["base_model"]:
        out.append(("Base model", anchor(entry["base_model_url"], entry["base_model"])))
    licence = entry.get("license_name") or entry["license"] or "Unknown"
    link = entry.get("license_link")
    out.append(("Licence", anchor(link, licence) if link and link.startswith("https://") else escape(licence)))
    if link and not link.startswith("https://"):
        out.append(("Licence link", escape(link)))
    for key in [*spec["fields"], *(k for k in details if k not in spec["fields"])]:
        value = details.get(key)
        if value is None:
            continue
        name = ROWS_NAME.get(catalog, "Rows") if key == "rows" else label(key)
        if key == "run_source":  # the quotes and their pages, as the entry has them
            out.append((name, f"<details><summary>Source and quotes</summary><p>{shown(value)}</p></details>"))
        else:
            out.append((name, shown(value)))
    for key in ("subjects", "judge", "swarm"):
        if entry.get(key):
            name = "Tested models" if key == "subjects" and catalog == "evals" else label(key)
            out.append((name, shown(entry[key])))
    for key, value in (entry.get("source") or {}).items():
        if value is not None:
            out.append((label(key), shown(value)))
    if entry.get("new_version"):
        out.append(("New version", anchor(entry_href(catalog, entry["new_version"]), entry["new_version"])))
    out += [("Checked", shown(entry.get("checked") or "no check date")), ("Added", shown(entry["added"])),
            ("Entry ID", shown(entry["id"]))]
    return out


def commands(details):
    """The Inspect commands of an entry, or nothing."""
    lines = []
    if details.get("inspect_commit"):
        lines.append("pip install git+https://github.com/UKGovernmentBEIS/inspect_evals@" + details["inspect_commit"])
    lines += [f"inspect eval {task}" for task in details.get("inspect_tasks", [])]
    if details.get("inspect_repo"):
        lines += [f"git clone {details['inspect_repo']}", f"git checkout {details['inspect_repo_commit']}",
                  f"inspect eval {details['inspect_repo_task']}"]
    if not lines:
        return ""
    return (f'<h2>Inspect commands</h2><pre><code>{escape(chr(10).join(lines))}</code></pre>'
            "<p>Not executed by MultiAgentBay. Read the setup steps of the code first.</p>")


def result_section(rows, cards):
    """The result rows of one entry, grouped by metric. A model that has a card links to it."""
    if not rows:  # an empty section does not show
        return ""
    verified = sum(bool(row["verified"]) for row in rows)
    intro = (f'<h2>Per-model results</h2><p class="meta">{len(rows)} result{'' if len(rows) == 1 else 's'}, {verified} verified, {len(rows) - verified} unverified. '
             f'<a href="data/results.json">All results as JSON</a></p>')
    links = {}
    for card in cards:
        for _, row in results.for_card(card, {"": rows}):
            links[row["model"]["name"], row["source"]["url"]] = (card["id"], results.ALIASES.get(card["id"], (None, None, ""))[2])

    def model(row):
        name = row["model"]["name"]
        card, note_text = links.get((name, row["source"]["url"]), (None, ""))
        linked = f'<a href="card-{escape(card)}.html">{escape(name)}</a>' if card else escape(name)
        return f'<span class="eval">{linked}</span>' + (f'<span class="meta">{escape(note_text)}</span>' if note_text else "")

    head = card_pages.result_heads("Model")
    groups = "".join(
        f'<tbody><tr class="area"><th colspan="6" scope="colgroup">{escape(metric)}</th></tr>'
        + "".join(card_pages.result_row(row, model(row)) for row in rows if row["metric"] == metric) + "</tbody>"
        for metric in dict.fromkeys(row["metric"] for row in rows))
    return intro + f'<table class="card"><thead><tr>{head}</tr></thead>{groups}</table>'


def entry_body(entry, title, rows, cards, near=(), names=None, numbers=()):
    catalog = entry["catalog"]
    tags = " · ".join(escape(t) for t in [entry["kind"], *entry["tags"]])
    links = " ".join(anchor(url, name) for name, url in entry["links"].items())
    text = "".join(f"<h2>{name}</h2><p>{escape(entry[key])}</p>"
                   for key, name in (("setup", "Setup"), ("evidence", "Evidence"), ("limitation", "Limitation")))
    fields = "".join(f"<div><dt>{escape(name)}</dt><dd>{value}</dd></div>" for name, value in facts(entry))
    line = f"{DRAFT_LINE} {CHECK_LINE}" if entry.get("drafted_by") else CHECK_LINE
    check = f'<p class="meta">{line}</p>' if entry.get("checked") else ""
    return (f'<article class="entry-page"><p><a href="{catalog}.html#{entry["id"]}">{escape(title)}</a></p>'
            f'<h1>{escape(entry["name"])}</h1><p class="meta">{tags}</p><p>{escape(entry["behavior"])}</p>'
            f'<p class="links">{links}</p>{text}{commands(entry["details"])}'
            f'{platform_block(entry)}{counts_block(entry)}{related_block(near, names)}<h2>Fields</h2><dl class="fields">{fields}</dl>{check}'
            f'{result_section(rows, cards)}{published.section(numbers, cards)}'
            f'<p><a href="data/{catalog}.json">Catalogue as JSON</a></p></article>')


def short(text, limit=160):
    """text on one line, cut at a word to at most limit characters, for a meta description."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1].rsplit(" ", 1)[0] + "…"


def hidden_body(entry, title):
    """The page of a hidden entry, at the address of its entry page: what we did and what failed. No entry text."""
    h = entry["hidden"]
    failed = "".join(f"<li>{escape(s)}</li>" for s in h["failed"])
    return (f'<article class="entry-page"><p><a href="{entry["catalog"]}.html">{escape(title)}</a></p>'
            f'<h1>{escape(entry["name"])}: hidden</h1>'
            f'<p>We checked the code of this entry and it failed. It is hidden from the site until the code is fixed. '
            f'We did not change the code.</p>'
            f'<h2>What we did</h2><p>{escape(h["ran"])}</p>'
            f'<p class="links">{anchor(entry["links"]["Code"] + "/tree/" + h["commit"], "Code at the commit we checked")}</p>'
            f'<h2>What failed</h2><ul>{failed}</ul>'
            f'<h2>Limits of this report</h2><p>{escape(h["notes"])}</p>'
            f'<p class="meta">Date: {escape(h["date"])}. An AI agent did this check. No person reviewed it.</p></article>')


def write_hidden(out, header, footer, groups):
    for catalog, group in groups.items():
        for entry in group:
            body = hidden_body(entry, SPEC["catalogs"][catalog]["title"])
            (out / entry_href(catalog, entry["id"])).write_text(
                card_pages.document(f'{entry["name"]}: hidden', body, header(catalog), footer,
                                    f'{entry["name"]} is hidden: its code failed our check.'))


def write(out, header, footer, groups, found, cards, near=None, numbers=None):
    """header is a function of the catalogue name, so that the navigation marks the catalogue."""
    near = near or {}
    names = {f"{catalog}/{e['id']}": e["name"] for catalog, group in groups.items() for e in group}
    for catalog, group in groups.items():
        title = SPEC["catalogs"][catalog]["title"]
        for entry in group:
            ref = f"{catalog}/{entry['id']}"
            body = entry_body(entry, title, found.get(ref, []), cards, near.get(ref, ()), names,
                              (numbers or {}).get(ref, ()))
            (out / entry_href(catalog, entry["id"])).write_text(
                card_pages.document(entry["name"], body, header(catalog), footer, short(f'{entry["name"]}: {entry["behavior"]}')))
