#!/usr/bin/env python3
"""SmartOT VariableCOLR: a gradient that moves when the weight does.

This is a true variable font (Inter's ``wght`` 100-900 and ``opsz``
14-32 axes, outlines and all) whose letters and digits are painted
with a vertical blue-violet-red gradient -- and the gradient itself
is variable. At wght 100 the violet midpoint sits high (stop offset
0.75) and the gradient is compressed, so letters read mostly blue;
at the default wght 400 the midpoint is centred (0.5); at wght 900
it drops to 0.25 and the gradient stretches, so heavy letters read
mostly red. Drag the weight slider and colour and weight change
together. Set it with CSS ``font-variation-settings: "wght" 900``
(or font-weight, which maps onto the same axis).

Technique (COLR v1 variable paint): every letter/digit glyph gets a
COLR v1 paint tree -- PaintGlyph filled with a
PaintVarLinearGradient whose VarColorLine holds three VarColorStops
(blue, violet, red from a CPAL palette). The violet stop's
StopOffset and the gradient's top endpoint (y1) carry variation
deltas in the COLR table's ItemVariationStore (VarStore): two
variation regions on the wght axis (below/above the 400 default)
with delta rows of +0.25/-0.25 (F2Dot14 raw units, 4096) for the
stop offset and -300/+300 font units for y1. The opsz axis is
neutral in both regions, so optical size changes outlines only.
This is the variable-colour mechanism of COLR v1 as shipped in
Chrome and Firefox; there is no calt trickery and no twin glyphs --
one glyph per character, paint evaluated at the current axis
location.

Renderer support, honestly: Chrome 98+ and Firefox 107+ render
COLR v1 gradients and their variation. Safari/WebKit (macOS and
iOS, all versions at writing) does not render COLR v1 at all --
and, as Daniel's iPhone showed, it also ignores the COLR v0
fallback records inside a version 1 table, so the glyphs vanish.
The specimen therefore ships a second file
(SmartOT-VariableCOLR-fallback) whose COLR table is version 0
only -- flat violet letters, outlines still variable with weight
-- and CSS font-tech(color-COLRv1) selects the gradient file
only where it can actually paint. The v1 file keeps its v0
records for renderers that do honour them. Most print/PDF
pipelines use the plain monochrome outlines. Renderers without
variable-font support get the default instance (wght 400).

Limits: gradient applies to letters (incl. Czech diacritics) and
digits; punctuation and symbols stay ink. The gradient is anchored
to the baseline and a fixed height, not to each glyph's bounding
box, so descenders (g, y) sit below the blue end and accents reach
into the red -- by design, but it means short and tall letters show
different slices of the ramp. Only the stop offset and gradient
height vary; the three palette colours themselves are fixed (COLR
variation cannot change palette indices). Built from
base/Inter-Variable.ttf (OFL) rather than the static base, so the
file is a full variable font and larger than the other experiments.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.colorLib.builder import buildCOLR, buildCPAL, populateCOLRv0
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.varLib.builder import (buildVarData, buildVarRegionList,
                                      buildVarStore)

from smartot_helpers import glyph_for, rename, set_colr, vf_path

HERE = os.path.dirname(os.path.abspath(__file__))
CHARSET = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
           "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽáčďéěíňóřšťúůýž0123456789")
# CPAL palette: blue (baseline) -> violet (variable midpoint) -> red (top)
PALETTE = [(0x00, 0x57, 0xB8, 0xFF), (0x7A, 0x3D, 0xB8, 0xFF),
           (0xD9, 0x2B, 0x2B, 0xFF)]
NO_VAR = 0xFFFFFFFF
GRADIENT_TOP = 1400       # y1 at default wght 400 (UPM 2048)
STOP_MID = 0.5            # violet stop offset at default
STOP_DELTA = 4096         # F2Dot14 raw: 0.25 of the ramp
TOP_DELTA = 300           # font units of gradient stretch


def build_variable_colr(base_path, out_path, family, fallback=False):
    # a variable font needs the variable base, not the static one
    f = TTFont(vf_path(base_path, HERE))
    assert "fvar" in f and "glyf" in f
    axes = [a.axisTag for a in f["fvar"].axes]
    assert "wght" in axes, axes

    # ItemVariationStore: two wght regions (thin side, heavy side),
    # every other axis neutral. Delta rows, in VarIndexBase order:
    #   0: violet StopOffset (+0.25 thin / -0.25 heavy)
    #   1: violet Alpha (constant)
    #   2..7: gradient x0 y0 x1 y1 x2 y2 (only y1 moves)
    region_list = buildVarRegionList(
        [{"wght": (-1, -1, 0)}, {"wght": (0, 1, 1)}], axes)
    items = [[STOP_DELTA, -STOP_DELTA],   # StopOffset
             [0, 0],                      # Alpha
             [0, 0], [0, 0],              # x0, y0
             [0, 0], [-TOP_DELTA, TOP_DELTA],  # x1, y1
             [0, 0], [0, 0]]              # x2, y2
    var_store = buildVarStore(region_list, [buildVarData([0, 1], items)])

    def paint(gname):
        return {
            "Format": ot.PaintFormat.PaintGlyph,
            "Glyph": gname,
            "Paint": {
                "Format": ot.PaintFormat.PaintVarLinearGradient,
                "ColorLine": {"Extend": 0, "ColorStop": [
                    {"StopOffset": 0.0, "PaletteIndex": 0, "Alpha": 1.0,
                     "VarIndexBase": NO_VAR},
                    {"StopOffset": STOP_MID, "PaletteIndex": 1,
                     "Alpha": 1.0, "VarIndexBase": 0},
                    {"StopOffset": 1.0, "PaletteIndex": 2, "Alpha": 1.0,
                     "VarIndexBase": NO_VAR},
                ]},
                "x0": 0, "y0": 0, "x1": 0, "y1": GRADIENT_TOP,
                "x2": 1000, "y2": 0, "VarIndexBase": 2,
            },
        }

    glyphs = {}
    for ch in CHARSET:
        g = glyph_for(f, ch)
        assert g, ch
        glyphs[g] = paint(g)
    if fallback:
        # COLR version 0 ONLY. Safari/WebKit ignores v0 records
        # inside a v1 table (glyphs vanish on iPhone), so the
        # fallback the specimen serves it must not contain any
        # v1 paint at all. Flat violet, variable outlines.
        set_colr(f, {g: [(g, 1)] for g in glyphs}, PALETTE)
        print(f"variable-colr fallback: {len(glyphs)} flat violet "
              f"glyphs, COLR v0 only, axes {axes}")
    else:
        f["COLR"] = buildCOLR(glyphs, version=1,
                              glyphMap=f.getReverseGlyphMap(),
                              varStore=var_store)
        # v0 records too, for renderers that honour them.
        populateCOLRv0(f["COLR"].table,
                       {g: [(g, 1)] for g in glyphs},
                       glyphMap=f.getReverseGlyphMap())
        f["CPAL"] = buildCPAL([[tuple(v / 255 for v in c)
                                  for c in PALETTE]])
        print(f"variable-colr: {len(glyphs)} gradient glyphs, "
              f"axes {axes}, VarStore regions 2, "
              f"delta rows {len(items)}")

    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "Gradient",
    "Gradient",
    "Gradient",
]


def _ramp(t, mid):
    """Colour at ramp position t with violet stop at `mid`."""
    stops = [(0.0, PALETTE[0]), (mid, PALETTE[1]), (1.0, PALETTE[2])]
    t = min(1.0, max(0.0, t))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            k = 0 if t1 == t0 else (t - t0) / (t1 - t0)
            return tuple(round(c0[i] + (c1[i] - c0[i]) * k)
                         for i in range(3))
    return PALETTE[-1][:3]


def make_proof(font_path, proof_path):
    """Static frame at wght 100/400/900. PIL renders the variable
    outlines but not COLR v1 paint, so the gradient is composited
    from the same stop/endpoint maths the VarStore encodes."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1280, 500), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 34), "SmartOT VariableCOLR — gradient stops shift "
              "with wght", font=title, fill=(110, 110, 110))
    size = 104
    # (wght, violet stop offset, gradient top) per the delta rows:
    # normalised wght -1 at 100, 0 at 400, +1 at 900
    rows = [(100, STOP_MID + 0.25, GRADIENT_TOP - TOP_DELTA, 185),
            (400, STOP_MID, GRADIENT_TOP, 325),
            (900, STOP_MID - 0.25, GRADIENT_TOP + TOP_DELTA, 465)]
    for wght, mid, top, baseline in rows:
        draw.text((48, baseline), f"wght {wght}",
                  font=ImageFont.truetype(font_path, 30),
                  fill=(110, 110, 110), anchor="ls")
        font = ImageFont.truetype(font_path, size)
        font.set_variation_by_axes([14, wght])  # opsz, wght
        text = "Gradient"
        width = int(font.getlength(text)) + 8
        mask = Image.new("L", (width, size + 40), 0)
        ImageDraw.Draw(mask).text((4, size), text, font=font,
                                  fill=255, anchor="ls")
        grad = Image.new("RGB", mask.size)
        gdraw = ImageDraw.Draw(grad)
        scale = size / 2048  # font units -> px
        for py in range(mask.height):
            t = (size - py) / (top * scale)
            gdraw.line([(0, py), (width, py)], fill=_ramp(t, mid))
        img.paste(grad, (300, baseline - size), mask)
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT VariableCOLR")
    ap.add_argument("--base", default=os.path.join(
        _here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=os.path.join(
        _here, "SmartOT-VariableCOLR.ttf"))
    ap.add_argument("--family", default="SmartOT VariableCOLR")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print(build_variable_colr(args.base, args.out, args.family))
    # COLRv0-only twin file for Safari/iOS (see docstring);
    # src/build_all.py converts it to WOFF2 alongside the main.
    fallback_out = args.out.replace(".ttf", "-fallback.ttf")
    print(build_variable_colr(args.base, fallback_out, args.family,
                              fallback=True))
    if args.proof:
        print(make_proof(args.out, os.path.join(_here, "proof.png")))
