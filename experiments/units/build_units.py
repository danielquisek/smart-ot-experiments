#!/usr/bin/env python3
"""SmartOT units: Type values from 0 to 60 ft, in, mi or lb, or temperatures from −40 to 200°F. The metric equivalent appears alongside in raised blue text. Whole numbers and supported ordinary/nonbreaking separators work; Fahrenheit accepts a hyphen or true minus.

Limits: Whole 0–60 ft/in/mi/lb, −40 to 200°F; glued, one ordinary space or supported nonbreaking space before the unit. Rounded to two decimal places for lengths/weights and integer °C; nonlisted values, decimals or mixed compound units are not computed.
Text layer untouched.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, word_guard

BLUE = (0x00, 0x57, 0xB8, 0xFF)
SCALE = 0.55
RAISE = 380

# (value, unit, metric text appended as small glyphs)
TABLE = []
for unit,metric,factor in (("ft","m",.3048),("in","cm",2.54),("mi","km",1.609344),("lb","kg",.45359237)):
    for n in range(0,61):
        TABLE.append((str(n),unit,f"={n * factor:.2f}".replace(".",",")+metric))
for fahr in range(-40,201):
    metric=f"={round((fahr-32)*5/9)}°C"
    TABLE.append((str(fahr),"°F",metric))
    if fahr<0:TABLE.append((str(fahr).replace("-","−"),"°F",metric))


def small_twin(f, glyphset, ch):
    """Scaled + raised outline twin of ch's glyph, named <glyph>.small."""
    g = glyph_for(f, ch)
    name = f"{g}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(glyphset)  # base glyphs may be composites
    tpen = TransformPen(pen, (SCALE, 0, 0, SCALE, 0, RAISE))
    glyphset[g].draw(tpen)
    adv = int(f["hmtx"][g][0] * SCALE) + 12
    add_glyph(f, name, pen.glyph(), adv, lsb=int(f["hmtx"][g][1] * SCALE))
    return name


def build_units(base_path, out_path, family):
    f = load(base_path)
    glyphset = f.getGlyphSet()
    space = glyph_for(f, " ")
    layers = {}
    small = {}
    for _, _, metric in TABLE:
        for ch in metric:
            if ch not in small:
                small[ch] = small_twin(f, glyphset, ch)
                layers[small[ch]] = [(small[ch], 0)]

    digits=[glyph_for(f,c) for c in "0123456789"]
    signs=[glyph_for(f,c) for c in "-−"]
    last_glyphs=sorted({glyph_for(f,u[-1]) for _,u,_ in TABLE})
    spaces=sorted({glyph_for(f,c) for c in " \u00a0\u202f" if glyph_for(f,c)})
    for g in digits+signs:
        composite(f,g+".prot",[(g,0,0)],f["hmtx"][g][0])
    for g in last_glyphs:
        composite(f,g+".safe",[(g,0,0)],f["hmtx"][g][0])
        composite(f,g+".conv",[(g,0,0)],f["hmtx"][g][0])
    def cls(n,gs):return f"@{n} = [{' '.join(gs)}];\n"
    guard=sorted({g for g in word_guard(f)+[glyph_for(f,c) for c in ".,-−/:"]+[d+".prot" for d in digits]+[sg+".prot" for sg in signs] if g})
    fea=cls("Guard",guard)+cls("Digits",digits)+cls("Prot",[g+".prot" for g in digits])+cls("Signs",signs)+cls("SignProt",[g+".prot" for g in signs])
    fea+=cls("Word",word_guard(f)+[g+".prot" for g in digits])+cls("Last",last_glyphs)+cls("Safe",[g+".safe" for g in last_glyphs])+cls("Space",spaces)
    fea+="lookup GuardDigits { sub @Guard @Digits' by @Prot; sub @Guard @Signs' by @SignProt; } GuardDigits;\n"
    fea+="lookup GuardLast {\n"
    for unit in sorted({u for _,u,_ in TABLE}):
        head=" ".join(glyph_for(f,c) for c in unit[:-1]);last=glyph_for(f,unit[-1])
        fea+=f"  sub {head} {last}' @Word by {last}.safe;\n"
    fea+="} GuardLast;\n"
    rules=[]
    # Number-continuation twins preserve the visual text but guarantee that
    # only a complete integer starts a conversion; no 161 ft -> 61 ft.
    for i,(value,unit,metric) in enumerate(TABLE):
        unit_glyphs=[glyph_for(f,c) for c in unit];last=unit_glyphs[-1]
        expansion=" ".join([last+".conv"]+[small[c] for c in metric])
        fea+=f"lookup conv{i} {{ sub {last} by {expansion}; }} conv{i};\n"
        source=[glyph_for(f,c)+(".prot" if j and c.isdigit() else "") for j,c in enumerate(value)]
        head=" ".join(unit_glyphs[:-1]);num=" ".join(source)
        for mid in ("","@Space "):
            pat=f"{num} {mid}{head} {last}'".replace("  "," ")
            rules.append(f"  sub {pat} lookup conv{i};\n")
    lookups=[]
    for offset in range(0,len(rules),60):
        name=f"convert{offset}";lookups.append(name)
        fea+=f"lookup {name} {{\n"+"".join(rules[offset:offset+60])+f"}} {name};\n"
    fea+="feature calt { lookup GuardDigits; lookup GuardLast; "+" ".join(f"lookup {l};" for l in lookups)+" } calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["6 ft, 12 in, 5 mi,",
           "10 lb, 72°F, 100°F",
           "1 ft, 3 in, 1 mi, 2 lb, 32°F",
           "Výška 6 ft, váha 10 lb, 68 °F"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Units")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Units.ttf"))
    ap.add_argument("--family", default="SmartOT Units")
    args = ap.parse_args()
    print(build_units(args.base, args.out, args.family))
