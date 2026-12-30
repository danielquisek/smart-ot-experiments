#!/usr/bin/env python3
"""SmartOT Quine: the font that describes itself (calt + COLR).

Type the word quine (or Quine), followed by a space or punctuation,
and a small panel appears above it showing an excerpt of this very
builder -- the trigger definition and the bake call, verbatim from
the PANEL constant below -- plus a mini glyph specimen
(AaBbCcDdEe 0123456789) drawn by glyphs of the font itself. The
word itself turns teal. Text is untouched: copy/paste and search
still see the plain word quine.

Mechanism: a staging lookup marks every non-initial letter of a
letter run with a .mid twin, so the trigger pattern (plain q plus
mid u/i/n/e plus a boundary) can only match the whole word quine
standing alone, never inside a longer word. Per-letter lookups swap
in teal twins; the q twin carries the whole panel as pre-baked COLR
layer glyphs (scaled-down composites of the base letters, a cream
plaque and a teal frame), hung above the word.

Honest limits: this is not a true quine. A font cannot read its own
builder, so the panel is an excerpt baked in at build time; edit
the builder and the panel only stays truthful if PANEL is updated
and the font rebuilt. Only quine/Quine trigger it (not QUINE), a
boundary must follow (a quine at the very end of a text run does
not perform until you type past it), and the panel reaches about
1.95 em above the baseline and about 5.4 em wide, so it needs
generous line spacing and will overlap whatever is above/right of
the word in tight setting.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import (composite, frame_glyph, glyph_for, load,
                             rect_glyph, rename, set_colr, add_glyph)

TRIGGER = "quine"  # type + space
# The panel lines. The first two are verbatim lines of this builder
# (the TRIGGER definition above and the bake call in build_quine);
# the third is a glyph specimen. Keep them truthful when editing.
PANEL = [
    'TRIGGER = "quine"  # type + space',
    'layers = bake(f, PANEL)  # COLR',
    'AaBbCcDdEe 0123456789',
]

TEAL = (0x00, 0x7A, 0x7A, 0xFF)
CREAM = (0xFF, 0xF3, 0xD6, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
GREY = (0x8A, 0x8F, 0x98, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
PALETTE = [TEAL, CREAM, INK, ORANGE, GREY, BLUE]
I_TEAL, I_CREAM, I_INK, I_ORANGE, I_GREY, I_BLUE = range(6)

SCALE = 0.28          # panel text size relative to the word
LINE_H = 380          # panel line height, font units
PANEL_Y = 800         # panel bottom, above cap height
LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
           "àâäèêëìîïòôöùûüÿñçßæøåÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ"
           "0123456789")  # digits too: 1quine must not trigger


def scaled_twin(f, gname):
    name = f"{gname}.q28"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (SCALE, 0, 0, SCALE, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * SCALE))
    return name


def bake(f, panel):
    """Bake the panel artwork; return COLR layers for the q twin."""
    line_w = [sum(f["hmtx"][glyph_for(f, ch)][0] * SCALE
                  for ch in line if ch != " ") +
              sum(f["hmtx"][glyph_for(f, " ")][0] * SCALE
                  for ch in line if ch == " ")
              for line in panel]
    panel_w = int(max(line_w)) + 160
    panel_h = LINE_H * len(panel) + 90
    x0, y0 = -80, PANEL_Y
    layers = []
    bg = rect_glyph(f, "quine.plaque", x0, y0, x0 + panel_w,
                    y0 + panel_h, 0)
    layers.append((bg, I_CREAM))
    frame = frame_glyph(f, "quine.frame", x0, y0, x0 + panel_w,
                        y0 + panel_h, 22, 0)
    layers.append((frame, I_TEAL))
    for li, line in enumerate(panel):
        baseline = y0 + panel_h - 300 - li * LINE_H
        x = x0 + 80
        in_string = False
        in_comment = False
        for ch in line:
            g = glyph_for(f, ch)
            adv = f["hmtx"][g][0] * SCALE
            if ch == '"':
                in_string = not in_string
                idx = I_ORANGE
            elif ch == "#":
                in_comment = True
                idx = I_GREY
            elif li == len(panel) - 1:
                idx = I_BLUE          # specimen line
            elif in_string:
                idx = I_ORANGE
            elif in_comment:
                idx = I_GREY
            else:
                idx = I_INK
            if ch != " ":
                small = scaled_twin(f, g)
                lname = f"quine.p{li}.{len(layers)}"
                # Bake the character at its panel position: COLR v0
                # layers are drawn at the glyph origin, so a composite
                # layer glyph carrying the (x, baseline) offset renders
                # misplaced (panel text collapsed at the left edge).
                from fontTools.pens.recordingPen import \
                    DecomposingRecordingPen
                rec = DecomposingRecordingPen(f.getGlyphSet())
                f.getGlyphSet()[small].draw(rec)
                pen = TTGlyphPen(None)
                rec.replay(TransformPen(pen, (1, 0, 0, 1, int(x), baseline)))
                glyph = pen.glyph()
                add_glyph(f, lname, glyph, 0)
                glyph.recalcBounds(f["glyf"])
                f["hmtx"][lname] = (0, glyph.xMin)
                layers.append((lname, idx))
            x += adv
    return layers


def build_quine(base_path, out_path, family):
    f = load(base_path)
    letters = [glyph_for(f, c) for c in dict.fromkeys(LETTERS)
               if glyph_for(f, c)]
    for g in letters:
        composite(f, f"{g}.mid", [(g, 0, 0)], f["hmtx"][g][0])
    layers = bake(f, PANEL)  # COLR
    panel_layers = layers
    layers = {}
    # teal twins for the trigger letters; q/Q carry the panel
    twins = {}
    for form in (TRIGGER, TRIGGER.capitalize()):
        for wi, ch in enumerate(form):
            g = glyph_for(f, ch)
            src = g if wi == 0 else f"{g}.mid"
            twin = f"{g}.quine{wi}"
            extra = panel_layers if wi == 0 else []
            composite(f, twin, [(g, 0, 0)] + [(e[0], 0, 0) for e in extra],
                      f["hmtx"][g][0])
            layers[twin] = [(g, I_TEAL)] + list(extra)
            twins[(form, wi)] = (src, twin)
    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"'-–—/"]
    boundary = [b for b in boundary if b]
    fea = "@letters = [" + " ".join(letters) + "];\n"
    fea += "@wordAll = [" + " ".join(letters + [f"{g}.mid" for g in letters]) + "];\n"
    fea += "lookup markMid {\n" + "".join(
        f"  sub @wordAll {g}' by {g}.mid;\n" for g in letters) + "} markMid;\n"
    for (form, wi), (src, twin) in twins.items():
        fea += f"lookup quine{form}{wi} {{ sub {src} by {twin}; }} quine{form}{wi};\n"
    fea += "lookup trigger {\n"
    for form in (TRIGGER, TRIGGER.capitalize()):
        seq = " ".join(
            f"{twins[(form, wi)][0]}' lookup quine{form}{wi}"
            for wi in range(len(form)))
        fea += f"  sub {seq} [{' '.join(boundary)}];\n"
    fea += "} trigger;\n"
    fea += "feature calt {\n  lookup markMid;\n  lookup trigger;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 2050)
    f.save(out_path)
    return out_path


LINES = [
    "quine ",
    "a font describing itself: quine ",
    "not this: quines sequined QUINE",
]
SAMPLE = "quine — a font describing itself "


def _glyph_polys(f, name):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    pen = DecomposingRecordingPen(f.getGlyphSet())
    f.getGlyphSet()[name].draw(pen)
    polys, cur, start, pos = [], None, None, None

    def quad(p0, p1, p2, n=10):
        return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
                for t in [i / n for i in range(1, n + 1)]]

    def cubic(p0, p1, p2, p3, n=12):
        return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] +
                 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
                 (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] +
                 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1])
                for t in [i / n for i in range(1, n + 1)]]

    for op, args in pen.value:
        if op == "moveTo":
            cur, start, pos = [args[0]], args[0], args[0]
        elif op == "lineTo":
            cur.append(args[0]); pos = args[0]
        elif op == "qCurveTo":
            pts = list(args)
            if pts[-1] is None:
                pts[-1] = start
            for i in range(len(pts) - 1):
                end = pts[i + 1] if i + 2 == len(pts) else (
                    (pts[i][0] + pts[i + 1][0]) / 2,
                    (pts[i][1] + pts[i + 1][1]) / 2)
                cur += quad(pos, pts[i], end)
                pos = end
        elif op == "curveTo":
            cur += cubic(pos, *args); pos = args[-1]
        elif op == "closePath":
            if cur:
                polys.append(cur)
            cur = None
    return polys


def make_proof(font_path, proof_path):
    """Shape with HarfBuzz; rasterise COLR layers from outlines
    (PIL alone renders COLR fonts monochrome)."""
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    f = TTFont(font_path)
    order = f.getGlyphOrder()
    colr = {g: [(layer.name, layer.colorID) for layer in layers]
            for g, layers in f["COLR"].ColorLayers.items()}
    pal = f["CPAL"].palettes[0]
    face = hb.Face(open(font_path, "rb").read())
    hb_font = hb.Font(face)
    img = Image.new("RGB", (1280, 760), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 30), "SmartOT — type the trigger word, get its "
              "own builder excerpt", font=title, fill=(110, 110, 110))
    size, scale, ss = 64, 64 / 1000, 3
    baselines = (330, 590, 710)
    for line, baseline in zip(LINES, baselines):
        buf = hb.Buffer(); buf.add_str(line); buf.guess_segment_properties()
        hb.shape(hb_font, buf)
        x = 48.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = order[info.codepoint]
            layers = colr.get(name, [(name, None)])
            for layer_glyph, pal_idx in layers:
                colour = ((27, 27, 47) if pal_idx is None or pal_idx == 0xFFFF
                          else (pal[pal_idx].red, pal[pal_idx].green,
                                pal[pal_idx].blue))
                polys = _glyph_polys(f, layer_glyph)
                if not polys:
                    continue
                xs = [p[0] for poly in polys for p in poly]
                ys = [p[1] for poly in polys for p in poly]
                w = max(1, int((max(xs) - min(xs)) * scale * ss) + 2)
                h = max(1, int((max(ys) - min(ys)) * scale * ss) + 2)
                mask = Image.new("L", (w, h), 0)
                for poly in polys:
                    m = Image.new("L", (w, h), 0)
                    ImageDraw.Draw(m).polygon(
                        [((px - min(xs)) * scale * ss,
                          (max(ys) - py) * scale * ss) for px, py in poly],
                        fill=255)
                    mask = ImageChops.difference(mask, m)
                mask = mask.resize((max(1, w // ss), max(1, h // ss)),
                                   Image.LANCZOS)
                layer_img = Image.new("RGB", mask.size, colour)
                img.paste(layer_img,
                          (int(x + (pos.x_offset + min(xs)) * scale),
                           int(baseline - (pos.y_offset + max(ys)) * scale)),
                          mask)
            x += pos.x_advance * scale
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Quine")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Quine.ttf"))
    ap.add_argument("--family", default="SmartOT Quine")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print(build_quine(args.base, args.out, args.family))
    if args.proof:
        print(make_proof(args.out, _os.path.join(_here, "proof.png")))
