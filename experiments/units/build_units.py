#!/usr/bin/env python3
"""SmartOT Units: imperial values show their metric equivalent in-font.

A calt context rule (digit(s) + unit) fires a multiple substitution on the
last unit glyph: sub t by t small.eq small.one ... — the appended glyphs are
scaled-outline twins (~55%, raised baseline, blue) spelling e.g. =1,83m.
Lookup table (~28 entries): 1-12 ft->m, 1/2/3/6/12 in->cm, 1/5/10 mi->km,
1/2/5/10 lb->kg, 32/68/72/100 °F->°C. Czech decimal comma.
Text layer untouched: copy/paste keeps "6 ft"."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

BLUE = (0x00, 0x57, 0xB8, 0xFF)
SCALE = 0.55
RAISE = 380

# (value, unit, metric text appended as small glyphs)
TABLE = []
for ft in range(1, 13):
    TABLE.append((str(ft), "ft", f"={ft * 0.3048:.2f}".replace(".", ",") + "m"))
for inch in (1, 2, 3, 6, 12):
    TABLE.append((str(inch), "in",
                  f"={inch * 2.54:.2f}".replace(".", ",") + "cm"))
for mi in (1, 5, 10):
    TABLE.append((str(mi), "mi", f"={mi * 1.609344:.2f}".replace(".", ",") + "km"))
for lb in (1, 2, 5, 10):
    TABLE.append((str(lb), "lb", f"={lb * 0.4536:.2f}".replace(".", ",") + "kg"))
for fahr in (32, 68, 72, 100):
    TABLE.append((str(fahr), "°F", f"={round((fahr - 32) * 5 / 9)}°C"))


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

    guard = [glyph_for(f, c) for c in
             "0123456789.,-abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    letters = [glyph_for(f, c) for c in
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    fea = "@guard = [" + " ".join(sorted({g for g in guard if g})) + "];\n"
    fea += "@letters = [" + " ".join(sorted({g for g in letters if g})) + "];\n"
    rules_long, rules_short = [], []
    for i, (value, unit, metric) in enumerate(TABLE):
        unit_glyphs = [glyph_for(f, c) for c in unit]
        last = unit_glyphs[-1]
        if f"{last}.conv" not in f.getGlyphOrder():
            composite(f, f"{last}.conv", [(last, 0, 0)], f["hmtx"][last][0])
        expansion = " ".join([f"{last}.conv"] + [small[c] for c in metric])
        fea += f"lookup conv{i} {{ sub {last} by {expansion}; }} conv{i};\n"
        digits = " ".join(glyph_for(f, c) for c in value)
        head = " ".join(unit_glyphs[:-1])
        # with and without a space before the unit ("6 ft" / "6ft", "72 °F")
        # multi-digit values in an earlier pass, so 12 ft cannot
        # suffix-match as 2 ft
        rules = rules_long if len(value) > 1 else rules_short
        for mid in (f"{space} ", ""):
            pat = f"{digits} {mid}{head} {last}'".replace("  ", " ")
            # no suffix-matching inside longer numbers (13 ft is not 3 ft),
            # decimals (6.5 ft), or glued words (5 min, 6 ftx)
            rules.append(f"  ignore sub @guard {pat};\n")
            rules.append(f"  ignore sub {pat} @letters;\n")
            rules.append(f"  sub {pat} lookup conv{i};\n")
    fea += "lookup convertLong {\n" + "".join(rules_long) + "} convertLong;\n"
    fea += "lookup convertShort {\n" + "".join(rules_short) + "} convertShort;\n"
    fea += ("feature calt {\n  lookup convertLong;\n"
            "  lookup convertShort;\n} calt;\n")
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
