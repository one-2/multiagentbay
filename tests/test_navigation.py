"""Header navigation, the home page and the Catalogs page."""
import json
import unittest
from html.parser import HTMLParser

from common import SPEC, card_fixture, make_root

from build import build, current, navigation

SPECIAL = 'Say <|im_end|> </script><img src=x onerror=alert(1)> {{TITLE}} <!--FOOTER--> <b'
VOID = {"meta", "link", "br", "input", "img", "hr"}


class Balance(HTMLParser):
    """Fail on a tag that is not closed or is closed out of order. SVG shapes close themselves."""

    def __init__(self):
        super().__init__()
        self.open, self.nav, self.stack_at_link = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.open.append((tag, dict(attrs)))
        if tag == "a" and any(t == "nav" and a.get("aria-label") == "Main" for t, a in self.open):
            in_menu = any(a.get("class") == "menu-list" for _, a in self.open)
            self.nav.append((dict(attrs)["href"], in_menu))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.open or self.open[-1][0] != tag:
            raise AssertionError(f"unexpected </{tag}>")
        self.open.pop()


def parse(path):
    page = Balance()
    page.feed(path.read_text())
    page.close()
    if page.open:
        raise AssertionError(f"{path.name}: <{page.open[-1][0]}> is not closed")
    return page


class Navigation(unittest.TestCase):
    def built(self, root):
        build(root)
        return root / "_site"

    def test_model_cards_first_and_lists_under_catalogs(self):
        out = self.built(make_root(self))
        expected = ([("grid.html", False), ("catalogs.html", False)]
                    + [(f"{name}.html", True) for name in SPEC["catalogs"]] + [("news.html", False)])
        pages = list(out.glob("*.html"))
        self.assertIn(out / "catalogs.html", pages)
        for path in pages:
            self.assertEqual(parse(path).nav, expected, path.name)
            text = path.read_text()
            self.assertIn('id="theme-toggle"', text, path.name)
            self.assertIn('href="style.css"', text, path.name)

    def test_headings(self):
        out = self.built(make_root(self))
        for name, title in (("environments", "Environments"), ("modelorgs", "Model organisms"), ("control", "Control")):
            self.assertIn(f"<h1>{title}</h1>", (out / f"{name}.html").read_text())
            self.assertIn(f'<a href="{name}.html" aria-current="page">{title}</a>', (out / f"{name}.html").read_text())

    def test_home_page_holds_the_model_card_grid(self):
        home = (self.built(make_root(self)) / "index.html").read_text()
        self.assertIn("<h2>Model cards</h2>", home)
        self.assertIn('href="card-testdata-model.html"', home)
        self.assertIn('href="cards.css"', home)

    def test_empty_input(self):
        nav = navigation({})
        self.assertIn('<div class="menu-list" hidden></div>', nav)
        self.assertTrue(nav.startswith('<a href="grid.html">Model cards</a><div class="menu">'))

    def test_zero_count(self):
        out = self.built(make_root(self))
        page = (out / "catalogs.html").read_text()
        self.assertEqual(page.count('<span class="count">0</span>'), len(SPEC["catalogs"]))

    def test_malformed_or_unclosed_input_and_special_tokens_stay_data(self):
        card = card_fixture()
        card["model"] = card["developer"] = SPECIAL
        root = make_root(self)
        (root / "cards/testdata-model.json").write_text(json.dumps(card))
        out = self.built(root)
        home = (out / "index.html").read_text()
        self.assertNotIn("<img", home)
        self.assertEqual(home.count('<footer class="wrap">'), 1)
        self.assertIn("{{TITLE}}", home)
        parse(out / "index.html")

    def test_current_marks_only_the_exact_link(self):
        header = '<a href="grid.html">A</a><a href="news.html">B</a>'
        self.assertEqual(current(header, "news.html"), '<a href="grid.html">A</a><a href="news.html" aria-current="page">B</a>')
        self.assertEqual(current(header, "absent.html"), header)


if __name__ == "__main__":
    unittest.main()
