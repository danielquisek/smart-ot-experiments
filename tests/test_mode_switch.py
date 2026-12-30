#!/usr/bin/env python3
"""Real HarfBuzz/FreeType tests for the shipped ModeSwitch variable font."""
import ctypes as C
from pathlib import Path
import string
import sys
from PIL import Image,ImageDraw,ImageFont,features
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper,bind,P,U

FONT=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"fonts-ttf/SmartOT-ModeSwitch.ttf"
BASE=ROOT/"base/SmartOT-Base.ttf"

class Variation(C.Structure):
    _fields_=[("tag",U),("value",C.c_float)]
setvar=bind("hb_font_set_variations",None,P,C.POINTER(Variation),U)


def set_mode(shaper,mode):
    value=Variation(int.from_bytes(b"MODE","big"),mode)
    setvar(shaper.font,C.byref(value),1)


def raster_test():
    assert features.check("raqm")
    images=[]
    for mode in range(3):
        font=ImageFont.truetype(str(FONT),260)
        font.set_variation_by_axes([mode])
        img=Image.new("RGB",(850,520),"white")
        ImageDraw.Draw(img).text((40,380),"Ag Qy",font=font,anchor="ls",
                fill=(30,40,47),features=["calt"],embedded_color=True)
        images.append(img)
    counts=[]
    palette=[(30,40,47),(150,157,160),(222,66,47),(242,176,49),(97,108,116)]
    for img in images:
        colors={color:n for n,color in img.getcolors(1000000)}
        counts.append([colors.get(color,0) for color in palette])
    assert counts[0][0]>1000 and not any(counts[0][1:]),counts
    assert counts[1][1]>1000 and counts[1][2]>30 and counts[1][3]>30,counts
    assert counts[2][0]>1000 and counts[2][4]>30,counts
    assert images[1].tobytes()!=images[2].tobytes()
    # Disabling calt makes an actual FreeType raster identical for all
    # axis values, not just structurally identical glyph identities.
    raw=[]
    for mode in range(3):
        font=ImageFont.truetype(str(FONT),260)
        font.set_variation_by_axes([mode])
        img=Image.new("L",(850,520),255)
        ImageDraw.Draw(img).text((40,380),"Ag Qy",font=font,anchor="ls",fill=0,features=["-calt"])
        raw.append(img.tobytes())
    assert raw[0]==raw[1]==raw[2]
    return counts

def main():
    checks=0
    with TTFont(FONT) as font, TTFont(BASE) as base, Shaper(FONT) as s, Shaper(BASE) as b:
        assert len(font["fvar"].axes)==1
        axis=font["fvar"].axes[0]
        assert (axis.axisTag,axis.minValue,axis.defaultValue,axis.maxValue)==("MODE",0,1,2)
        assert [x.coordinates["MODE"] for x in font["fvar"].instances]==[0,1,2]
        assert len(font["GSUB"].table.FeatureVariations.FeatureVariationRecord)==2
        assert not any(font["gvar"].variations.values())
        assert len(font["COLR"].ColorLayers)==124
        for mode,suffix in [(0,""),(.49,""),(.5,".modeconstruction"),
                           (1,".modeconstruction"),(1.49,".modeconstruction"),
                           (1.5,".modemetrics"),(2,".modemetrics")]:
            set_mode(s,mode)
            for ch in string.ascii_letters+string.digits:
                n=base.getBestCmap()[ord(ch)]
                row=s.run(ch)[0]; plain=b.run(ch)[0]
                assert row[0]==n+suffix,(mode,ch,row)
                assert row[1:]==plain[1:]
                assert s.run(ch,False)==b.run(ch,False)
                if suffix:
                    assert font["hmtx"][n+suffix][0]==base["hmtx"][n][0]
                    comp=font["glyf"][n+suffix]
                    src=[c for c in comp.components if c.glyphName==n]
                    assert len(src)==1 and (src[0].x,src[0].y)==(0,0)
                checks+=1
            for phrase in ["AV To Wa", "Ag Qy 123", "Café ž", "A\u0301", "!? — € ñ"]:
                actual=s.run(phrase);raw=b.run(phrase)
                assert s.run(phrase,False)==b.run(phrase,False)
                assert [v[1:] for v in actual]==[v[1:] for v in raw], (mode,phrase)
            for ch in "Čéñ!?€—":
                assert s.run(ch)==b.run(ch), (mode,ch)
        # Construction overlays retain the actual number of stored nodes.
        for ch in string.ascii_letters+string.digits:
            g=base.getBestCmap()[ord(ch)]
            coords,ends,flags=base["glyf"][g].getCoordinates(base["glyf"])
            on=sum(bool(flag&1) for flag in flags)
            off=len(coords)-on
            assert font["glyf"][g+".mode.on"].numberOfContours==on
            if off:
                assert font["glyf"][g+".mode.off"].numberOfContours==off
            else:
                assert g+".mode.off" not in font.getGlyphOrder()
    counts=raster_test()
    print(f"PASS: {checks} axis/glyph probes, 7 axis threshold settings, real "
          f"FeatureVariations with calt bypass, exact kerning/mark positions, "
          f"actual stored point counts and distinct FreeType rasters {counts}")

if __name__=="__main__":
    main()
