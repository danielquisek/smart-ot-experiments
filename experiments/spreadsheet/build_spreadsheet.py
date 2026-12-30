#!/usr/bin/env python3
"""SmartOT Spreadsheet: a two-cell spreadsheet that evaluates above the line.

Type exactly
    A1=5 B1=3 SUM(A1:B1)      or      A1=5 B1=3 PRODUCT(A1:B1)
(assignments in either order, single spaces) followed by a space or
punctuation, and the result appears in a green pill centred above the
whole expression: "= 8" / "= 15". The typed text stays foreground ink
and untouched in the text layer.

How: a font cannot compute, so this is a generated pattern table --
every (A1, B1) pair with values 0-9 for both functions, in both
assignment orders (400 calt rules, chunked into lookups of 25). The
result pill is a COLR composite baked into a twin of the first letter,
centred over the exact width of that expression (digit widths differ,
so centring is per combination).

Limits, plainly: only cells A1 and B1, only single-digit values 0-9,
only SUM and PRODUCT over the range A1:B1 (not B1:A1), uppercase only,
exactly one space between the three parts and none inside SUM(A1:B1),
no trailing "=" (the pill supplies it), and a boundary character
(space/punctuation) must follow the closing bracket -- at the very end
of a text with nothing after it, nothing shows yet. Anything else --
A1=12, A2, AVERAGE, lowercase sum -- is just ordinary text.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, set_colr, rename

GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
PALE = (0xD9, 0xF2, 0xE3, 0xFF)
SCALE = 0.5
PILL_Y0, PILL_Y1 = 780, 1250
TEXT_Y = 855


def fix_component_flags(f):
    """Helper composites lack ARGS_ARE_XY_VALUES/WORDS flags; set them so
    renderers (FreeType/browsers) honour component offsets."""
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004



def round_coords(f):
    """Baked offsets/scales can be fractional; glyf wants integers."""
    for g in f["glyf"].glyphs.values():
        if getattr(g, "coordinates", None) is not None:
            for i, (x, y) in enumerate(g.coordinates):
                g.coordinates[i] = (int(round(x)), int(round(y)))
        for c in getattr(g, "components", []):
            c.x, c.y = int(round(c.x)), int(round(c.y))
    for name, (adv, lsb) in list(f["hmtx"].metrics.items()):
        g = f["glyf"][name]
        g.recalcBounds(f["glyf"])
        # FreeType shifts a glyph by lsb - xMin; baked-offset layer
        # glyphs must therefore carry lsb == xMin to land where drawn.
        f["hmtx"].metrics[name] = (int(round(adv)), int(g.xMin))

def text_outline(f, name, text, x, y, scale=SCALE):
    """One glyph holding `text` outlines scaled and baked at (x, y)."""
    pen = TTGlyphPen(f.getGlyphSet())
    cx = x
    for ch in text:
        g = glyph_for(f, ch)
        assert g, ch
        tpen = TransformPen(pen, (scale, 0, 0, scale, cx, y))
        f.getGlyphSet()[g].draw(tpen)
        cx += f["hmtx"][g][0] * scale
    return add_glyph(f, name, pen.glyph(), 0)


def build_spreadsheet(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    variants = {}          # typed expression -> twin glyph of its first letter
    for func in ("SUM", "PRODUCT"):
        for a in range(10):
            for b in range(10):
                result = a + b if func == "SUM" else a * b
                for swapped in (False, True):
                    first_cell, second_cell = ("B1", "A1") if swapped else ("A1", "B1")
                    first_val, second_val = (b, a) if swapped else (a, b)
                    expr = (f"{first_cell}={first_val} {second_cell}={second_val} "
                            f"{func}(A1:B1)")
                    first = glyph_for(f, expr[0])
                    expr_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in expr)
                    label = f"= {result}"
                    label_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in label) * SCALE
                    x = (expr_w - label_w) / 2
                    tag = f"{func}{a}{b}{'s' if swapped else ''}"
                    pill = rect_glyph(f, f"sheet.pill{tag}",
                                      x - 100, PILL_Y0, x + label_w + 100, PILL_Y1, 0)
                    text = text_outline(f, f"sheet.res{tag}", label, x, TEXT_Y)
                    name = f"{first}.sheet{tag}"
                    # non-COLR fallback: letter + result text, no pill
                    composite(f, name, [(first, 0, 0), (text, 0, 0)],
                              f["hmtx"][first][0])
                    layers[name] = [(first, 0xFFFF), (pill, 1), (text, 0)]
                    variants[expr] = name
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, " ")) if g]
    boundary = spaces + [glyph_for(f, c) for c in ".,!?;:)]}\"-–/”’"
                         if glyph_for(f, c)]
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    fea = f"@bnd = [{' '.join(boundary)}];\n"
    fea += f"@guard = [{' '.join(sorted({g for g in guard if g}))}];\n"
    items = list(variants.items())
    lookups = []
    for start in range(0, len(items), 25):   # chunk the big table
        lname = f"Sheet{start // 25}"
        lookups.append(lname)
        fea += f"lookup {lname} {{\n"
        for expr, name in items[start:start + 25]:
            rest = " ".join(glyph_for(f, ch) for ch in expr[1:])
            fea += f"  ignore sub @guard {glyph_for(f, expr[0])}' {rest} @bnd;\n"
        for expr, name in items[start:start + 25]:
            rest = " ".join(glyph_for(f, ch) for ch in expr[1:])
            fea += f"  sub {glyph_for(f, expr[0])}' {rest} @bnd by {name};\n"
        fea += f"}} {lname};\n"
    fea += ("feature calt {\n" + "".join(f"  lookup {n};\n" for n in lookups)
            + "} calt;\n")
    print("spreadsheet rules", len(items))
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREEN, PALE])
    fix_component_flags(f)
    round_coords(f)
    rename(f, family)
    # room for the pill above the line
    f["hhea"].ascent = max(f["hhea"].ascent, 1300)
    f["OS/2"].sTypoAscender = max(f["OS/2"].sTypoAscender, 1300)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1300)
    f.save(out_path)
    return out_path


LINES = ["A1=5 B1=3 SUM(A1:B1) ",
         "A1=7 B1=8 PRODUCT(A1:B1) ",
         "B1=9 A1=9 SUM(A1:B1) ",
         "A1=0 B1=4 PRODUCT(A1:B1) "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Spreadsheet")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Spreadsheet.ttf"))
    ap.add_argument("--family", default="SmartOT Spreadsheet")
    args = ap.parse_args()
    print(build_spreadsheet(args.base, args.out, args.family))
