"""Numbers that paper authors published, shown on the entry page of the paper. See docs/SPEC.md section 4h.

catalogs/_published/<catalog>/<id>.json holds the rows of one entry. They are not result rows (results.py): they add no
card value, have no verified mark and do not go into data/results.json.
"""
import json
import re
from html import escape
from pathlib import Path

KEYS = {"model", "variant", "metric", "higher_is_better", "value", "arxiv", "table", "row", "col"}
NOTE = "The authors of the paper published these numbers. We did not run them."
DIRECTION = {True: "higher is better", False: "lower is better", None: ""}


def check_row(row):
    """Raise ValueError if row is not a published row."""
    if not isinstance(row, dict) or set(row) != KEYS:
        raise ValueError(f"A row needs exactly: {sorted(KEYS)}")
    if not all(isinstance(row[k], str) and row[k].strip() for k in ("model", "variant", "metric", "value", "arxiv")):
        raise ValueError("model, variant, metric, value and arxiv must be text")
    if not re.fullmatch(r"\d{4}\.\d{4,5}", row["arxiv"]):
        raise ValueError("arxiv must be an arXiv ID without version")
    if type(row["table"]) is not int or row["table"] < 1 or not all(type(row[k]) is int and row[k] >= 0 for k in ("row", "col")):
        raise ValueError("table must be a positive integer; row and col must not be negative")
    if row["higher_is_better"] is not None and type(row["higher_is_better"]) is not bool:
        raise ValueError("higher_is_better must be true, false or null")


def load(root, groups):
    """Return {"<catalog>/<id>": [row, ...]}."""
    found = {}
    for path in sorted((Path(root) / "catalogs/_published").glob("*/*.json")):
        name = f"{path.parent.name}/{path.name}"
        if path.stem not in {entry["id"] for entry in groups.get(path.parent.name, [])}:
            raise ValueError(f"{name}: no entry has this ID")
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(rows, list) or not rows:
                raise ValueError("expected a non-empty list of rows")
            for row in rows:
                check_row(row)
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from None
        found[f"{path.parent.name}/{path.stem}"] = rows
    return found


def section(rows, cards):
    """The section of an entry page: one table for each paper table, grouped by condition. Empty for no rows.

    A condition is a list of clauses joined by "; ". Clauses that all rows of one paper table share show once above it.
    """
    if not rows:
        return ""
    ids = {card["model"]: card["id"] for card in cards}

    def model(name):
        return f'<a href="card-{escape(ids[name])}.html">{escape(name)}</a>' if name in ids else escape(name)

    out = [f'<h2>Numbers from the paper</h2><p class="meta">{NOTE} {len(rows)} number{"" if len(rows) == 1 else "s"}.</p>']
    for arxiv, table in sorted({(r["arxiv"], r["table"]) for r in rows}):
        part = [r for r in rows if (r["arxiv"], r["table"]) == (arxiv, table)]
        clauses = [r["variant"].split("; ") for r in part]
        shared = [c for c in clauses[0] if all(c in other for other in clauses)]
        conditions = {}
        for r, own in zip(part, clauses):
            conditions.setdefault("; ".join(c for c in own if c not in shared), []).append(r)
        out.append(f'<h3><a href="https://arxiv.org/abs/{escape(arxiv)}">arXiv:{escape(arxiv)}</a>, Table {table}</h3>')
        if shared:
            out.append(f'<p class="meta">Condition of all rows: {escape("; ".join(shared))}</p>')
        out.append('<table class="published"><thead><tr><th scope="col">Model</th><th scope="col">Metric</th>'
                   '<th scope="col">Value</th></tr></thead>')
        for condition, members in conditions.items():
            head = f'<tr class="area"><th colspan="3" scope="colgroup">{escape(condition)}</th></tr>' if condition else ""
            body = "".join(
                f'<tr><td>{model(r["model"])}</td><td>{escape(r["metric"])}'
                + (f' <span class="meta">({DIRECTION[r["higher_is_better"]]})</span>' if r["higher_is_better"] is not None else "")
                + f'</td><td class="num">{escape(r["value"])}</td></tr>' for r in members)
            out.append(f"<tbody>{head}{body}</tbody>")
        out.append("</table>")
    return "".join(out)
