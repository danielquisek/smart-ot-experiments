#!/usr/bin/env python3
"""SmartOT Temp: temperature value coloured blue->red by heat.
Buckets via calt lookahead to °C / °F. Text layer untouched.

Limits: only 1-2 digit values directly before °C/°F colour (no space,
no decimals, no 100+ values, no bare degree or plain C/F); buckets
are coarse (\u00b0C: <=10 cold, <=20 mild, <=30 warm, above hot;
negatives always freezing)."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

# bucket colours: freezing, cold, mild, warm, hot
COLOURS=[(0x00,0x3F,0xA3,0xFF),(0x00,0x83,0xC8,0xFF),(0x0E,0xA8,0x6E,0xFF),
         (0xE8,0x8A,0x00,0xFF),(0xD9,0x2B,0x2B,0xFF)]

def build_temp(base_path,out_path,family):
    f=load(base_path)
    digits=[glyph_for(f,str(d)) for d in range(10)]
    minus=glyph_for(f,"-"); deg=glyph_for(f,"°")
    layers={}; twins={}
    for d in range(10):
        for b in range(5):
            name=f"{digits[d]}.t{b}"
            composite(f,name,[(digits[d],0,0)],f["hmtx"][digits[d]][0])
            twins[(d,b)]=name; layers[name]=[(name,b)]
    for b in range(5):
        name=f"{minus}.t{b}"
        composite(f,name,[(minus,0,0)],f["hmtx"][minus][0]); layers[name]=[(name,b)]
    C=glyph_for(f,"C"); F=glyph_for(f,"F")
    for d in range(10):
        composite(f,f"{digits[d]}.cont",[(digits[d],0,0)],f["hmtx"][digits[d]][0])
    comma=glyph_for(f,","); period=glyph_for(f,".")
    def bucket_c(tens,ones,neg):
        if neg: return 0
        v=(tens or 0)*10+ones if tens is not None else ones
        return 1 if v<=10 else 2 if v<=20 else 3 if v<=30 else 4
    def bucket_f(tens,ones,neg):
        if neg: return 0
        v=(tens or 0)*10+ones if tens is not None else ones
        return 0 if v<=32 else 1 if v<=50 else 2 if v<=68 else 3 if v<=86 else 4
    digclass="["+" ".join(digits)+"]"
    contclass="["+" ".join(f"{digits[d]}.cont" for d in range(10))+"]"
    fea="feature calt {\n"
    # Protect: digits inside a 3+ digit run (100°C) or after a decimal
    # separator (36,6°C) become inert .cont twins, so only true 1-2 digit
    # values colour -- no misleading cold-blue tail on 100°C.
    fea+="  lookup TempProtect {\n"
    for d in range(10):
        fea+=f"    sub {digclass} {digclass} {digits[d]}' by {digits[d]}.cont;\n"
        fea+=f"    sub {digclass} {digclass} {digits[d]}' {digclass} by {digits[d]}.cont;\n"
        fea+=f"    sub {digclass} [{comma} {period}] {digits[d]}' by {digits[d]}.cont;\n"
    fea+="  } TempProtect;\n  lookup TempProtect2 {\n"
    for d in range(10):
        fea+=f"    sub {contclass} {digits[d]}' by {digits[d]}.cont;\n"
        fea+=f"    sub {digclass} {contclass} {digits[d]}' by {digits[d]}.cont;\n"
    fea+="  } TempProtect2;\n  lookup TempColour {\n"
    for unit,bucket in ((C,bucket_c),(F,bucket_f)):
        # negative: -D°C and -DD°C
        for d in range(10):
            fea+=f"  sub {minus}' {digits[d]} {deg} {unit} by {minus}.t0;\n"
            fea+=f"  sub {minus}.t0 {digits[d]}' {deg} {unit} by {twins[(d,0)]};\n"
            for e in range(10):
                fea+=f"  sub {minus}' {digits[d]} {digits[e]} {deg} {unit} by {minus}.t0;\n"
                fea+=f"  sub {minus}.t0 {digits[d]}' {digits[e]} {deg} {unit} by {twins[(d,0)]};\n"
                fea+=f"  sub {minus}.t0 {twins[(d,0)]} {digits[e]}' {deg} {unit} by {twins[(e,0)]};\n"
        # positive two-digit
        for t in range(10):
            for o in range(10):
                b=bucket(t,o,False)
                fea+=f"  sub {digits[t]}' {digits[o]} {deg} {unit} by {twins[(t,b)]};\n"
                fea+=f"  sub {twins[(t,b)]} {digits[o]}' {deg} {unit} by {twins[(o,b)]};\n"
        # positive one-digit (not preceded by digit: approximated by requiring
        # the digit directly before degree; two-digit rules already consumed
        # tens position, ones position handled above via twin backtrack)
        for d in range(10):
            b=bucket(None,d,False)
            fea+=f"  sub {digits[d]}' {deg} {unit} by {twins[(d,b)]};\n"
    fea+="  } TempColour;\n} calt;\n"
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,COLOURS)
    rename(f,family); f.save(out_path); return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Temp")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Temp.ttf"))
    ap.add_argument("--family", default="SmartOT Temp")
    args = ap.parse_args()
    print(build_temp(args.base, args.out, args.family))
