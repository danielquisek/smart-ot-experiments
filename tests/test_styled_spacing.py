"""Actual Inter variable-instance kerning and transformed metrics checks."""
from pathlib import Path
import sys
import tempfile
import unittest

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper

BASE=ROOT/"base/SmartOT-Base.ttf"
VF=ROOT/"base/Inter-Variable.ttf"
NAMES=("QuestionDoubt","ReadingLevel")

def deltas(shaper,font,text,on=True):
    return [adv-font["hmtx"][g][0] for g,_,adv,*_ in shaper.run(text,on)]

class StyledSpacingTests(unittest.TestCase):
    def test_native_source_exact_pairs_and_mixed_styles(self):
        # Independent HarfBuzz reference: static wght300/opsz14 source with
        # actual variable GPOS deltas applied; compare normalized pair kern
        # separately from intentional slant/mono advance changes.
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"light.ttf"
            vf=TTFont(VF)
            opt=subset.Options();opt.layout_features=["kern"]
            ss=subset.Subsetter(opt);ss.populate(text="AVToWaMaybeMAYBEperhapspossibly? .")
            ss.subset(vf)
            inst=instantiateVariableFont(vf,{"wght":300,"opsz":14},inplace=False)
            inst.save(src)
            sf=1000/inst["head"].unitsPerEm
            with Shaper(src) as ref, Shaper(BASE) as base,TTFont(BASE) as bf:
                for name, examples in (("QuestionDoubt",("maybe","perhaps","MAYBE","possibly?")),
                                      ("ReadingLevel",("AV","To","Wa"))):
                    ttf=ROOT/"fonts-ttf"/f"SmartOT-{name}.ttf"
                    web=ROOT/"fonts"/f"SmartOT-{name}.woff2"
                    webttf=Path(tmp)/f"{name}.ttf"
                    with TTFont(web) as f:f.flavor=None;f.save(webttf)
                    for path in (ttf,webttf):
                        with Shaper(path) as sh,TTFont(path) as f:
                            for text in examples:
                                expected=[round(x*sf) for x in deltas(ref,inst,text)]
                                observed=deltas(sh,f,text)
                                self.assertEqual(len(expected),len(observed))
                                self.assertTrue(all(abs(a-b)<=1 for a,b in zip(expected,observed)),(name,text,expected,observed))
                            # Mixed light/unmodified punctuation follows average
                            # of source instance and base, not an arbitrary regular copy.
                            text="A?" if name=="QuestionDoubt" else "AV."
                            # A? only the question mark is styled; AV. first pair
                            # light-light, V/period crosses styles.
                            if name=="ReadingLevel":
                                expected=round((deltas(ref,inst,text)[1]*sf+deltas(base,bf,text)[1])/2)
                                actual=deltas(sh,f,text)[1]
                            else:
                                expected=round((deltas(ref,inst,text)[0]*sf+deltas(base,bf,text)[0])/2)
                                actual=deltas(sh,f,text)[0]
                            self.assertLessEqual(abs(expected-actual),1,(text,expected,actual))
                            for text in ("AV","To","Wa","Really?","ordinary words","A\u0301\u0308",
                                         "i\u0327","perhaps maybe","the quick brown"):
                                self.assertEqual([r[1:] for r in sh.run(text,False)],
                                                 [r[1:] for r in base.run(text,False)],(name,text))
                            # Neither word spaces nor unstyled runs are altered.
                            self.assertEqual(f["hmtx"]["space"],bf["hmtx"]["space"])
                            self.assertEqual([r[1:] for r in sh.run("Regular upright",True)],
                                             [r[1:] for r in base.run("Regular upright",False)],name)

    def test_outline_bearings_and_fixed_cells(self):
        for name,suffix in (("QuestionDoubt",".doubt"),("ReadingLevel",".mono")):
            with TTFont(ROOT/"fonts-ttf"/f"SmartOT-{name}.ttf") as f:
                for g in f.getGlyphOrder():
                    if not g.endswith(suffix):continue
                    glyph=f["glyf"][g];adv,lsb=f["hmtx"][g]
                    self.assertEqual(lsb,glyph.xMin,g)
                    margin=12 if name=="QuestionDoubt" else 23
                    self.assertGreaterEqual(lsb,margin,g)
                    self.assertGreaterEqual(adv-glyph.xMax,margin,g)
                    if suffix==".mono":self.assertEqual(adv,680,g)
        with Shaper(ROOT/"fonts-ttf/SmartOT-ReadingLevel.ttf") as sh:
            for text in ("WWWWWWWWW","mmmmmmmmm","AVeryLongWord","photosynthesis"):
                self.assertTrue(all(g.endswith(".mono") and adv==680 for g,_,adv,*_ in sh.run(text)),text)

if __name__=="__main__":
    unittest.main()
