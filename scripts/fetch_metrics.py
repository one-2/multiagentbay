"""Refresh catalogs/_metrics/counts.json: GitHub stars and paper citation counts. The only script here that uses the network.

Stars: `gh api repos/<owner>/<repo>` (GitHub REST API, uses the gh login; only a public repository name is sent).
Citations: Semantic Scholar Graph API, batch endpoint, by arXiv ID (no key; only public arXiv IDs and a generic User-Agent are sent).
A lookup that fails leaves the old value and its date in place. A value that was never read stays missing (never 0).
Usage: python3 scripts/fetch_metrics.py [--stars] [--citations] [--dry-run]
"""
import argparse
import datetime
import json
import subprocess
import time
import urllib.error
import urllib.request

import metrics
from entries import ROOT, entries

BATCH = "https://api.semanticscholar.org/graph/v1/paper/batch?fields=citationCount"
USER_AGENT = "catalogue-counts/1.0"
CHUNK = 100
WAITS = (5, 20, 60)  # seconds before each retry of a limited or failed request


def github_stars(repo):
    """Star count of owner/repo, or None when the lookup fails."""
    try:
        done = subprocess.run(["gh", "api", f"repos/{repo}", "--jq", ".stargazers_count"], capture_output=True, text=True, timeout=60)
        value = json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return value if type(value) is int and value >= 0 else None


def semantic_scholar(ids, sleep=time.sleep, opener=urllib.request.urlopen):
    """{arXiv ID: citation count or None} for the IDs. A failed chunk gives None for each of its IDs."""
    found = {}
    for start in range(0, len(ids), CHUNK):
        chunk = ids[start:start + CHUNK]
        request = urllib.request.Request(BATCH, json.dumps({"ids": [f"ARXIV:{i}" for i in chunk]}).encode(),
                                         {"Content-Type": "application/json", "User-Agent": USER_AGENT})
        rows = None
        for wait in (*WAITS, None):
            try:
                with opener(request, timeout=60) as reply:
                    rows = json.load(reply)
                break
            except urllib.error.HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or wait is None:
                    break
            except (urllib.error.URLError, OSError, ValueError):
                if wait is None:
                    break
            sleep(wait)
        ok = isinstance(rows, list) and len(rows) == len(chunk)
        for i, row in zip(chunk, rows if ok else [None] * len(chunk)):
            count = row.get("citationCount") if isinstance(row, dict) else None
            found[i] = count if type(count) is int and count >= 0 else None
    return found


def wanted(groups):
    """The repositories and arXiv IDs that the entries name, sorted."""
    items = [e for group in groups.values() for e in group]
    return sorted({metrics.repo_of(e) for e in items} - {None}), sorted({metrics.paper_of(e) for e in items} - {None})


def refresh(data, repos, papers, today, stars=github_stars, citations=semantic_scholar, do_stars=True, do_citations=True):
    """Return (new data, {"stars": [ok, failed], "citations": [ok, failed]}). Keys that no entry names are dropped. A failed lookup keeps the old record."""
    out = {"repos": {k: v for k, v in data["repos"].items() if k in repos}, "papers": {k: v for k, v in data["papers"].items() if k in papers}}
    report = {"stars": [0, 0], "citations": [0, 0]}
    if do_stars:
        for repo in repos:
            value = stars(repo)
            if value is None:
                report["stars"][1] += 1
            else:
                report["stars"][0] += 1
                out["repos"][repo] = {"stars": value, "source": metrics.SOURCES["stars"], "read": today}
    if do_citations and papers:
        for paper, value in citations(papers).items():
            if value is None:
                report["citations"][1] += 1
            else:
                report["citations"][0] += 1
                out["papers"][paper] = {"citations": value, "source": metrics.SOURCES["citations"], "read": today}
    return out, report


def write(root, data):
    path = root / metrics.FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    note = ("Stars belong to a repository and citations to a paper. Read by scripts/fetch_metrics.py. "
            "A key that is missing was never read. A value is kept when a refresh fails, with its old date.")
    text = json.dumps({"note": note, **data}, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    path.write_text(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stars", action="store_true", help="read stars only")
    parser.add_argument("--citations", action="store_true", help="read citations only")
    parser.add_argument("--dry-run", action="store_true", help="print the counts, write nothing")
    args = parser.parse_args()
    both = not (args.stars or args.citations)
    data = metrics.load(ROOT)
    repos, papers = wanted(entries(ROOT))
    new, report = refresh(data, repos, papers, datetime.date.today().isoformat(), do_stars=both or args.stars, do_citations=both or args.citations)
    metrics.check(new)
    print(f"stars: {report['stars'][0]} read, {report['stars'][1]} failed (of {len(repos)} repositories)")
    print(f"citations: {report['citations'][0]} read, {report['citations'][1]} failed (of {len(papers)} papers)")
    if not args.dry_run:
        write(ROOT, new)


if __name__ == "__main__":
    main()
