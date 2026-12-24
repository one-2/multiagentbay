import datetime
import unittest

from common import make_root
import news
from build import build

SPECIAL = "&lt;|im_end|&gt; &lt;img src=x onerror=alert(1)&gt; &lt;!--FOOTER--&gt; {{TITLE}} &lt;!--TITLE--&gt;"


def source(stories=1, count=None, text="Body", url="https://example.org/a"):
    article = (f'<article class="story"><div class="num">01</div><div><p class="label">Preprint <span> \u00b7 </span> arXiv</p>'
               f'<h2><a href="{url}">Title</a></h2><p class="body">{text}</p><a class="source" href="{url}">Read the source</a></div></article>')
    return ('<!doctype html><html><head><meta charset="utf-8"><title>T</title></head><body><div class="wrap"><main><section class="hero">'
            '<div class="eyebrow">Demo edition</div><h1>What<br>next?</h1><p class="lede">Lede</p>'
            f'<div class="meta"><span><strong>{stories if count is None else count} stories</strong></span><span>Generated draft</span></div>'
            f'</section><div class="intro"><p>THE EDITION</p><p>Claims are attributed.</p></div>{article * stories}</main>'
            '<footer><p>Summaries may be wrong.</p><p><a href="x">Project</a></p></footer></div></body></html>')


def edition(date, subject="Digest: A", **kw):
    return news.parse(source(**kw), date, subject)


def digest(*dates):
    return {"source_commit": "abc1234", "editions": [edition(d, f"Digest {d}") for d in dates]}


class SyncChecks(unittest.TestCase):
    def test_only_our_repo_and_known_paths(self):
        ok = news.RAW.format("a" * 40, "editions/2026-12-24.html")
        news.check_source(ok)
        for bad in ("https://raw.githubusercontent.com/other/repo/" + "a" * 40 + "/index.html",
                    "https://evil.example/one-2/multiagent-news/" + "a" * 40 + "/index.html",
                    news.RAW.format("main", "index.html"), news.RAW.format("a" * 40, "../x.html"), ""):
            with self.assertRaises(ValueError):
                news.check_source(bad)

    def test_links_must_be_plain_https(self):
        for url in ("http://example.org/a", "javascript:alert(1)", "https://user@example.org/a", "https://example.org/a b", "https://example.org/" + "a" * 3000):
            with self.assertRaises(ValueError):
                edition("2026-12-24", url=url)

    def test_oversized_text_and_story_count_are_refused(self):
        with self.assertRaises(ValueError):
            edition("2026-12-24", text="x" * (news.MAX_FIELD + 1))
        with self.assertRaises(ValueError):
            edition("2026-12-24", stories=news.MAX_STORIES + 1)

    def test_a_drop_in_editions_is_refused(self):
        news.check_update(digest("2026-12-24", "2026-12-23"), digest("2026-12-25", "2026-12-24", "2026-12-23"))
        news.check_update(digest("2026-12-24"), digest("2026-12-24"))
        with self.assertRaises(ValueError):
            news.check_update(digest("2026-12-24", "2026-12-23"), digest("2026-12-24"))


class News(unittest.TestCase):
    def test_parts_are_read(self):
        e = edition("2026-12-20")
        self.assertEqual(e["headline"], "What next?")
        self.assertEqual(e["meta"], ["1 stories", "Generated draft"])
        self.assertEqual((e["intro"], e["note"], e["disclaimer"]), ("THE EDITION", "Claims are attributed.", "Summaries may be wrong."))
        self.assertEqual(e["stories"], [{"num": "01", "label": "Preprint \u00b7 arXiv", "url": "https://example.org/a", "title": "Title", "body": "Body"}])

    def test_index_lists_editions_newest_first(self):
        html = ('<ul><li><a href="./editions/2026-12-19.html">2026-12-19 \u2014 Digest: A</a></li>'
                '<li><a href="./editions/2026-12-20.html">2026-12-20 \u2014 Digest: B \u2014 C</a></li><li><a href="x">other</a></li></ul>')
        self.assertEqual(news.parse_index(html), [("2026-12-20", "Digest: B \u2014 C"), ("2026-12-19", "Digest: A")])
        self.assertEqual(news.parse_index(""), [])
        with self.assertRaises(ValueError):
            news.parse_index('<a href="./editions/2026-12-19.html">2026-12-19</a>')

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            news.parse("", "2026-12-20", "S")

    def test_zero_stories(self):
        d = {"source_commit": "abc", "editions": [edition("2026-12-20", stories=0)]}
        self.assertIn("No stories in this edition.", news.render(d, d["editions"][0], "", ""))

    def test_malformed_unclosed_missing_and_unsafe_input(self):
        for bad in (source()[:-40], source().replace("</h1>", "</p>"), source(1, count=2),
                    source().replace('class="body"', 'class="text"'), source().replace('class="num"', 'class="x"'),
                    source().replace('class="intro"', 'class="x"'), source(url="javascript:alert(1)")):
            with self.assertRaises(ValueError):
                news.parse(bad, "2026-12-20", "S")
        for date in ("", "2026-13-01", "20 Dec"):
            with self.assertRaises(ValueError):
                news.parse(source(), date, "S")

    def test_snapshot_needs_editions_newest_first(self):
        for bad in ({}, {"source_commit": "a", "editions": []}, {"source_commit": "", "editions": digest("2026-12-20")["editions"]},
                    {"source_commit": "a", "editions": digest("2026-12-19", "2026-12-20")["editions"]},
                    {"source_commit": "a", "editions": digest("2026-12-20", "2026-12-20")["editions"]}):
            with self.assertRaises(ValueError):
                news.check(bad)
        news.check(digest("2026-12-20", "2026-12-19"))

    def test_special_tokens_stay_text(self):
        d = {"source_commit": "abc", "editions": [edition("2026-12-20", text=SPECIAL)]}
        page = news.render(d, d["editions"][0], "<header></header>", "<footer></footer>")
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("<footer></footer>"), 1)
        self.assertIn("&lt;|im_end|&gt;", page)
        self.assertIn("{{TITLE}}", page)
        self.assertIn("&lt;!--TITLE--&gt;", page)

    def test_previous_news_is_the_last_7_days_and_the_rest_is_past_news(self):
        latest = datetime.date(2026, 12, 20)
        dates = [(latest - datetime.timedelta(days=n)).isoformat() for n in (0, 1, 7, 8, 30)]
        d = digest(*dates)
        page = news.render(d, d["editions"][0], "", "")
        recent, past = page.split("Previous news")[1].split("Past news")
        for date in dates[1:3]:
            self.assertIn(f'<a href="news-{date}.html">{date}</a>', recent)
        for date in dates[3:]:
            self.assertIn(f'<a href="news-{date}.html">{date}</a>', past)
        self.assertLess(recent.index(dates[1]), recent.index(dates[2]))
        self.assertNotIn("news-2026-12-20", page)

    def test_cut_text_is_left_out_and_the_snapshot_keeps_it(self):
        d = digest("2026-12-20")
        e = d["editions"][0]
        e["lede"] = "Research in AI: how agents cooperate, compete, communicate and scale."
        e["meta"] = ["1 stories", "Generated from public sources"]
        page = news.render(d, e, "", "")
        self.assertIn("<p>Research in AI.</p>", page)
        self.assertIn('<strong>1 stories</strong>', page)
        for gone in ("how agents", "Generated from", "THE EDITION", "Claims are attributed.", "intro"):
            self.assertNotIn(gone, page)
        self.assertIn("Copied from", page)
        self.assertEqual((e["intro"], e["note"]), ("THE EDITION", "Claims are attributed."))
        e["lede"] = "Plain lede"  # no phrase: unchanged; empty and odd input do not fail
        self.assertEqual(news.lede(e["lede"]), "Plain lede")
        self.assertEqual(news.lede("a: how agents cooperate, compete, communicate and scale. More"), "a: how agents cooperate, compete, communicate and scale. More")

    def test_empty_lists_are_not_shown(self):
        d = digest("2026-12-20")
        self.assertNotIn("Previous news", news.render(d, d["editions"][0], "", ""))
        d = digest("2026-12-20", "2026-12-19")
        page = news.render(d, d["editions"][0], "", "")
        self.assertIn("Previous news", page)
        self.assertNotIn("Past news", page)
        old = news.render(d, d["editions"][1], "", "")
        self.assertIn('<a href="news.html">2026-12-20</a>', old)

    def test_built_pages_keep_parts_and_links_and_stay_out_of_agent_outputs(self):
        root = make_root(self)
        build(root)
        out, snapshot = root / "_site", news.load()
        for ed in snapshot["editions"]:
            page = (out / news.href(snapshot, ed)).read_text()
            for label in (ed["edition"], ed["disclaimer"], ed["meta"][0]):
                self.assertIn(news.escape(label), page)
            for gone in (ed["intro"], ed["note"], "Generated from public sources", "how agents cooperate", 'class="intro"'):
                self.assertNotIn(gone, page)
            self.assertIn("<p>Research and developments in multi-agent AI.</p>", page)
            self.assertIn("Copied from", page)
            self.assertIn('Made with code from <a href="https://github.com/Integuide/ai-news">Integuide AI News</a> (MIT licence).', page)
            self.assertNotIn("MULTI-AGENT RESEARCH", page)
            for story in ed["stories"]:
                self.assertIn(f'href="{news.escape(story["url"])}"', page)
                self.assertIn(news.escape(story["label"]), page)
        self.assertIn('href="news.html"', (out / "index.html").read_text())
        for name in ("catalogs.json", "llms.txt"):
            self.assertNotIn(snapshot["editions"][0]["stories"][0]["url"], (out / name).read_text())


if __name__ == "__main__":
    unittest.main()
