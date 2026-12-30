"""Real HarfBuzz/FreeType tests for Nested's bounded font-internal parser."""
import random
from itertools import product
from pathlib import Path
import tempfile
import unittest
from fontTools.ttLib import TTFont
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from test_layout_assets import Shaper

FONT = ROOT / "fonts-ttf/SmartOT-Nested.ttf"
WOFF = ROOT / "fonts/SmartOT-Nested.woff2"
BASE = ROOT / "base/SmartOT-Base.ttf"
OPEN, CLOSE = "([{", ")]}"
BRACKETS = OPEN+CLOSE

def reference(text):
    """Ordinary explicit stack oracle, independent of the GSUB implementation."""
    answers = [None] * len(text)
    stack = []
    poisoned = False
    for i,c in enumerate(text):
        if c == "α":
            # Unsupported glyph starts a new independent segment.
            stack = []
            poisoned = False
        if c not in BRACKETS:
            continue
        answers[i] = ".nestError"
        if poisoned:
            continue
        if c in OPEN:
            if len(stack) >= 3:
                poisoned = True
            else:
                stack.append((i, OPEN.index(c)))
        elif stack and stack[-1][1] == CLOSE.index(c):
            depth = len(stack)
            j,_ = stack.pop()
            answers[i] = answers[j] = ".nest"+str(depth)
    return answers

def check_shape(test, shaper, text):
    on = shaper.run(text)
    raw = shaper.run(text, False)
    expected = reference(text)
    names = [glyph + (style or "") for (glyph,*_), style in zip(raw, expected)]
    test.assertEqual(len(on), len(raw), text)
    test.assertEqual([x[0] for x in on], names, text)
    test.assertEqual([x[1] for x in on], [x[1] for x in raw], text)
    # Error/colour glyphs retain the base advance. Bracket positions with
    # pair positioning may legitimately differ for decorated glyphs.
    test.assertEqual([x[2] for x in on], [x[2] for x in raw], text)

class NestedTests(unittest.TestCase):
    def test_stack_oracle(self):
        cases = ["x = ([a + (b × c)])", "x = ([a + (b × c)]", "x = ([a + b})]",
                 "x = ((((a))))", "x = [a (b} c)]", "x = (a α b) [c]",
                 "x = (české [písmo])", "x = (a [b] c) {d}",
                 "x = (a " + "b"*512 + ")",
                 "x = (a [b] c) [{(d)}]", "x = {[(a)]} (b)",
                 "x = (a " + "(b) "*150 + "c)"]
        # Exhaust short words over every bracket type, then fuzz longer.
        cases.extend("x " + "".join(seq) + " y"
                     for n in range(1,6) for seq in product(BRACKETS, repeat=n))
        rng=random.Random(920)
        cases.extend("x "+ "".join(rng.choices(BRACKETS+" ab×", k=rng.randrange(1,80)))+" y"
                     for _ in range(2000))
        with Shaper(FONT) as shaper:
            for text in cases: check_shape(self,shaper,text)

    def test_base_layout_and_inactive_feature(self):
        with Shaper(FONT) as s, Shaper(BASE) as base:
            for text in ["AVATAR To Wa", "ordinary words", "Vítejte",
                         "Teď (AV) a [To]", "AV A\u0301"]:
                self.assertEqual(s.run(text,False),base.run(text,False))
            for text in ["AVATAR To Wa", "ordinary words", "Vítejte", "AV A\u0301"]:
                self.assertEqual(s.run(text),base.run(text))
        with TTFont(FONT) as f:
            self.assertIn("GPOS",f)
            self.assertIn("GDEF",f)

    def test_woff2_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            font = Path(tmp)/"Nested.ttf"
            try:
                f = TTFont(WOFF)
            except ImportError:
                self.skipTest("WOFF2 requires Brotli")
            with f:
                f.flavor = None
                f.save(font)
            with Shaper(font) as s:
                for t in ["x = ([a + (b × c)])","x = ([a + b})]","x = ((((a))))"]:
                    check_shape(self,s,t)

    def test_freetype_embedded_colours(self):
        try:
            from PIL import Image,ImageDraw,ImageFont,features
        except ImportError:
            self.skipTest("Pillow unavailable")
        if not features.check_feature("raqm"):
            self.skipTest("Pillow lacks RAQM shaping")
        font=ImageFont.truetype(str(FONT),90)
        def pixels(t, enabled=True):
            image = Image.new("RGB",(1200,180),"white")
            ImageDraw.Draw(image).text((20,0), t, font=font, fill="black",
                      features=["calt" if enabled else "-calt"],embedded_color=True)
            return set(image.getdata())
        teal,blue,violet,red=(0,110,108),(34,86,180),(134,62,163),(205,40,43)
        colours={teal,blue,violet,red}
        self.assertEqual(pixels("x = ([a + (b × c)])") & colours,{teal,blue,violet})
        self.assertEqual(pixels("x = ([a + (b × c)]") & colours,{red,blue,violet})
        self.assertEqual(pixels("x = ([a + b})]") & colours,{blue,red})
        self.assertEqual(pixels("x = ((((a))))") & colours,{red})
        self.assertEqual(pixels("x = ([a + (b × c)])",False) & colours,set())

if __name__=="__main__":
    unittest.main()
