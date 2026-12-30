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
from smartot_layout import remember_base_layout, restore_base_layout
from smartot_styled_spacing import register_styled_variants, apply_styled_spacing

RED = (0xD9, 0x2B, 0x2B, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)      # word colour 1
BLUE = (0x00, 0x57, 0xB8, 0xFF)     # word colour 2
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)


def load(path):
    f = TTFont(path)
    assert "glyf" in f, "base font must be TrueType-flavoured (glyf)"
    remember_base_layout(f)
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
    restore_base_layout(f)
    apply_styled_spacing(f)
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


def word_guard(f):
    """Glyphs that prevent a standalone token from matching inside a word.

    Use the font's whole Unicode cmap, not ASCII only: Czech and other
    accented letters, combining marks, numeric characters and connector
    punctuation (e.g. underscore) are word continuations as well. This is
    an explicit token guard, not a Unicode line-breaking algorithm.
    """
    glyphs = cmap(f)
    # A single glyph can also be mapped from ordinary punctuation
    # (Inter maps U+02BC and U+2019 to quoteright). Give visible
    # punctuation boundaries precedence over such aliases.
    punctuation = {g for cp, g in glyphs.items()
                   if unicodedata.category(chr(cp)).startswith("P")
                   and unicodedata.category(chr(cp)) != "Pc"}
    return sorted({g for cp, g in glyphs.items()
                   if unicodedata.category(chr(cp))[0] in "LMN"
                   or unicodedata.category(chr(cp)) == "Pc"} - punctuation)


def fea_class(name, glyphs):
    return f"@{name} = [{' '.join(glyphs)}];\n"




def vf_path(base_path, here=None):
    """Inter variable font: next to the base font, else ../../base/."""
    cands = [os.path.join(os.path.dirname(os.path.abspath(base_path)),
                          "Inter-Variable.ttf")]
    if here:
        cands.append(os.path.join(here, "..", "..", "base",
                                  "Inter-Variable.ttf"))
    for cand in cands:
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError("Inter-Variable.ttf not found in base/")


def add_axis_twins(f, base_path, suffix, wght, opsz=14, chars="",
                   scale=1.0, xscale=1.0, shear=0.0, mono_adv=None,
                   here=None, styled_kerning=False, fit_mono=False,
                   slant_spacing=False):
    """Duplicate glyphs instanced from Inter variable at (wght, opsz).

    calt cannot change variation coordinates per glyph, so glyphs are
    instanced from base/Inter-Variable.ttf (axes: wght 100-900,
    opsz 14-32; no width/italic axis), outlines decomposed and scaled
    UPM 2048 -> 1000 into the base font as .<suffix> twins. `scale`
    scales uniformly, `xscale` horizontally only (simulated width:
    <1 condensed, >1 expanded), `shear` slants (x += shear*y,
    simulated italic), `mono_adv` forces a uniform advance with
    centred outlines (simulated mono). Returns {char: twin name}.
    """
    from fontTools import subset
    from fontTools.misc.transform import Transform
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    chars = "".join(dict.fromkeys(chars))
    vf = TTFont(vf_path(base_path, here))
    opts = subset.Options()
    opts.layout_features = ["kern"] if styled_kerning else []
    ss = subset.Subsetter(opts)
    source_chars = chars
    if styled_kerning:
        # Include the common Latin and punctuation repertoire for mixed-style
        # pairs, not only the characters that trigger alternates.
        source_chars += "".join(chr(cp) for cp in f.getBestCmap()
                                if 32 <= cp <= 0x024F or unicodedata.category(chr(cp))[0] in "PZ")
    ss.populate(text=source_chars)
    ss.subset(vf)
    inst = instantiateVariableFont(vf, {"wght": wght, "opsz": opsz},
                                   inplace=False)
    glyphset = inst.getGlyphSet()
    inst_cmap = inst.getBestCmap()
    s = 1000.0 / inst["head"].unitsPerEm * scale
    sx = s * xscale
    twins = {}
    for ch in chars:
        gname = glyph_for(f, ch)
        src = inst_cmap.get(ord(ch))
        if not gname or not src:
            continue
        adv_inst, lsb_inst = inst["hmtx"][src]
        adv = mono_adv if mono_adv else round(adv_inst * sx)
        dx = (mono_adv - adv_inst * sx) / 2.0 if mono_adv else 0.0
        rec = DecomposingRecordingPen(glyphset)
        glyphset[src].draw(rec)
        def draw(x_factor, shift):
            pen = TTGlyphPen(None)
            rec.replay(TransformPen(pen, Transform(x_factor, 0, shear * s, s, shift, 0)))
            glyph = pen.glyph()
            glyph.recalcBounds(f["glyf"])
            return glyph
        glyph = draw(sx, dx)
        adjusted = styled_kerning or fit_mono or slant_spacing
        if getattr(glyph,"numberOfContours",0) and fit_mono and mono_adv:
            # Keep a uniform cell without overlapping wide W/m outlines.
            # Fit only the wide glyphs; center all ink in that cell.
            width = glyph.xMax-glyph.xMin
            wanted = min(width, mono_adv-48)
            factor = sx * wanted/width if width else sx
            glyph = draw(factor, 0)
            dx = (mono_adv-glyph.xMin-glyph.xMax)/2
            glyph = draw(factor, dx)
        elif getattr(glyph,"numberOfContours",0) and slant_spacing and shear:
            # Shear about the glyph's vertical midpoint, not the baseline.
            dx -= shear * (glyph.yMin + glyph.yMax)/2
            glyph = draw(sx, dx)
            if glyph.xMin < 12:
                dx += 12-glyph.xMin
                glyph = draw(sx,dx)
            adv = max(adv,glyph.xMax+12)
        name = f"{gname}.{suffix}"
        lsb = getattr(glyph,"xMin",0) if adjusted else round(lsb_inst * sx + dx)
        add_glyph(f, name, glyph, adv, lsb=lsb)
        twins[ch] = name
    if styled_kerning:
        register_styled_variants(f,twins,inst,sx,mono=mono_adv is not None)
    return twins


# --- game frame kit (Snake/Mastermind/board games) ---
import math as _math
from fontTools.pens.recordingPen import DecomposingRecordingPen as _RecPen
from fontTools.pens.transformPen import TransformPen as _TransformPen


def rect_pen(pen, x0, y0, x1, y1):
    pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
    pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()


def circle_pen(pen, cx, cy, r, reverse=False):
    sign = -1 if reverse else 1
    pts = [(cx + r * _math.cos(sign * 2 * _math.pi * k / 24),
            cy + r * _math.sin(sign * 2 * _math.pi * k / 24))
           for k in range(24)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


class FrameKit:
    """Positioned COLR layers + text/artwork glyphs for game frames.

    COLR v0 layer glyphs are drawn at the glyph origin, so every
    layer must carry its final position in its own outline:
    wrap() makes a composite layer glyph containing the artwork
    component at its final offset. Never list a shared artwork
    glyph as a layer while positioning it only in the base glyph.
    """

    def __init__(self, f):
        self.f = f
        self.layers = {}
        self._wrap = {}
        self.glyphset = f.getGlyphSet()

    def wrap(self, src, dx, dy):
        key = (src, dx, dy)
        if key not in self._wrap:
            name = f"{src}.at{dx}_{dy}".replace("-", "m")
            composite(self.f, name, [(src, dx, dy)], 0)
            self._wrap[key] = name
        return self._wrap[key]

    def merged(self, name, draw):
        pen = TTGlyphPen(None)
        draw(pen)
        glyph = pen.glyph()
        glyph.recalcBounds(self.f["glyf"])
        return add_glyph(self.f, name, glyph, 0, lsb=glyph.xMin)

    def text(self, name, text, scale=0.30):
        pen = TTGlyphPen(None)
        x = 0
        for ch in text:
            if ch == " ":
                x += int(281 * scale)
                continue
            src = glyph_for(self.f, ch)
            rec = _RecPen(self.glyphset)
            self.glyphset[src].draw(rec)
            rec.replay(_TransformPen(pen, (scale, 0, 0, scale, x, 0)))
            x += int(self.f["hmtx"][src][0] * scale)
        glyph = pen.glyph()
        glyph.recalcBounds(self.f["glyf"])
        add_glyph(self.f, name, glyph, 0, lsb=glyph.xMin)
        return x

    def variant(self, name, parts, advance):
        """parts: [(layerGlyph, paletteIndex)] already positioned."""
        composite(self.f, name, [(n, 0, 0) for n, _ in parts], advance)
        self.layers[name] = parts
        return name

    def centred(self, ch, advance, colour_idx):
        g = glyph_for(self.f, ch)
        dx = (advance - self.f["hmtx"][g][0]) // 2
        return (self.wrap(g, dx, 0), colour_idx)
