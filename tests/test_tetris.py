"""Native falling-block regression checks using an independent board model."""
from collections import deque
import ctypes.util
from io import BytesIO
from pathlib import Path
import random
import sys
import tempfile
import unittest

from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
TTF=ROOT/"fonts-ttf"/"SmartOT-Tetris.ttf"
WOFF2=ROOT/"fonts"/"SmartOT-Tetris.woff2"
BASE=ROOT/"base"/"SmartOT-Base.ttf"
sys.path.insert(0,str(ROOT/"src"))
if ctypes.util.find_library("harfbuzz"):
    from test_layout_assets import Shaper
else:
    Shaper=None

ORDER="IJLSTZO"
# Independent ASCII row definitions, bottom row first.
PICTURES={"I":("####",),"J":("###","..#"),"L":("###","#.."),
          "S":("##.",".##"),"T":("###",".#."),"Z":(".##","##."),
          "O":("##","##")}
def orientations(piece):
    cells={(x,y) for y,row in enumerate(PICTURES[piece]) for x,c in enumerate(row) if c=="#"}
    result=[]
    for _ in range(4):
        norm=frozenset((x-min(a for a,b in cells),y-min(b for a,b in cells)) for x,y in cells)
        if norm not in result:result.append(norm)
        cells={(y,-x) for x,y in cells}
    return result
SHAPES={p:orientations(p) for p in ORDER}
MOVES="LRTDH"

def cells(p,r,x,y):
    return frozenset((a+x,b+y) for a,b in SHAPES[p][r])

def can(board,p,r,x,y):
    occupied=cells(p,r,x,y)
    return not occupied&board and all(0<=a<4 and 0<=b<4 for a,b in occupied)

def spawn(board,p,score):
    width=1+max(x for x,y in SHAPES[p][0])
    height=1+max(y for x,y in SHAPES[p][0])
    x,y=(4-width)//2,4-height
    return (board,p,0,x,y,score) if can(board,p,0,x,y) else (board,"over",0,0,0,score)

START=spawn(frozenset(),"I",0)

def advance(state,cmd):
    board,p,r,x,y,score=state
    if p not in ORDER:return state
    if cmd in "LR":
        newx=x+(-1 if cmd=="L" else 1)
        return (board,p,r,newx,y,score) if can(board,p,r,newx,y) else state
    if cmd=="T":
        rr=(r+1)%len(SHAPES[p])
        # Rotation tries the documented fixed offsets in this order.
        for dx,dy in [(0,0),(0,-1),(-1,0),(1,0),(-2,0),(-3,0),(0,-2),(0,-3),(-1,-1),(-1,-2),(-1,-3)]:
            if can(board,p,rr,x+dx,y+dy):return board,p,rr,x+dx,y+dy,score
        return state
    if cmd=="D" and can(board,p,r,x,y-1):
        return board,p,r,x,y-1,score
    if cmd=="H":
        while can(board,p,r,x,y-1):y-=1
    full=board|cells(p,r,x,y)
    lines={yy for yy in range(4) if all((xx,yy) in full for xx in range(4))}
    score+=len(lines)
    rest=frozenset((xx,yy-sum(z<yy for z in lines)) for xx,yy in full if yy not in lines)
    if score>=6:return rest,"win",0,0,0,score
    return spawn(rest,ORDER[(ORDER.index(p)+1)%7],score)

def name(s,kind):
    board,p,r,x,y,score=s
    bitmask=sum(1<<(4*yy+xx) for xx,yy in board)
    return f"tet.{kind}.{bitmask:04X}.{p}.{r}.{x}.{y}.{score}"

def expected(moves,spaced):
    s=START;out=[name(s,"state")]
    for i,c in enumerate(moves):
        if i and spaced:out.append("tet.space")
        s=advance(s,c)
        out.append(name(s,"state"))
    out.append(name(s,"frame"))
    return out


@unittest.skipUnless(Shaper,"native HarfBuzz not installed")
class TetrisShaping(unittest.TestCase):
    def assert_game(self,font,moves,spaced=False):
        text="tetris["+(" " if spaced else "").join(moves)+"]"
        run=font.run(text)
        self.assertEqual([r[0] for r in run],expected(moves,spaced),text)
        self.assertEqual([r[2] for r in run],[0]*(len(run)-1)+[1390],text)
        self.assertTrue(all(r[3:]==(0,0,0) for r in run),text)
        self.assertFalse(any(g[0].startswith("tet.") for g in font.run(text,False)),text)

    def test_examples_clears_and_terminal(self):
        with Shaper(TTF) as font:
            for cmd in ("","T","L","R","D","H","HH","TD","HRHTHRTTDRHTHRHD"):
                self.assert_game(font,cmd)
                self.assert_game(font,cmd,True)
            self.assertEqual(font.glyphs("tetris[H]")[-1],"tet.frame.0000.J.0.0.2.1")
            self.assertEqual(font.glyphs("tetris[HH]")[-1],"tet.frame.0047.L.0.0.2.1")
            self.assertIn(".over.",font.glyphs("tetris[TD]")[-1])
            self.assertIn(".win.",font.glyphs("tetris[HRHTHRTTDRHTHRHD]")[-1])
            self.assertEqual(font.glyphs("tetris[TD]")[-1],font.glyphs("tetris[TDLRTHD]")[-1])
            self.assertEqual(font.glyphs("tetris[HRHTHRTTDRHTHRHD]")[-1],font.glyphs("tetris[HRHTHRTTDRHTHRHDH]")[-1])

    def test_complete_reachable_graph(self):
        paths={START:""};queue=deque([START])
        while queue:
            s=queue.popleft()
            for c in MOVES:
                dest=advance(s,c)
                if dest not in paths:
                    paths[dest]=paths[s]+c
                    queue.append(dest)
        self.assertEqual(len(paths),473)
        self.assertEqual({s[1] for s in paths},set(ORDER)|{"win","over"})
        self.assertTrue(all(len(p)<48 for p in paths.values()))
        with Shaper(TTF) as font:
            for path in paths.values():
                for c in MOVES:
                    self.assert_game(font,path+c)
                    self.assert_game(font,path+c,True)

    def test_bounds_invalid_and_reset(self):
        rng=random.Random(5822)
        with Shaper(TTF) as font,Shaper(BASE) as base:
            for n in range(1,49):
                for _ in range(5):
                    self.assert_game(font,"".join(rng.choices(MOVES,k=n)),rng.choice([True,False]))
            bad=("xtetris[H]","tetris[H]x","tetris[h]","Tetris[H]","tetris[H",
                 "tetris[ X]","tetris[ H]","tetris[H ]","tetris[HT H]","tetris[H  T]",
                 "tetris[H\nT]","tetris[H\tT]","tetris["+"H"*49+"]","tetris["+" ".join("H"*49)+"]")
            for text in bad:self.assertEqual(font.run(text),font.run(text,False),text)
            for text in ("AV To Wa office","A\u0301\u0308","i\u0327","Tetris","tetris[HH]"):
                self.assertEqual(font.run(text,False),base.run(text,False),text)
            self.assertEqual([g for g in font.glyphs("tetris[HH] tetris[]") if g.startswith("tet.frame")],
                             [font.glyphs("tetris[HH]")[-1],font.glyphs("tetris[]")[-1]])

    def test_woff2_gsub_gpos_gdef_parity(self):
        try:
            with TTFont(WOFF2) as w,TTFont(TTF) as f,TTFont(BASE) as b:
                self.assertEqual(w.getGlyphOrder(),f.getGlyphOrder())
                for tag in ("GSUB","GPOS","GDEF"):self.assertEqual(w.reader[tag],f.reader[tag])
                for tag in ("GPOS","GDEF"):
                    # FontTools may reorder offsets on serialization; XML
                    # equality proves unchanged lookup semantics.
                    actual,original=BytesIO(),BytesIO()
                    f.saveXML(actual,tables=[tag]);b.saveXML(original,tables=[tag])
                    self.assertEqual(actual.getvalue(),original.getvalue())
                with tempfile.TemporaryDirectory() as td:
                    decoded=Path(td)/"web.ttf";w.flavor=None;w.save(decoded)
                    with Shaper(decoded) as font:self.assert_game(font,"HRHTHRTTDRHTHRHD")
        except ImportError:self.skipTest("WOFF2 Brotli decoder missing")


class TetrisRaster(unittest.TestCase):
    def test_outline_falling_and_solid_settled_cells(self):
        try:
            from PIL import features,Image,ImageDraw,ImageFont
        except ImportError:self.skipTest("Pillow unavailable")
        if not features.check("raqm"):self.skipTest("RAQM unavailable")
        font=ImageFont.truetype(str(TTF),1000)
        def raster(text,flag="calt"):
            img=Image.new("L",(1500,1000),255)
            ImageDraw.Draw(img).text((0,950),text,font=font,fill=0,anchor="ls",features=[flag])
            return img
        initial=raster("tetris[]")
        # Initial active I spans top row; hollow centre and black border.
        self.assertGreater(initial.getpixel((134,236)),230)
        self.assertLess(initial.getpixel((67,236)),60)
        # HH: J settled at bottom-left, L active at top-left.
        stacked=raster("tetris[HH]")
        self.assertLess(stacked.getpixel((134,776)),60)
        self.assertGreater(stacked.getpixel((134,236)),230)
        self.assertLess(stacked.getpixel((67,236)),60)
        # Raw calt-off typography is not a game board.
        self.assertNotEqual(stacked.tobytes(),raster("tetris[HH]","-calt").tobytes())


if __name__=="__main__":unittest.main()
