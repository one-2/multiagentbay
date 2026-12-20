"""Validate the eval suite in suite/<version>.json. See docs/SPEC.md section 3."""
import datetime
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from entries import ROOT

PATH = ROOT / "suite/v1.json"
TOP = {"version", "date", "area_framework", "rows"}
ROW = {"id", "area", "eval", "metric", "direction", "n_counts", "source"}
# note: a remark on the row. test: one plain sentence that says what the eval does. entry: "<catalog>/<id>" of its
# entry page. size_metric: the measure of the size sub-rows, when it is not the metric of the row.
OPTIONAL = {"note", "test", "entry", "size_metric"}
# "neither": the source gives no better direction. null: not chosen or not checked.
DIRECTIONS = ("lower", "higher", "neither", None)


def _text(value):
    return isinstance(value, str) and value.strip() != ""


def _source(value):
    if not (isinstance(value, dict) and set(value) == {"name", "url"} and _text(value["name"]) and _text(value["url"])):
        return False
    url = urlsplit(value["url"])
    return url.scheme == "https" and bool(url.hostname) and not any(c.isspace() for c in value["url"])


def validate(suite):
    """Raise ValueError if suite is not a valid eval suite."""
    if not isinstance(suite, dict) or set(suite) != TOP:
        raise ValueError(f"A suite needs exactly these fields: {sorted(TOP)}")
    if not (_text(suite["version"]) and re.fullmatch(r"v\d+", suite["version"])):
        raise ValueError("version must be v<number>")
    if not (_text(suite["date"]) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", suite["date"])):
        raise ValueError("date must be YYYY-MM-DD")
    datetime.date.fromisoformat(suite["date"])
    if not _source(suite["area_framework"]):
        raise ValueError("area_framework needs a name and an HTTPS url")
    if not isinstance(suite["rows"], list) or not suite["rows"]:
        raise ValueError("rows must be a non-empty list")
    seen = set()
    for row in suite["rows"]:
        if not isinstance(row, dict) or not ROW <= set(row) <= ROW | OPTIONAL:
            raise ValueError(f"A row needs {sorted(ROW)} and may add {sorted(OPTIONAL)}")
        key = row["id"]
        if not (_text(key) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key)) or key in seen:
            raise ValueError(f"Invalid or repeated row id: {key!r}")
        seen.add(key)
        if not all(_text(row[field]) for field in ("area", "eval", "n_counts")):
            raise ValueError(f"{key}: area, eval and n_counts must be text")
        if not (row["metric"] is None or _text(row["metric"])):
            raise ValueError(f"{key}: metric must be text or null")
        if row["direction"] not in DIRECTIONS:
            raise ValueError(f"{key}: direction must be one of {DIRECTIONS}")
        if not (row["source"] is None or _source(row["source"])):
            raise ValueError(f"{key}: source must be null or a name and an HTTPS url")
        for field in sorted(OPTIONAL & set(row)):
            if not _text(row[field]):
                raise ValueError(f"{key}: {field} must be text")
        if (row["source"] is None or row["metric"] is None) and "note" not in row:
            raise ValueError(f"{key}: a row without source or metric needs a note")


def metric(row, sized):
    """The metric of a pooled value, or of a size sub-row."""
    return row.get("size_metric", row["metric"]) if sized else row["metric"]


def load(path=PATH):
    """Return the validated suite. The file name must match its version."""
    path = Path(path)
    try:
        suite = json.loads(path.read_text())
        validate(suite)
        if path.stem != suite["version"]:
            raise ValueError("version must match the file name")
    except ValueError as error:
        raise ValueError(f"{path.name}: {error}") from None
    return suite
