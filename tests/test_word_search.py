"""WordSearch: native HarfBuzz and FreeType checks against an independent oracle."""
from itertools import product
from pathlib import Path
import random
import sys
import tempfile
import unittest
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper
FONT=ROOT/"fonts-ttf/SmartOT-WordSearch.ttf"
WOFF=ROOT/"fonts/SmartOT-WordSearch.woff2"
BASE=ROOT/"base/SmartOT-Base.ttf"
ABC="ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def oracle(term,grid):
    out=[0]*16
    for bit,dr,dc in ((1,0,1),(2,1,0)):
        for r,c in product(range(4),repeat=2):
            coords=[(r+dr*i,c+dc*i) for i in range(len(term))]
            if any(not (0<=x<4 and 0<=y<4) for x,y in coords):continue
            indices=[4*x+y for x,y in coords]
            text="".join(grid[i] for i in indices)
            if text in (term,term[::-1]):
                for i in indices:out[i]|=bit
    return out

def raw(term,grid):
    return "find["+term+"]:"+"/".join(grid[i:i+4] for i in range(0,16,4))

def check(test,s,term,grid):
    source=raw(term,grid)
    shaped=s.run(source)
    styles=oracle(term,grid)
    actual=[g[0] for g in shaped if g[0].startswith("ws.cell")]
    expected=[f"ws.cell{i}.{v}.h{styles[i]}" for i,v in enumerate(grid)]
    test.assertEqual(actual,expected,source)
    test.assertEqual(len(shaped),len(source),source)
    test.assertEqual([x[1] for x in shaped],list(range(len(source))),source)
    test.assertFalse(any(g[0].startswith(("ws.s2","ws.s3","ws.t2","ws.t3")) for g in shaped),source)
    cells=[g for g in shaped if g[0].startswith("ws.cell")]
    test.assertEqual([g[2] for g in cells],[0]*15+[1060],source)

class WordSearchTests(unittest.TestCase):
    def test_explicit_and_random_grids(self):
        cases=[("CAT","CATXABCTTAXAXCAT"),("DOG","GODXOOXXDXXXABCD"),
               ("IT","ITTIABCDTITIXYZT"),("AA","A"*16),("AAA","A"*16),
               ("ZZ","A"*16),("ZXQ","ZXQZZXXXQXXXYZQZ")]
        rng=random.Random(3017)
        # Exercise arbitrary alphabet and intentionally match every position,
        # every direction, and both term lengths. Other cells random.
        for n in (2,3):
            for dr,dc in [(0,1),(0,-1),(1,0),(-1,0)]:
                for r,c in product(range(4),repeat=2):
                    coords=[(r+dr*i,c+dc*i) for i in range(n)]
                    if not all(0<=x<4 and 0<=y<4 for x,y in coords):continue
                    for _ in range(8):
                        term="".join(rng.choices(ABC,k=n))
                        grid=rng.choices(ABC,k=16)
                        for (x,y),value in zip(coords,term):grid[4*x+y]=value
                        cases.append((term,"".join(grid)))
            for _ in range(400):
                # Dense alphabet enables accidental multiple intersections.
                alphabet=rng.sample(ABC,rng.randint(2,7))
                cases.append(("".join(rng.choices(alphabet,k=n)),
                              "".join(rng.choices(alphabet,k=16))))
        with Shaper(FONT) as s, Shaper(BASE) as base:
            for term,grid in cases:
                check(self,s,term,grid)
                t=raw(term,grid)
                self.assertEqual(s.run(t,False),base.run(t,False),t)

    def test_malformed_and_ordinary(self):
        malformed=["find[A]:ABCD/EFGH/IJKL/MNOP","find[ABCD]:ABCD/EFGH/IJKL/MNOP",
                   "find[cat]:ABCD/EFGH/IJKL/MNOP","find[CA2]:ABCD/EFGH/IJKL/MNOP",
                   "find[CAT]:ABC/EFGH/IJKL/MNOP","find[CAT]:ABCDE/EFGH/IJKL/MNOP",
                   "find[CAT]:ABCD/EFGH/IJKL/MNO","find[CAT]:ABCD/EFGH/IJKL/MNOPQ",
                   "find[CAT]:ABCD/EFGH/IJKL/MNOP/QRST","find[CAT]ABCD/EFGH/IJKL/MNOP",
                   "find[CAT]:ABcD/EFGH/IJKL/MNOP","find[CAT]:ABCD/EFGH/IJKL/ MNOP",
                   "xfind[CAT]:ABCD/EFGH/IJKL/MNOP","find[CAT]:ABCD/EFGH/IJKL/MNOPx"]
        with Shaper(FONT) as s, Shaper(BASE) as base:
            for t in malformed:
                self.assertEqual(s.run(t),s.run(t,False),t)
            for t in ["ordinary words","AVATAR To","Vítejte","Find the CAT."]:
                self.assertEqual(s.run(t),base.run(t),t)
            text=raw("CAT","CATXABCTTAXAXCAT")+" "+raw("DOG","GODXOOXXDXXXABCD")
            self.assertEqual(len([v for v in s.run(text) if v[0].startswith("ws.cell")]),32)
        with TTFont(FONT) as f:
            self.assertIn("GPOS",f);self.assertIn("GDEF",f)

    def test_woff2_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"ws.ttf"
            try:f=TTFont(WOFF)
            except ImportError:self.skipTest("WOFF2 requires Brotli")
            with f:f.flavor=None;f.save(out)
            with Shaper(out) as s:check(self,s,"CAT","CATXABCTTAXAXCAT")

    def test_actual_grid_colours(self):
        try:from PIL import Image,ImageDraw,ImageFont,features
        except ImportError:self.skipTest("Pillow unavailable")
        if not features.check_feature("raqm"):self.skipTest("Pillow lacks RAQM shaping")
        font=ImageFont.truetype(str(FONT),180)
        text=raw("CAT","CATXABCTTAXAXCAT")
        image=Image.new("RGB",(800,260),"white")
        ImageDraw.Draw(image).text((20,170),text,font=font,fill="black",
                         anchor="ls",embedded_color=True)
        colours={(188,226,217),(249,222,179),(218,201,240)}
        result=set(image.getdata())
        self.assertTrue(colours <= result)
        # Each cell background matches its oracle style in an actual crop.
        with Shaper(FONT) as s:
            shaped=s.run(text); prefix=sum(g[2] for g in shaped if g[1]<text.index(":")+1)
        for i,style in enumerate(oracle("CAT","CATXABCTTAXAXCAT")):
            x=20+(prefix+20+260*(i%4))*.18
            y=170-(540-260*(i//4)+211)*.18
            pixels=set(image.crop((round(x),round(y),round(x+43),round(y+43))).getdata())
            expected={1:(188,226,217),2:(249,222,179),3:(218,201,240)}
            self.assertEqual(pixels & colours,{expected[style]} if style else set(),i)

if __name__=="__main__":unittest.main()
