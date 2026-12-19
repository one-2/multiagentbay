"""The numbers on the About page (about.html). The build counts them, so the page matches the data."""
import export
from card_pages import RESULTS


def counts(groups, cards, suite_v):
    """{mark: text} for about.html."""
    values = [value for card in cards for value in card["values"]]
    facts = [card[key] for card in cards for key in ("release_date", "weights")]
    results = export.rows(cards, suite_v)
    entries = [entry for group in groups.values() for entry in group]
    found = {
        "MODELS": len(cards),
        "ROWS": len(suite_v["rows"]),
        "VALUES": len(values),
        **{status.upper(): sum(v["status"] == status for v in values) for status in ("sourced", "run", "placeholder")},
        # A none value with sub-rows has sourced results by size, so it is not "no data".
        "NONE": sum(v["status"] == "none" and not v["sizes"] for v in values),
        "SIZE_ONLY": sum(v["status"] == "none" and bool(v["sizes"]) for v in values),
        "SIZES": sum(len(v["sizes"]) for v in values),
        "FACTS": len(facts),
        "FACTS_SOURCED": sum(f["status"] in RESULTS for f in facts),
        "FACTS_PLACEHOLDER": sum(f["status"] == "placeholder" for f in facts),
        "RESULTS": len(results),
        "PRIMARY": sum(r["checked"] == "primary" for r in results),
        "DATASET": sum(r["checked"] == "dataset" for r in results),
        "NO_N": sum(r["n"] is None for r in results),
        "NO_SPREAD": sum(r["spread"] is None for r in results),
        "ENTRIES": len(entries),
        "ENTRIES_CHECKED": sum(bool(e.get("checked")) for e in entries),
        "ENTRIES_UNCHECKED": sum(not e.get("checked") for e in entries),
    }
    return {mark: str(count) for mark, count in found.items()}
