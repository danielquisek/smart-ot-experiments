#!/usr/bin/env python3
"""SmartOT Braille: Braille cell above every letter, always on.

Each a-z / A-Z letter is calt-substituted by a composite of itself
(foreground ink) plus its English Braille 2x3 dot cell centred above it
(COLR): raised dots ink, empty positions pale, so the full cell grid is
always visible. No boundary needed. Text layer untouched.

Limits: letters a-z/A-Z only (English Braille alphabet) -- no digits,
punctuation, contractions or accented letters; uppercase shows the same
cell as lowercase (no capital sign); the cell sits in the ascender space
above the letter, so tight line spacing may crowd the line above.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

# Raised dot numbers per letter; cell layout 1 4 / 2 5 / 3 6.
BRAILLE = {
    "a": (1,), "b": (1, 2), "c": (1, 4), "d": (1, 4, 5), "e": (1, 5),
    "f": (1, 2, 4), "g": (1, 2, 4, 5), "h": (1, 2, 5), "i": (2, 4),
    "j": (2, 4, 5), "k": (1, 3), "l": (1, 2, 3), "m": (1, 3, 4),
    "n": (1, 3, 4, 5), "o": (1, 3, 5), "p": (1, 2, 3, 4),
    "q": (1, 2, 3, 4, 5), "r": (1, 2, 3, 5), "s": (2, 3, 4),
    "t": (2, 3, 4, 5), "u": (1, 3, 6), "v": (1, 2, 3, 6),
    "w": (2, 4, 5, 6), "x": (1, 3, 4, 6), "y": (1, 3, 4, 5, 6),
    "z": (1, 3, 5, 6),
}
INK = (0x1B, 0x1B, 0x2F, 0xFF)
PALE = (0xAF, 0xC0, 0xD8, 0xFF)
R = 46                 # dot radius
COL_DX = 72            # column offset from letter centre
ROWS = (960, 868, 776)  # dot centre heights, top row first


def dot_glyph(f, name, cx, cy):
    pen = TTGlyphPen(None)
    pts = [(cx + R * math.cos(a), cy + R * math.sin(a))
           for a in [i * math.pi / 8 for i in range(16)]]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)




def build_braille(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    rules = {"lower": [], "upper": []}
    for ch, raised in BRAILLE.items():
        for form in (ch, ch.upper()):
            g = glyph_for(f, form)
            adv = f["hmtx"][g][0]
            name = f"{g}.braille"
            comps, baked = [(g, 0, 0)], []
            for dot in range(1, 7):
                col = -COL_DX if dot <= 3 else COL_DX
                row = ROWS[(dot - 1) % 3]
                dname = dot_glyph(f, f"{g}.b{dot}", adv / 2 + col, row)
                comps.append((dname, 0, 0))
                baked.append((dname, 0 if dot in raised else 1))
            composite(f, name, comps, adv)
            layers[name] = [(g, 0xFFFF)] + baked
            rules["lower" if form == ch else "upper"].append(
                f"  sub {g}' by {name};\n")
    fea = ""
    for key, chunk in rules.items():
        fea += f"lookup Braille{key.capitalize()} {{\n" + "".join(chunk) \
            + f"}} Braille{key.capitalize()};\n"
    fea += ("feature calt {\n  lookup BrailleLower;\n"
            "  lookup BrailleUpper;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [INK, PALE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = ["braille reads", "abcdefghijklmnopqrstuvwxyz",
         "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "dot dot dot"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Braille")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Braille.ttf"))
    ap.add_argument("--family", default="SmartOT Braille")
    args = ap.parse_args()
    print(build_braille(args.base, args.out, args.family))
