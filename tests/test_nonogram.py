#!/usr/bin/env python3
"""Exhaustive local clue patterns and native 2D shaping/rendering tests."""
from itertools import product
from pathlib import Path
import random
import re
import sys
from PIL import Image,ImageDraw,ImageFont,features
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"experiments/nonogram")]
from test_layout_assets import Shaper
from build_nonogram import SIZE,GAP,GRID_X,ADVANCE,CLUE_BASE,CLUE_STEP,PALETTE,SAMPLE,runs
FONT=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"fonts-ttf/SmartOT-Nonogram.ttf"
BASE=ROOT/"base/SmartOT-Base.ttf"

def token(rows):
    return "nono["+"/".join(rows)+"]"

def check_grid(s,rows):
    cols=["".join(row[c] for row in rows) for c in range(5)]
    expect=[]
    for i,(r,c) in enumerate(zip(rows,cols)):
        expect.append((f"nono.c{i}.{c}",(4+6*i if i else 0),0,0,GRID_X+i*SIZE+(SIZE-GAP)//2,0))
        expect.append((f"nono.r{i}.{r}",5+6*i,0,0,0,(4-i)*SIZE))
    expect.append(("nono.end",34,ADVANCE,0,0,0))
    assert s.run(token(rows))==expect,(rows,s.run(token(rows)),expect)
    return 10

def expected_runs(bits):
    return [len(x) for x in re.findall("1+",bits)] or [0]

def check_clue_outline(font,base,bits,kind):
    values=expected_runs(bits)
    assert runs(bits)==values
    name="nono."+kind+"."+bits+".numbers"
    actual=list(font["glyf"][name].getCoordinates(font["glyf"])[0])
    expected=[]
    for i,v in enumerate(reversed(values)):
        g=base.getBestCmap()[ord(str(v))]
        coords=base["glyf"][g].getCoordinates(base["glyf"])[0]
        if kind=="row":cx=GRID_X-51-i*83;y=25
        else:cx=0;y=CLUE_BASE+i*CLUE_STEP
        width=base["hmtx"][g][0]*.12
        expected.extend((x*.12+cx-width/2,yy*.12+y) for x,yy in coords)
    assert len(actual)==len(expected),(bits,kind)
    assert all(abs(a[0]-e[0])<=1 and abs(a[1]-e[1])<=1
               for a,e in zip(actual,expected)),(bits,kind)

def raster_check(rows):
    assert features.check("raqm")
    font=ImageFont.truetype(str(FONT),1000)
    img=Image.new("RGB",(1150,1150),"white")
    ox,oy=30,1080
    ImageDraw.Draw(img).text((ox,oy),token(rows),font=font,anchor="ls",
                features=["calt"],embedded_color=True)
    for r,line in enumerate(rows):
        for c,bit in enumerate(line):
            x=ox+GRID_X+c*SIZE+(SIZE-GAP)//2
            y=oy-(4-r)*SIZE-(SIZE-GAP)//2
            expected=PALETTE[0 if bit=="1" else 1][:3]
            assert img.getpixel((x,y))==expected,(r,c,bit,img.getpixel((x,y)))
    # Check every potential clue slot, proving the real rendered image
    # contains exactly the expected count of digits at both margins.
    teal=PALETTE[2][:3]
    for r,row in enumerate(rows):
        count=len(expected_runs(row))
        for i in range(3):
            cx=ox+GRID_X-51-i*83
            y=oy-(4-r)*SIZE
            area=img.crop((cx-40,y-120,cx+40,y-10))
            n=sum(k for k,col in area.getcolors(100000) if col==teal)
            assert bool(n)==(i<count),(r,row,i,n)
    for c in range(5):
        bits="".join(row[c] for row in rows)
        count=len(expected_runs(bits))
        for i in range(3):
            cx=ox+GRID_X+c*SIZE+(SIZE-GAP)//2
            y=oy-CLUE_BASE-i*CLUE_STEP
            area=img.crop((cx-44,y-100,cx+44,y+2))
            n=sum(k for k,col in area.getcolors(100000) if col==teal)
            assert bool(n)==(i<count),(c,bits,i,n)

def main():
    patterns=["".join(p) for p in product("01",repeat=5)]
    rng=random.Random(652)
    total=0
    with Shaper(FONT) as s,Shaper(BASE) as base:
        for i in range(5):
            for pattern in patterns:
                rows=["00000"]*5;rows[i]=pattern
                total+=check_grid(s,rows)
                rows=["".join(pattern[r] if c==i else "0" for c in range(5)) for r in range(5)]
                total+=check_grid(s,rows)
        for _ in range(150):
            total+=check_grid(s,[rng.choice(patterns) for _ in range(5)])
        for rows in [["00000"]*5,["11111"]*5,
                     ["10101","01010","10101","01010","10101"],
                     SAMPLE[5:-1].split("/")]:
            total+=check_grid(s,rows);raster_check(rows)
        value=SAMPLE
        bad=[value[:-1],value[:-2]+"]",value[:-1]+"0]",
             value.replace("/","",1),value.replace("/","//",1),
             value.replace("0","2",1),value.replace("0"," ",1),
             value.replace("0","-1",1),value.replace("nono","Nono"),
             "a"+value,"2"+value,"_"+value,"é"+value,
             value+"z",value+"3",value+"_",value+"é",
             value[:-1]+"/00000]",value.replace("01010","0101",1)]
        for x in bad:
            assert not any(n.startswith("nono.") for n,*_ in s.run(x)),x
        for x in [value,"AV "+value+" café","(" + value + ")", "AV To Wa Café A\u0301"]:
            assert s.run(x,False)==base.run(x,False)
        assert s.run("AV To Wa Café A\u0301")==base.run("AV To Wa Café A\u0301")
        for text,num in [("("+value+")",11),(value+" "+value,22),("Text "+value+" end",11)]:
            assert sum(n.startswith("nono.") for n,*_ in s.run(text))==num,text
    with TTFont(FONT) as f,TTFont(BASE) as base:
        assert len(f["GPOS"].table.LookupList.Lookup)==len(base["GPOS"].table.LookupList.Lookup)+1
        assert f["GPOS"].table.LookupList.Lookup[-1].LookupType==1
        assert len(f["COLR"].ColorLayers)==320
        for bits in patterns:
            for kind in ("row","col"):
                check_clue_outline(f,base,bits,kind)
    print(f"PASS: {total} exact row/column clue substitutions and GPOS placements; 64 clue outline checks against independently calculated run lengths; {len(bad)} malformed/adjacent guards; 100 actual FreeType cell centres and all clue slots; base text/kerning unchanged.")

if __name__=="__main__":
    main()
