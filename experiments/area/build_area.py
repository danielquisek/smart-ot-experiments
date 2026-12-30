#!/usr/bin/env python3
"""SmartOT Area: digit sequences render as a filled area chart.
100 trapezoid fill glyphs + line segments, calt lookahead like Spark.
Text layer untouched.

Limits: as Spark -- every digit sequence fills, height is the raw
digit 0-9 with no axis or normalisation, and decimal comma/point or
minus breaks the filled shape (tick / red block below the baseline)."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, rect_glyph, add_glyph, set_colr, rename
# digit gradient, shared with SmartOT Chart
GRADIENT = [  # 0..9
    (0xB8,0xC4,0xD6,0xFF),(0x00,0x57,0xB8,0xFF),(0x00,0x7A,0xC8,0xFF),
    (0x00,0x9E,0xA8,0xFF),(0x0E,0xA8,0x6E,0xFF),(0x3D,0xB8,0x3D,0xFF),
    (0x8F,0xC0,0x1E,0xFF),(0xE8,0xA8,0x00,0xFF),(0xE8,0x6E,0x00,0xFF),
    (0xD9,0x2B,0x2B,0xFF),
]
RED = (0xD9,0x2B,0x2B,0xFF)

def build_area(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    adv = int(0.42*upm); max_h = int(0.70*upm); t = int(0.07*upm)
    def h(d): return int(max_h*d/9)
    layers = {}
    for a in range(10):
        for b in range(10):
            fill = f"area.fill{a}.{b}"
            pen = TTGlyphPen(None)
            pen.moveTo((0,0)); pen.lineTo((0,h(a))); pen.lineTo((adv,h(b))); pen.lineTo((adv,0))
            pen.closePath()
            add_glyph(f, fill, pen.glyph(), adv, lsb=0)
            line = f"area.line{a}.{b}"
            pen = TTGlyphPen(None)
            pen.moveTo((0,h(a)-t//2)); pen.lineTo((adv,h(b)-t//2))
            pen.lineTo((adv,h(b)+t//2)); pen.lineTo((0,h(a)+t//2))
            pen.closePath()
            add_glyph(f, line, pen.glyph(), adv, lsb=0)
            name = f"area.{a}.{b}"
            rect_glyph(f, name, 0, 0, 1, 1, adv)  # base glyph, layers paint it
            layers[name] = [(fill, 10+a), (line, a)]
    for d in range(10):
        name = f"area.pt{d}"
        s = int(0.05*upm)
        rect_glyph(f, name, -s, 0, s, max(h(d),1), adv)
        layers[name] = [(name, 10+d)]
    rect_glyph(f, "area.sep", 40, 0, 160, int(0.04*upm), 200)
    layers["area.sep"] = [("area.sep", 0)]
    rect_glyph(f, "area.neg", 60, -int(0.30*upm), adv-60, 0, adv)
    layers["area.neg"] = [("area.neg", 20)]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    fea = "feature calt {\n  lookup AreaSeg {\n"
    for a in range(10):
        for b in range(10):
            fea += f"    sub {digits[a]}' {digits[b]} by area.{a}.{b};\n"
    fea += "  } AreaSeg;\n"
    for d in range(10):
        fea += f"  sub {digits[d]} by area.pt{d};\n"
    for ch in ",.":
        fea += f"  sub {glyph_for(f,ch)} by area.sep;\n"
    fea += f"  sub {glyph_for(f,'-')} by area.neg;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    translucent = [(r,g,b,0x66) for (r,g,b,a) in GRADIENT]
    set_colr(f, layers, GRADIENT+translucent+[RED])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Area")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Area.ttf"))
    ap.add_argument("--family", default="SmartOT Area")
    args = ap.parse_args()
    print(build_area(args.base, args.out, args.family))
