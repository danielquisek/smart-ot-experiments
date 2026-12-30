#!/usr/bin/env python3
"""SmartOT Chart: digits render as tiny bar charts (calt + COLR).
Each digit becomes a bar whose height is the digit value, coloured on a
blue->red gradient. Text layer untouched: copy/paste keeps the numbers.

Limits: every digit becomes a bar, including digits inside words or
identifiers; there is no axis, scale or grouping -- it is a shape
view of the digit string, not a plotted dataset. Decimal comma/point
is a baseline tick and minus a red bar below the baseline."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, rect_glyph, set_colr, rename

GRADIENT = [  # 0..9
    (0xB8,0xC4,0xD6,0xFF),(0x00,0x57,0xB8,0xFF),(0x00,0x7A,0xC8,0xFF),
    (0x00,0x9E,0xA8,0xFF),(0x0E,0xA8,0x6E,0xFF),(0x3D,0xB8,0x3D,0xFF),
    (0x8F,0xC0,0x1E,0xFF),(0xE8,0xA8,0x00,0xFF),(0xE8,0x6E,0x00,0xFF),
    (0xD9,0x2B,0x2B,0xFF),
]
RED = (0xD9,0x2B,0x2B,0xFF)

def build_chart(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    adv = int(0.42*upm); bw = int(0.30*upm); x0 = (adv-bw)//2
    max_h = int(0.70*upm)
    layers = {}
    fea = "feature calt {\n"
    for d in range(10):
        h = max(int(0.04*upm), int(max_h*d/9))
        name = f"chart.bar{d}"
        rect_glyph(f, name, x0, 0, x0+bw, h, adv)
        layers[name] = [(name, d)]
        fea += f"  sub {glyph_for(f,str(d))} by {name};\n"
    # decimal comma/point: small baseline tick, narrow
    rect_glyph(f, "chart.sep", 40, 0, 160, int(0.04*upm), 200)
    layers["chart.sep"] = [("chart.sep", 0)]
    for ch in ",.":
        fea += f"  sub {glyph_for(f,ch)} by chart.sep;\n"
    # minus: red bar hanging below the baseline
    rect_glyph(f, "chart.neg", x0, -int(0.30*upm), x0+bw, 0, adv)
    layers["chart.neg"] = [("chart.neg", 10)]
    fea += f"  sub {glyph_for(f,'-')} by chart.neg;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, GRADIENT+[RED])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Chart")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Chart.ttf"))
    ap.add_argument("--family", default="SmartOT Chart")
    args = ap.parse_args()
    print(build_chart(args.base, args.out, args.family))
