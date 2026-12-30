#!/usr/bin/env python3
"""Shared helpers for Smart OT experiment builders.

Glyph/twin/COLR utilities used by every experiment. Base font must be
glyf-flavoured; metrics in builders assume UPM 1000 (see base/).
"""
import copy
import os
import sys
import unicodedata

from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

RED = (0xD9, 0x2B, 0x2B, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)      # word colour 1
BLUE = (0x00, 0x57, 0xB8, 0xFF)     # word colour 2
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)


def load(path):
    f = TTFont(path)
    assert "glyf" in f, "base font must be TrueType-flavoured (glyf)"
    return f


def cmap(f):
    return f.getBestCmap()


def glyph_for(f, ch):
    return cmap(f).get(ord(ch))


def add_glyph(f, name, glyph, advance, lsb=0):
    order = f.getGlyphOrder()
    if name not in order:
        order.append(name)
        f.setGlyphOrder(order)
    f["glyf"][name] = glyph
    f["hmtx"][name] = (advance, lsb)
    if "vmtx" in f:
        f["vmtx"][name] = f["vmtx"][f.getGlyphOrder()[0]]
    return name


def composite(f, name, components, advance):
    """components: list of (glyphName, dx, dy)"""
    g = Glyph()
    g.numberOfContours = -1
    g.components = []
    for comp_name, dx, dy in components:
        c = GlyphComponent()
        c.glyphName = comp_name
        c.x, c.y = dx, dy
        c.flags = 0x04 | 0x200  # ROUND_XY_TO_GRID | USE_MY_METRICS off; keep simple
        c.flags = 0x04
        g.components.append(c)
    return add_glyph(f, name, g, advance)


def rect_glyph(f, name, x0, y0, x1, y1, advance):
    pen = TTGlyphPen(None)
    pen.moveTo((x0, y0)); pen.lineTo((x1, y0)); pen.lineTo((x1, y1)); pen.lineTo((x0, y1))
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), advance, lsb=x0)


def frame_glyph(f, name, x0, y0, x1, y1, t, advance):
    """Hollow rectangle outline (outer contour + inner counter)."""
    pen = TTGlyphPen(None)
    pen.moveTo((x0, y0)); pen.lineTo((x1, y0)); pen.lineTo((x1, y1)); pen.lineTo((x0, y1))
    pen.closePath()
    pen.moveTo((x0 + t, y0 + t)); pen.lineTo((x0 + t, y1 - t))
    pen.lineTo((x1 - t, y1 - t)); pen.lineTo((x1 - t, y0 + t))
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), advance, lsb=x0)


def set_colr(f, layers_by_glyph, palette):
    """layers_by_glyph: {glyph: [(layerGlyph, paletteIndex), ...]}"""
    from fontTools.colorLib.builder import buildCOLR, buildCPAL
    f["COLR"] = buildCOLR(layers_by_glyph, version=0,
                           glyphMap=f.getReverseGlyphMap())
    f["CPAL"] = buildCPAL([[tuple(v / 255 for v in c) for c in palette]])


def rename(f, family, style="Regular"):
    name = f["name"]
    full = f"{family} {style}" if style != "Regular" else family
    ps = family.replace(" ", "") + ("-" + style.replace(" ", "") if style != "Regular" else "")
    for nid, val in [(1, family), (2, style), (3, f"SmartOT prototype;{ps}"),
                     (4, full), (6, ps), (16, family), (17, style)]:
        name.setName(val, nid, 3, 1, 0x409)
        name.setName(val, nid, 1, 0, 0)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1000)


def letters_of(f):
    out = []
    for cp, gname in sorted(cmap(f).items()):
        ch = chr(cp)
        if unicodedata.category(ch).startswith("L"):
            out.append(gname)
    return out


def fea_class(name, glyphs):
    return f"@{name} = [{' '.join(glyphs)}];\n"


