#!/usr/bin/env python3
"""SmartOT Spark: digit sequences render as a sparkline.
100 segment glyphs (digit -> next digit) chosen by calt chaining rules;
a trailing digit becomes a point. Text layer untouched.

Limits: every digit sequence becomes a line, including digits inside
words or identifiers; height is the raw digit 0-9 with no axis or
normalisation. Decimal comma/point is a baseline tick and minus a
red block below the baseline, breaking the line."""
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

def build_spark(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    adv = int(0.42*upm); max_h = int(0.70*upm); t = int(0.07*upm)
    def h(d): return int(max_h*d/9)
    layers = {}
    for a in range(10):
        for b in range(10):
            name = f"spark.{a}.{b}"
            pen = TTGlyphPen(None)
            pen.moveTo((0, h(a)-t//2)); pen.lineTo((adv, h(b)-t//2))
            pen.lineTo((adv, h(b)+t//2)); pen.lineTo((0, h(a)+t//2))
            pen.closePath()
            add_glyph(f, name, pen.glyph(), adv, lsb=0)
            layers[name] = [(name, a)]
    for d in range(10):
        name = f"spark.pt{d}"
        s = int(0.11*upm)
        rect_glyph(f, name, -s//2, h(d)-s//2, s//2, h(d)+s//2, adv)  # joins previous segment end
        layers[name] = [(name, d)]
    rect_glyph(f, "spark.sep", 40, 0, 160, int(0.04*upm), 200)
    layers["spark.sep"] = [("spark.sep", 0)]
    rect_glyph(f, "spark.neg", 60, -int(0.30*upm), adv-60, 0, adv)
    layers["spark.neg"] = [("spark.neg", 10)]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    fea = "feature calt {\n  lookup SparkSeg {\n"
    for a in range(10):
        for b in range(10):
            fea += f"    sub {digits[a]}' {digits[b]} by spark.{a}.{b};\n"
    fea += "  } SparkSeg;\n"
    for d in range(10):
        fea += f"  sub {digits[d]} by spark.pt{d};\n"
    for ch in ",.":
        fea += f"  sub {glyph_for(f,ch)} by spark.sep;\n"
    fea += f"  sub {glyph_for(f,'-')} by spark.neg;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, GRADIENT+[RED])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Spark")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Spark.ttf"))
    ap.add_argument("--family", default="SmartOT Spark")
    args = ap.parse_args()
    print(build_spark(args.base, args.out, args.family))
