#!/usr/bin/env python3
"""SmartOT Anatomy: a lone letter, digit or symbol grows a labelled
anatomy diagram above itself (calt + COLR).

Type any single character a-z, A-Z, 0-9 or one of the common symbols
& @ % ? ! \u00a7 \u00b6 \u00a9 \u00ae \u2122 \u20ac $ \u00a3 \u00a5 + = * # / \\ ( ) [ ] { } < > : ; , . ' " - \u2014 \u2026 \u00b0
on its own (space or punctuation either side) and it is swapped for a
wide twin: the typed character stays on the baseline at the left, and
above/right of it sits a 1.1x copy with dashed ascender / x-height /
baseline guides, blue dots on the named parts, leader lines and small
labels (stem, bowl, counter, terminal, leg, tail, dot, slash...).

Annotation points are hand-placed for the base font's outlines
(Inter shapes: double-storey a, single-storey g with an ear), so the
labels describe this font's glyphs, not every font's. Guide heights
are the base metrics at UPM 1000: ascender/cap 728, x-height 546,
baseline 0. The twin advance is 3200 units (wide glyphs like W, @
and the em dash need the room) and the font's ascent is raised to
1750, so a diagram line needs generous leading; in tight text the
diagram will overlap the line above.

Scope: single characters only, standing alone. "age", "Rack", "12",
"50%", "a+b", "x.y", "don't" and "3.14" stay plain; brackets and
quotes around a character and sentence punctuation after it are fine
((k), (&), k.), but symbols glued to other symbols ("..", "()")
stay plain, and a character at the very end of a text run needs a
trailing space or punctuation to fire. Text layer untouched;
without COLR the diagram still shows in monochrome.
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
LABEL_X = 2050
ADVANCE = 3200
LABEL_SCALE = 0.22
# (guide name, glyph-space y, pale palette idx, label palette idx)
GUIDES = [("ascender", 728, I_PALE_PURPLE, I_PURPLE),
          ("x-height", 546, I_PALE_BLUE, I_BLUE),
          ("baseline", 0, I_PALE_RED, I_RED)]
# annotation label baseline slots, top to bottom (guide labels sit at
# 1325 / 1125 / 524, so the slots thread between them)
SLOTS = {4: [1520, 950, 770, 360], 3: [1520, 950, 400],
         2: [950, 360], 1: [950]}

# character -> [(part label, point in glyph coords), ...] top to bottom
PARTS = {
    "a": [("terminal", (78, 492)), ("counter", (262, 398)),
          ("stem", (438, 262)), ("bowl", (130, 128))],
    "b": [("ascender", (122, 700)), ("stem", (122, 360)),
          ("bowl", (500, 270)), ("counter", (320, 270))],
    "c": [("terminal", (470, 470)), ("counter", (300, 270)),
          ("arc", (120, 140))],
    "d": [("ascender", (490, 700)), ("stem", (490, 360)),
          ("counter", (290, 270)), ("bowl", (120, 140))],
    "e": [("counter", (292, 425)), ("bar", (292, 302)),
          ("bowl", (140, 150)), ("terminal", (492, 118))],
    "f": [("terminal", (300, 720)), ("crossbar", (180, 470)),
          ("stem", (150, 200))],
    "g": [("ear", (492, 528)), ("bowl", (150, 385)),
          ("counter", (292, 300)), ("tail", (210, -175))],
    "h": [("ascender", (122, 700)), ("arch", (430, 470)),
          ("counter", (300, 270)), ("leg", (470, 80))],
    "i": [("tittle", (122, 660)), ("stem", (122, 270))],
    "j": [("tittle", (122, 660)), ("stem", (122, 270)),
          ("hook", (40, -120))],
    "k": [("stem", (142, 600)), ("arm", (420, 470)),
          ("counter", (300, 300)), ("leg", (430, 140))],
    "l": [("ascender", (122, 700)), ("stem", (122, 360)),
          ("terminal", (150, 40))],
    "m": [("arch", (330, 500)), ("stem", (122, 360)),
          ("counter", (260, 270)), ("leg", (755, 80))],
    "n": [("arch", (430, 500)), ("stem", (122, 360)),
          ("counter", (300, 270)), ("leg", (470, 80))],
    "o": [("bowl", (120, 400)), ("counter", (300, 270))],
    "p": [("stem", (122, 360)), ("bowl", (500, 270)),
          ("counter", (320, 270)), ("descender", (122, -160))],
    "q": [("bowl", (120, 400)), ("counter", (290, 270)),
          ("stem", (490, 200)), ("descender", (490, -160))],
    "r": [("shoulder", (300, 500)), ("stem", (122, 300)),
          ("terminal", (330, 430))],
    "s": [("terminal", (430, 470)), ("spine", (265, 280)),
          ("counter", (265, 140))],
    "t": [("stem", (150, 600)), ("crossbar", (160, 470)),
          ("terminal", (280, 60))],
    "u": [("stem", (122, 360)), ("counter", (300, 300)),
          ("bowl", (300, 80))],
    "v": [("terminal", (70, 520)), ("diagonal", (180, 270)),
          ("vertex", (281, 40))],
    "w": [("terminal", (80, 520)), ("diagonal", (200, 270)),
          ("vertex", (200, 40))],
    "x": [("terminal", (80, 520)), ("crossing", (273, 273)),
          ("diagonal", (430, 120))],
    "y": [("terminal", (70, 520)), ("diagonal", (180, 350)),
          ("vertex", (281, 180)), ("descender", (180, -160))],
    "z": [("bar", (280, 510)), ("diagonal", (280, 273)),
          ("terminal", (450, 40))],
    "A": [("apex", (345, 700)), ("counter", (345, 300)),
          ("crossbar", (345, 200)), ("leg", (600, 60))],
    "B": [("stem", (140, 360)), ("bowl", (520, 560)),
          ("counter", (330, 540))],
    "C": [("terminal", (610, 600)), ("counter", (370, 360)),
          ("arc", (130, 200))],
    "D": [("stem", (140, 360)), ("bowl", (580, 360)),
          ("counter", (360, 360))],
    "E": [("arm", (480, 690)), ("bar", (420, 364)),
          ("stem", (140, 200)), ("terminal", (480, 40))],
    "F": [("arm", (470, 690)), ("bar", (400, 400)),
          ("stem", (140, 180))],
    "G": [("terminal", (620, 600)), ("counter", (370, 360)),
          ("bar", (560, 300)), ("arc", (130, 200))],
    "H": [("stem", (140, 500)), ("crossbar", (372, 364)),
          ("counter", (372, 180)), ("leg", (600, 80))],
    "I": [("stem", (135, 364))],
    "J": [("terminal", (430, 690)), ("stem", (430, 360)),
          ("hook", (150, 40))],
    "K": [("arm", (520, 620)), ("stem", (140, 360)),
          ("vertex", (300, 330)), ("leg", (580, 80))],
    "L": [("stem", (140, 500)), ("foot", (300, 40)),
          ("terminal", (500, 60))],
    "M": [("stem", (140, 500)), ("diagonal", (300, 450)),
          ("vertex", (452, 220)), ("leg", (770, 80))],
    "N": [("stem", (140, 500)), ("diagonal", (380, 364)),
          ("leg", (620, 80))],
    "O": [("bowl", (140, 550)), ("counter", (382, 364))],
    "P": [("stem", (140, 360)), ("bowl", (510, 560)),
          ("counter", (330, 540))],
    "Q": [("bowl", (165, 575)), ("counter", (382, 375)),
          ("tail", (605, -25))],
    "R": [("bowl", (455, 575)), ("counter", (330, 560)),
          ("stem", (142, 360)), ("leg", (478, 150))],
    "S": [("terminal", (520, 620)), ("spine", (321, 364)),
          ("counter", (321, 170))],
    "T": [("bar", (120, 690)), ("stem", (323, 360)),
          ("terminal", (560, 690))],
    "U": [("stem", (140, 500)), ("counter", (372, 400)),
          ("bowl", (372, 90))],
    "V": [("terminal", (80, 690)), ("diagonal", (220, 360)),
          ("vertex", (345, 40))],
    "W": [("terminal", (80, 690)), ("diagonal", (260, 360)),
          ("vertex", (492, 300))],
    "X": [("terminal", (90, 690)), ("crossing", (341, 364)),
          ("diagonal", (560, 120))],
    "Y": [("diagonal", (200, 550)), ("vertex", (339, 330)),
          ("stem", (339, 140))],
    "Z": [("bar", (315, 690)), ("diagonal", (315, 364)),
          ("terminal", (520, 40))],
    "0": [("bowl", (140, 550)), ("counter", (315, 364))],
    "1": [("flag", (140, 620)), ("stem", (240, 360)),
          ("foot", (240, 40))],
    "2": [("arc", (430, 580)), ("diagonal", (300, 300)),
          ("foot", (300, 40))],
    "3": [("arc", (430, 580)), ("waist", (340, 380)),
          ("terminal", (430, 120))],
    "4": [("diagonal", (200, 450)), ("counter", (300, 380)),
          ("crossbar", (320, 220)), ("stem", (490, 140))],
    "5": [("bar", (300, 690)), ("bowl", (460, 270)),
          ("counter", (300, 250)), ("terminal", (140, 120))],
    "6": [("terminal", (430, 620)), ("arc", (180, 400)),
          ("bowl", (480, 220)), ("counter", (310, 230))],
    "7": [("bar", (280, 690)), ("diagonal", (350, 360)),
          ("terminal", (220, 60))],
    "8": [("bowl", (460, 580)), ("counter", (310, 540)),
          ("waist", (310, 364))],
    "9": [("bowl", (140, 550)), ("counter", (310, 500)),
          ("tail", (430, 200)), ("terminal", (180, 80))],
    "&": [("loop", (300, 580)), ("counter", (300, 430)),
          ("diagonal", (380, 250)), ("tail", (560, 60))],
    "@": [("ring", (180, 500)), ("bowl", (350, 380)),
          ("counter", (470, 300)), ("tail", (800, 80))],
    "%": [("circle", (260, 580)), ("slash", (490, 364)),
          ("counter", (720, 150))],
    "?": [("curve", (380, 600)), ("counter", (250, 500)),
          ("dot", (250, 60))],
    "!": [("stem", (144, 500)), ("dot", (144, 60))],
    "\u00a7": [("curve", (380, 600)), ("spine", (285, 300)),
          ("terminal", (180, -80))],
    "\u00b6": [("bowl", (380, 560)), ("counter", (330, 540)),
          ("stem", (200, 250))],
    "\u00a9": [("ring", (180, 550)), ("arc", (500, 450)),
          ("counter", (460, 364))],
    "\u00ae": [("ring", (140, 600)), ("stem", (300, 500)),
          ("leg", (430, 260))],
    "\u2122": [("bar", (150, 690)), ("stem", (150, 560)),
          ("vertex", (420, 560))],
    "\u20ac": [("terminal", (520, 620)), ("bar", (280, 430)),
          ("arc", (150, 180))],
    "$": [("stem", (321, 760)), ("curve", (480, 560)),
          ("terminal", (180, 40))],
    "\u00a3": [("arc", (330, 620)), ("crossbar", (280, 300)),
          ("foot", (300, 40))],
    "\u00a5": [("diagonal", (180, 600)), ("bar", (275, 300)),
          ("stem", (275, 120))],
    "+": [("stem", (330, 470)), ("crossbar", (500, 285))],
    "=": [("bars", (330, 400)), ("terminal", (520, 170))],
    "*": [("arm", (360, 640)), ("centre", (250, 520))],
    "#": [("stem", (220, 550)), ("bar", (320, 480)),
          ("counter", (320, 300))],
    "/": [("diagonal", (240, 600)), ("terminal", (80, -60))],
    "\\": [("diagonal", (120, 600)), ("terminal", (300, -60))],
    "(": [("terminal", (280, 730)), ("arc", (180, 364))],
    ")": [("terminal", (90, 730)), ("arc", (190, 364))],
    "[": [("arm", (210, 730)), ("stem", (160, 364)),
          ("terminal", (260, -90))],
    "]": [("arm", (160, 730)), ("stem", (210, 364)),
          ("terminal", (110, -90))],
    "{": [("terminal", (330, 730)), ("cusp", (110, 318)),
          ("arc", (220, 80))],
    "}": [("terminal", (100, 730)), ("cusp", (320, 318)),
          ("arc", (210, 80))],
    "<": [("terminal", (500, 510)), ("diagonal", (300, 400)),
          ("vertex", (130, 285))],
    ">": [("terminal", (160, 510)), ("diagonal", (360, 400)),
          ("vertex", (530, 285))],
    ":": [("dots", (144, 450))],
    ";": [("dot", (144, 450)), ("tail", (140, -80))],
    ",": [("head", (144, 40)), ("tail", (110, -120))],
    ".": [("dot", (144, 60))],
    "'": [("terminal", (150, 600))],
    '"': [("marks", (150, 600))],
    "-": [("bar", (230, 310))],
    "\u2014": [("bar", (500, 310))],
    "\u2026": [("dots", (430, 60))],
    "\u00b0": [("ring", (160, 620)), ("counter", (228, 569))],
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
    while x < 1990:
        x1 = min(x + 46, 1990)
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
                placed = baked(f, f"{glyph}.at{g}{ly}", glyph, lx, ly)
                comps.append((placed, 0, 0))
                lay.append((placed, idx))
        big_placed = baked(f, f"{big}.at{g}", big, *ORIGIN)
        comps.append((big_placed, 0, 0))
        lay.append((big_placed, I_INK))
        for (label, point), slot in zip(parts, slots):
            leader = leader_glyph(f, g, label, point, slot)
            comps.append((leader, 0, 0))
            lay.append((leader, I_BLUE))
            text = label_glyph(f, label)
            placed = baked(f, f"{text}.at{g}", text, LABEL_X, slot)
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
    def glyphs_of(chars):
        return [g for g in (glyph_for(f, c) for c in chars) if g]
    symbols = glyphs_of([c for c in PARTS if not c.isalnum()])
    openers = glyphs_of("([{")
    closers = glyphs_of(")]}")
    quotes = glyphs_of("\'" + '"')
    # punctuation that may legitimately follow a lone character
    sent = glyphs_of(".,;:!?\u2026") + closers + quotes
    sent_punct = glyphs_of(".,;:!?\u2026") + quotes
    sym_no_open_quote = [g for g in symbols
                         if g not in openers + quotes]
    # substituted twins must still count as their character for the
    # guards, or "a!" would fire twice (a, then ! after a.anatomy)
    twins = {c: glyph_for(f, c) + ".anatomy" for c in PARTS}
    word_chars = word_chars + list(twins.values())
    symbols = symbols + [twins[c] for c in PARTS if not c.isalnum()]
    sym_no_open_quote = (sym_no_open_quote
                         + [twins[c] for c in PARTS
                            if c.isalnum() or c not in "([{'\""])
    sym_no_sent = [g for g in symbols if g not in sent]
    fea = fea_class("wordChars", [g for g in word_chars if g])
    fea += fea_class("boundary", [b for b in boundary if b])
    fea += fea_class("symbols", symbols)
    fea += fea_class("quotes", quotes)
    fea += fea_class("sentPunct", sent_punct)
    fea += fea_class("symNoOpenQuote", sym_no_open_quote)
    fea += fea_class("symNoSent", sym_no_sent)
    fea += "feature calt {\n"
    for letter in PARTS:
        g = glyph_for(f, letter)
        if letter.isalnum():
            # glued to a symbol (a+b, x.y, don't, 3.14, \u20ac5) is not alone;
            # brackets/quotes around it and sentence punctuation after
            # it are fine ((k), 'k', k.)
            fea += f"  ignore sub @symNoOpenQuote {g}' @boundary;\n"
            fea += f"  ignore sub @wordChars @quotes {g}' @boundary;\n"
            fea += f"  ignore sub {g}' @symNoSent;\n"
            fea += f"  ignore sub {g}' @sentPunct @wordChars;\n"
        else:
            if letter in "([{)]}":
                fea += f"  ignore sub @symbols {g}' @boundary;\n"
            else:
                fea += f"  ignore sub @symNoOpenQuote {g}' @boundary;\n"
            if letter in "([{":
                fea += f"  ignore sub {g}' @symbols;\n"
            else:
                fea += f"  ignore sub {g}' @symNoSent;\n"
                fea += f"  ignore sub {g}' {g};\n"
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
    "a g R Q ",
    "8 & ? % ",
    "age Rack 12 50% stay plain, k alone fires ",
]
VIDEO_LINES = ["a g ", "R Q "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Anatomy")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Anatomy.ttf"))
    ap.add_argument("--family", default="SmartOT Anatomy")
    args = ap.parse_args()
    print(build_anatomy(args.base, args.out, args.family))
