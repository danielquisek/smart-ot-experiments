#!/usr/bin/env python3
"""SmartOT Rounder: decimals display rounded to 2 places, right away.
3.14159 shows as 3.14, 2.71828 as 2.72, 1.005 as 1.01. Extra digits become
zero-width blanks; the digit that absorbed the rounding is coloured green
(rounded up) or blue (rounded down). Carry cascades through the decimals
and into the integer part (1.995 -> 2.00). Known flaw: a number that needs
a new integer digit (9.996 -> 10.00) cannot grow one, so it shows 0.00.
The text layer keeps full precision: copy gives back the original."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

GREEN=(0x0E,0x7A,0x3D,0xFF); BLUE=(0x00,0x57,0xB8,0xFF)

def build_rounder(base_path,out_path,family):
    f=load(base_path)
    digits=[glyph_for(f,str(d)) for d in range(10)]
    layers={}
    # coloured display twins: .up = value after rounding up, .down = kept
    for d in range(10):
        for suffix,idx in (("up",0),("down",1)):
            name=f"{digits[d]}.{suffix}"
            composite(f,name,[(digits[d],0,0)],f["hmtx"][digits[d]][0])
            layers[name]=[(name,idx)]
    # zero-width blanks: .hideup/.hidedown carry the rounding direction,
    # .hide is a plain vanished digit
    for d in range(10):
        for suffix in ("hideup","hidedown","hide"):
            composite(f,f"{digits[d]}.{suffix}",[],0)
            g=f["glyf"][f"{digits[d]}.{suffix}"]; g.numberOfContours=0; g.components=[]
    # carry states: green zero that still owes +1 to the digit on its left
    for suffix in ("carrya","carryb","carryc"):
        name=f"{digits[0]}.{suffix}"
        composite(f,name,[(digits[0],0,0)],f["hmtx"][digits[0]][0])
        layers[name]=[(name,0)]
    dot=glyph_for(f,"."); comma=glyph_for(f,",")
    def cls(name,glyphs): return f"@{name} = [{' '.join(glyphs)}];\n"
    fea=cls("DIG",digits)
    fea+=cls("HIDE",[f"{digits[d]}.{s}" for d in range(10) for s in ("hideup","hidedown","hide")])
    fea+=cls("HIDEUP",[f"{digits[d]}.hideup" for d in range(10)])
    fea+=cls("HIDEDOWN",[f"{digits[d]}.hidedown" for d in range(10)])
    fea+="feature calt {\n  lookup RoundMark {\n"
    # 3rd decimal vanishes, remembering whether it rounds up
    for sep in (dot,comma):
        for c in range(10):
            state="hideup" if c>=5 else "hidedown"
            fea+=f"    sub {sep} @DIG @DIG {digits[c]}' by {digits[c]}.{state};\n"
    fea+="  } RoundMark;\n"
    # any further digits vanish too (one lookup per position)
    for i in range(8):
        fea+=f"  lookup RoundHide{i} {{\n"
        for d in range(10):
            fea+=f"    sub @HIDE {digits[d]}' by {digits[d]}.hide;\n"
        fea+=f"  }} RoundHide{i};\n"
    # 2nd decimal absorbs the rounding
    fea+="  lookup RoundD2 {\n"
    for b in range(10):
        fea+=f"    sub {digits[b]}' @HIDEDOWN by {digits[b]}.down;\n"
        if b<9:
            fea+=f"    sub {digits[b]}' @HIDEUP by {digits[b+1]}.up;\n"
        else:
            fea+=f"    sub {digits[9]}' @HIDEUP by {digits[0]}.carrya;\n"
    fea+="  } RoundD2;\n  lookup RoundD1 {\n"
    # carry into 1st decimal
    for sep in (dot,comma):
        for a in range(10):
            if a<9:
                fea+=f"    sub {sep} {digits[a]}' {digits[0]}.carrya by {digits[a+1]}.up;\n"
            else:
                fea+=f"    sub {sep} {digits[9]}' {digits[0]}.carrya by {digits[0]}.carryb;\n"
    fea+="  } RoundD1;\n"
    # carry into the integer part, cascading left
    for i in range(7):
        fea+=f"  lookup RoundInt{i} {{\n"
        for sep in (dot,comma):
            for a in range(10):
                if a<9:
                    fea+=f"    sub {digits[a]}' {sep} {digits[0]}.carryb by {digits[a+1]}.up;\n"
                else:
                    fea+=f"    sub {digits[9]}' {sep} {digits[0]}.carryb by {digits[0]}.carryc;\n"
        for a in range(10):
            if a<9:
                fea+=f"    sub {digits[a]}' {digits[0]}.carryc by {digits[a+1]}.up;\n"
            else:
                fea+=f"    sub {digits[9]}' {digits[0]}.carryc by {digits[0]}.carryc;\n"
        fea+=f"  }} RoundInt{i};\n"
    fea+="} calt;\n"
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,[GREEN,BLUE])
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
