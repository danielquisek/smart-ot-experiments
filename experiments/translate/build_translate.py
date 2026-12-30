#!/usr/bin/env python3
"""SmartOT Translate (Say Sans-inspired): type English, Czech
translation appears above the word. Dictionary pattern-matched by calt;
translation drawn as scaled glyph composites over the first letter.
Appears once a word boundary (space/punctuation) follows. Text untouched."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

DICT={
 "hello":"ahoj","world":"svět","cat":"kočka","dog":"pes","house":"dům",
 "water":"voda","book":"kniha","love":"láska","friend":"přítel","school":"škola",
 "city":"město","river":"řeka","sun":"slunce","moon":"měsíc","tree":"strom",
 "bird":"pták","fish":"ryba","bread":"chléb","milk":"mléko","coffee":"káva",
 "morning":"ráno","night":"noc","day":"den","year":"rok","time":"čas",
 "man":"muž","woman":"žena","child":"dítě","mother":"matka","father":"otec",
 "king":"král","queen":"královna","fire":"oheň","earth":"země","wind":"vítr",
 "rain":"déšť","snow":"sníh","summer":"léto","winter":"zima","spring":"jaro",
 "autumn":"podzim","red":"červená","blue":"modrá","green":"zelená","black":"černá",
 "white":"bílá","big":"velký","small":"malý","good":"dobrý","bad":"špatný",
 "new":"nový","old":"starý","happy":"šťastný","thank":"děkuji","please":"prosím",
 "yes":"ano","no":"ne","one":"jeden","two":"dva","three":"tři",
 "font":"písmo","letter":"písmeno","word":"slovo","language":"jazyk",
}
BLUE=(0x00,0x57,0xB8,0xFF)

def scaled_twin(f,gname,scale=0.42):
    name=f"{gname}.small"
    if name in f.getGlyphOrder(): return name
    pen=TTGlyphPen(f.getGlyphSet())
    tpen=TransformPen(pen,(scale,0,0,scale,0,0))
    f.getGlyphSet()[gname].draw(tpen)
    add_glyph(f,name,pen.glyph(),int(f["hmtx"][gname][0]*scale))
    return name

def build_translate(base_path,out_path,family):
    f=load(base_path)
    upm=f["head"].unitsPerEm
    layers={}
    # translation composites over first letter, both cases
    variants={}
    for en,cz in DICT.items():
        for form in (en,en.capitalize()):
            first=glyph_for(f,form[0])
            name=f"{first}.tr{en}"
            comps=[(first,0,0)]
            word_w=sum(f["hmtx"][glyph_for(f,ch)][0] for ch in form)
            trans_w=sum(int(f["hmtx"][glyph_for(f,ch)][0]*0.42) for ch in cz if glyph_for(f,ch))
            x=(word_w-trans_w)//2; y=int(0.78*upm)
            for ch in cz:
                g=glyph_for(f,ch)
                if g is None: continue
                small=scaled_twin(f,g)
                comps.append((small,x,y))
                x+=int(f["hmtx"][g][0]*0.42)
            composite(f,name,comps,f["hmtx"][first][0])
            variants[form]=name
            # colour only translation layer parts: COLR layers are whole
            # glyphs, so colour via separate layer glyphs is complex; instead
            # paint composite in ink and add blue copy of small parts.
            layers[name]=[(first,0xFFFF)]+[(c[0],0) for c in comps[1:]]
            # reposition layer glyphs: COLR v0 has no offsets, so bake
            # position into per-word layer glyphs
            baked=[]
            x=(word_w-trans_w)//2
            for ch in cz:
                g=glyph_for(f,ch)
                if g is None: continue
                small=scaled_twin(f,g)
                lname=f"{small}.at{en}{x}"
                composite(f,lname,[(small,x,y)],0)
                baked.append((lname,0))
                x+=int(f["hmtx"][g][0]*0.42)
            layers[name]=[(first,0xFFFF)]+baked
    boundary=[glyph_for(f,c) for c in " .,!?;:)]"]
    boundary=[b for b in boundary if b]
    bclass=" ".join(boundary)
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    fea="@guard = [" + " ".join(sorted({g for g in guard if g})) + "];\n"
    fea+="feature calt {\n"
    for form,name in variants.items():
        rest=" ".join(glyph_for(f,ch) for ch in form[1:])
        fea+=f"  ignore sub @guard {glyph_for(f,form[0])}' {rest} [{bclass}];\n"
    for form,name in variants.items():
        rest=" ".join(glyph_for(f,ch) for ch in form[1:])
        fea+=f"  sub {glyph_for(f,form[0])}' {rest} [{bclass}] by {name};\n"
    fea+="} calt;\n"
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,[BLUE])
    rename(f,family); f.save(out_path); return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Translate")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Translate.ttf"))
    ap.add_argument("--family", default="SmartOT Translate")
    args = ap.parse_args()
    print(build_translate(args.base, args.out, args.family))
