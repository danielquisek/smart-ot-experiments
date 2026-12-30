#!/usr/bin/env python3
"""SmartOT BDPQ: b/d/p/q redrawn so none is a mirror/rotation of another.

Design (all four share the base font's b/d/p/q advance 612, x-height 546,
ascender 728, descender -204; metrics adapted from the original design):
  b  straight stem, bowl, foot serif kicking right at the baseline
  d  bowl, stem with a curved tail hooking left at the top
  p  stem descending with a foot kicking right at the bottom, bowl
  q  bowl, descending stem ending in a hook tail curling right (like a g tail)
Colour coding via COLR (b blue, d green, p orange, q purple);
build(..., colour=False) gives monochrome shapes only.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from smartot_helpers import load, add_glyph, composite, set_colr, rename, glyph_for
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

ADV = 612
STEM = 88          # stem thickness
XH = 546           # x-height
ASC = 728          # ascender
DESC = -204        # descender
OVER = -12         # baseline overshoot
BOWL_T = 84        # bowl stroke


def bowl(pen, x0, x1, y0, y1, t):
    """Bowl as outer contour + inner counter (rounded rect-ish oval)."""
    # outer, clockwise-ish; quadratic curves
    mx = (x0 + x1) / 2
    pen.moveTo((x0, y0 + (y1 - y0) * 0.32))
    pen.qCurveTo((x0, y1), (mx, y1))
    pen.qCurveTo((x1, y1), (x1, (y0 + y1) / 2))
    pen.qCurveTo((x1, y0), (mx, y0))
    pen.qCurveTo((x0, y0), (x0, y0 + (y1 - y0) * 0.32))
    pen.closePath()
    ix0, ix1, iy0, iy1 = x0 + t, x1 - t, y0 + t, y1 - t
    imx = (ix0 + ix1) / 2
    pen.moveTo((ix0, iy0 + (iy1 - iy0) * 0.32))
    pen.qCurveTo((ix0, iy0), (imx, iy0))
    pen.qCurveTo((ix1, iy0), (ix1, (iy0 + iy1) / 2))
    pen.qCurveTo((ix1, iy1), (imx, iy1))
    pen.qCurveTo((ix0, iy1), (ix0, iy0 + (iy1 - iy0) * 0.32))
    pen.closePath()


def rect(pen, x0, y0, x1, y1):
    # clockwise in y-up coords, same winding as bowl outer contour,
    # so overlapping stem/bowl/foot union instead of cancelling
    pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0))
    pen.closePath()


def make_b():
    pen = TTGlyphPen(None)
    x = 77
    rect(pen, x, OVER, x + STEM, ASC)                    # stem
    bowl(pen, x, 562, OVER, XH + 10, BOWL_T)             # bowl
    rect(pen, x, OVER, x + STEM + 78, OVER + 64)         # foot kick right
    return pen.glyph()


def make_d():
    pen = TTGlyphPen(None)
    x = 535 - STEM
    bowl(pen, 51, 535, OVER, XH + 10, BOWL_T)
    rect(pen, x, OVER, x + STEM, ASC - 60)               # stem
    # curved tail hooking left at top (clockwise winding)
    pen.moveTo((x + STEM, ASC - 60))
    pen.lineTo((x + STEM, ASC - 116))
    pen.lineTo((x - 92, ASC - 116))
    pen.qCurveTo((x - 146, ASC - 118), (x - 148, ASC - 74))
    pen.qCurveTo((x - 150, ASC - 10), (x - 96, ASC - 4))
    pen.qCurveTo((x, ASC + 6), (x, ASC - 60))
    pen.closePath()
    return pen.glyph()


def make_p():
    pen = TTGlyphPen(None)
    x = 77
    rect(pen, x, DESC, x + STEM, XH + 10)                # descending stem
    bowl(pen, x, 562, OVER, XH + 10, BOWL_T)
    rect(pen, x, DESC, x + STEM + 78, DESC + 64)         # foot kick right at bottom
    return pen.glyph()


def make_q():
    pen = TTGlyphPen(None)
    x = 535 - STEM
    bowl(pen, 51, 535, OVER, XH + 10, BOWL_T)
    rect(pen, x, DESC + 70, x + STEM, XH + 10)           # descending stem
    # hook tail curling right at the bottom (clockwise winding)
    pen.moveTo((x + STEM, DESC + 70))
    pen.lineTo((x + STEM, DESC + 110))
    pen.lineTo((x + 94, DESC + 110))
    pen.qCurveTo((x + 146, DESC + 112), (x + 148, DESC + 70))
    pen.qCurveTo((x + 150, DESC + 8), (x + 92, DESC + 2))
    pen.qCurveTo((x, DESC - 6), (x, DESC + 70))
    pen.closePath()
    return pen.glyph()


MAKERS = {"b": make_b, "d": make_d, "p": make_p, "q": make_q}
COLOURS = {"b": (0x00, 0x57, 0xB8, 0xFF), "d": (0x0E, 0x7A, 0x3D, 0xFF),
           "p": (0xD9, 0x6B, 0x00, 0xFF), "q": (0x7B, 0x2D, 0x8E, 0xFF)}


def build(base, out, family, colour=False):
    f = load(base)
    layers = {}
    fea = "feature calt {\n"
    for ch, maker in MAKERS.items():
        gname = glyph_for(f, ch)
        new = f"{gname}.bdpq"
        add_glyph(f, new, maker(), ADV, lsb=f["hmtx"][gname][1])
        if colour:
            layers[new] = [(new, list(MAKERS).index(ch))]
        fea += f"  sub {gname} by {new};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    if colour:
        set_colr(f, layers, [COLOURS[c] for c in MAKERS])
    rename(f, family)
    f.save(out)
    return out


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT BDPQ")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-BDPQ.ttf"))
    ap.add_argument("--family", default="SmartOT BDPQ")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family, colour=True))
