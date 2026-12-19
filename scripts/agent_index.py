"""Write index/<catalogue>.tsv: small search files for agents that have only a web-fetch tool. Adapted from GlassBay.

One line per entry: id, name, kind, tags, description, URL. Tab separated, with a header line.
"""
import re

COLUMNS = ("id", "name", "kind", "tags", "description", "url")
MAX_DESCRIPTION = 160


def clean(value):
    """One line, no tabs."""
    return re.sub(r"\s+", " ", str(value or "")).strip()


def describe(text):
    """First sentence of text, cut at a word boundary to at most MAX_DESCRIPTION characters."""
    text = clean(text)
    sentence = re.match(r".*?[.!?](?=\s|$)", text)
    text = sentence.group(0) if sentence else text
    if len(text) <= MAX_DESCRIPTION:
        return text
    return text[:MAX_DESCRIPTION - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def row(entry, url):
    values = (entry["id"], entry["name"], entry["kind"], ",".join(clean(t).replace(",", " ") for t in entry.get("tags") or []), describe(entry.get("behavior")), url)
    return "\t".join(clean(v) for v in values)


def write(groups, out):
    """Write one file per catalogue. A catalogue with 0 entries gets the header line only. The URL is relative to the site root."""
    (out / "index").mkdir(exist_ok=True)
    for catalog, group in groups.items():
        rows = [row(e, f"data/{catalog}.json") for e in sorted(group, key=lambda e: (e["kind"], e["id"]))]
        (out / "index" / f"{catalog}.tsv").write_text("\n".join(["\t".join(COLUMNS)] + rows) + "\n")
