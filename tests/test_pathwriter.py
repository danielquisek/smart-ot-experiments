"""PathWriter native HarfBuzz/FreeType tests.

Run: python -m unittest discover -s tests -p test_pathwriter.py
"""
from collections import deque
import ctypes as C
import ctypes.util
from io import BytesIO
from pathlib import Path
import random
import string
import sys
import tempfile
import unittest

from fontTools.ttLib import TTFont
from fontTools.misc.xmlWriter import XMLWriter

ROOT=Path(__file__).resolve().parents[1]
TTF=ROOT/"fonts-ttf"/"SmartOT-PathWriter.ttf"
WOFF2=ROOT/"fonts"/"SmartOT-PathWriter.woff2"
BASE=ROOT/"base"/"SmartOT-Base.ttf"
sys.path.insert(0,str(ROOT/"src"))
if ctypes.util.find_library("harfbuzz"):
    import test_layout_assets as hb
else:
    hb=None

CONTENT=string.ascii_letters+string.digits
DIRECTION={"↗":1,"→":0,"↘":-1}
with TTFont(BASE) as f:
    cmap=f.getBestCmap()
    glyphs={c:cmap[ord(c)] for c in CONTENT+" "}
    widths={c:f["hmtx"][glyphs[c]][0]+60 for c in glyphs}


def transition(state, token):
    height,direction=state
    if token in DIRECTION:
        return height,DIRECTION[token]
    return max(-6,min(6,height+direction)),direction


def state_name(state):
    z,d=state
    return f"{z+6:02}{d+1}"


def expected(body):
    """Independent model: expected name, advance and absolute y position."""
    out=[("pw.start",85,0)]
    state=(0,0)
    for token in body:
        dest=transition(state,token)
        if token in DIRECTION:
            out.append(("pw.turn."+state_name(dest),0,state[0]*65))
        else:
            out.append(("pw."+state_name(state)+"."+glyphs[token],widths[token],state[0]*65))
        state=dest
    out.append(("pw.end",90,state[0]*65))
    return out


def no_cursive(font,value):
    raw=value.encode()
    buf=hb.buffer()
    try:
        hb.add(buf,raw,len(raw),0,len(raw))
        hb.guess(buf)
        features=(hb.Feature*2)()
        for i,flag in enumerate((b"calt=1",b"curs=0")):
            assert hb.feature(flag,-1,C.byref(features[i]))
        hb.shape(font.font,buf,features,2)
        n=hb.U()
        info=hb.infos(buf,C.byref(n))
        pos=hb.positions(buf,C.byref(n))
        return [(font.names[info[i].codepoint],pos[i].x_advance,pos[i].y_offset)
                for i in range(n.value)]
    finally:
        hb.bind("hb_buffer_destroy",None,hb.P)(buf)


@unittest.skipUnless(hb,"native HarfBuzz not installed")
class PathWriterShaping(unittest.TestCase):
    def assert_program(self,font,body):
        value="path["+body+"]"
        shaped=font.run(value)
        actual=[(r[0],r[2],r[5]) for r in shaped]
        self.assertEqual(actual,expected(body),value)
        self.assertTrue(all(r[3:5]==(0,0) for r in shaped),value)
        self.assertTrue(all(abs(p[2])<=390 for p in actual),value)
        self.assertFalse(any(g[0].startswith("pw.") for g in font.run(value,False)))

    def test_examples_bounds_and_real_cursive_attachment(self):
        with hb.Shaper(TTF) as font:
            for body in ("Hello ↗world ↘again","↘follow ↗the →rail","↗ABCDEFGH→IJK",
                         "↗"+"W"*23,"↘"+"W"*23,"A↗↘→B","A B  C","1","↗X"):
                self.assert_program(font,body)
            value="path[↗AB↘CD]"
            shaped=font.run(value)
            disabled=no_cursive(font,value)
            self.assertEqual([r[0] for r in shaped],[r[0] for r in disabled])
            # With curs disabled the outlines are not pre-shifted; all
            # y offsets become zero and normal advances are no longer joined.
            self.assertTrue(all(row[2]==0 for row in disabled))
            self.assertNotEqual([r[2] for r in shaped],[r[1] for r in disabled])
            self.assertEqual([r[5] for r in shaped],[0,0,0,65,130,130,65,0])

    def test_every_state_and_transition(self):
        paths={(0,0):""}
        queue=deque([(0,0)])
        while queue:
            s=queue.popleft()
            for token in "A↗→↘":
                dest=transition(s,token)
                if dest not in paths:
                    paths[dest]=paths[s]+token
                    queue.append(dest)
        self.assertEqual(len(paths),39)
        with hb.Shaper(TTF) as font:
            for path in paths.values():
                for c in CONTENT+" "+"↗→↘":
                    # Append a final letter so turns/spaces aren't invalid.
                    body=path+c+"A"
                    if body.startswith(" "):
                        continue
                    self.assert_program(font,body)

    def test_random_invalid_and_base_spacing(self):
        rng=random.Random(2431)
        with hb.Shaper(TTF) as font,hb.Shaper(BASE) as base:
            for size in range(2,25):
                for _ in range(10):
                    tokens=rng.choice(CONTENT+"↗→↘")+"".join(rng.choices(CONTENT+" ↗→↘",k=size-2))+rng.choice(CONTENT)
                    self.assert_program(font,tokens)
            invalid=("path[]","path[A","path[A↗]","path[↗]","path[ A]","path[A ]",
                     "path[A.B]","path[à]","path[A\u0301]","path[A\tB]","path[A\nB]",
                     "path["+"A"*25+"]","xpath[A]","path[A]x","épath[A]","path[A]2",
                     "path[A]_","path[A]é","Path[A]","path[A\u0301B]")
            for value in invalid:
                self.assertEqual(font.run(value),font.run(value,False),value)
            for value in ("AV To Wa office","A\u0301\u0308","i\u0327","Praha Žluťoučký","AB↗CD","path[Hello ↗world]"):
                self.assertEqual(font.run(value,False),base.run(value,False),value)
                if not value.startswith("path["):
                    self.assertEqual(font.run(value,True),base.run(value,False),value)
            v=font.run("path[↗ABC] path[DEF]")
            start=[r for r in v if r[0]=="pw.start"]
            self.assertEqual([r[5] for r in start],[0,0])

    def test_woff2_matches_ttf(self):
        try:
            with TTFont(WOFF2) as w,TTFont(TTF) as t:
                self.assertEqual(w.getGlyphOrder(),t.getGlyphOrder())
                for tag in ("GSUB","GPOS","GDEF"):
                    self.assertEqual(w.reader[tag],t.reader[tag])
                with tempfile.TemporaryDirectory() as td:
                    decoded=Path(td)/"web.ttf";w.flavor=None;w.save(decoded)
                    with hb.Shaper(decoded) as font:
                        self.assert_program(font,"Hello ↗world ↘again")
        except ImportError:
            self.skipTest("WOFF2 Brotli decoder missing")


class PathWriterLayout(unittest.TestCase):
    def test_only_new_cursive_lookup_and_no_base_layout_loss(self):
        with TTFont(TTF) as f,TTFont(BASE) as base:
            self.assertEqual(f.reader["GDEF"],base.reader["GDEF"])
            gp=f["GPOS"].table
            bp=base["GPOS"].table
            def xml(lookup,font):
                out=BytesIO();writer=XMLWriter(out)
                lookup.toXML(writer,font)
                return out.getvalue()
            self.assertEqual(len(gp.LookupList.Lookup),len(bp.LookupList.Lookup)+1)
            for a,b in zip(gp.LookupList.Lookup,bp.LookupList.Lookup):
                self.assertEqual(xml(a,f),xml(b,base))
            lookup=gp.LookupList.Lookup[-1]
            self.assertEqual(lookup.LookupType,3)
            for st in lookup.SubTable:
                self.assertTrue(all(g.startswith("pw.") for g in st.Coverage.glyphs))
            # Verify the original feature lookup lists have not been edited.
            self.assertEqual([(r.FeatureTag,r.Feature.LookupListIndex) for r in gp.FeatureList.FeatureRecord if r.FeatureTag!="curs"],
                             [(r.FeatureTag,r.Feature.LookupListIndex) for r in bp.FeatureList.FeatureRecord])

    def test_raster_continuous_rail_and_cursive_switch(self):
        try:
            from PIL import features,Image,ImageDraw,ImageFont
        except ImportError:
            self.skipTest("Pillow unavailable")
        if not features.check("raqm"):
            self.skipTest("RAQM unavailable")
        font=ImageFont.truetype(str(TTF),1000)
        def raster(flags):
            image=Image.new("L",(1800,1050),255)
            ImageDraw.Draw(image).text((0,550),"path[↗AB]",font=font,fill=0,anchor="ls",features=flags)
            return image
        image=raster(["calt","curs"])
        # The joined rail rises across both original outlines. Probe along
        # the entire segment, including the seam between A and B.
        for x in range(100,1540,8):
            y=(822-(x-85)*65/750) if x<=835 else (757-(x-835)*65/714)
            self.assertLess(min(image.getpixel((x,round(y)+j)) for j in range(-4,5)),100,(x,y))
        self.assertNotEqual(image.tobytes(),raster(["calt","-curs"]).tobytes())


if __name__=="__main__":
    unittest.main()
