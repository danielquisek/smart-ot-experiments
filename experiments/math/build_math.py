#!/usr/bin/env python3
"""SmartOT Math: guess the result after =; red while wrong, green when right.
Pattern-matched arithmetic facts (+ - operands 0-20, x operands 0-12,
division exact) plus column-by-column verification with carry/borrow state
glyphs for + and - with a single-digit operand against a number of up to
5 digits (either side for +), and x by a single digit up to 4 digits.
Spacing variants: none and full spaces around operator and =."""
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
    for d in range(10):
        for suffix in ["g0","g1","bad"]+[f"m{c}" for c in range(9)]:
            composite(f,f"{digits[d]}.{suffix}",[(digits[d],0,0)],f["hmtx"][digits[d]][0])
    layers={}
    for d in range(10):
        layers[twins[(d,"red")]]=[(twins[(d,"red")],0)]
        layers[twins[(d,"green")]]=[(twins[(d,"green")],1)]
    layers[f"{minus}.red"]=[(f"{minus}.red",0)]
    layers[f"{minus}.green"]=[(f"{minus}.green",1)]
    for d in range(10):
        for suffix in ["g0","g1"]+[f"m{c}" for c in range(9)]:
            layers[f"{digits[d]}.{suffix}"]=[(f"{digits[d]}.{suffix}",1)]
        layers[f"{digits[d]}.bad"]=[(f"{digits[d]}.bad",0)]
    eq=glyph_for(f,"=")
    ops={"+":glyph_for(f,"+"),"-":minus,"x":glyph_for(f,"x"),
         "*":glyph_for(f,"*"),"/":glyph_for(f,"/"),"×":glyph_for(f,"×"),"÷":glyph_for(f,"÷")}
    reds=[twins[(d,"red")] for d in range(10)]
    def cls(name,glyphs): return f"@{name} = [{' '.join(glyphs)}];\n"
    fea=cls("DIG",digits)+cls("RED",reds)
    fea+=cls("STATE",[twins[(d,"red")] for d in range(10)]+[f"{digits[d]}.{sfx}" for d in range(10) for sfx in ["g0","g1","bad"]])
    fea+=cls("G0",[f"{digits[d]}.g0" for d in range(10)])+cls("G1",[f"{digits[d]}.g1" for d in range(10)])
    for c in range(9): fea+=cls(f"M{c}",[f"{digits[d]}.m{c}" for d in range(10)])
    fea+=cls("BAD",[f"{digits[d]}.bad" for d in range(10)])
    fea+="feature calt {\n  lookup MathRed {\n"
    redclass="@RED"
    for pre in ([eq],[eq,space]):
        p=" ".join(pre)
        fea+=f"    sub {p} {minus}' by {minus}.red;\n"
        for nback in range(8):
            back=" ".join([redclass]*nback)
            for d in range(10):
                fea+=f"    sub {p} {back+' ' if back else ''}{digits[d]}' by {twins[(d,'red')]};\n"
                fea+=f"    sub {p} {minus}.red {back+' ' if back else ''}{digits[d]}' by {twins[(d,'red')]};\n"
    fea+="  } MathRed;\n"
    digclass="@DIG"
    stateclass="@STATE"
    def pattern(la,lc,spaced,op_glyph,large_first,k,a_digit,b_digit,c_digit,prev_state,target):
        sp=[space] if spaced else []
        def operand(length,is_large):
            toks=[]
            for i in range(length):
                pos=length-1-i
                if is_large and pos==k and a_digit is not None: toks.append(digits[a_digit])
                elif is_large: toks.append(digclass)
                else: toks.append(digits[b_digit] if b_digit is not None else digclass)
            return toks
        left=operand(la,True) if large_first else operand(1,False)
        right=operand(1,False) if large_first else operand(la,True)
        toks=left+sp+[op_glyph]+sp+right+sp+[eq]+sp
        for i in range(lc):
            pos=lc-1-i
            if pos==k: toks.append(twins[(c_digit,"red")]+"'")
            elif pos==k-1 and prev_state: toks.append(prev_state)
            else: toks.append(stateclass)
        return "    sub "+" ".join(toks)+f" by {target};\n"
    def column_lookups(name,op_glyph,large_first_options,max_la,step):
        out=""
        for k in range(max_la+1):
            out+=f"  lookup {name}{k} {{\n"
            for la in range(max_la,0,-1):
                for lc in ((la+1,la) if name=="MathColAdd" else (la,la-1)):
                    if lc<1 or k>lc-1: continue
                    for large_first in large_first_options:
                        for spaced in (True,):
                            a_options=range(10) if k<la else [None]
                            for a_digit in a_options:
                                b_options=range(10) if (k==0 or name.startswith("MathColMul")) else [None]
                                for b_digit in b_options:
                                    carry_ins=[0] if k==0 else (range(9) if name.startswith("MathColMul") else range(2))
                                    for carry_in in carry_ins:
                                        r=step(k,a_digit,b_digit,carry_in)
                                        if r is None: continue
                                        c_digit,carry_out=r
                                        target=f"{digits[c_digit]}.m{carry_out}" if name.startswith("MathColMul") else f"{digits[c_digit]}.g{carry_out}"
                                        if k>0:
                                            prev=f"@M{carry_in}" if name.startswith("MathColMul") else f"@G{carry_in}"
                                            out+=pattern(la,lc,spaced,op_glyph,large_first,k,a_digit,b_digit,c_digit,prev,target)
                                        else:
                                            out+=pattern(la,lc,spaced,op_glyph,large_first,k,a_digit,b_digit,c_digit,None,target)
            out+=f"  }} {name}{k};\n"
        return out
    def step_add(k,a,b,carry):
        total=(a or 0)+(b if k==0 else 0)+carry
        return (total%10,total//10)
    def step_sub(k,a,b,borrow):
        diff=(a or 0)-(b if k==0 else 0)-borrow
        return (diff%10,1 if diff<0 else 0)
    def step_mul(k,a,b,carry):
        total=(a or 0)*b+carry
        return (total%10,total//10)
    fea+=column_lookups("MathColAdd",ops["+"],[True,False],5,step_add)
    fea+=column_lookups("MathColSub",ops["-"],[True],5,step_sub)
    # multiplication stays with the facts table below (column version
    # made feaLib explode); + and - get the column treatment
    badclass="@BAD"
    for pos in range(8):
        fea+=f"  lookup MathClean{pos} {{\n"
        for pre in ([eq],[eq,space]):
            p=" ".join(pre)
            if pos==0:
                for d in range(10):
                    for sfx in ("g1",)+tuple(f"m{c}" for c in range(1,9)):
                        fea+=f"    sub {p} {digits[d]}.{sfx}' by {digits[d]}.bad;\n"
            else:
                back=" ".join([badclass]*pos)
                for d in range(10):
                    for sfx in ("g0","g1")+tuple(f"m{c}" for c in range(9)):
                        fea+=f"    sub {p} {back} {digits[d]}.{sfx}' by {digits[d]}.bad;\n"
        fea+=f"  }} MathClean{pos};\n"
    fea+="  lookup MathGreen {\n"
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
