"""Issue 87: the skin. Colours live in the tokens block of style.css. Density and theme switches exist."""
import re
import sys
import unittest

from common import ROOT

RAW_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")


def without_tokens(css):
    """The css text with comments and the tokens block (the first :root rule) removed."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    start = css.find(":root {")
    if start < 0:
        return css
    return css[:start] + css[css.index("\n}", start) + 2:]


class SkinTest(unittest.TestCase):
    def test_no_raw_colour_outside_the_tokens_block(self):
        for name in ("style.css", "cards.css", "sizes.css"):
            rest = without_tokens((ROOT / name).read_text())
            self.assertEqual(RAW_COLOUR.findall(rest), [], name)

    def test_tokens_cover_density_and_theme(self):
        css = (ROOT / "style.css").read_text()
        for token in ("--u:", "--fz:", "--lh:", "--s-2:", "--fs-m:", "--r:", "--header-h:", "--ink:", "--shadow:"):
            self.assertIn(token, css)
        self.assertIn(':root[data-density="comfortable"]', css)
        self.assertIn(':root[data-theme="dark"]', css)

    def test_header_has_both_switches(self):
        header = (ROOT / "header.html").read_text()
        for text in ('id="theme-toggle"', 'id="density-toggle"', "dataset.density", "localStorage.setItem('density'"):
            self.assertIn(text, header)

    def test_explicit_themes_override_system_palette(self):
        css = (ROOT / "style.css").read_text()
        self.assertNotIn("light-dark(", without_tokens(css))
        self.assertRegex(css, r"--paper-light: #ffffff; --paper-dark: #0d1117; --paper: var\(--paper-light\)")
        self.assertRegex(css, r'@media \(prefers-color-scheme: dark\) \{ :root:not\(\[data-theme\]\) \{[^}]*--paper: var\(--paper-dark\)')
        self.assertRegex(css, r':root\[data-theme="dark"\] \{[^}]*--paper: var\(--paper-dark\)')
        self.assertIn("b.setAttribute('aria-pressed', String(k))", (ROOT / "header.html").read_text())

    def test_empty_input_and_unclosed_css(self):
        self.assertEqual(RAW_COLOUR.findall(""), [])
        self.assertEqual(RAW_COLOUR.findall("color: var(--ink); content: '#';"), [])


if __name__ == "__main__":
    unittest.main()


class MobileNTipTest(unittest.TestCase):
    def test_n_cell_has_a_tip_and_counts_are_singular(self):
        import card_pages
        self.assertIn('class="info n-tip"', card_pages.cell("n", "12"))
        self.assertIn(card_pages.N_TIP, card_pages.cell("n", "12"))
        self.assertNotIn("n-tip", card_pages.cell("Spread", "1"))
        self.assertIn(".n-tip { display: none; }", (ROOT / "cards.css").read_text())

    def test_n_tip_survives_special_text(self):
        import card_pages
        self.assertEqual(card_pages.cell("n", "<b>&</b>").count("n-tip"), 1)
