#!/usr/bin/env python3
"""SmartOT Shoes: EU shoe size shows US/UK equivalents above it.

Typing "EU 42" or "EU42" (EU 36-48, half sizes included) shows
"US 8.5 · UK 8" as scaled glyph composites centred above the typed
form, in blue (COLR); the typed form stays foreground ink. Appears
once a word boundary (space/punctuation) follows. Half sizes are
matched in earlier lookups than whole sizes, so "EU42.5" cannot
suffix-match as "EU42" + full stop. Text layer untouched.

Table: generic men's conversion (EU42 = US 8.5 / UK 8, EU45 =
US 11 / UK 10.5, ...), generated as US = 8.5 + 0.75*(EU-42) rounded
to the nearest half size, UK = US - 0.5; half EU sizes interpolated
the same way. Brand lasts vary by up to half a size -- treat as a
guide, not a fit guarantee.

Limits: men's table only (women's US runs ~1.5 sizes higher for the
same EU); only the "EU42" / "EU 42" forms match (not "42 EU", not
lowercase "eu42"); sizes outside EU 36-48 show nothing.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

BLUE = (0x00, 0x57, 0xB8, 0xFF)
SCALE = 0.38


def fmt(x):
    return str(int(x)) if x == int(x) else str(x)


def table():
    """[(eu, us, uk)] EU 36-48 in half steps, generic men's."""
    out = []
    for i in range(25):
        eu = 36 + i / 2
        us = math.floor((8.5 + 0.75 * (eu - 42)) * 2 + 0.5) / 2
        out.append((eu, us, us - 0.5))
    return out


def scaled_twin(f, gname, scale=SCALE):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    tpen = TransformPen(pen, (scale, 0, 0, scale, 0, 0))
    f.getGlyphSet()[gname].draw(tpen)
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name




def build_shoes(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    layers = {}
    # (typed form, variant glyph) -- half sizes first (see docstring)
    forms = {"half": [], "whole": []}
    for eu, us, uk in table():
        label = f"US {fmt(us)} · UK {fmt(uk)}"
        for typed in (f"EU{fmt(eu)}", f"EU {fmt(eu)}"):
            first = glyph_for(f, typed[0])
            tag = typed.replace(" ", "_").replace(".", "p")
            name = f"{first}.sh{tag}"
            typed_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in typed)
            label_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * SCALE)
                          for ch in label)
            x = (typed_w - label_w) // 2
            y = int(0.78 * upm)
            comps = [(first, 0, 0)]
            baked = []  # COLR v0 has no offsets: bake position into glyphs
            for ch in label:
                g = glyph_for(f, ch)
                assert g, (label, ch)
                small = scaled_twin(f, g)
                comps.append((small, x, y))
                lname = f"{small}.at{tag}{x}"
                if lname not in f.getGlyphOrder():
                    composite(f, lname, [(small, x, y)], 0)
                baked.append((lname, 0))
                x += int(f["hmtx"][g][0] * SCALE)
            composite(f, name, comps, f["hmtx"][first][0])
            layers[name] = [(first, 0xFFFF)] + baked
            forms["half" if eu != int(eu) else "whole"].append((typed, name))
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, " ")) if g]
    boundary = spaces + [g for g in (glyph_for(f, c) for c in
                         ".,!?;:)]}\"-–/”’") if g]
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    digits = [glyph_for(f, c) for c in "0123456789"]
    seps = [glyph_for(f, c) for c in ".,"]
    fea = f"@bnd = [{' '.join(boundary)}];\n"
    fea += f"@guard = [{' '.join(sorted({g for g in guard if g}))}];\n"
    fea += f"@digits = [{' '.join(digits)}];\n"
    fea += f"@seps = [{' '.join(g for g in seps if g)}];\n"
    lookups = []
    for key in ("half", "whole"):
        items = forms[key]
        for start in range(0, len(items), 10):   # chunk the table
            lname = f"Shoes{key.capitalize()}{start // 10}"
            lookups.append(lname)
            fea += f"lookup {lname} {{\n"
            for typed, name in items[start:start + 10]:
                rest = " ".join(glyph_for(f, ch) for ch in typed[1:])
                fea += f"  ignore sub @guard {glyph_for(f, typed[0])}' {rest} @bnd;\n"
                # EU42.5 / EU42,5 must not show whole-size EU42 equivalents
                fea += f"  ignore sub {glyph_for(f, typed[0])}' {rest} @seps @digits;\n"
            for typed, name in items[start:start + 10]:
                rest = " ".join(glyph_for(f, ch) for ch in typed[1:])
                fea += f"  sub {glyph_for(f, typed[0])}' {rest} @bnd by {name};\n"
            fea += f"}} {lname};\n"
    fea += "feature calt {\n" + "".join(f"  lookup {n};\n" for n in lookups) \
        + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = ["Size EU 42, EU42.5, EU 45,",
         "EU36, EU 39.5, EU 48.",
         "Barefoot EU 41, boots EU 44.5,",
         "not EU 35, not 42 EU."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Shoes")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Shoes.ttf"))
    ap.add_argument("--family", default="SmartOT Shoes")
    args = ap.parse_args()
    print(build_shoes(args.base, args.out, args.family))
