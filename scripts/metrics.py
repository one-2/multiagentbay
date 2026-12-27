"""GitHub stars and paper citations of the catalogue entries, and the links between entries that share code, a framework or a harness.

The numbers live in catalogs/_metrics/counts.json, written by scripts/fetch_metrics.py (the only script that uses the network).
The build only reads that file. A value that was never read is missing: the page shows no number, never 0.
Stars belong to a repository and citations belong to a paper, so the file is keyed by repository and by arXiv ID, not by entry.
Related entries come only from fields the entry already records: the GitHub repository of any link (Code, Source, ...), `built_on` and `details.harness`.
"""
import datetime
import json
import re
from pathlib import Path

from entries import ROOT, entry_href

FILE = "catalogs/_metrics/counts.json"
GITHUB = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?(?:[/#?].*)?$")
FOLDER = re.compile(r"https://github\.com/[^/]+/[^/]+/(?:tree|blob)/[^/]+/[^/]")
ARXIV = re.compile(r"https://arxiv\.org/abs/(\d{4}\.\d{4,5})(?:v\d+)?$")
REPO_KEY = re.compile(r"[a-z0-9_.-]+/[a-z0-9_.-]+")
SOURCES = {"stars": "GitHub REST API", "citations": "Semantic Scholar Graph API"}
NOT_A_HARNESS = {"unknown"}


def repo_of(entry):
    """The lower-case owner/repo of the GitHub link under Code, or None."""
    match = GITHUB.match(entry["links"].get("Code", ""))
    return f"{match[1]}/{match[2]}".lower() if match else None


def repos_of(entry):
    """The lower-case owner/repo of every GitHub link of the entry (Code, Source and any other label). Used to relate entries."""
    out = []
    for url in entry["links"].values():
        match = GITHUB.match(url) if isinstance(url, str) else None
        if match and f"{match[1]}/{match[2]}".lower() not in out:
            out.append(f"{match[1]}/{match[2]}".lower())
    return out


def is_folder(entry):
    """True when the Code link points at a folder or file inside a repository (tree/ or blob/ with a path), so the stars are those of the whole repository."""
    return bool(repo_of(entry)) and bool(FOLDER.match(entry["links"]["Code"]))


def paper_of(entry):
    """The arXiv ID (no version) of the link under Paper, or None."""
    match = ARXIV.match(entry["links"].get("Paper", ""))
    return match[1] if match else None


def _date(value):
    try:
        datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        return False
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value))


def check(data):
    """Raise ValueError if the data file has the wrong shape. A value is an integer of 0 or more, with its source and date read."""
    if not isinstance(data, dict) or set(data) - {"note", "repos", "papers"}:
        raise ValueError("counts.json may only use: note, repos, papers")
    for group, key, field, id_ok in (("repos", "stars", "stars", REPO_KEY.fullmatch), ("papers", "citations", "citations", re.compile(r"\d{4}\.\d{4,5}").fullmatch)):
        for name, record in (data.get(group) or {}).items():
            if not id_ok(name):
                raise ValueError(f"counts.json {group}: bad key {name!r}")
            if (not isinstance(record, dict) or set(record) != {field, "source", "read"} or type(record[field]) is not int
                    or record[field] < 0 or record["source"] != SOURCES[key] or not _date(record["read"])):
                raise ValueError(f"counts.json {group} {name}: needs {field} (integer, 0 or more), source {SOURCES[key]!r} and read (YYYY-MM-DD)")


def load(root=ROOT):
    """The data file as {"repos": {...}, "papers": {...}}. No file means no values."""
    path = Path(root) / FILE
    data = json.loads(path.read_text()) if path.exists() else {}
    check(data)
    return {"repos": data.get("repos") or {}, "papers": data.get("papers") or {}}


def attach(groups, data):
    """Copies of the entries with a `metrics` object: {"stars": value or None, "citations": value or None}.

    A value is {value, <repo or paper>, source, read, shared_by} (stars also have `folder`: the Code link is a folder inside the repository, so the number is the whole repository's) where shared_by counts the entries of the catalogue that name the same repository or paper.
    The entry files stay as they are; the object only goes into the built data."""
    entries = [e for group in groups.values() for e in group]
    repos, papers = {}, {}
    for e in entries:
        for table, key in ((repos, repo_of(e)), (papers, paper_of(e))):
            if key:
                table[key] = table.get(key, 0) + 1
    out = {}
    for catalog, group in groups.items():
        out[catalog] = []
        for e in group:
            repo, paper = repo_of(e), paper_of(e)
            stars, cites = data["repos"].get(repo), data["papers"].get(paper)
            metrics = {
                "stars": stars and {"value": stars["stars"], "repo": repo, "source": stars["source"], "read": stars["read"], "shared_by": repos[repo], "folder": is_folder(e)},
                "citations": cites and {"value": cites["citations"], "paper": paper, "source": cites["source"], "read": cites["read"], "shared_by": papers[paper]},
            }
            out[catalog].append({**e, "metrics": {k: v or None for k, v in metrics.items()}})
    return out


def related(groups):
    """{"<catalogue>/<id>": [(other "<catalogue>/<id>", [reason, ...]), ...]} for every entry that has at least one related entry.

    Entries are related when they record the same GitHub repository in any link, the same framework or harness name
    (`built_on` name or `details.harness`, compared ignoring case), the same `built_on.entry_id`, or when one is
    named by the `built_on.entry_id` of the other. A harness of "unknown" counts for nothing. Nothing is guessed from text."""
    by_ref = {f"{e['catalog']}/{e['id']}": e for group in groups.values() for e in group}
    repo, frame, uses, used_by = {}, {}, {}, {}
    for ref, e in by_ref.items():
        for key in repos_of(e):
            repo.setdefault(key, []).append(ref)
        names = {}
        for item in e.get("built_on", ()):
            names.setdefault(item["name"].lower(), item["name"])
            if item.get("entry_id"):
                uses.setdefault(ref, []).append(item["entry_id"])
                used_by.setdefault(item["entry_id"], []).append(ref)
        for name in e["details"].get("harness") or ():
            if name.lower() not in NOT_A_HARNESS:
                names.setdefault(name.lower(), name)
        for low, shown in names.items():
            frame.setdefault(low, []).append((ref, shown))
    out = {ref: {} for ref in by_ref}

    def add(ref, other, reason):
        if other != ref and ref in by_ref and other in by_ref:
            out[ref].setdefault(other, [])
            if reason not in out[ref][other]:
                out[ref][other].append(reason)

    for key, refs in repo.items():
        for a in refs:
            for b in refs:
                add(a, b, f"same code repository: {key}")
    for members in frame.values():
        for a, name_a in members:
            for b, _ in members:
                add(a, b, f"same framework or harness: {name_a}")
    for a, targets in uses.items():
        for b in targets:
            add(a, b, "this entry is built on it")
            add(b, a, "built on this entry")
            for c in used_by[b]:
                add(a, c, f"both built on the same entry: {by_ref[b]['name'] if b in by_ref else b}")
    return {ref: sorted(others.items(), key=lambda kv: (by_ref[kv[0]]["name"].lower(), kv[0])) for ref, others in out.items() if others}


def fields(entry):
    """Which fields of the entry can relate it to another: repository (any GitHub link), built_on, harness. For the coverage count."""
    found = []
    if repos_of(entry):
        found.append("repository")
    if entry.get("built_on"):
        found.append("built_on")
    if any(h.lower() not in NOT_A_HARNESS for h in entry["details"].get("harness") or ()):
        found.append("harness")
    return found


def href(ref):
    return entry_href(*ref.split("/"))


SHORT = {"GitHub REST API": "GitHub", "Semantic Scholar Graph API": "Semantic Scholar"}


def lines(metrics):
    """The visible text of the values of one entry, as [(label, text)]. A missing value gives no line. Stars of a repository that holds the entry only as a folder give no line: they do not describe the entry. catalog.js builds the same text."""
    out = []
    stars, cites = metrics.get("stars"), metrics.get("citations")
    if stars and not stars.get("folder"):
        more = f"; the repository holds {stars['shared_by']} entries" if stars["shared_by"] > 1 else ""
        out.append(("Repository stars", f"{stars['value']:,} ({SHORT[stars['source']]}, read {stars['read']}{more})"))
    if cites:
        more = f"; the paper is the source of {cites['shared_by']} entries" if cites["shared_by"] > 1 else ""
        out.append(("Paper citations", f"{cites['value']:,} ({SHORT[cites['source']]}, read {cites['read']}{more})"))
    return out
