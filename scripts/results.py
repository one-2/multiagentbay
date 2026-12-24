"""Per-model results of the catalogue entries, with their verified marks. Copied from GlassBay `staging` (b1f20beb).

catalogs/_results/<catalog>/<id>.json holds the result rows of one entry. The row format and the checks come from
GlassBay scripts/entries.py. catalogs/_verified/results.json holds the records of the rows that two labellers matched to
the paper text (GlassBay scripts/verified.py). Both labellers were AI agents (Claude Opus, low effort) and no person
checked the rows (GlassBay PR 299).

The files are GlassBay files without edits, except three corrections in evals/collaborative-intelligence.json (source
arXiv 2611.02633v2; GlassBay file blob 9ce09ead):
- 54 locators "Table 2, ..." are now "Table 4, ...". Table 2 was the main results table in v1. In v2 it is Table 4.
- 252 rows have the spread_note HALF_NOTE, because the paper prints half of each interval and not its ends.
- 18 "baseline score" rows have a new note. Section 2.3 gives takeover tasks another baseline than the other tasks.
tests/test_results.py removes the three corrections and compares the result with the GlassBay file.
evals/favorbench.json is not a GlassBay file. Its 12 rows come from Table 1 of the source paper (read from the LaTeX source, 2026-12-24).

A record names a row by entry, source URL, locator, model,
metric, setting, value, unit and role. A row whose value changes loses the mark: its record then names no row, and load
fails. A row with no record is unverified. A result row is not a card value: a card value changes only with a source check.
"""
import json
from pathlib import Path

from cards import _date, _number, _text, _url
from entries import ROOT

KEYS = {"model", "dataset", "metric", "value", "unit", "higher_is", "role", "n", "n_unit", "spread", "spread_note",
        "setting", "date", "source", "locator", "notes"}
# A record names one row by these fields.
RECORD = ("entry", "source_url", "locator", "model", "metric", "setting", "value", "unit", "role")
# The spread_note of a row whose source prints "value ± half". The card page then shows the half, not low and high.
HALF_NOTE = "The source prints the value and half of the 95% bootstrap interval. low and high are the value minus and plus that half."
# A source that names a card model differently: {card id: (source URL, name in the source, note on the card page)}.
ALIASES = {"deepseek-v4-1-flash-1017": ("https://arxiv.org/abs/2611.02633", "DeepSeek V4.1 Flash",
                                        "The paper gives no 1017 snapshot; that it is the same model is inferred.")}


def check_row(row):
    """Raise ValueError if row is not a result row."""
    if not isinstance(row, dict) or not row.keys() <= KEYS:
        raise ValueError(f"A result may only use: {sorted(KEYS)}")
    model, dataset, source, spread = (row.get(key) for key in ("model", "dataset", "source", "spread"))
    if not (isinstance(model, dict) and _text(model.get("name"))):
        raise ValueError("model needs a name")
    if not (isinstance(dataset, dict) and _text(dataset.get("task_id"))):
        raise ValueError("dataset needs a task_id")
    if not (isinstance(source, dict) and _url(source.get("url"))):
        raise ValueError("source needs an HTTPS url")
    if not all(_text(row.get(key)) for key in ("metric", "unit", "role", "locator")):
        raise ValueError("metric, unit, role and locator must be text")
    if not _number(row.get("value")):
        raise ValueError("value must be a number")
    n = row.get("n")
    if not (n is None or (type(n) is int and n > 0 and _text(row.get("n_unit")))):
        raise ValueError("n must be a positive integer with an n_unit, or null")
    if any(row.get(key) is not None and not _text(row[key]) for key in ("spread_note", "setting", "notes")):
        raise ValueError("spread_note, setting and notes must be text or null")
    if row.get("higher_is") not in (None, "better", "worse", "neither"):
        raise ValueError("higher_is must be better, worse or neither")
    if row.get("date") is not None and not _date(row["date"]):
        raise ValueError("date must be YYYY-MM-DD or null")
    if spread is not None and not (isinstance(spread, dict) and set(spread) == {"type", "low", "high"} and _text(spread["type"])
                                   and _number(spread["low"]) and _number(spread["high"]) and spread["low"] <= spread["high"]):
        raise ValueError("spread needs type, low and high, with low not above high")


def row_key(entry, row):
    return (entry, row["source"]["url"], row["locator"], row["model"]["name"], row["metric"], row.get("setting") or "",
            row["value"], row["unit"], row["role"])


def _read(path):
    """The JSON list in path."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("Expected a list")
    except ValueError as error:
        raise ValueError(f"{path.name}: {error}") from None
    return data


def _records(path):
    """{row key: date} from the verified file. No file means that no row is verified."""
    dates = {}
    for record in _read(path) if path.is_file() else []:
        if not (isinstance(record, dict) and all(key in record for key in RECORD) and _date(record.get("verified"))
                and _text(record.get("quote"))):
            raise ValueError(f"{path.name}: a record needs {list(RECORD)}, a verified date and the quote")
        key = tuple((record[x] or "") if x == "setting" else record[x] for x in RECORD)
        try:
            duplicate = key in dates
        except TypeError:  # a list or an object where a plain value belongs
            raise ValueError(f"{path.name}: a record field must be text or a number") from None
        if duplicate:
            raise ValueError(f"{path.name}: duplicate record for {record['entry']} / {record['model']}")
        dates[key] = record["verified"]
    return dates


def load(root, groups):
    """Return {"<catalog>/<id>": [row, ...]}. Each row has "verified": the date of its record, or None."""
    folder = Path(root) / "catalogs/_results"
    found = {}
    for path in sorted(folder.glob("*/*.json")):
        catalog = path.parent.name
        if path.stem not in {entry["id"] for entry in groups.get(catalog, [])}:
            raise ValueError(f"{catalog}/{path.name}: no {catalog} entry has this ID")
        rows = _read(path)
        if not rows:
            raise ValueError(f"{catalog}/{path.name}: expected a non-empty list of rows")
        for number, row in enumerate(rows, 1):
            try:
                check_row(row)
            except ValueError as error:
                raise ValueError(f"{catalog}/{path.name}, row {number}: {error}") from None
        found[f"{catalog}/{path.stem}"] = rows
    dates = _records(Path(root) / "catalogs/_verified/results.json")
    orphans = set(dates) - {row_key(entry, row) for entry, rows in found.items() for row in rows}
    if orphans:
        raise ValueError(f"{len(orphans)} verified records name no result row, for example: {sorted(map(str, orphans))[0]}")
    return {entry: [{**row, "verified": dates.get(row_key(entry, row))} for row in rows] for entry, rows in found.items()}


def for_card(card, found):
    """[(entry, row)] for the model of one card, in file order. The model name must match exactly, or by ALIASES."""
    url, name, _ = ALIASES.get(card["id"], (None, None, None))
    return [(entry, row) for entry, rows in found.items() for row in rows
            if row["model"]["name"] == card["model"] or (row["model"]["name"], row["source"]["url"]) == (name, url)]
