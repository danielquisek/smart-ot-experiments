#!/usr/bin/env python3
"""Exercise PixelCanvas with the actual shipping font and shaping/rendering engines.

Run with Python that provides FontTools and Pillow (with libraqm).
The default validates the shipped TTF; optionally pass a TTF decoded from WOFF2.
"""
import random
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"experiments/pixelcanvas")]
from test_layout_assets import Shaper
from smartot_layout import _layout_xml
from build_pixelcanvas import ADVANCE, BOTTOM, GAP, LEFT, SIZE, PALETTE, SAMPLE, tile

FONT = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"fonts-ttf/SmartOT-PixelCanvas.ttf"
BASE = ROOT/"base/SmartOT-Base.ttf"

def token(rows):
    return "pix[" + "/".join(rows) + "]"

def check_grid(s, rows):
    value = token(rows)
    shaped = s.run(value)
    assert len(shaped) == 73, shaped
    expect = [("px.start", 0, 0, 0, 0, 0)]
    for r,row in enumerate(rows):
        if r:
            expect.append((f"px.sep{r}", 4+r*9-1, 0,0,0,0))
        expect.extend((tile(r,c,int(v)),4+r*9+c,0,0,0,0) for c,v in enumerate(row))
    expect.append(("px.end",75,ADVANCE,0,0,0))
    assert shaped == expect, (rows, shaped, expect)
    return value

def raster(rows):
    # A pixel in each cell's centre must match the exact CPAL colour;
    # every cell has independent x/y placement. The actual engine
    # rather than a synthetic bitmap paints the run.
    assert features.check("raqm")
    f = ImageFont.truetype(str(FONT), 1000)
    value = token(rows)
    img = Image.new("RGB",(1100,1100),"white")
    draw=ImageDraw.Draw(img)
    ox,oy=30,1030
    draw.text((ox,oy),value,font=f,anchor="ls",embedded_color=True,features=["calt"])
    for r,row in enumerate(rows):
        for c,v in enumerate(row):
            x=ox+LEFT+c*SIZE+(SIZE-GAP)//2
            y=oy-BOTTOM-(7-r)*SIZE-(SIZE-GAP)//2
            assert img.getpixel((x,y)) == PALETTE[int(v)][:3], (r,c,v,img.getpixel((x,y)))
    # The fallback's distinct tile patterns must render without COLR.
    noncolor = Image.new("L",(1100,1100),255)
    ImageDraw.Draw(noncolor).text((ox,oy),value,font=f,anchor="ls",fill=0,
                                  embedded_color=False,features=["calt"])
    assert noncolor.getextrema()[0] < 255
    for v in range(4):
        # Capture actual cell from any occurrence of this colour.
        r,c=next((r,c) for r,row in enumerate(rows) for c,d in enumerate(row)
                 if int(d)==v)
        x=ox+LEFT+c*SIZE; y=oy-BOTTOM-(7-r)*SIZE
        cell=noncolor.crop((x,y-SIZE+GAP,x+SIZE-GAP,y))
        # Pillow may still display colour layers converted to L;
        # glyf checks below cover the actual outline fallback.
        assert cell.getextrema()[0] < 255

def main():
    counts = 0
    rng = random.Random(104)
    with Shaper(FONT) as s, Shaper(BASE) as base:
        for v in "0123":
            check_grid(s,[v*8]*8)
            counts += 64
        rows = ["".join(str((r+c)%4) for c in range(8)) for r in range(8)]
        valid = check_grid(s,rows)
        raster(rows)
        counts += 64
        for _ in range(50):
            vals=["".join(str(rng.randrange(4)) for c in range(8)) for r in range(8)]
            check_grid(s,vals)
            counts +=64
        original=valid
        bad=[original[:-1],original[0:-2]+"]",original[:-1]+"0]",
             original.replace("/","",1),original.replace("/","//",1),
             original.replace("0","4",1),original.replace("0"," ",1),
             original.replace("0","-1",1),original.replace("pix","Pix"),
             original.replace("pix","xpix"),original.replace("pix","2pix"),
             original.replace("pix","_pix"),"é"+original,original+"a",
             original+"9",original+"_",original+"é",
             original[:-1]+"/00000000]",original.replace("0123","123",1)]
        for value in bad:
            assert not any(n.startswith("px.") for n,*_ in s.run(value)), value
        for value in [original,SAMPLE,"AV "+original+" café","(" + original + ")"]:
            assert s.run(value,False)==base.run(value,False), value
        # Unrelated prose retains base positioning even with calt on.
        prose="AV To Wa Café A\u0301"
        assert s.run(prose)==base.run(prose)
        for value,n in [("("+original+")",64),(original+" "+original,128),
                        ("Text "+original+" end",64)]:
            assert sum(".v" in x[0] and x[0].startswith("px.r") for x in s.run(value)) == n, value
        assert sum(x[2] for x in s.run(original)) == ADVANCE
    with TTFont(FONT) as font, TTFont(BASE) as base:
        assert _layout_xml(font,"GPOS")==_layout_xml(base,"GPOS")
        assert _layout_xml(font,"GDEF")==_layout_xml(base,"GDEF")
        assert len(font["COLR"].ColorLayers)==256
        for r in range(8):
            for c in range(8):
                shapes=[]
                for v in range(4):
                    name=tile(r,c,v)
                    layer=font["COLR"].ColorLayers[name][0]
                    assert layer.colorID==v
                    outline=font["glyf"][name]
                    assert outline.numberOfContours>=1
                    shapes.append(tuple(outline.coordinates))
                assert len(set(shapes))==4
    print(f"PASS: {counts} cell substitutions; all four colours/64 positions; "
          f"{len(bad)} malformed/boundary checks; FreeType RGB cell centres; "
          "four non-colour outlines; base GPOS/GDEF and calt-off shaping unchanged")

if __name__=="__main__":
    main()
