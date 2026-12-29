"""Numbers that paper authors published, shown on the entry page of the paper. See docs/SPEC.md section 4h.

catalogs/_published/<catalog>/<id>.json holds the rows of one entry. They are not result rows (results.py): they add no
card value, have no verified mark and do not go into data/results.json.
"""
import json
import re
from html import escape
from pathlib import Path

KEYS = {"model", "variant", "metric", "higher_is_better", "value", "arxiv", "tabular_index", "caption", "row", "col"}
NOTE = "The authors of the paper published these numbers. We did not run them."
DIRECTION = {True: "higher is better", False: "lower is better", None: ""}
CUT = 200  # the parser cuts a caption at this length
# Raw LaTeX. A dollar sign is money only in "($)" and "($K, ...)".
LATEX = re.compile(r"[\\{}~^_`]|\$(?!K?[),])")
SENTENCE = re.compile(r"(?<!e\.g)(?<!i\.e)(?<!\bvs)(?<!\bcf)(?<!\bFig)(?<!\bEq)(?<!\bSec)(?<!\bal)[.!?](?=\s+[A-Z(]|\s*$)")


def locator(caption):
    """The first sentence of a table caption, or a start of it that ends in an ellipsis, or "" if neither is clean.

    Only removes text from the end of the caption. It never rewrites or adds words.
    """
    text = caption.strip()
    end = SENTENCE.search(text)
    # A period at the very end of a cut caption can be a decimal point.
    if end and not (len(caption) >= CUT and end.end() == len(text)):
        text, whole = text[:end.end()], True
    else:
        whole = len(caption) < CUT
    dirty = LATEX.search(text)
    if dirty:
        text, whole = text[:dirty.start()], False
    if whole:
        return text
    text = text[:text.rfind(" ") + 1]  # the last word can be a part of a word
    if text.count("(") > text.count(")"):
        text = text[:text.rfind("(")]
    text = text.rstrip(" ,;:(-")
    return f"{text}…" if len(text.split()) >= 3 else ""


def check_row(row):
    """Raise ValueError if row is not a published row."""
    if not isinstance(row, dict) or set(row) != KEYS:
        raise ValueError(f"A row needs exactly: {sorted(KEYS)}")
    if not all(isinstance(row[k], str) and row[k].strip() for k in ("model", "variant", "metric", "value", "arxiv")):
        raise ValueError("model, variant, metric, value and arxiv must be text")
    if not re.fullmatch(r"\d{4}\.\d{4,5}", row["arxiv"]):
        raise ValueError("arxiv must be an arXiv ID without version")
    if not all(type(row[k]) is int and row[k] >= 0 for k in ("tabular_index", "row", "col")):
        raise ValueError("tabular_index, row and col must be integers that are not negative")
    if not isinstance(row["caption"], str):
        raise ValueError("caption must be text")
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
    for arxiv, index in sorted({(r["arxiv"], r["tabular_index"]) for r in rows}):
        part = [r for r in rows if (r["arxiv"], r["tabular_index"]) == (arxiv, index)]
        clauses = [r["variant"].split("; ") for r in part]
        shared = [c for c in clauses[0] if all(c in other for other in clauses)]
        conditions = {}
        for r, own in zip(part, clauses):
            conditions.setdefault("; ".join(c for c in own if c not in shared), []).append(r)
        out.append(f'<h3><a href="https://arxiv.org/abs/{escape(arxiv)}">arXiv:{escape(arxiv)}</a></h3>')
        caption = locator(part[0]["caption"])
        if caption:
            out.append(f'<p class="meta">Table caption: {escape(caption)}</p>')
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
