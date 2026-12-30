"""Deterministic Carry arithmetic, unchanged text and render regressions."""
from pathlib import Path
import random
import re
import sys
import tempfile
import unittest

from fontTools.ttLib import TTFont
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from test_layout_assets import Shaper

TTF = ROOT / "fonts-ttf/SmartOT-Carry.ttf"
WOFF2 = ROOT / "fonts/SmartOT-Carry.woff2"
STATE = re.compile(r"carry\.b(\d)\.r(\d)\.c([01])\.l([01])$")


def assert_arithmetic(test, shaper, a, b):
    text = f"add[{a}+{b}]"
    shaped = shaper.run(text)
    raw = shaper.run(text, False)
    parsed = [STATE.fullmatch(g[0]) for g in shaped]
    states = [tuple(map(int, m.groups())) for m in parsed if m]
    test.assertEqual(len(states), len(a), text)
    test.assertEqual([g[1] for g in shaped], [g[1] for g in raw], text)
    test.assertTrue(all(not g[0].startswith("carry.") for g in raw), text)
    test.assertEqual([g[0] for g in shaped[:3]], [g[0] for g in raw[:3]], text)
    test.assertEqual(shaped[3][0], f"carry.open{len(a)}", text)
    test.assertEqual([g[0] for g in shaped[4:5+len(a)]],
                     [g[0] for g in raw[4:5+len(a)]], text)
    test.assertEqual(shaped[-1][0], raw[-1][0], text)
    test.assertEqual([g[2] for g in shaped], [g[2] for g in raw], text)
    carry = 0
    for aval, bval, (saved_b, digit, outgoing, lead) in reversed(list(zip(a, b, states))):
        test.assertEqual(saved_b, int(bval), text)
        carry, result = divmod(int(aval) + int(bval) + carry, 10)
        test.assertEqual((digit, outgoing), (result, carry), text)
    test.assertEqual(states[0][3], carry, text)
    test.assertTrue(all(not r[3] for r in states[1:]), text)
    result = ("1" if carry else "") + "".join(str(r[1]) for r in states)
    test.assertEqual(result, str(int(a)+int(b)).zfill(len(a)), text)


class CarryTests(unittest.TestCase):
    def test_native_shaping_and_woff2_roundtrip(self):
        cases = [(str(a), str(b)) for a in range(10) for b in range(10)]
        rng = random.Random(20261230)
        for width in range(2, 6):
            cases += [("9"*width, str(1).zfill(width)), ("9"*width, "9"*width),
                      ("0"*width, "0"*width), ("0"*width, "9"*width)]
            cases += [(f"{rng.randrange(10**width):0{width}d}",
                       f"{rng.randrange(10**width):0{width}d}") for _ in range(500)]
        cases += [("7382", "4956"), ("10001", "09099"), ("11111","88889")]
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp) / "web.ttf"
            with TTFont(WOFF2) as font:
                font.flavor = None
                font.save(web)
            for path in (TTF, web):
                with Shaper(path) as shaper:
                    for a, b in cases:
                        assert_arithmetic(self, shaper, a, b)
                    for text in ("add[1+2", "add[1+22]", "add[1+]", "add[+1]", "add[]",
                                 "add[123456+123456]", "add[12 +34]", "add[12+ 34]",
                                 "add[-1+2]", "ADD[1+2]", "add[１+２]", "add[1.2+3.4]",
                                 "xadd[1+2]", "add[1+2]x", "_add[1+2]", "add[1+2]_",
                                 "éadd[1+2]", "add[1+2]é", "9add[1+2]", "add[1+2]9",
                                 "AV To Wa A\u0301"):
                        self.assertEqual(shaper.run(text), shaper.run(text, False), text)
                    multi = shaper.glyphs("(add[1+2]) add[9+9].")
                    self.assertEqual(sum(bool(STATE.fullmatch(g)) for g in multi), 2)
        print(f"Carry verified on {len(cases)} arithmetic cases per asset (native and WOFF2).")

    def test_layout_and_freetype(self):
        with TTFont(TTF) as font:
            self.assertTrue({"GPOS","GDEF","GSUB","COLR","CPAL"}.issubset(font.keys()))
            for name in font.getGlyphOrder():
                if STATE.fullmatch(name):
                    self.assertEqual(font["hmtx"][name][1], font["glyf"][name].xMin)
            self.assertGreaterEqual(-font["hhea"].descent, 490)
        with Shaper(TTF) as shaped, Shaper(ROOT / "base/SmartOT-Base.ttf") as base:
            for probe in ("AV", "To", "Ta", "Wa", "r.", "office", "waffle",
                          "A\u0301\u0308", "i\u0327"):
                self.assertEqual([r[1:] for r in shaped.run(probe, False)],
                                 [r[1:] for r in base.run(probe, False)], probe)
        try:
            from PIL import features, Image, ImageDraw, ImageFont
        except ImportError:
            self.skipTest("Pillow unavailable; native shaping tests still run")
        if not features.check_feature("raqm"):
            self.skipTest("RAQM unavailable; native shaping tests still run")
        font = ImageFont.truetype(str(TTF), 100, layout_engine=ImageFont.Layout.RAQM)
        im = Image.new("RGBA", (1000, 200), (255,255,255,255))
        d = ImageDraw.Draw(im)
        d.text((10,10), "add[7382+4956]", font=font, fill="black", embedded_color=True)
        pixels = im.getcolors(100000)
        colors = {rgba for count,rgba in pixels if count > 4}
        self.assertIn((0x0E,0x7A,0x3D,255), colors)
        self.assertIn((0,0x57,0xB8,255), colors)
        self.assertGreater(font.getbbox("add[7382+4956]")[3],
                           font.getbbox("add[7382+4956]", features=["-calt"])[3])


if __name__ == "__main__":
    unittest.main()
