#!/usr/bin/env python3
"""SmartOT Rounder: decimals display rounded to 2 places, right away.
3.14159 shows as 3.14, 2.71828 as 2.72, 1.005 as 1.01. Extra digits become
zero-width blanks; the digit that absorbed the rounding is coloured green
(rounded up) or blue (rounded down). Carry cascades through the decimals
and into the integer part (1.995 -> 2.00). When every integer digit is
nine, the first carried zero becomes a two-digit 10 glyph (9.996 -> 10.00,
99.999 -> 100.00). Reverse chaining propagates carry right-to-left without
a fixed integer length cap. The text layer keeps full precision: copy gives
back the original. Dot and comma are decimal separators; an integer digit
is required before the separator. This is not a grouped-number parser."""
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
    # The leading overflow digit is an expanded composite, not a change
    # to the underlying number of source characters.
    one_adv=f["hmtx"][digits[1]][0]
    zero_adv=f["hmtx"][digits[0]][0]
    overflow="zero.overflow"
    composite(f,overflow,[(digits[1],0,0),(digits[0],one_adv,0)],one_adv+zero_adv)
    layers[overflow]=[(overflow,0)]
    dot=glyph_for(f,"."); comma=glyph_for(f,",")
    def cls(name,glyphs): return f"@{name} = [{' '.join(glyphs)}];\n"
    fea=cls("DIG",digits)
    fea+=cls("HIDE",[f"{digits[d]}.{s}" for d in range(10) for s in ("hideup","hidedown","hide")])
    fea+=cls("HIDEUP",[f"{digits[d]}.hideup" for d in range(10)])
    fea+=cls("HIDEDOWN",[f"{digits[d]}.hidedown" for d in range(10)])
    fea+=cls("PREVCARRY",digits+[f"{digits[d]}.up" for d in range(10)]
             +["zero.carryc",overflow])
    fea+="feature calt {\n  lookup RoundMark {\n"
    # 3rd decimal vanishes, remembering whether it rounds up
    for sep in (dot,comma):
        for c in range(10):
            state="hideup" if c>=5 else "hidedown"
            fea+=f"    sub @DIG {sep} @DIG @DIG {digits[c]}' by {digits[c]}.{state};\n"
    fea+="  } RoundMark;\n"
    # Chaining propagates through further digits in the same forward pass.
    fea+="  lookup RoundHide {\n"
    for d in range(10):
        fea+=f"    sub @HIDE {digits[d]}' by {digits[d]}.hide;\n"
    fea+="  } RoundHide;\n"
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
    # Reverse chaining is processed right-to-left, so carry can reach an
    # arbitrarily long integer within the current shaping run.
    fea+="  lookup RoundInt {\n"
    for sep in (dot,comma):
        for a in range(10):
            target=f"{digits[a+1]}.up" if a<9 else "zero.carryc"
            fea+=f"    rsub {digits[a]}' {sep} zero.carryb by {target};\n"
    for a in range(10):
        target=f"{digits[a+1]}.up" if a<9 else "zero.carryc"
        fea+=f"    rsub {digits[a]}' zero.carryc by {target};\n"
    fea+="  } RoundInt;\n"
    # If carry reaches the start of the integer without a non-nine to
    # absorb it, expand just that first zero to a visible green 10.
    # The overflow glyph itself protects the next zero in the forward pass.
    fea+="  lookup RoundOverflow {\n"
    fea+="    ignore sub @PREVCARRY zero.carryc';\n"
    fea+=f"    sub zero.carryc' by {overflow};\n"
    fea+="  } RoundOverflow;\n"
    fea+="} calt;\n"
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})
    for name in layers:
        g=f["glyf"][name]
        g.recalcBounds(f["glyf"])
        adv,_=f["hmtx"][name]
        f["hmtx"][name]=(adv,getattr(g,"xMin",0))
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
