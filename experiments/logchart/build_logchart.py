#!/usr/bin/env python3
"""SmartOT LogChart: digits as log-compressed bars.

Same idea as SmartOT Chart (digits render as tiny bar charts,
blue->red gradient, text layer untouched), but bar height is
proportional to log10(d+1), scaled so digit 9 reaches the same
maximum height as the linear chart. Small digits get much taller
bars than in the linear version; the top end compresses.
Heights (UPM 1000, max 700): 0->40 (minimum tick, log10(1)=0),
1->210, 2->333, 3->421, 4->489, 5->544, 6->591, 7->632, 8->667,
9->700. Decimal comma/point is a baseline tick, minus a red bar
hanging below the baseline, exactly as in Chart.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

# digit gradient, shared with SmartOT Chart
GRADIENT = [  # 0..9
    (0xB8,0xC4,0xD6,0xFF),(0x00,0x57,0xB8,0xFF),(0x00,0x7A,0xC8,0xFF),
    (0x00,0x9E,0xA8,0xFF),(0x0E,0xA8,0x6E,0xFF),(0x3D,0xB8,0x3D,0xFF),
    (0x8F,0xC0,0x1E,0xFF),(0xE8,0xA8,0x00,0xFF),(0xE8,0x6E,0x00,0xFF),
    (0xD9,0x2B,0x2B,0xFF),
]
RED = (0xD9,0x2B,0x2B,0xFF)
from smartot_helpers import glyph_for, load, rect_glyph, rename, set_colr

MAX_H = 700  # same maximum as SmartOT Chart (0.70 * UPM)
MIN_H = 40


def bar_height(d, upm=1000):
    return max(int(0.04 * upm), int(MAX_H * math.log10(d + 1)))


def build_logchart(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    adv = int(0.42 * upm)
    bw = int(0.30 * upm)
    x0 = (adv - bw) // 2
    layers = {}
    fea = "feature calt {\n"
    for d in range(10):
        h = bar_height(d, upm)
        name = f"log.bar{d}"
        rect_glyph(f, name, x0, 0, x0 + bw, h, adv)
        layers[name] = [(name, d)]
        fea += f"  sub {glyph_for(f, str(d))} by {name};\n"
    rect_glyph(f, "log.sep", 40, 0, 160, int(0.04 * upm), 200)
    layers["log.sep"] = [("log.sep", 0)]
    for ch in ",.":
        fea += f"  sub {glyph_for(f, ch)} by log.sep;\n"
    rect_glyph(f, "log.neg", x0, -int(0.30 * upm), x0 + bw, 0, adv)
    layers["log.neg"] = [("log.neg", 10)]
    fea += f"  sub {glyph_for(f, '-')} by log.neg;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, GRADIENT + [RED])
    rename(f, family)
    f.save(out_path)
    return out_path






SEQUENCE = "0123456789  11235813"


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT LogChart")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-LogChart.ttf"))
    ap.add_argument("--family", default="SmartOT LogChart")
    args = ap.parse_args()
    print(build_logchart(args.base, args.out, args.family))
