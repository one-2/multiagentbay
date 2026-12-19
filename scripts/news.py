"""The news page: a copy of the Multi-Agent News digest.

The source of truth is index.html on the gh-pages branch of one-2/multiagent-news. news/digest.json is a
generated snapshot of it, pinned to a source commit. Do not edit it by hand. To update the MAB page:

    python3 scripts/news.py sync      # needs the network; rewrites news/digest.json

Then review the diff, build, and open a PR. The build reads only the snapshot and makes no network calls.
Text from the source is data. It is escaped on output. News is not part of catalogs.json, llms.txt or MCP.
"""
import json
import subprocess
import sys
import urllib.request
from html import escape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGEST = ROOT / "news/digest.json"
REPO = "https://github.com/one-2/multiagent-news"
RAW = "https://raw.githubusercontent.com/one-2/multiagent-news/{}/index.html"
LIVE = "https://www.stelliott.online/multiagent-news/"
TEXT = ("source_commit", "edition", "headline", "lede", "note")
STORY = ("label", "title", "url", "body")
VOID = {"br", "meta", "link", "img", "input", "hr"}


class Page(HTMLParser):
    """Collect the text of the digest's known parts. Everything else on the source page is ignored."""

    def __init__(self):
        super().__init__()
        self.open = []  # (tag, class, key, text parts)
        self.found = {"meta": [], "stories": []}

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            if tag == "br":
                self.handle_data(" ")
            return
        attrs = dict(attrs)
        css = attrs.get("class") or ""
        inside = {(t, c) for t, c, _, _ in self.open}
        key = None
        if tag == "article" and css == "story":
            self.found["stories"].append({})
        elif css in ("eyebrow", "lede", "label", "body"):
            key = {"eyebrow": "edition"}.get(css, css)
        elif tag == "h1":
            key = "headline"
        elif tag == "span" and ("div", "meta") in inside:
            key = "meta"
        elif tag == "p" and any(t == "footer" for t, _ in inside) and "note" not in self.found:
            key = "note"
        elif tag == "a" and any(t == "h2" for t, _ in inside) and self.found["stories"]:
            key = "title"
            self.found["stories"][-1]["url"] = attrs.get("href") or ""
        self.open.append((tag, css, key, []))

    def handle_data(self, data):
        for _, _, key, parts in self.open:
            if key:
                parts.append(data)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.open or self.open[-1][0] != tag:
            raise ValueError(f"source page: unexpected </{tag}>")
        _, _, key, parts = self.open.pop()
        text = " ".join("".join(parts).split())
        if key == "meta":
            self.found["meta"].append(text)
        elif key in ("label", "title", "body"):
            if not self.found["stories"]:
                raise ValueError(f"source page: {key} outside a story")
            self.found["stories"][-1][key] = text
        elif key:
            self.found[key] = text


def check(digest):
    """Raise ValueError unless the snapshot is complete and every link is https."""
    if not isinstance(digest, dict):
        raise ValueError("digest must be an object")
    for field in TEXT:
        if not isinstance(digest.get(field), str) or not digest[field]:
            raise ValueError(f"digest: {field} is missing")
    meta, stories = digest.get("meta"), digest.get("stories")
    if not isinstance(meta, list) or not meta or not all(isinstance(m, str) and m for m in meta):
        raise ValueError("digest: meta (story count and source label) is missing")
    if not isinstance(stories, list):
        raise ValueError("digest: stories must be a list")
    for story in stories:
        for field in STORY:
            if not isinstance(story, dict) or not isinstance(story.get(field), str) or not story[field]:
                raise ValueError(f"digest: a story has no {field}")
        if not story["url"].startswith("https://"):
            raise ValueError("digest: story links must be https")
    # A changed source layout must fail the sync, not drop stories.
    if meta[0].split()[0] != str(len(stories)):
        raise ValueError(f"digest: source says '{meta[0]}', parsed {len(stories)} stories")
    return digest


def parse(html, commit):
    """Return the checked snapshot for one version of the source page."""
    page = Page()
    page.feed(html)
    page.close()
    if page.open:
        raise ValueError(f"source page: <{page.open[-1][0]}> is not closed")
    return check({"source_commit": commit, **page.found})


def load(path=DIGEST):
    return check(json.loads(Path(path).read_text()))


def render(digest, header, footer):
    e = escape
    commit = digest["source_commit"]
    stories = "".join(
        f'<li><p class="meta">{e(s["label"])}</p><h2><a href="{e(s["url"])}">{e(s["title"])}</a></h2>'
        f'<p>{e(s["body"])}</p><p><a href="{e(s["url"])}">Read the original paper</a></p></li>'
        for s in digest["stories"]) or "<li><p>No stories in this edition.</p></li>"
    body = (
        f'<p class="meta">{e(digest["edition"])}</p><h1>{e(digest["headline"])}</h1><p>{e(digest["lede"])}</p>'
        f'<p class="meta"><strong>{" | ".join(e(m) for m in digest["meta"])}</strong></p>'
        f'<ul class="entries">{stories}</ul><p>{e(digest["note"])}</p>'
        f'<p class="meta">Copied from <a href="{LIVE}">Multi-Agent News</a> '
        f'(<a href="{REPO}">one-2/multiagent-news</a>, commit <a href="{REPO}/commit/{e(commit)}">{e(commit[:7])}</a>).</p>'
    )
    text = (ROOT / "news.html").read_text().replace("<!--HEADER-->", header).replace("<!--FOOTER-->", footer)
    return text.replace("<!--NEWS-->", body)  # Last, so source text is never read as a mark.


def write(out, header, footer, digest=None):
    (Path(out) / "news.html").write_text(render(digest or load(), header, footer))


def sync():
    """Read the current gh-pages page at its commit and rewrite the snapshot."""
    ref = subprocess.run(["git", "ls-remote", REPO, "refs/heads/gh-pages"], capture_output=True, text=True, check=True, timeout=60)
    if not ref.stdout.split():
        raise ValueError("source repository has no gh-pages branch")
    commit = ref.stdout.split()[0]
    with urllib.request.urlopen(RAW.format(commit), timeout=30) as reply:
        digest = parse(reply.read().decode(), commit)
    DIGEST.write_text(json.dumps(digest, ensure_ascii=False, indent=1) + "\n")
    print(f"Wrote {DIGEST.relative_to(ROOT)}: {len(digest['stories'])} stories from {commit[:7]}")


if __name__ == "__main__":
    if sys.argv[1:] != ["sync"]:
        sys.exit("usage: python3 scripts/news.py sync")
    sync()
