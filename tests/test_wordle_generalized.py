"""Exact arbitrary five-letter scoring with duplicate letters and guards."""
from itertools import product
from pathlib import Path
import random
import string
import sys
import tempfile
import unittest
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper

def expected(guess,answer):
    # Independent reference, remove greens, then consume answer occurrences.
    remainder=list(answer)
    out=["grey"]*5
    for i,c in enumerate(guess):
        if answer[i]==c:out[i]="green";remainder[i]=None
    for i,c in enumerate(guess):
        if out[i]!="green" and c in remainder:
            out[i]="yellow";remainder[remainder.index(c)]=None
    return out

class WordleGeneralTests(unittest.TestCase):
    def test_scoring_and_boundaries(self):
        cases=[("".join(p[:5]),"".join(p[5:])) for p in product("AB",repeat=10)]
        rng=random.Random(20261230)
        for alphabet in ("ABC","ABCDE",string.ascii_uppercase):
            cases.extend(("".join(rng.choices(alphabet,k=5)),"".join(rng.choices(alphabet,k=5))) for _ in range(1000))
        with tempfile.TemporaryDirectory() as tmp:
            web=Path(tmp)/"web.ttf"
            with TTFont(ROOT/"fonts/SmartOT-Wordle.woff2") as f:f.flavor=None;f.save(web)
            for path in (ROOT/"fonts-ttf/SmartOT-Wordle.ttf",web):
                with Shaper(path) as s:
                    for idx,(a,b) in enumerate(cases):
                        if idx%2:a,b=a.lower(),b.lower()
                        text=a+"/"+b;shape=s.glyphs(text)
                        self.assertEqual([x.rsplit(".",1)[-1] for x in shape[:5]],expected(a,b),text)
                        self.assertEqual(shape[5:],[r[0] for r in s.run(text,False)][5:],text)
                        self.assertEqual([r[1] for r in s.run(text)],[r[1] for r in s.run(text,False)],text)
                    for text in ("XCRANE/SLATE","CRANE/SLATEX","CRANE/SLATE/MORE","aCRANE/SLATE",
                                 "1CRANE/SLATE","_CRANE/SLATE","ÉCRANE/SLATE","CRANE/SLATE_",
                                 "CRANE/SLATEé","CRANE/slate","ABcDE/ABCDE","ABCD/ABCDE",
                                 "ABCDE/ABCD","ABCDEF/ABCDE","ABCDE/ABCDEF","ABCDE /ABCDE"):
                        self.assertEqual(s.run(text),s.run(text,False),text)
                    both=s.glyphs("(ZZZZZ/AZZAZ) abcde/edcba.")
                    self.assertEqual(sum(g.endswith(".green") for g in both),4)
        print(f"Verified {len(cases)} arbitrary Wordle cases per asset.")
if __name__=="__main__":unittest.main()
