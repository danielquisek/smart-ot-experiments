#!/usr/bin/env python3
"""SmartOT Anatomy: a lone a, e, g, R, Q or k grows a labelled
anatomy diagram above itself (calt + COLR).

Type one of the six letters on its own (space or punctuation either
side) and it is swapped for a wide twin: the typed letter stays on the
baseline at the left, and above/right of it sits a 1.1x copy of the
same letter with dashed ascender / x-height / baseline guides, blue
dots on the named parts, leader lines and small labels:

    a  terminal, counter, stem, bowl
    e  counter, bar, bowl, terminal
    g  ear, bowl, counter, tail
    R  bowl, counter, stem, leg
    Q  bowl, counter, tail
    k  stem, arm, counter, leg

Annotation points are hand-placed for the base font's outlines
(Inter shapes: double-storey a, single-storey g with an ear), so the
labels describe this font's letters, not every font's. Guide heights
are the base metrics at UPM 1000: ascender/cap 728, x-height 546,
baseline 0. The twin advance is 2840 units and the font's ascent is
raised to 1750, so a diagram line needs generous leading; in tight
text the diagram will overlap the line above.

Scope: only the six letters, only standing alone. "age" and "Rack"
stay plain, other lone letters (b, x, A) stay plain, and a letter at
the very end of a text run needs a trailing space or punctuation to
fire. Text layer untouched; without COLR the diagram still shows in
monochrome.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import string

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent

from smartot_helpers import (INK, BLUE, load, glyph_for, add_glyph,
                             set_colr, rename, fea_class)


def composite(f, name, components, advance):
    """Composite with ARGS_ARE_XY_VALUES set, so the (dx, dy) offsets
    are honoured by every rasteriser (the shared helper's flags omit
    it, which HarfBuzz's raster paint reads as point matching)."""
    g = Glyph()
    g.numberOfContours = -1
    g.components = []
    for comp_name, dx, dy in components:
        c = GlyphComponent()
        c.glyphName = comp_name
        c.x, c.y = dx, dy
        c.flags = 0x0001 | 0x0002 | 0x0004  # words, xy values, round
        g.components.append(c)
    return add_glyph(f, name, g, advance)

PURPLE = (0x7C, 0x3A, 0xED, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
PALE_PURPLE = (0xBE, 0x8C, 0xE6, 0xFF)
PALE_BLUE = (0x78, 0xAA, 0xF0, 0xFF)
PALE_RED = (0xF0, 0x78, 0x78, 0xFF)
PALETTE = [INK, BLUE, PURPLE, RED, PALE_PURPLE, PALE_BLUE, PALE_RED]
I_INK, I_BLUE, I_PURPLE, I_RED = 0, 1, 2, 3
I_PALE_PURPLE, I_PALE_BLUE, I_PALE_RED = 4, 5, 6

# diagram geometry (UPM 1000): typed letter at (30, 0), big copy
# scaled 1.1 with its baseline at y=560, labels in a right column
SCALE = 1.1
ORIGIN = (820, 560)
LABEL_X = 1780
ADVANCE = 2840
LABEL_SCALE = 0.22
# (guide name, glyph-space y, pale palette idx, label palette idx)
GUIDES = [("ascender", 728, I_PALE_PURPLE, I_PURPLE),
          ("x-height", 546, I_PALE_BLUE, I_BLUE),
          ("baseline", 0, I_PALE_RED, I_RED)]
# annotation label baseline slots, top to bottom (guide labels sit at
# 1325 / 1125 / 524, so the slots thread between them)
SLOTS = {4: [1520, 950, 770, 360], 3: [1520, 950, 400]}

# letter -> [(part label, point in glyph coords), ...] top to bottom
PARTS = {
    "a": [("terminal", (78, 492)), ("counter", (262, 398)),
          ("stem", (438, 262)), ("bowl", (130, 128))],
    "e": [("counter", (292, 425)), ("bar", (292, 302)),
          ("bowl", (140, 150)), ("terminal", (492, 118))],
    "g": [("ear", (492, 528)), ("bowl", (150, 385)),
          ("counter", (292, 300)), ("tail", (210, -175))],
    "R": [("bowl", (455, 575)), ("counter", (330, 560)),
          ("stem", (142, 360)), ("leg", (478, 150))],
    "Q": [("bowl", (165, 575)), ("counter", (382, 375)),
          ("tail", (605, -25))],
    "k": [("stem", (142, 600)), ("arm", (420, 470)),
          ("counter", (300, 300)), ("leg", (430, 140))],
}


def baked(f, name, src, dx, dy):
    """src outline translated by (dx, dy) as a simple glyph.

    COLR layer glyphs that are composites with x offsets lose those
    offsets in some rasterisers (FreeType/HarfBuzz raster paint), so
    every placed layer glyph here has its position baked in.
    """
    if name in f["glyf"]:
        return name
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    rec = DecomposingRecordingPen(f.getGlyphSet())
    f.getGlyphSet()[src].draw(rec)
    pen = TTGlyphPen(None)
    rec.replay(TransformPen(pen, (1, 0, 0, 1, dx, dy)))
    glyph = pen.glyph()
    add_glyph(f, name, glyph, 0)
    # COLR layer glyphs are positioned by their lsb: it must equal
    # xMin or rasterisers shift the layer left by xMin
    glyph.recalcBounds(f["glyf"])
    f["hmtx"][name] = (0, glyph.xMin)
    return name


def scaled_twin(f, gname, scale, suffix):
    name = f"{gname}.{suffix}"
    if name in f["glyf"]:
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(
        TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name


def label_glyph(f, text):
    """Small label text as one composite glyph (advance 0, for COLR)."""
    name = "anlabel." + text.replace("-", "_")
    if name in f["glyf"]:
        return name
    comps, x = [], 0
    for ch in text:
        g = glyph_for(f, ch)
        small = scaled_twin(f, g, LABEL_SCALE, "an22")
        comps.append((small, x, 0))
        x += int(f["hmtx"][g][0] * LABEL_SCALE)
    return composite(f, name, comps, 0)


def guide_glyph(f, y):
    """Dashed horizontal guide across the diagram width."""
    name = f"anguide.{y}"
    if name in f["glyf"]:
        return name
    pen = TTGlyphPen(None)
    x = 760
    while x < 1720:
        x1 = min(x + 46, 1720)
        pen.moveTo((x, y - 5)); pen.lineTo((x1, y - 5))
        pen.lineTo((x1, y + 5)); pen.lineTo((x, y + 5))
        pen.closePath()
        x += 76
    return add_glyph(f, name, pen.glyph(), 0, lsb=760)


def leader_glyph(f, letter, label, point, label_y):
    """Blue dot on the part plus a leader line to the label column."""
    name = f"anlead.{letter}.{label}"
    px = ORIGIN[0] + point[0] * SCALE
    py = ORIGIN[1] + point[1] * SCALE
    tx, ty = LABEL_X - 24, label_y + 52
    pen = TTGlyphPen(None)
    # leader line as a thin quad
    dx, dy = tx - px, ty - py
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length * 3.5, dx / length * 3.5
    pen.moveTo((px + nx, py + ny)); pen.lineTo((tx + nx, ty + ny))
    pen.lineTo((tx - nx, ty - ny)); pen.lineTo((px - nx, py - ny))
    pen.closePath()
    # dot: 16-gon, radius 23
    for i in range(16):
        a = 2 * math.pi * i / 16
        pt = (px + 23 * math.cos(a), py + 23 * math.sin(a))
        pen.moveTo(pt) if i == 0 else pen.lineTo(pt)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0, lsb=int(px - 23))


def build_anatomy(base_path, out_path, family):
    f = load(base_path)
    layers = {}

    guide_layers = []
    for guide_name, gy, pale_idx, label_idx in GUIDES:
        y = int(ORIGIN[1] + gy * SCALE)
        guide_layers.append((guide_glyph(f, y), pale_idx))
        guide_layers.append((label_glyph(f, guide_name), label_idx,
                             LABEL_X, y - 36))

    for letter, parts in PARTS.items():
        g = glyph_for(f, letter)
        big = scaled_twin(f, g, SCALE, "an110")
        slots = SLOTS[len(parts)]
        typed_placed = baked(f, f"{g}.antyped", g, 30, 0)
        comps = [(typed_placed, 0, 0)]
        lay = [(typed_placed, I_INK)]
        # guides + guide labels first (behind the big letter), with
        # label positions baked into per-letter layer glyphs
        for entry in guide_layers:
            if len(entry) == 2:
                comps.append((entry[0], 0, 0))
                lay.append(entry)
            else:
                glyph, idx, lx, ly = entry
                placed = baked(f, f"{glyph}.at{letter}{ly}", glyph, lx, ly)
                comps.append((placed, 0, 0))
                lay.append((placed, idx))
        big_placed = baked(f, f"{big}.at{letter}", big, *ORIGIN)
        comps.append((big_placed, 0, 0))
        lay.append((big_placed, I_INK))
        for (label, point), slot in zip(parts, slots):
            leader = leader_glyph(f, letter, label, point, slot)
            comps.append((leader, 0, 0))
            lay.append((leader, I_BLUE))
            text = label_glyph(f, label)
            placed = baked(f, f"{text}.at{letter}", text, LABEL_X, slot)
            comps.append((placed, 0, 0))
            lay.append((placed, I_BLUE))
        twin = f"{g}.anatomy"
        composite(f, twin, comps, ADVANCE)
        layers[twin] = lay

    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_"
                  + "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
                  + "àâäèêëìîïòôöùûüÿñçßæøåÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ"]
    boundary = [glyph_for(f, c) for c in " .,!?;:)]·|\"'}-–—/"]
    fea = fea_class("wordChars", [g for g in word_chars if g])
    fea += fea_class("boundary", [b for b in boundary if b])
    fea += "feature calt {\n"
    for letter in PARTS:
        g = glyph_for(f, letter)
        fea += f"  ignore sub @wordChars {g}' @boundary;\n"
        fea += f"  sub {g}' @boundary by {g}.anatomy;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    # the diagram needs the room: raise the line box
    f["hhea"].ascent = 1750
    f["OS/2"].sTypoAscender = 1750
    f["OS/2"].usWinAscent = 1750
    f["OS/2"].sTypoDescender = -320
    f["OS/2"].usWinDescent = 320
    f.save(out_path)
    return out_path


SAMPLES = [
    "a e g R Q k ",
    "age Rack b stay plain, k alone fires ",
]
VIDEO_LINES = ["a e g ", "R Q k "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Anatomy")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Anatomy.ttf"))
    ap.add_argument("--family", default="SmartOT Anatomy")
    args = ap.parse_args()
    print(build_anatomy(args.base, args.out, args.family))
