"""The news page: a copy of the Multi-Agent News editions.

The source of truth is the gh-pages branch of one-2/multiagent-news: index.html (it lists the editions) and
editions/<date>.html (one page for each edition). news/digest.json is a generated snapshot of all editions, pinned to a
source commit. Do not edit it by hand. To update the MAB pages:

    python3 scripts/news.py sync      # needs the network; rewrites news/digest.json

The sync refuses any source that is not one-2/multiagent-news, redirects, long text, links that are not https and a drop in the number of editions; it writes nothing then.
The daily deploy runs the sync before the build and commits nothing. A person can still sync, review the diff and open a PR. The build reads only the snapshot and makes no network calls.
The latest edition is news.html. Each earlier edition is news-<date>.html. The page lists the earlier editions of the 7 days before the
latest edition under "Previous news" and the rest under "Past news". The build never reads the clock.
The pages leave out the intro block (intro, note), the meta item 'Generated from public sources' and the lede phrase after the colon. The snapshot keeps them.
A story body with data-abstract in the source is a paper abstract, quoted from its authors: the snapshot keeps "abstract": true.
Text from the source is data. It is escaped on output. News is not part of catalogs.json, llms.txt or MCP.
"""
import datetime
import json
import re
import subprocess
import sys
import urllib.request
from html import escape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGEST = ROOT / "news/digest.json"
REPO = "https://github.com/one-2/multiagent-news"
RAW = "https://raw.githubusercontent.com/one-2/multiagent-news/{}/{}"
CODE = "https://github.com/Integuide/ai-news"
LIVE = "https://www.stelliott.online/multiagent-news/"
RECENT_DAYS = 7
FEED = "news.rss"
SITE = "https://multiagentbay.org/"
RAW_PREFIX = "https://raw.githubusercontent.com/one-2/multiagent-news/"
MAX_PAGE_BYTES = 1_000_000  # one fetched source page
MAX_FIELD = 6000  # characters in one text field
MAX_URL = 2000
MAX_STORIES = 40
MAX_EDITIONS = 1000
COMMIT = re.compile(r"^[0-9a-f]{40}$")
SOURCE_PATH = re.compile(r"^(index\.html|editions/\d{4}-\d\d-\d\d\.html)$")
CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff\ufffe\uffff]")  # not valid in XML or text
BAD_URL = re.compile(r"[\s\x00-\x1f\x7f]")
TEXT = ("date", "subject", "edition", "headline", "lede", "intro", "note", "disclaimer")
STORY = ("num", "label", "title", "url", "body")
VOID = {"br", "meta", "link", "img", "input", "hr"}
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
# Source text the pages leave out (issue 71). The snapshot keeps it.
LEDE_CUT = re.compile(r":\s*how agents cooperate, compete, communicate and scale\.$")
META_CUT = {"Generated from public sources"}
EDITION_LINK = re.compile(r"^\./editions/(\d{4}-\d\d-\d\d)\.html$")


class Page(HTMLParser):
    """Collect the text of one edition page. Everything else on the source page is ignored."""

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
        elif css in ("eyebrow", "lede", "label", "body", "num"):
            key = {"eyebrow": "edition"}.get(css, css)
            if css == "body" and "data-abstract" in attrs and self.found["stories"]:
                self.found["stories"][-1]["abstract"] = True
        elif tag == "h1":
            key = "headline"
        elif tag == "span" and ("div", "meta") in inside:
            key = "meta"
        elif tag == "p" and ("div", "intro") in inside:
            key = "note" if "intro" in self.found else "intro"
        elif tag == "p" and any(t == "footer" for t, _ in inside) and "disclaimer" not in self.found:
            key = "disclaimer"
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
        elif key in ("num", "label", "title", "body"):
            if not self.found["stories"]:
                raise ValueError(f"source page: {key} outside a story")
            self.found["stories"][-1][key] = text
        elif key:
            self.found[key] = text


class Index(HTMLParser):
    """The list of editions on the source index page: (date, subject) for each link to editions/<date>.html."""

    def __init__(self):
        super().__init__()
        self.href, self.parts, self.found = None, [], []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href") or ""
        if tag == "a" and EDITION_LINK.match(href):
            self.href, self.parts = href, []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            text = " ".join("".join(self.parts).split())
            date = EDITION_LINK.match(self.href).group(1)
            prefix = f"{date} \u2014 "
            if not text.startswith(prefix) or not text[len(prefix):]:
                raise ValueError(f"source index: edition link '{text}' is not '<date> \u2014 <subject>'")
            self.found.append((date, text[len(prefix):]))
            self.href = None


def strip_control(value):
    """The value with control characters removed from every string in it."""
    if isinstance(value, str):
        return CONTROL.sub("", value)
    if isinstance(value, list):
        return [strip_control(v) for v in value]
    if isinstance(value, dict):
        return {k: strip_control(v) for k, v in value.items()}
    return value


def check_edition(edition):
    """Raise ValueError unless one edition is complete and every link is https."""
    if not isinstance(edition, dict):
        raise ValueError("digest: an edition must be an object")
    for field in TEXT:
        if not isinstance(edition.get(field), str) or not edition[field]:
            raise ValueError(f"digest: edition field {field} is missing")
        if CONTROL.search(edition[field]):
            raise ValueError(f"digest: edition field {field} has a control character")
        if len(edition[field]) > MAX_FIELD:
            raise ValueError(f"digest: edition field {field} is longer than {MAX_FIELD} characters")
    try:
        datetime.date.fromisoformat(edition["date"])
    except ValueError:
        raise ValueError(f"digest: edition date '{edition['date']}' is not YYYY-MM-DD") from None
    meta, stories = edition.get("meta"), edition.get("stories")
    if isinstance(meta, list) and any(isinstance(m, str) and CONTROL.search(m) for m in meta):
        raise ValueError("digest: meta has a control character")
    if not isinstance(meta, list) or not meta or not all(isinstance(m, str) and m for m in meta):
        raise ValueError("digest: meta (story count and source label) is missing")
    if not isinstance(stories, list):
        raise ValueError("digest: stories must be a list")
    if len(stories) > MAX_STORIES:
        raise ValueError(f"digest: more than {MAX_STORIES} stories in one edition")
    for story in stories:
        for field in STORY:
            if not isinstance(story, dict) or not isinstance(story.get(field), str) or not story[field]:
                raise ValueError(f"digest: a story has no {field}")
            if CONTROL.search(story[field]):
                raise ValueError(f"digest: story field {field} has a control character")
            if len(story[field]) > MAX_FIELD:
                raise ValueError(f"digest: story field {field} is longer than {MAX_FIELD} characters")
        if story.get("abstract", True) is not True:
            raise ValueError("digest: story field abstract must be true or absent")
        url = story["url"]
        if not url.startswith("https://") or len(url) > MAX_URL or BAD_URL.search(url) or "@" in url.split("/")[2]:
            raise ValueError("digest: story links must be https, without spaces or credentials")
    # A changed source layout must fail the sync, not drop stories.
    if meta[0].split()[0] != str(len(stories)):
        raise ValueError(f"digest: source says '{meta[0]}', parsed {len(stories)} stories")
    return edition


def check(digest):
    """Raise ValueError unless the snapshot holds complete editions, newest first, one for each date."""
    if not isinstance(digest, dict):
        raise ValueError("digest must be an object")
    if not isinstance(digest.get("source_commit"), str) or not digest["source_commit"]:
        raise ValueError("digest: source_commit is missing")
    editions = digest.get("editions")
    if not isinstance(editions, list) or not editions:
        raise ValueError("digest: editions must be a list with at least one edition")
    if len(editions) > MAX_EDITIONS:
        raise ValueError(f"digest: more than {MAX_EDITIONS} editions")
    for edition in editions:
        check_edition(edition)
    dates = [e["date"] for e in editions]
    if dates != sorted(set(dates), reverse=True):
        raise ValueError("digest: editions must be newest first, one for each date")
    return digest


def parse(html, date, subject):
    """Return the checked edition for one version of a source edition page."""
    page = Page()
    page.feed(html)
    page.close()
    if page.open:
        raise ValueError(f"source page: <{page.open[-1][0]}> is not closed")
    return check_edition(strip_control({"date": date, "subject": subject, **page.found}))


def parse_index(html):
    page = Index()
    page.feed(html)
    page.close()
    return sorted(set(page.found), reverse=True)


def load(path=DIGEST):
    return check(json.loads(Path(path).read_text()))


def long_date(date):
    d = datetime.date.fromisoformat(date)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def href(digest, edition):
    """The page of an edition: news.html for the latest, news-<date>.html for the others."""
    return "news.html" if edition is digest["editions"][0] else f"news-{edition['date']}.html"


def groups(digest, edition):
    """(recent, past): the other editions, newest first. Recent: within RECENT_DAYS days before the latest edition."""
    latest = datetime.date.fromisoformat(digest["editions"][0]["date"])
    recent, past = [], []
    for other in digest["editions"]:
        if other is not edition:
            age = (latest - datetime.date.fromisoformat(other["date"])).days
            (recent if age <= RECENT_DAYS else past).append(other)
    return recent, past


def listing(digest, title, editions):
    e = escape
    items = "".join(f'<li><a href="{href(digest, o)}">{e(o["date"])}</a> \u2014 {e(o["subject"])}</li>' for o in editions)
    return f'<section class="editions"><h2>{title}</h2><ul>{items}</ul></section>' if editions else ""


def lede(text):
    """The lede without the cut phrase: 'Research ... AI: how ... scale.' becomes 'Research ... AI.'"""
    return LEDE_CUT.sub(".", text)


def render(digest, edition, header, footer):
    e = escape
    commit = digest["source_commit"]
    stories = "".join(
        f'<li><p class="story-head"><span class="num">{e(s["num"])}</span><span class="label">{e(s["label"])}</span></p>'
        f'<h2><a href="{e(s["url"])}">{e(s["title"])}</a></h2><p>{e(s["body"])}</p>'
        f'<p><a class="source" href="{e(s["url"])}">Read the source</a></p></li>'
        for s in edition["stories"]) or "<li><p>No stories in this edition.</p></li>"
    recent, past = groups(digest, edition)
    body = (
        f'<p class="meta">{e(edition["edition"])}</p><h1>{e(edition["headline"])}</h1><p>{e(lede(edition["lede"]))}</p>'
        f'<p class="meta"><strong>{" | ".join(e(m) for m in edition["meta"] if m not in META_CUT)}</strong></p>'
        f'<ul class="entries">{stories}</ul>'
        + listing(digest, "Previous news", recent) + listing(digest, "Past news", past)
        + f'<p class="meta">{e(edition["disclaimer"])}</p>'
        f'<p class="meta"><a href="{FEED}">RSS feed</a></p>'
        f'<p class="meta">Copied from <a href="{LIVE}">Multi-Agent News</a> '
        f'(<a href="{REPO}">one-2/multiagent-news</a>, commit <a href="{REPO}/commit/{e(commit)}">{e(commit[:7])}</a>).</p>'
        f'<p class="meta">Made with code from <a href="{CODE}">Integuide AI News</a> (MIT licence).</p>'
    )
    text = (ROOT / "news.html").read_text().replace("<!--HEADER-->", header).replace("<!--FOOTER-->", footer)
    text = text.replace("<!--TITLE-->", e(f"{long_date(edition['date'])} \u00b7 News"))
    text = text.replace("{{DATE}}", e(long_date(edition["date"])))
    return text.replace("<!--NEWS-->", body)  # Last, so source text is never read as a mark.


def rfc822(date):
    """The edition date as 00:00:00 GMT. It never reads the clock."""
    d = datetime.date.fromisoformat(date)
    return f"{DAYS[d.weekday()]}, {d.day:02d} {MONTHS[d.month - 1][:3]} {d.year} 00:00:00 GMT"


def feed(digest):
    """The RSS 2.0 feed: one item for each edition, newest first, with absolute links and the story titles."""
    e = escape
    items = "".join(
        f"<item><title>{e(x['subject'])}</title><link>{SITE}news-{x['date']}.html</link>"
        f'<guid isPermaLink="false">multiagentbay-news-{x["date"]}</guid><pubDate>{rfc822(x["date"])}</pubDate>'
        f"<description>{e('; '.join(s['title'] for s in x['stories']) or 'No stories in this edition.')}</description></item>\n"
        for x in digest["editions"])
    return ('<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>MultiAgentBay news</title><link>{SITE}news.html</link>"
            "<description>Daily news on multi-agent AI, copied from Multi-Agent News.</description><language>en-AU</language>"
            f'<lastBuildDate>{rfc822(digest["editions"][0]["date"])}</lastBuildDate>'
            f'<atom:link rel="self" type="application/rss+xml" href="{SITE}{FEED}"/>\n{items}</channel></rss>\n')


def write(out, header, footer, digest=None):
    digest = digest or load()
    for edition in digest["editions"]:
        page = render(digest, edition, header, footer)
        (Path(out) / href(digest, edition)).write_text(page)
        dated = page
        if edition is digest["editions"][0]:  # the newest edition is the same page twice: the dated copy points to news.html
            dated = page.replace("</head>", f'<link rel="canonical" href="{SITE}news.html"></head>', 1)
        (Path(out) / f"news-{edition['date']}.html").write_text(dated)  # a dated page for every edition, so a feed link never moves
    (Path(out) / FEED).write_text(feed(digest), encoding="utf-8")


def check_source(url):
    """Raise ValueError unless url is a file of our own news repo."""
    if not url.startswith(RAW_PREFIX) or not COMMIT.match(url[len(RAW_PREFIX):].split("/", 1)[0]) \
            or not SOURCE_PATH.match(url[len(RAW_PREFIX):].split("/", 1)[1]):
        raise ValueError(f"source is not our news repo: {url}")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):
        raise ValueError("source redirected: refused")


def fetch(commit, path):
    url = RAW.format(commit, path)
    check_source(url)
    with urllib.request.build_opener(NoRedirect).open(url, timeout=30) as reply:
        data = reply.read(MAX_PAGE_BYTES + 1)
    if len(data) > MAX_PAGE_BYTES:
        raise ValueError(f"source page {path} is larger than {MAX_PAGE_BYTES} bytes")
    return data.decode()


def check_update(old, new):
    """Raise ValueError if the source lost more than half of the committed editions (a sudden drop).

    A smaller prune is accepted, so a source that retires old editions does not block the daily run for good."""
    before, after = len(old["editions"]), len(new["editions"])
    if after * 2 < before:
        raise ValueError(f"source lists {after} editions, the snapshot has {before}: refused. "
                         "If the source really retired them, run `python3 scripts/news.py sync --accept-drop` locally, review the diff and open a PR.")


def sync(accept_drop=False):
    """Read the current gh-pages branch at its commit and rewrite the snapshot with every listed edition.

    Nothing is written unless every check passes."""
    ref = subprocess.run(["git", "ls-remote", REPO, "refs/heads/gh-pages"], capture_output=True, text=True, check=True, timeout=60)
    if not ref.stdout.split():
        raise ValueError("source repository has no gh-pages branch")
    commit = ref.stdout.split()[0]
    listed = parse_index(fetch(commit, "index.html"))
    if not listed:
        raise ValueError("source index lists no editions")
    editions = [parse(fetch(commit, f"editions/{date}.html"), date, subject) for date, subject in listed]
    digest = check({"source_commit": commit, "editions": editions})
    if DIGEST.exists() and not accept_drop:
        check_update(load(), digest)
    DIGEST.write_text(json.dumps(digest, ensure_ascii=False, indent=1) + "\n")
    print(f"Wrote {DIGEST.relative_to(ROOT)}: {len(editions)} editions, {sum(len(x['stories']) for x in editions)} stories from {commit[:7]}")


if __name__ == "__main__":
    if sys.argv[1:] not in (["sync"], ["sync", "--accept-drop"]):
        sys.exit("usage: python3 scripts/news.py sync [--accept-drop]")
    try:
        sync(accept_drop=len(sys.argv) > 2)
    except ValueError as error:
        sys.exit(f"sync refused: {error}")
