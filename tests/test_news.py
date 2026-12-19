import unittest

from common import make_root
import news
from build import build

SPECIAL = "&lt;|im_end|&gt; &lt;img src=x onerror=alert(1)&gt; &lt;!--FOOTER--&gt; {{TITLE}}"


def source(stories=1, count=None, text="Body", url="https://example.org/a"):
    article = (f'<article class="story"><div class="num">01</div><div><p class="label">PAPER <span> / </span> PREPRINT</p>'
               f'<h2><a href="{url}">Title</a></h2><p class="body">{text}</p><a class="source" href="{url}">Read</a></div></article>')
    return ('<!doctype html><html><head><meta charset="utf-8"><title>T</title></head><body><main><section class="hero">'
            '<div class="eyebrow">Demo edition</div><h1>What<br>next?</h1><p class="lede">Lede</p>'
            f'<div class="meta"><span><strong>{stories if count is None else count} stories</strong></span><span>Generated draft · not sent</span></div>'
            f'</section>{article * stories}</main><footer><p>Preprints, not verified.</p><p><a href="x">Project</a></p></footer></body></html>')


class News(unittest.TestCase):
    def test_parts_are_read(self):
        digest = news.parse(source(), "abc")
        self.assertEqual(digest["headline"], "What next?")
        self.assertEqual(digest["meta"], ["1 stories", "Generated draft · not sent"])
        self.assertEqual(digest["note"], "Preprints, not verified.")
        self.assertEqual(digest["stories"], [{"label": "PAPER / PREPRINT", "url": "https://example.org/a", "title": "Title", "body": "Body"}])

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            news.parse("", "abc")

    def test_zero_stories(self):
        page = news.render(news.parse(source(0), "abc"), "", "")
        self.assertIn("No stories in this edition.", page)

    def test_malformed_unclosed_missing_and_unsafe_input(self):
        for bad in (source()[:-40], source().replace("</h1>", "</p>"), source(1, count=2),
                    source().replace('class="body"', 'class="text"'), source(url="javascript:alert(1)")):
            with self.assertRaises(ValueError):
                news.parse(bad, "abc")

    def test_special_tokens_stay_text(self):
        page = news.render(news.parse(source(text=SPECIAL), "abc"), "<header></header>", "<footer></footer>")
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("<footer></footer>"), 1)
        self.assertIn("&lt;|im_end|&gt;", page)
        self.assertIn("{{TITLE}}", page)

    def test_built_page_keeps_draft_label_and_links_and_stays_out_of_agent_outputs(self):
        root = make_root(self)
        build(root)
        out, digest = root / "_site", news.load()
        page = (out / "news.html").read_text()
        for label in (digest["edition"], *digest["meta"], digest["note"]):
            self.assertIn(news.escape(label), page)
        for story in digest["stories"]:
            self.assertIn(f'href="{news.escape(story["url"])}"', page)
        self.assertIn('href="news.html"', (out / "index.html").read_text())
        for name in ("catalogs.json", "llms.txt"):
            self.assertNotIn(digest["stories"][0]["url"], (out / name).read_text())


if __name__ == "__main__":
    unittest.main()
