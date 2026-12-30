"""Verify every selectable Rewrite pair on the compiled fonts."""
from itertools import product
from pathlib import Path
import random
import sys
import tempfile
import unittest

from fontTools.ttLib import TTFont
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments/rewrite"))
from test_layout_assets import Shaper
from build_rewrite import ALPHABET, MAX_BODY

TTF = ROOT / "fonts-ttf/SmartOT-Rewrite.ttf"
WEB = ROOT / "fonts/SmartOT-Rewrite.woff2"

def run_rule(test, shaper, cmap, a, b, body):
    head = f"rewrite[{a}>{b}|"
    source = head + body + "]"
    expected_text = head + body.replace(a, b) + "]"
    shaped = shaper.run(source)
    raw = shaper.run(source, False)
    expected_pos = shaper.run(expected_text, False)
    test.assertEqual(len(shaped), len(source), source)
    test.assertEqual([x[1] for x in shaped], [x[1] for x in raw], source)
    test.assertEqual([x[1:] for x in shaped], [x[1:] for x in expected_pos], source)
    expected = [cmap[ord(c)] for c in head] + [
        f"rewrite.result.u{ord(b):02X}" if c == a else cmap[ord(c)] for c in body
    ] + [cmap[ord("]")]]
    test.assertEqual([r[0] for r in shaped], expected, source)
    test.assertEqual([r[0] for r in raw], [cmap[ord(c)] for c in source], source)


class RewriteTests(unittest.TestCase):
    def test_exhaustive_rules_and_boundaries(self):
        rng = random.Random(20261230)
        cases = []
        for a,b in product(ALPHABET, repeat=2):
            # Each selected rule has both positive and negative body cases,
            # including repeated occurrences and identity substitutions.
            other = ALPHABET[(ALPHABET.index(a)+1) % len(ALPHABET)]
            cases.append((a,b,a + other + a + b + a))
        for _ in range(500):
            a,b = rng.choices(ALPHABET, k=2)
            body = "".join(rng.choices(ALPHABET, k=rng.randrange(1, MAX_BODY+1)))
            cases.append((a,b,body))
        cases += [(" ","-","First Last"),("/","-","2026/12/30"),("0","X","Ref 000 123"),
                  ("a","b","a"*MAX_BODY),("A","X","A"),("1"," ","a1b1"),
                  (" ","_"," "*MAX_BODY),("a","a","a"*MAX_BODY)]
        with tempfile.TemporaryDirectory() as tmp:
            web = Path(tmp)/"web.ttf"
            with TTFont(WEB) as w:
                w.flavor = None
                w.save(web)
            for path in (TTF,web):
                with TTFont(path) as tt:
                    cmap = tt.getBestCmap()
                with Shaper(path) as s:
                    for a,b,body in cases:
                        run_rule(self,s,cmap,a,b,body)
                    malformed = [
                        "rewrite[A>B|]", "rewrite[A>B|ABC", "rewrite[A>B|"+ "A"*33 +"]",
                        "rewrite[AA>B|AAA]", "rewrite[A>BB|AAA]", "rewrite[>B|A]",
                        "rewrite[A>|A]", "rewrite[A>B|A|B]", "rewrite[A>B|A>B]",
                        "rewrite[A>B|A[B]", "rewrite[ö>B|AAA]", "rewrite[A>ö|AAA]",
                        "rewrite[A>B|AéB]", "rewrite[A>B|A\tB]",
                        "xrewrite[A>B|A]", "rewrite[A>B|A]x", "_rewrite[A>B|A]",
                        "rewrite[A>B|A]_", "érewrite[A>B|A]", "rewrite[A>B|A]é",
                        "REWRITE[A>B|AAA]", "rewrite[A=>B|AAA]", "ordinary ABA text"
                    ]
                    for text in malformed:
                        self.assertEqual(s.run(text),s.run(text,False),text)
                    multi=s.glyphs("(rewrite[A>B|ABA]) rewrite[B>C|BBB].")
                    self.assertEqual(multi.count("rewrite.result.u42"),2)
                    self.assertEqual(multi.count("rewrite.result.u43"),3)
        print(f"Rewrite verified {len(ALPHABET)**2} selectable pairs plus boundaries and random bodies; {len(cases)} cases per asset.")

    def test_render_and_layout(self):
        with TTFont(TTF) as tt:
            self.assertTrue({"GSUB","GPOS","GDEF","COLR","CPAL"}.issubset(tt.keys()))
            cmap=tt.getBestCmap()
            for c in ALPHABET:
                name=f"rewrite.result.u{ord(c):02X}"
                self.assertEqual(tt["hmtx"][name],tt["hmtx"][cmap[ord(c)]])
                self.assertEqual(tt["glyf"][name].components[0].glyphName,cmap[ord(c)])
        with Shaper(TTF) as s, Shaper(ROOT/"base/SmartOT-Base.ttf") as base:
            for probe in ("AV", "To", "Ta", "r.", "office", "A\u0301\u0308", "i\u0327"):
                self.assertEqual([r[1:] for r in s.run(probe,False)],
                                 [r[1:] for r in base.run(probe,False)])
        try:
            from PIL import features,ImageFont,Image,ImageDraw
        except ImportError:
            self.skipTest("Pillow unavailable; native shaping verified separately")
        if not features.check_feature("raqm"):
            self.skipTest("Pillow RAQM unavailable; native shaping verified separately")
        ft=ImageFont.truetype(str(TTF),70,layout_engine=ImageFont.Layout.RAQM)
        im=Image.new("RGBA",(1100,150),"white")
        ImageDraw.Draw(im).text((12,12),"rewrite[/>-|2026/12/30]",font=ft,
                                 fill="black",embedded_color=True)
        self.assertIn((0,0x57,0xB8,255),{color for n,color in im.getcolors(100000) if n>4})


if __name__=="__main__":
    unittest.main()
