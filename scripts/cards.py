"""Validate the model cards in cards/<id>.json. See docs/SPEC.md sections 4 and 5.

A card has one value for each row of the eval suite. A missing n or spread is null.
A value holds a list "sizes": one sub-row for each swarm size or team size that a source reports.
A placeholder or none value holds no number and no source. A card holds no grade and no score.
"""
import datetime
import ipaddress
import json
import math
import re
from pathlib import Path
from urllib.parse import urlsplit

import suite
from entries import ROOT

PATH = ROOT / "cards"
TOP = {"id", "model", "developer", "release_date", "weights", "suite", "values"}
# A card of an earlier model also has "archived" (docs/SPEC.md section 4d): date, reason, and optional successor.
ARCHIVED = {"date", "reason", "successor"}
FIELD = {"status", "value", "n", "spread", "source", "location", "date_read", "checked", "note"}
VALUE = FIELD | {"row", "unit", "sizes"}
SIZE = FIELD | {"group", "size", "size_unit", "unit"}
# A sub-row can also give "series", the set that its value is measured over (values of two sets are not one series),
# and "spread_note", what the source shows when the spread is null.
SIZE_OPTIONAL = {"series", "spread_note"}
SIZE_UNITS = ("agents", "teammates")
STATUSES = ("sourced", "run", "placeholder", "none")
# "primary": read at the source URL. "dataset": copied from the report card, not read at the source.
CHECKED = ("primary", "dataset")
# A host name label: 1 to 63 letters, digits or hyphens, with no hyphen at either end.
LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")


def _text(value):
    return isinstance(value, str) and value.strip() != ""


def _date(value):
    if not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _host(host):
    """Return True for a host name of at most 253 characters or a dotted IPv4 address."""
    labels = host.split(".")
    if len(host) > 253 or not all(LABEL.fullmatch(label) for label in labels):
        return False
    if not labels[-1].isdigit():
        return True
    try:  # A numeric last label means an IPv4 address.
        ipaddress.IPv4Address(host)
    except ValueError:
        return False
    return True


def _url(value):
    # Reject whitespace and raw ASCII control characters (0x00 to 0x1F, 0x7F) before parsing.
    if not _text(value) or any(c.isspace() or ord(c) < 0x20 or ord(c) == 0x7F for c in value):
        return False
    try:
        url = urlsplit(value)
        url.port  # raises ValueError for a port that is not a number from 0 to 65535
    except ValueError:
        return False
    # A host with an optional port: no user name, no empty port.
    netloc = re.fullmatch(r"([^:]*)(:[0-9]+)?", url.netloc)
    return url.scheme == "https" and netloc is not None and _host(netloc[1])


def _field(name, field, keys, valid_value, optional=frozenset()):
    if not isinstance(field, dict) or set(field) - optional != keys:
        raise ValueError(f"{name}: needs exactly these fields: {sorted(keys)}")
    if field["status"] not in STATUSES:
        raise ValueError(f"{name}: status must be one of {STATUSES}")
    if field["note"] is not None and not _text(field["note"]):
        raise ValueError(f"{name}: note must be text or null")
    if field["status"] in ("placeholder", "none"):
        filled = sorted(k for k in keys - {"row", "status", "note", "sizes"} if field[k] is not None)
        if filled:
            raise ValueError(f"{name}: a {field['status']} value must have null {filled}")
        return
    if not valid_value(field["value"]):
        raise ValueError(f"{name}: invalid value {field['value']!r}")
    if not _url(field["source"]):
        raise ValueError(f"{name}: source must be an HTTPS url")
    if not _text(field["location"]):
        raise ValueError(f"{name}: location must be text")
    if not _date(field["date_read"]):
        raise ValueError(f"{name}: date_read must be YYYY-MM-DD")
    if field["checked"] not in CHECKED:
        raise ValueError(f"{name}: checked must be one of {CHECKED}")
    if not (field["n"] is None or (type(field["n"]) is int and field["n"] > 0)):
        raise ValueError(f"{name}: n must be a positive integer or null")
    if not (field["spread"] is None or _text(field["spread"])):
        raise ValueError(f"{name}: spread must be text or null")


def _number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:  # an integer too large for a float
        return False


def _sizes(value):
    """Validate the sub-rows of a value. A placeholder has no source, so it has no sub-rows."""
    name, sizes = value["row"], value["sizes"]
    if not isinstance(sizes, list):
        raise ValueError(f"{name}: sizes must be a list")
    if sizes and value["status"] == "placeholder":
        raise ValueError(f"{name}: a placeholder value must have no sizes")
    seen = []
    for sub in sizes:
        _field(f"{name}: size", sub, SIZE, _number, SIZE_OPTIONAL)
        if not all(_text(sub[key]) for key in SIZE_OPTIONAL & set(sub)):
            raise ValueError(f"{name}: {sorted(SIZE_OPTIONAL)} must be text")
        if "spread_note" in sub and sub["spread"] is not None:
            raise ValueError(f"{name}: spread_note is for a null spread")
        if sub["status"] not in ("sourced", "run"):
            raise ValueError(f"{name}: a size must be sourced or run")
        if not (_text(sub["group"]) and _text(sub["unit"])):
            raise ValueError(f"{name}: group and unit must be text")
        if not (type(sub["size"]) is int and sub["size"] > 0 and sub["size_unit"] in SIZE_UNITS):
            raise ValueError(f"{name}: size must be a positive integer and size_unit one of {SIZE_UNITS}")
        key = (sub["group"], sub["size"])
        if key in seen:
            raise ValueError(f"{name}: repeated size {key}")
        seen.append(key)


def validate(card, suite_v):
    """Raise ValueError if card is not a valid card for the eval suite suite_v."""
    if not isinstance(card, dict) or set(card) - {"archived"} != TOP:
        raise ValueError(f"A card needs exactly these fields: {sorted(TOP)}, and optionally archived")
    if "archived" in card:
        note = card["archived"]
        if not (isinstance(note, dict) and set(note) - {"successor"} == ARCHIVED - {"successor"} and set(note) <= ARCHIVED
                and _date(note["date"]) and _text(note["reason"]) and (note.get("successor") is None or _text(note["successor"]))):
            raise ValueError("archived needs a date, a reason, and optionally a successor, as text")
    if not (_text(card["id"]) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", card["id"])):
        raise ValueError("id must be lower-case words joined by hyphens")
    if not (_text(card["model"]) and _text(card["developer"])):
        raise ValueError("model and developer must be text")
    if card["suite"] != {"version": suite_v["version"], "date": suite_v["date"]}:
        raise ValueError("suite must give the version and date of the eval suite")
    _field("release_date", card["release_date"], FIELD, _date)
    _field("weights", card["weights"], FIELD, lambda v: v in ("open", "closed"))
    values = card["values"]
    rows = [row["id"] for row in suite_v["rows"]]
    if not (isinstance(values, list) and all(isinstance(v, dict) for v in values) and [v.get("row") for v in values] == rows):
        raise ValueError("values must have each suite row once, in suite order")
    for value in values:
        name = value["row"]
        _field(name, value, VALUE, _number)
        _sizes(value)
        if value["status"] in ("placeholder", "none"):
            continue
        if not _text(value["unit"]):
            raise ValueError(f"{name}: unit must be text")


def load(path=PATH, suite_v=None):
    """Return the validated cards in the directory path, in id order. The file name must match the id."""
    suite_v = suite_v or suite.load()
    files = sorted(Path(path).glob("*.json"), key=lambda file: file.stem)  # "a" before "a-1", whatever the suffix sorts as
    if not files:
        raise ValueError(f"No cards in {path}")
    cards = []
    for file in files:
        try:
            card = json.loads(file.read_text())
            validate(card, suite_v)
            if file.stem != card["id"]:
                raise ValueError("id must match the file name")
        except ValueError as error:
            raise ValueError(f"{file.name}: {error}") from None
        cards.append(card)
    return cards


def frontier(model_cards):
    """The cards on the frontier list: no "archived" field."""
    return [card for card in model_cards if "archived" not in card]


def earlier(model_cards):
    """The cards of earlier models: they keep their data and their page, and leave the frontier list."""
    return [card for card in model_cards if "archived" in card]


def _removed_field(field, valid):
    return (isinstance(field, dict) and set(field) == {"value", "source"} and valid(field["value"])
            and isinstance(field["source"], str) and field["source"].startswith("https://"))


def load_removed(path=ROOT / "cards-removed.json"):
    """Cards removed with no result to keep: [{"id", "model", "date", "reason", "release_date", "weights"}].
    release_date and weights are {"value", "source"}, copied from the removed card. Each id keeps a redirect page."""
    items = json.loads(Path(path).read_text()) if Path(path).exists() else []
    for item in items:
        if not (isinstance(item, dict) and set(item) == {"id", "model", "date", "reason", "release_date", "weights"} and _text(item["model"])
                and _removed_field(item["release_date"], _date) and _removed_field(item["weights"], lambda v: v in ("open", "closed"))
                and _text(item["reason"]) and _date(item["date"]) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(item["id"]))):
            raise ValueError(f"cards-removed.json: bad item {item!r}")
    return items
