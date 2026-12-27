"""Shape genuine input with Kasra, then compare against explicitly written Persian."""

import sys
import unittest
from pathlib import Path
import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reference import fix, m


def load(name):
    return hb.Font(hb.Face((ROOT / "docs/fonts" / name).read_bytes()))


font = load("Kasra.ttf")
plain = load("Vazirmatn.ttf")


def shape(face, text, weight=400):
    face.set_variations({"wght": weight})
    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction = "rtl"
    buf.script = "Arab"
    buf.language = "fa"
    hb.shape(face, buf)
    return [
        (g.codepoint, p.x_advance, p.x_offset, p.y_offset)
        for g, p in zip(buf.glyph_infos, buf.glyph_positions)
    ]


class TestKasra(unittest.TestCase):
    def compare(self, text, expected, weight):
        self.assertEqual(fix(text), expected)
        got = shape(font, text, weight)
        self.assertTrue(all(g[0] < plain.face.glyph_count for g in got))
        self.assertEqual(got, shape(plain, expected, weight))

    def test_examples(self):
        for text, expected in [
            ("کتابه من کجاست؟", "کتابِ من کجاست؟"),
            ("این کتابه خیلی خوبه", "این کتابه خیلی خوبه"),
            ("کتابه من روی میزه", "کتابِ من روی میزه"),
            ("کتاب‌هایه بچه‌ها", "کتاب‌هایِ بچه‌ها"),
            ("قیمته این گوشی چنده؟", "قیمتِ این گوشی چنده؟"),
            ("خونه ما خیلی بزرگه", "خونه ما خیلی بزرگه"),
            ("کتابِ من", "کتابِ من"),
        ]:
            for w in [100, 400, 700, 900]:
                with self.subTest(text=text, weight=w):
                    self.compare(text, expected, w)

    def test_phrase_table(self):
        for pair in m["pairs"]:
            x, y = pair.split()
            text = x + "ه " + y
            self.compare(text, fix(text), 400)
