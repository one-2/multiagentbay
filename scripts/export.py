"""Write card-values.csv and card-values.json: the sourced and run values of the model cards (docs/SPEC.md section 4).

One row for each value and each swarm size or team size sub-row. A placeholder or none value has no row,
but the sub-rows of a none value do. A missing n or spread is null in JSON and an empty cell in CSV.
"""
import csv
import json

import suite
from card_pages import RESULTS

COLUMNS = ("model_id", "model", "developer", "suite_version", "area", "row", "eval", "metric", "direction",
           "experiment", "size", "size_unit", "value", "unit", "n", "n_counts", "spread", "status", "checked",
           "source", "location", "date_read", "note", "spread_note")
# A spreadsheet reads a text cell that starts with one of these as a formula.
FORMULA = ("=", "+", "-", "@", "\t", "\r")


def rows(cards, suite_v):
    """One dict for each result, in card order, then suite order. Sub-rows follow their value."""
    suite_rows = {row["id"]: row for row in suite_v["rows"]}
    out = []
    for card in cards:
        for value in card["values"]:
            row = suite_rows[value["row"]]
            head = {"model_id": card["id"], "model": card["model"], "developer": card["developer"],
                    "suite_version": card["suite"]["version"], "area": row["area"], "row": row["id"],
                    "eval": row["eval"], "metric": row["metric"], "direction": row["direction"], "n_counts": row["n_counts"]}
            for field in [value, *value["sizes"]]:
                if field["status"] not in RESULTS:
                    continue
                found = dict(head, metric=suite.metric(row, "group" in field), experiment=field.get("group"),
                             size=field.get("size"), size_unit=field.get("size_unit"),
                             **{key: field[key] for key in ("value", "unit", "n", "spread", "status", "checked",
                                                            "source", "location", "date_read", "note")})
                found["spread_note"] = field.get("spread_note")
                out.append({key: found[key] for key in COLUMNS})
    return out


def csv_cell(value):
    """Numbers stay numbers. Text that looks like a formula gets a leading apostrophe."""
    if isinstance(value, str) and value.startswith(FORMULA):
        return "'" + value
    return value


def write(out, suite_v, cards):
    found = rows(cards, suite_v)
    data = {"suite": {"version": suite_v["version"], "date": suite_v["date"]}, "columns": list(COLUMNS), "values": found}
    (out / "card-values.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with open(out / "card-values.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows([csv_cell(row[key]) for key in COLUMNS] for row in found)
