#!/usr/bin/env python3
"""Verify repaired proportional styled glyphs against actual Inter VF positioning.

Run after building the affected TTFs. Pass an optional directory containing
the previous release's TTFs to additionally check glyph identities and raw text.
"""
import ctypes as C
from pathlib import Path
import sys
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper,bind,P,U
FONTDIR=ROOT/"fonts-ttf"
BASE=ROOT/"base/SmartOT-Base.ttf"
VF=ROOT/"base/Inter-Variable.ttf"

class Variation(C.Structure):
    _fields_=[("tag",U),("value",C.c_float)]
setvar=bind("hb_font_set_variations",None,P,C.POINTER(Variation),U)

# Prefix/suffix excluded from measurement; test interior styled pairs
# against their source instance, including simulated width and size scaling.
CASES=[
    ("Emphasis","*AVATAR*","AVATAR",".w800",800,14,1),
    ("HeadingOptical","# AVATAR","AVATAR",".head",700,32,1.15),
    ("WhisperShout","AVATAR","AVATAR",".w900",900,14,1),
    ("WhisperShout","wave","wave",".w300",300,14,1),
    ("QuoteSlant","„AVATAR“","AVATAR",".slant",400,14,1),
    ("Formality","therefore","therefore",".formal",600,32,1.10),
    ("Urgency","TODAY","TODAY",".urg",800,14,1.08),
    ("Volume","WAVE!!!","WAVE",".v900",900,14,1.06),
    ("AxisDemo","wght=900 AVATAR","AVATAR",".w900",900,14,1),
    ("MagnitudeWeight","777777","777777",".w600",600,14,1),
    ("PriceWeight","77777 Kč","77777",".p900",900,32,1.06),
    ("TemperatureWeight","-37°C","-37°",".tfreeze",300,14,.88),
    ("Era","1877","1877",".old",300,14,.92),
    ("Era","2077","2077",".y800",800,32,1.05),
]

def main():
    old=Path(sys.argv[1]) if len(sys.argv)>1 else None
    checked=nonzero=0
    with Shaper(VF) as source, Shaper(BASE) as base:
        for name,text,content,suffix,wght,opsz,xscale in CASES:
            path=FONTDIR/f"SmartOT-{name}.ttf"
            vals=(Variation*2)(Variation(int.from_bytes(b"wght","big"),wght),
                               Variation(int.from_bytes(b"opsz","big"),opsz))
            setvar(source.font,vals,2)
            with Shaper(path) as output, TTFont(path) as font:
                actual=[row for row in output.run(text) if row[0].endswith(suffix) and not row[0].startswith("space.")]
                assert len(actual)>=len(content),(name,actual)
                actual=actual[:len(content)]
                for i,(l,r) in enumerate(zip(content,content[1:])):
                    a=actual[i]
                    raw_l=source.run(l,False)
                    pair=source.run(l+r,False)
                    assert len(raw_l)==1,(name,l,raw_l)
                    # Ligature/context substitutions should not be mistaken
                    # for a two-glyph kern reference.
                    if len(pair)!=2: continue
                    expect=round((pair[0][2]-raw_l[0][2])*1000/2048*xscale)
                    got=a[2]-font["hmtx"][a[0]][0]
                    assert abs(got-expect)<=1,(name,text,l+r,got,expect)
                    checked+=1
                    nonzero+=int(bool(expect))
                assert output.run(text,False)==base.run(text,False),(name,text)
                assert output.run("AV To Wa Café A\u0301",False)==base.run("AV To Wa Café A\u0301",False)
                if old:
                    with Shaper(old/path.name) as previous:
                        assert [a[:2] for a in output.run(text)]==[a[:2] for a in previous.run(text)],(name,text)
                        assert output.run(text,False)==previous.run(text,False)
    with Shaper(FONTDIR/"SmartOT-CodeMono.ttf") as mono, TTFont(FONTDIR/"SmartOT-CodeMono.ttf") as font:
        shaped=mono.run("`WWWMW@i`")
        cells=[r for r in shaped if r[0].endswith(".mono")]
        assert len(cells)==7,cells
        for g,_,advance,*_ in cells:
            assert advance==700
            outline=font["glyf"][g]
            assert outline.xMin>=0 and outline.xMax<=700,(g,outline.xMin,outline.xMax)
            assert font["hmtx"][g][1]==outline.xMin
    for name,text in (("Echo","AV To Wa"),("Freeze","AV To Wa"),
                      ("Burn","AV To Wa"),("Sprout","TREE FLOWER")):
        path=FONTDIR/f"SmartOT-{name}.ttf"
        with Shaper(path) as output,Shaper(BASE) as base:
            a=output.run(text); b=base.run(text,False)
            assert [r[1:] for r in a]==[r[1:] for r in b],name
            assert output.run(text,False)==b,name
            if old:
                with Shaper(old/path.name) as previous:
                    prior=previous.run(text)
                    assert [r[:2] for r in a]==[r[:2] for r in prior],name
                    assert [r[1:] for r in prior]!=[r[1:] for r in a],name
    assert nonzero>=10
    print(f"PASS: {checked} interior Inter source pair probes ({nonzero} nonzero), original calt-off shaping, stable substitutions, seven fixed-width code cells, and four decorative overlays with exact base kerning.")

if __name__=="__main__":
    main()
