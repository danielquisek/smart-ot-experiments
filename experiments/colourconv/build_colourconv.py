#!/usr/bin/env python3
"""SmartOT Colour: type a colour value, conversions appear above
with a live swatch. rgb(R,G,B) <-> #RRGGBB <-> cmyk(C,M,Y,K).
Web-safe cube (steps of 51, 216 colours) + 28 named CSS colours +
14 Czech colour names (červená, modrá, zelená, ...), all lowercase
exact spelling. Text layer untouched; appears once a boundary
follows."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, set_colr, rename

NAMED={"red":(255,0,0),"lime":(0,255,0),"blue":(0,0,255),"yellow":(255,255,0),
"cyan":(0,255,255),"magenta":(255,0,255),"orange":(255,165,0),"purple":(128,0,128),
"pink":(255,192,203),"brown":(165,42,42),"grey":(128,128,128),"gray":(128,128,128),
"black":(0,0,0),"white":(255,255,255),"navy":(0,0,128),"teal":(0,128,128),
"olive":(128,128,0),"maroon":(128,0,0),"gold":(255,215,0),"silver":(192,192,192),
"coral":(255,127,80),"salmon":(250,128,114),"khaki":(240,230,140),"indigo":(75,0,130),
"violet":(238,130,238),"beige":(245,245,220),"ivory":(255,255,240),"turquoise":(64,224,208)}

# Czech colour names at their CSS-equivalent values (zelená is CSS
# green, not lime; fialová is CSS purple, not violet)
NAMED_CZ={"červená":(255,0,0),"modrá":(0,0,255),"zelená":(0,128,0),
"žlutá":(255,255,0),"černá":(0,0,0),"bílá":(255,255,255),
"růžová":(255,192,203),"fialová":(128,0,128),"oranžová":(255,165,0),
"hnědá":(165,42,42),"šedá":(128,128,128),"zlatá":(255,215,0),
"stříbrná":(192,192,192),"tyrkysová":(64,224,208)}

def cmyk(r,g,b):
    if (r,g,b)==(0,0,0): return (0,0,0,100)
    k=1-max(r,g,b)/255
    c=(1-r/255-k)/(1-k); m=(1-g/255-k)/(1-k); y=(1-b/255-k)/(1-k)
    return tuple(round(v*100) for v in (c,m,y,k))

def entries():
    cols=set()
    vals=(0,51,102,153,204,255)
    for r in vals:
        for g in vals:
            for b in vals: cols.add((r,g,b))
    out=[]
    for (r,g,b) in sorted(cols):
        hx=f"#{r:02X}{g:02X}{b:02X}"; c,m,y,k=cmyk(r,g,b)
        out.append((f"rgb({r},{g},{b})",hx,f"cmyk({c},{m},{y},{k})",(r,g,b)))
        out.append((hx,f"rgb({r},{g},{b})",f"cmyk({c},{m},{y},{k})",(r,g,b)))
        out.append((hx.lower(),f"rgb({r},{g},{b})",f"cmyk({c},{m},{y},{k})",(r,g,b)))
        out.append((f"cmyk({c},{m},{y},{k})",hx,f"rgb({r},{g},{b})",(r,g,b)))
    for name,(r,g,b) in {**NAMED,**NAMED_CZ}.items():
        hx=f"#{r:02X}{g:02X}{b:02X}"; c,m,y,k=cmyk(r,g,b)
        out.append((name,hx,f"rgb({r},{g},{b})",(r,g,b)))
        out.append((f"rgb({r},{g},{b})",hx,f"cmyk({c},{m},{y},{k})",(r,g,b)))
        out.append((hx,f"rgb({r},{g},{b})",f"cmyk({c},{m},{y},{k})",(r,g,b)))
    # dedupe by typed form, keep first
    seen={}; 
    for e in out: seen.setdefault(e[0],e)
    return list(seen.values())

def scaled_twin(f,gname,scale=0.40):
    name=f"{gname}.small40"
    if name in f.getGlyphOrder(): return name
    pen=TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen,(scale,0,0,scale,0,0)))
    add_glyph(f,name,pen.glyph(),int(f["hmtx"][gname][0]*scale))
    return name

def build(base_path,out_path,family):
    f=load(base_path); upm=f["head"].unitsPerEm
    palette=[(0x11,0x18,0x26,0xFF)]  # 0 = ink for above text
    pal_index={}
    def pal(rgb):
        if rgb not in pal_index:
            pal_index[rgb]=len(palette); palette.append((rgb[0],rgb[1],rgb[2],0xFF))
        return pal_index[rgb]
    layers={}; variants={}
    for i,(typed,line1,line2,rgb) in enumerate(entries()):
        first=glyph_for(f,typed[0])
        if first is None: continue
        name=f"{first}.cc{i}"
        typed_w=sum(f["hmtx"][glyph_for(f,ch)][0] for ch in typed if glyph_for(f,ch))
        comps=[(first,0,0)]; baked=[(first,pal(rgb))]
        for row,line in enumerate((line1,line2)):
            y=int((0.82+row*0.36)*upm)
            line_w=sum(int(f["hmtx"][glyph_for(f,ch)][0]*0.40) for ch in line if glyph_for(f,ch))
            x=(typed_w-line_w)//2
            if row==0: x+=int(0.30*upm)  # room for swatch
            for ch in line:
                g=glyph_for(f,ch)
                if g is None: continue
                small=scaled_twin(f,g)
                lname=f"{small}.cc{i}r{row}x{x}"
                composite(f,lname,[(small,x,y)],0)
                comps.append((small,x,y)); baked.append((lname,0))
                x+=int(f["hmtx"][g][0]*0.40)
        # swatch square left of first line
        sw=f"swatch.cc{i}"
        sx=max(0,(typed_w-sum(int(f['hmtx'][glyph_for(f,ch)][0]*0.40) for ch in line1 if glyph_for(f,ch)))//2)
        rect_glyph(f,sw,sx,int(0.82*upm),sx+int(0.26*upm),int(1.08*upm),0)
        comps.append((sw,0,0)); baked.append((sw,pal(rgb)))
        composite(f,name,comps,f["hmtx"][first][0])
        layers[name]=baked; variants[typed]=name
    boundary=[glyph_for(f,c) for c in " .,!?;:)"]
    bclass=" ".join(b for b in boundary if b)
    entry_rgb={typed:rgb for typed,_,_,rgb in entries()}
    twins={}
    def twin(g,rgb):
        key=(g,rgb)
        if key not in twins:
            name=f"{g}.ccol{pal(rgb)}"
            composite(f,name,[(g,0,0)],f["hmtx"][g][0])
            layers[name]=[(name,pal(rgb))]
            twins[key]=name
        return twins[key]
    typed_glyphs=set()
    for typed in variants:
        for ch in typed:
            g=glyph_for(f,ch)
            if g: typed_glyphs.add(g)
    rgbs=sorted(set(entry_rgb.values()))
    for rgb in rgbs:
        for g in typed_glyphs: twin(g,rgb)
    fea=""
    # glued-letter guard, Czech letters included so áčervená and
    # áorange stay plain like xorange does
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
             "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"]
    fea += "@guard = [" + " ".join(sorted({g for g in guard if g})) + "];\n"
    for rgb in rgbs:
        firsts=[variants[t] for t in variants if entry_rgb[t]==rgb]
        fea+=f"@first_{pal(rgb)} = [{' '.join(firsts)}];\n"
        cols=[twins[(g,rgb)] for g in typed_glyphs]
        fea+=f"@col_{pal(rgb)} = [{' '.join(cols)}];\n"
    fea+="feature calt {\n"
    items=sorted(variants.items(),key=lambda kv:-len(kv[0]))
    for ci in range(0,len(items),150):
        fea+=f"  lookup First{ci//150} {{\n"
        for typed,name in items[ci:ci+150]:
            glyphs=[glyph_for(f,ch) for ch in typed]
            if any(g is None for g in glyphs): continue
            rest=" ".join(glyphs[1:])
            fea+=f"    ignore sub @guard {glyphs[0]}' {rest} [{bclass}];\n"
        for typed,name in items[ci:ci+150]:
            glyphs=[glyph_for(f,ch) for ch in typed]
            if any(g is None for g in glyphs): continue
            rest=" ".join(glyphs[1:])
            fea+=f"    sub {glyphs[0]}' {rest} [{bclass}] by {name};\n"
        fea+=f"  }} First{ci//150};\n"
    for ci in range(0,len(rgbs),24):
        fea+=f"  lookup Colour{ci//24} {{\n"
        for rgb in rgbs[ci:ci+24]:
            p=pal(rgb)
            for g in sorted(typed_glyphs):
                fea+=f"    sub [@first_{p} @col_{p}] {g}' by {twins[(g,rgb)]};\n"
        fea+=f"  }} Colour{ci//24};\n"
    fea+="} calt;\n"
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,palette)
    rename(f,family); f.save(out_path); return out_path,len(variants),len(palette)


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Colour")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Colour.ttf"))
    ap.add_argument("--family", default="SmartOT Colour")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
