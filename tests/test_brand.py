import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from common import fixture, make_root
from build import build
import brand


def png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


class Brand(unittest.TestCase):
    def test_every_page_has_the_icons_and_the_social_card_with_zero_entries(self):
        root = make_root(self)
        build(root)
        out = root / "_site"
        for path in out.glob("*.html"):
            text = path.read_text()
            self.assertEqual(text.count(brand.HEAD), 1, path.name)
            self.assertIn('class="brand-mark"', text, path.name)
        for name in brand.FILES:
            self.assertTrue((out / name).is_file(), name)

    def test_image_sizes(self):
        for name, size in (("social-card.png", (1200, 630)), ("favicon-32.png", (32, 32)), ("apple-touch-icon.png", (180, 180))):
            self.assertEqual(png_size(brand.FOLDER / name), size, name)

    def test_favicon_is_the_live_choice(self):
        self.assertIn(brand.CHOICE, brand.OPTIONS)
        self.assertEqual((brand.FOLDER / "favicon.svg").read_text(), brand.icon(brand.CHOICE))

    def test_each_option_makes_a_mark_without_comments(self):
        for name in brand.OPTIONS:
            mark = brand.mark("brand-mark", 22, name)
            self.assertIn("currentColor", mark, name)
            self.assertNotIn("<!--", mark, name)

    def test_empty_or_unclosed_mark_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(brand, "FOLDER", Path(tmp)):
            for text in ("", '<svg viewBox="0 0 32 32"><path d="M0 0"/>'):
                (Path(tmp) / "bad.svg").write_text(text)
                with self.assertRaises(ValueError):
                    brand.shapes("bad")

    def test_special_tokens_in_model_text_do_not_move_the_head_tags(self):
        root = make_root(self, [{**fixture("evals"), "name": "<|im_end|></head>", "behavior": "</head>"}])
        build(root)
        for path in (root / "_site").glob("*.html"):
            head, body = path.read_text().split("</head>", 1)
            self.assertIn(brand.HEAD, head, path.name)
            self.assertNotIn("og:image", body, path.name)

    def test_absent_option(self):
        with self.assertRaises(FileNotFoundError):
            brand.shapes("absent")


if __name__ == "__main__":
    unittest.main()
