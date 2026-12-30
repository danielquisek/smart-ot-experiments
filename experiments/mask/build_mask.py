#!/usr/bin/env python3
"""SmartOT Mask: password dots, text stays copyable (calt).

Every glyph except the space renders as a dot, each dot keeping the
original glyph's advance so line breaks and layout do not move; word
gaps survive. Copy/paste still yields the real text.

Limits: this is a visual mask only, not security -- the text layer is
intact, length and word gaps leak, and turning calt off (or copying)
reveals everything. Glyphs outside the base font's cmap are not
masked by this font at all.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import load, cmap, glyph_for, add_glyph, composite, rename


def build_mask(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    cm = cmap(f)
    targets = []
    for cp, gname in sorted(cm.items()):
        ch = chr(cp)
        if unicodedata.category(ch).startswith("C"):
            continue
        if gname not in targets:
            targets.append(gname)
    # dot glyph; each target gets a dot variant with its OWN advance, so
    # masking preserves the original layout (line breaks do not move)
    adv = int(0.55 * upm)
    r = int(0.11 * upm)
    cx, cy = adv // 2, int(0.26 * upm)
    pen = TTGlyphPen(None)
    import math
    pts = [(cx + r * math.cos(2 * math.pi * i / 24),
            cy + r * math.sin(2 * math.pi * i / 24)) for i in range(24)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    add_glyph(f, "mask.dot", pen.glyph(), adv, lsb=cx - r)
    # space keeps its own (blank) glyph so word gaps survive; everything else -> dot.
    space = glyph_for(f, " ")
    nbsp = glyph_for(f, "\u00a0")
    fea = "feature calt {\n"
    dot_by_adv = {}
    for g in targets:
        if g in (space, nbsp):
            continue
        g_adv = f["hmtx"][g][0]
        if g_adv not in dot_by_adv:
            name = f"mask.dot.{g_adv}"
            composite(f, name, [("mask.dot", (g_adv - adv) // 2, 0)], g_adv)
            dot_by_adv[g_adv] = name
        fea += f"  sub {g} by {dot_by_adv[g_adv]};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Mask")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Mask.ttf"))
    ap.add_argument("--family", default="SmartOT Mask")
    args = ap.parse_args()
    print(build_mask(args.base, args.out, args.family))
