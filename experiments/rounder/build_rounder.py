#!/usr/bin/env python3
"""SmartOT Rounder: decimal numbers show their 2dp rounding.
Digits past the 2nd decimal go pale; the 2nd decimal is coloured
green (rounds up, next digit >=5) or blue (rounds down).
Text layer untouched."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

PALE=(0xB8,0xC4,0xD6,0xFF); GREEN=(0x0E,0x7A,0x3D,0xFF); BLUE=(0x00,0x57,0xB8,0xFF)

def build_rounder(base_path,out_path,family):
    f=load(base_path)
    digits=[glyph_for(f,str(d)) for d in range(10)]
    layers={}; twins={}
    for d in range(10):
        for suffix,idx in (("pale",0),("up",1),("down",2)):
            name=f"{digits[d]}.{suffix}"
            composite(f,name,[(digits[d],0,0)],f["hmtx"][digits[d]][0])
            twins[(d,suffix)]=name; layers[name]=[(name,idx)]
    dot=glyph_for(f,"."); comma=glyph_for(f,",")
    fea="feature calt {\n  lookup RoundMark {\n"
    for sep in (dot,comma):
        for a in range(10):
            for b in range(10):
                for c in range(10):
                    suffix="up" if c>=5 else "down"
                    fea+=f"    sub {sep} {digits[a]} {digits[b]}' {digits[c]} by {twins[(b,suffix)]};\n"
    fea+="  } RoundMark;\n  lookup RoundPale {\n"
    for sep in (dot,comma):
        # 3rd decimal onward pale: backtrack sep digit marked-digit
        for d in range(10):
            for a in range(10):
                for b in range(10):
                    for suffix in ("up","down"):
                        fea+=f"    sub {sep} {digits[a]} {twins[(b,suffix)]} {digits[d]}' by {twins[(d,'pale')]};\n"
            # subsequent pale digits
            for e in range(10):
                fea+=f"    sub {twins[(e,'pale')]} {digits[d]}' by {twins[(d,'pale')]};\n"
    fea+="  } RoundPale;\n} calt;\n"
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,[PALE,GREEN,BLUE])
    rename(f,family); f.save(out_path); return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Rounder")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Rounder.ttf"))
    ap.add_argument("--family", default="SmartOT Rounder")
    args = ap.parse_args()
    print(build_rounder(args.base, args.out, args.family))
