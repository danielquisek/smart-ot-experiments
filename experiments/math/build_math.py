#!/usr/bin/env python3
"""SmartOT Math: result after = red, green when right.
Pattern-matched arithmetic facts: + - operands 0-20, x operands 0-12,
division exact (dividend<=144, divisor/quotient<=12). Spacing variants:
none and full spaces around operator and =. Font cannot compute; rules do."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

RED=(0xD9,0x2B,0x2B,0xFF); GREEN=(0x0E,0x7A,0x3D,0xFF)

def build_math(base_path, out_path, family):
    f=load(base_path)
    digits=[glyph_for(f,str(d)) for d in range(10)]
    twins={}
    for d in range(10):
        for suffix in ("red","green"):
            name=f"{digits[d]}.{suffix}"
            composite(f,name,[(digits[d],0,0)],f["hmtx"][digits[d]][0])
            twins[(d,suffix)]=name
    minus=glyph_for(f,"-"); space=glyph_for(f," ")
    for suffix in ("red","green"):
        composite(f,f"{minus}.{suffix}",[(minus,0,0)],f["hmtx"][minus][0])
    layers={}
    for d in range(10):
        layers[twins[(d,"red")]]=[(twins[(d,"red")],0)]
        layers[twins[(d,"green")]]=[(twins[(d,"green")],1)]
    layers[f"{minus}.red"]=[(f"{minus}.red",0)]
    layers[f"{minus}.green"]=[(f"{minus}.green",1)]
    eq=glyph_for(f,"=")
    ops={"+":glyph_for(f,"+"),"-":minus,"x":glyph_for(f,"x"),
         "*":glyph_for(f,"*"),"/":glyph_for(f,"/"),"×":glyph_for(f,"×"),"÷":glyph_for(f,"÷")}
    reds=[twins[(d,"red")] for d in range(10)]
    fea="feature calt {\n  lookup MathRed {\n"
    # result digits (up to 3, optional minus, optional space after =) go red
    for pre in ([eq],[eq,space]):
        p=" ".join(pre)
        fea+=f"    sub {p} {minus}' by {minus}.red;\n"
        for d in range(10):
            fea+=f"    sub {p} {digits[d]}' by {twins[(d,'red')]};\n"
            fea+=f"    sub {p} {minus}.red {digits[d]}' by {twins[(d,'red')]};\n"
            for e in range(10):
                fea+=f"    sub {p} {twins[(e,'red')]} {digits[d]}' by {twins[(d,'red')]};\n"
                fea+=f"    sub {p} {minus}.red {twins[(e,'red')]} {digits[d]}' by {twins[(d,'red')]};\n"
                for g in range(10):
                    fea+=f"    sub {p} {twins[(e,'red')]} {twins[(g,'red')]} {digits[d]}' by {twins[(d,'red')]};\n"
    fea+="  } MathRed;\n  lookup MathGreen {\n"
    def num_glyphs(n): return [digits[int(ch)] for ch in str(n)]
    def result_glyphs(r):
        return [f"{minus}.red" if ch=="-" else twins[(int(ch),"red")] for ch in str(r)]
    def green_of(g): return g.replace(".red",".green")
    facts=[]
    for a in range(21):
        for b in range(21):
            facts.append((a,"+",b,a+b)); facts.append((a,"-",b,a-b))
    for a in range(13):
        for b in range(13):
            for op in ("x","*","×"): facts.append((a,op,b,a*b))
    for b in range(1,13):
        for q in range(13):
            for op in ("/","÷"): facts.append((b*q,op,b,q))
    nrules=0
    for a,op,b,r in facts:
        rg=result_glyphs(r)
        for spaced in (False,True):
            expr=num_glyphs(a)+([space] if spaced else [])+[ops[op]]+([space] if spaced else [])+num_glyphs(b)+([space] if spaced else [])+[eq]+([space] if spaced else [])
            for i,g in enumerate(rg):
                prev=[f"[{x} {green_of(x)}]" for x in rg[:i]]
                back=" ".join(expr+prev); look=" ".join(rg[i+1:])
                fea+=f"    sub {back} {g}' {look} by {green_of(g)};\n" if look else f"    sub {back} {g}' by {green_of(g)};\n"
                nrules+=1
    fea+="  } MathGreen;\n} calt;\n"
    print("green rules",nrules)
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,[RED,GREEN])
    rename(f,family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Math")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Math.ttf"))
    ap.add_argument("--family", default="SmartOT Math")
    args = ap.parse_args()
    print(build_math(args.base, args.out, args.family))
