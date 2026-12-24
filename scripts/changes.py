"""The change log of the model card values: changes.html and the Atom feed changes.atom, built from git history.

A value is a release date, the weights, an eval value or a swarm or team size sub-row with status sourced or run.
A change of value, unit, n or spread is a value change. A change of note, source, location, read date, check state,
experiment name of a sub-row or of the text in brackets after a spread is not.

The build reads the first-parent history of cards/, so it needs the full history. One commit gives one feed entry.
It reads commits only: an edit that is not committed is not in the log.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from html import escape
from itertools import groupby
from pathlib import Path

import brand
import suite
from card_pages import RESULTS, number
from cards import _url
from entries import ROOT

FACTS = {"release_date": "Release date", "weights": "Weights"}
REPO = "https://github.com/one-2/multiagentbay"
PAGE, FEED = brand.SITE + "changes.html", brand.SITE + "changes.atom"
KINDS = ("added", "changed", "removed")
# Characters that XML 1.0 does not allow, also as character references.
NOT_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


class HistoryError(RuntimeError):
    """The git history cannot give a change log. The build stops, so it does not publish an empty log."""


def git(root, *args, data=None):
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    run = subprocess.run(["git", "-C", str(root), *args], input=data, capture_output=True, env=env)
    if run.returncode:
        raise HistoryError(f"git {args[0]} failed: {run.stderr.decode(errors='replace').strip()}")
    return run.stdout


def blobs(root, names):
    """{object name: bytes} for the git blobs in names, with one git process."""
    out, found, at = git(root, "cat-file", "--batch", data="".join(f"{name}\n" for name in names).encode()), {}, 0
    for name in names:
        end = out.index(b"\n", at)
        size = int(out[at:end].split()[2])
        found[name] = out[end + 1:end + 1 + size]
        at = end + size + 2
    return found


def values(card):
    """{(row or fact, experiment, size): field} for each value of one card. Experiment and size are None outside sub-rows."""
    found = {}

    def add(key, field):
        if field.get("status") in RESULTS:
            found[key] = field

    for fact in FACTS:
        add((fact, None, None), card.get(fact) or {})
    for value in card.get("values") or []:
        add((value["row"], None, None), value)
        for sub in value.get("sizes") or []:  # the first cards have no sizes
            add((value["row"], sub["group"], sub["size"]), sub)
    return found


def measured(field):
    """The parts of a field that make it a different value."""
    spread = field.get("spread")
    if isinstance(spread, str):
        spread = spread.split(" (")[0]  # the text in brackets says what the spread is
    return field.get("value"), field.get("unit"), field.get("n"), spread


def compare(old, new):
    """[(key, old field or None, new field or None)] for the values that differ."""
    keys = list(new) + [key for key in old if key not in new]
    found = [(key, old.get(key), new.get(key)) for key in keys
             if key not in old or key not in new or measured(old[key]) != measured(new[key])]
    # A sub-row that only moves to a new experiment name is a wording change, not a removal and an addition.
    gone, renamed = {}, set()
    for key, before, after in found:
        if after is None and key[1] is not None:
            gone.setdefault((key[0], key[2], measured(before)), []).append(key)
    for key, before, after in found:
        if before is None and key[1] is not None and gone.get((key[0], key[2], measured(after))):
            renamed |= {key, gone[(key[0], key[2], measured(after))].pop()}
    return [change for change in found if change[0] not in renamed]


def history(root):
    """The commits that change card values, newest first: {"hash", "time", "changes"}. None if root is not a git checkout."""
    root = Path(root)
    if not (root / ".git").exists():
        return None
    if git(root, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise HistoryError("The change log needs the full git history, and this clone is shallow. Run: git fetch --unshallow")
    log = git(root, "log", "--first-parent", "--diff-merges=first-parent", "--reverse", "--raw", "--no-abbrev",
              "--no-renames", "--no-show-signature", "--format=%x01%H %ct", "--", "cards").decode(errors="replace")
    commits = []
    for chunk in log.split("\x01")[1:]:
        head, *lines = chunk.strip().split("\n")
        files = []
        for line in lines:
            meta, _, path = line.partition("\t")
            if re.fullmatch(r"cards/[^/]+\.json", path):
                files.append((path, meta.split()[3]))
        commits.append((*head.split(), files))
    content = blobs(root, sorted({blob for *_, files in commits for _, blob in files if blob.strip("0")}))
    state, models, out = {}, {}, []
    for commit, time, files in commits:
        changes = []
        for path, blob in files:
            new = {}
            if blob.strip("0"):  # all zeros: the commit deletes the file
                try:
                    card = json.loads(content[blob])
                    new = values(card)
                    models[path] = (str(card["id"]), str(card["model"]))
                except (ValueError, KeyError, TypeError, AttributeError) as error:
                    # The next good version of the card is compared with the last good one.
                    print(f"Change log: skipped {path} at {commit[:7]}, not a card: {error!r}", file=sys.stderr)
                    continue
            for (row, group, size), before, after in compare(state.get(path, {}), new):
                card_id, model = models[path]
                changes.append({"card": card_id, "model": model, "row": row, "group": group, "size": size,
                                "old": before, "new": after})
            state[path] = new
        if changes:
            out.append({"hash": commit, "time": datetime.fromtimestamp(int(time), timezone.utc), "changes": changes})
    return sorted(reversed(out), key=lambda commit: commit["time"], reverse=True)


def last_changed(root):
    """{card id: date (UTC) of the newest commit that changes cards/<id>.json}, from the same history as the change log.
    {} if root is not a git checkout or the clone is shallow: a shallow clone would give a wrong date, so no date shows."""
    root = Path(root)
    if not (root / ".git").exists() or git(root, "rev-parse", "--is-shallow-repository").strip() == b"true":
        return {}
    log = git(root, "log", "--first-parent", "--diff-merges=first-parent", "--name-only", "--no-show-signature",
              "--format=%x01%ct", "--", "cards").decode(errors="replace")
    dates = {}
    for chunk in log.split("\x01")[1:]:
        time, *paths = chunk.split()
        for path in paths:
            found = re.fullmatch(r"cards/([^/]+)\.json", path)
            if found and found[1] not in dates:
                dates[found[1]] = datetime.fromtimestamp(int(time), timezone.utc).strftime("%Y-%m-%d")
    return dates


def kind(change):
    return "added" if change["old"] is None else "removed" if change["new"] is None else "changed"


def summary(changes):
    """ "3 added, 1 changed" """
    counts = {name: sum(kind(c) == name for c in changes) for name in KINDS}
    return ", ".join(f"{counts[name]} {name}" for name in KINDS if counts[name])


def plain(value):
    return number(value) if type(value) in (int, float) else str(value)


def details(field):
    """[value and unit, n, spread] of a field, as text. Only the parts that the field has."""
    unit = f" {field['unit']}" if field.get("unit") else ""
    return ([plain(field.get("value")) + unit]
            + [f"{key}: {field[key]}" for key in ("n", "spread") if field.get(key) is not None])


def eval_name(change, rows):
    """(name, detail lines) of the eval row or the card fact of a change."""
    if change["row"] in FACTS:
        return FACTS[change["row"]], []
    row = rows.get(change["row"])
    metric = suite.metric(row, change["group"] is not None) if row else None
    name, lines = row["eval"] if row else change["row"], [metric] if metric else []
    if change["group"] is not None:
        sub = {"size": change["size"], "size_unit": (change["new"] or change["old"]).get("size_unit") or "agents"}
        unit = sub["size_unit"] if sub["size"] != 1 else sub["size_unit"][:-1]
        lines = lines + [f"{sub['size']} {unit}, {change['group']}"]
    return name, lines


def source(change):
    """The source URL of the new value, or of the old value for a removal. None if it is not an HTTPS URL."""
    url = (change["new"] or change["old"]).get("source")
    return url if _url(url) else None


def model_href(change, rows, current):
    """The card page of a change, at its eval row. None if the card is gone."""
    if change["card"] not in current:
        return None
    anchor = f"#row-{change['row']}" if change["row"] in rows else ""
    return f"card-{change['card']}.html{anchor}"


def table_row(change, rows, current):
    def cell(label, content):
        return f'<td data-label="{label}"><div>{content}</div></td>'

    def value(field):
        if field is None:
            return '<span>no value</span>'
        first, *rest = details(field)
        return escape(first) + "".join(f"<span>{escape(line)}</span>" for line in rest)

    href = model_href(change, rows, current)
    model = escape(change["model"])
    model = f'<a href="{escape(href)}">{model}</a>' if href else model
    name, lines = eval_name(change, rows)
    url = source(change)
    link = f'<a href="{escape(url)}">source</a>' if url else "<span>no link</span>"
    return (f'<tr><th scope="row">{model}</th>'
            + cell("Eval", escape(name) + "".join(f"<span>{escape(line)}</span>" for line in lines))
            + cell("Change", kind(change)) + cell("Old value", value(change["old"]))
            + cell("New value", value(change["new"])) + cell("Source", link) + "</tr>")


def body(commits, rows, current):
    head = ('<h1>Change log</h1>'
            '<p>Model card values that were added, changed or removed, newest first. Dates are commit dates in UTC. '
            'A change of value, unit, n or spread is listed. A change to only a note or to source wording is not. '
            'The source of a removed value is its old source.</p>'
            '<p><a href="changes.atom">Atom feed</a></p>')
    if commits is None:
        return head + "<p>This build has no git history, so it has no change log.</p>"
    if not commits:
        return head + "<p>No card value changes in the history.</p>"
    names = "".join(f'<th scope="col">{name}</th>' for name in ("Model", "Eval", "Change", "Old value", "New value", "Source"))
    out = [head]
    for date, group in groupby(commits, lambda commit: commit["time"].date().isoformat()):
        out.append(f"<h2>{date}</h2>")
        for commit in group:
            out.append(f'<section id="c-{commit["hash"]}"><h3>{summary(commit["changes"])} · '
                       f'<a href="{REPO}/commit/{commit["hash"]}">commit {commit["hash"][:7]}</a></h3>'
                       f'<table class="changes"><thead><tr>{names}</tr></thead><tbody>'
                       + "".join(table_row(change, rows, current) for change in commit["changes"])
                       + "</tbody></table></section>")
    return "".join(out)


def item(change, rows, current):
    """One line of a feed entry, as HTML with absolute links."""
    name, lines = eval_name(change, rows)
    old, new = ("no value" if field is None else ", ".join(details(field)) for field in (change["old"], change["new"]))
    href = model_href(change, rows, current)
    model = escape(change["model"])
    model = f'<a href="{escape(brand.SITE + href)}">{model}</a>' if href else model
    url = source(change)
    link = f' <a href="{escape(url)}">source</a>' if url else ""
    return (f'<li>{model}, {escape(", ".join([name, *lines]))}: {kind(change)}. '
            f"Old: {escape(old)}. New: {escape(new)}.{link}</li>")


def xml(text):
    return escape(NOT_XML.sub("", text))


def stamp(time):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ")


def feed(commits, rows, current):
    """The Atom feed: one entry for each commit."""
    entries = []
    for commit in commits or []:
        title = f"{commit['time'].date().isoformat()} card values: {summary(commit['changes'])}"
        link = f"{PAGE}#c-{commit['hash']}"
        content = "<ul>" + "".join(item(change, rows, current) for change in commit["changes"]) + "</ul>"
        entries.append(f"<entry><title>{xml(title)}</title><id>{link}</id><link rel=\"alternate\" href=\"{link}\"/>"
                       f"<updated>{stamp(commit['time'])}</updated><content type=\"html\">{xml(content)}</content></entry>\n")
    updated = stamp(commits[0]["time"]) if commits else "1970-01-01T00:00:00Z"
    return ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">\n'
            f"<title>MultiAgentBay card value changes</title><id>{FEED}</id><updated>{updated}</updated>\n"
            f'<author><name>MultiAgentBay</name></author><link rel="self" type="application/atom+xml" href="{FEED}"/>'
            f'<link rel="alternate" type="text/html" href="{PAGE}"/>\n' + "".join(entries) + "</feed>\n")


def write(out, header, footer, root, suite_v, cards):
    """Write out/changes.html and out/changes.atom. Raise HistoryError if the log of this repository would be empty."""
    commits = history(root)
    if commits is None:
        if Path(root).resolve() == ROOT:
            raise HistoryError(f"The change log needs a git checkout, and {ROOT} has no .git")
    elif not commits and any(values(card) for card in cards):
        raise HistoryError("The cards hold values, but the git history of cards/ gives no change. Commit the cards.")
    rows = {row["id"]: row for row in suite_v["rows"]}
    current = {card["id"] for card in cards}
    page = (ROOT / "changes.html").read_text().replace("<!--HEADER-->", header).replace("<!--FOOTER-->", footer)
    (out / "changes.html").write_text(page.replace("<!--CHANGES-->", body(commits, rows, current)), encoding="utf-8")
    (out / "changes.atom").write_text(feed(commits, rows, current), encoding="utf-8")
