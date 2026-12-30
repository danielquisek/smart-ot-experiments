#!/usr/bin/env python3
"""SmartOT FlagQuiz: type a country, its flag flies above it
(calt + COLR).

Type a listed country name -- Capitalised or lowercase, "France"
or "france" -- or its two-letter code in capitals ("FR"), and a
simplified flag is drawn in colour above the word, centred over
it, as soon as the word is complete. The word itself stays ink
and the text is untouched. A few aliases work too: Britain,
America, USA and Czech Republic.

Mechanism: each recognised form (name, lowercase name, code,
alias) has a twin of its first letter carrying the flag as pre-baked
COLR layer glyphs -- rectangles, triangles, discs and stars in flag
colours, plus a thin grey frame -- positioned above the word and
centred on the word's width, which the builder knows for every
form. One calt lookup holds an ignore rule per form (a letter or
digit glued in front blocks it) and then one substitution rule per
form, longest first, with a trailing boundary or end of text, so
"Francex" and "FRance" stay plain.

Honest limits: only the 41 flags in the table below are drawn, and
they are honest simplifications -- stripes, crosses, discs and
triangles survive at this size, coats of arms do not, so Spain's
and Portugal's emblems are omitted or reduced to a disc,
Canada's maple leaf is a stylised red leaf shape, the Union Jack's
red diagonals are centred instead of offset, the US stars are a
grid of dots, and India's chakra is a ring. Codes must be
uppercase ("fr" does nothing), ALL-CAPS country names do not
trigger, and a name glued to a neighbouring letter or digit gets
no flag (a newline alone is not a boundary). The flag needs about 1.6 em of clear
space above the word, and flags on neighbouring words can crowd
each other.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import re

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (add_glyph, composite, frame_glyph, glyph_for,
                             load, rect_glyph, rename, set_colr)

# ---- flag drawing vocabulary -------------------------------------
# Shapes are (kind, geometry, colour) in flag units: x 0..1 left to
# right, y 0..1 bottom to top. Disc/star radii are fractions of the
# flag height so they stay round at any aspect ratio.
COLOURS = {
    "white": (0xFF, 0xFF, 0xFF, 0xFF), "black": (0x1B, 0x1B, 0x2F, 0xFF),
    "red": (0xD9, 0x2B, 0x2B, 0xFF), "darkred": (0x8E, 0x1B, 0x2F, 0xFF),
    "blue": (0x00, 0x57, 0xB8, 0xFF), "navy": (0x01, 0x21, 0x6B, 0xFF),
    "sky": (0x6C, 0xAC, 0xE4, 0xFF), "green": (0x0E, 0x7A, 0x3D, 0xFF),
    "darkgreen": (0x00, 0x64, 0x2B, 0xFF), "yellow": (0xF2, 0xC2, 0x00, 0xFF),
    "gold": (0xE8, 0xA8, 0x12, 0xFF), "orange": (0xE8, 0x6E, 0x00, 0xFF),
    "frame": (0x8A, 0x8F, 0x98, 0xFF),
}


def rect(x0, y0, x1, y1, colour):
    return ("rect", (x0, y0, x1, y1), colour)


def disc(cx, cy, r, colour):
    return ("disc", (cx, cy, r), colour)


def poly(points, colour):
    return ("poly", tuple(points), colour)


def star(cx, cy, r, colour):
    return ("star", (cx, cy, r), colour)


def hstripes(bands):
    """bands: [(colour, weight), ...] top to bottom."""
    total = sum(w for _, w in bands)
    shapes, top = [], 1.0
    for colour, weight in bands:
        height = weight / total
        shapes.append(rect(0, top - height, 1, top, colour))
        top -= height
    return shapes


def vstripes(bands):
    """bands: [(colour, weight), ...] left to right."""
    total = sum(w for _, w in bands)
    shapes, left = [], 0.0
    for colour, weight in bands:
        width = weight / total
        shapes.append(rect(left, 0, left + width, 1, colour))
        left += width
    return shapes


def nordic(field, crosses):
    """crosses: [(colour, bar width in flag heights), ...] widest
    first; vertical bar centred at x=0.34, horizontal at y=0.5."""
    shapes = [rect(0, 0, 1, 1, field)]
    for colour, width in crosses:
        shapes.append(rect(0.34 - width / 3, 0, 0.34 + width / 3, 1, colour))
        shapes.append(rect(0, 0.5 - width / 2, 1, 0.5 + width / 2, colour))
    return shapes


def _greece():
    shapes = hstripes([("blue" if i % 2 == 0 else "white", 1)
                       for i in range(9)])
    shapes.append(rect(0, 4 / 9, 0.37, 1, "blue"))          # canton
    shapes.append(rect(0.148, 4 / 9, 0.222, 1, "white"))    # cross
    shapes.append(rect(0, 0.648, 0.37, 0.796, "white"))
    return shapes


def _union_jack():
    shapes = [rect(0, 0, 1, 1, "navy")]
    for w, colour in ((0.22, "white"), (0.09, "red")):      # diagonals
        shapes.append(poly([(0, 1), (w, 1), (1, w), (1, 0),
                            (1 - w, 0), (0, 1 - w)], colour))
        shapes.append(poly([(0, 0), (w, 0), (1, 1 - w), (1, 1),
                            (1 - w, 1), (0, w)], colour))
    shapes.append(rect(0.417, 0, 0.583, 1, "white"))        # cross
    shapes.append(rect(0, 1 / 3, 1, 2 / 3, "white"))
    shapes.append(rect(0.45, 0, 0.55, 1, "red"))
    shapes.append(rect(0, 0.4, 1, 0.6, "red"))
    return shapes


def _usa():
    shapes = hstripes([("red" if i % 2 == 0 else "white", 1)
                       for i in range(13)])
    shapes.append(rect(0, 6 / 13, 0.4, 1, "navy"))
    for row in range(4):
        for col in range(5):
            shapes.append(disc(0.045 + col * 0.078,
                               0.565 + row * 0.115, 0.028, "white"))
    return shapes


def _canada():
    leaf = [(0.50, 0.84), (0.545, 0.68), (0.62, 0.75), (0.60, 0.60),
            (0.685, 0.58), (0.60, 0.465), (0.645, 0.35), (0.535, 0.42),
            (0.53, 0.20), (0.47, 0.20), (0.465, 0.42), (0.355, 0.35),
            (0.40, 0.465), (0.315, 0.58), (0.40, 0.60), (0.38, 0.75),
            (0.455, 0.68)]
    return vstripes([("red", 1), ("white", 2), ("red", 1)]) + \
        [poly(leaf, "red")]


def _jamaica():
    return [rect(0, 0, 1, 1, "yellow"),
            poly([(0.07, 1), (0.93, 1), (0.5, 0.57)], "green"),
            poly([(0.07, 0), (0.93, 0), (0.5, 0.43)], "green"),
            poly([(0, 0.07), (0, 0.93), (0.43, 0.5)], "black"),
            poly([(1, 0.07), (1, 0.93), (0.57, 0.5)], "black")]


# (country, code, height/width ratio, shapes, aliases)
FLAGS = [
    ("France", "FR", 2 / 3, vstripes([("blue", 1), ("white", 1), ("red", 1)]), ()),
    ("Germany", "DE", 3 / 5, hstripes([("black", 1), ("red", 1), ("yellow", 1)]), ()),
    ("Italy", "IT", 2 / 3, vstripes([("green", 1), ("white", 1), ("red", 1)]), ()),
    ("Spain", "ES", 2 / 3, hstripes([("red", 1), ("yellow", 2), ("red", 1)]), ()),
    ("Netherlands", "NL", 2 / 3, hstripes([("red", 1), ("white", 1), ("blue", 1)]), ()),
    ("Belgium", "BE", 13 / 15, vstripes([("black", 1), ("yellow", 1), ("red", 1)]), ()),
    ("Poland", "PL", 5 / 8, hstripes([("white", 1), ("red", 1)]), ()),
    ("Czechia", "CZ", 2 / 3,
     hstripes([("white", 1), ("red", 1)]) +
     [poly([(0, 0), (0, 1), (0.5, 0.5)], "blue")], ("Czech Republic",)),
    ("Ukraine", "UA", 2 / 3, hstripes([("blue", 1), ("yellow", 1)]), ()),
    ("Sweden", "SE", 5 / 8, nordic("blue", [("yellow", 0.20)]), ()),
    ("Norway", "NO", 8 / 11, nordic("red", [("white", 0.28), ("navy", 0.16)]), ()),
    ("Denmark", "DK", 28 / 37, nordic("red", [("white", 0.19)]), ()),
    ("Finland", "FI", 11 / 18, nordic("white", [("blue", 0.33)]), ()),
    ("Iceland", "IS", 18 / 25, nordic("blue", [("white", 0.30), ("red", 0.17)]), ()),
    ("Greece", "GR", 2 / 3, _greece(), ()),
    ("Ireland", "IE", 1 / 2, vstripes([("green", 1), ("white", 1), ("orange", 1)]), ()),
    ("Portugal", "PT", 2 / 3,
     vstripes([("darkgreen", 2), ("red", 3)]) +
     [disc(0.4, 0.5, 0.20, "yellow"), disc(0.4, 0.5, 0.12, "red")], ()),
    ("Austria", "AT", 2 / 3, hstripes([("red", 1), ("white", 1), ("red", 1)]), ()),
    ("Hungary", "HU", 1 / 2, hstripes([("red", 1), ("white", 1), ("green", 1)]), ()),
    ("Romania", "RO", 2 / 3, vstripes([("navy", 1), ("yellow", 1), ("red", 1)]), ()),
    ("Bulgaria", "BG", 3 / 5, hstripes([("white", 1), ("green", 1), ("red", 1)]), ()),
    ("Estonia", "EE", 7 / 11, hstripes([("blue", 1), ("black", 1), ("white", 1)]), ()),
    ("Lithuania", "LT", 3 / 5, hstripes([("yellow", 1), ("green", 1), ("red", 1)]), ()),
    ("Latvia", "LV", 1 / 2, hstripes([("darkred", 2), ("white", 1), ("darkred", 2)]), ()),
    ("Switzerland", "CH", 1.0,
     [rect(0, 0, 1, 1, "red"), rect(0.42, 0.2, 0.58, 0.8, "white"),
      rect(0.2, 0.42, 0.8, 0.58, "white")], ()),
    ("United Kingdom", "GB", 1 / 2, _union_jack(), ("Britain", "UK")),
    ("Japan", "JP", 2 / 3,
     [rect(0, 0, 1, 1, "white"), disc(0.5, 0.5, 0.30, "red")], ()),
    ("Canada", "CA", 1 / 2, _canada(), ()),
    ("Brazil", "BR", 7 / 10,
     [rect(0, 0, 1, 1, "green"),
      poly([(0.5, 0.92), (0.88, 0.5), (0.5, 0.08), (0.12, 0.5)], "yellow"),
      disc(0.5, 0.5, 0.22, "navy")], ()),
    ("Argentina", "AR", 5 / 8,
     hstripes([("sky", 1), ("white", 1), ("sky", 1)]) +
     [disc(0.5, 0.5, 0.14, "gold")], ()),
    ("Chile", "CL", 2 / 3,
     hstripes([("white", 1), ("red", 1)]) +
     [rect(0, 0.5, 1 / 3, 1, "blue"), star(1 / 6, 0.75, 0.13, "white")], ()),
    ("Cuba", "CU", 1 / 2,
     hstripes([("blue", 1), ("white", 1), ("blue", 1), ("white", 1),
               ("blue", 1)]) +
     [poly([(0, 0), (0, 1), (0.42, 0.5)], "red"),
      star(0.14, 0.5, 0.11, "white")], ()),
    ("Jamaica", "JM", 1 / 2, _jamaica(), ()),
    ("Turkey", "TR", 2 / 3,
     [rect(0, 0, 1, 1, "red"), disc(0.42, 0.5, 0.30, "white"),
      disc(0.50, 0.5, 0.24, "red"), star(0.69, 0.5, 0.13, "white")], ()),
    ("Bangladesh", "BD", 3 / 5,
     [rect(0, 0, 1, 1, "darkgreen"), disc(0.45, 0.5, 0.32, "red")], ()),
    ("Indonesia", "ID", 2 / 3, hstripes([("red", 1), ("white", 1)]), ()),
    ("Thailand", "TH", 2 / 3,
     hstripes([("red", 1), ("white", 1), ("navy", 2), ("white", 1),
               ("red", 1)]), ()),
    ("India", "IN", 2 / 3,
     hstripes([("orange", 1), ("white", 1), ("green", 1)]) +
     [disc(0.5, 0.5, 0.16, "navy"), disc(0.5, 0.5, 0.12, "white"),
      disc(0.5, 0.5, 0.05, "navy")], ()),
    ("China", "CN", 2 / 3,
     [rect(0, 0, 1, 1, "red"), star(0.17, 0.78, 0.14, "yellow"),
      star(0.32, 0.90, 0.055, "yellow"), star(0.36, 0.78, 0.055, "yellow"),
      star(0.36, 0.64, 0.055, "yellow"), star(0.32, 0.52, 0.055, "yellow")], ()),
    ("Vietnam", "VN", 2 / 3,
     [rect(0, 0, 1, 1, "red"), star(0.5, 0.5, 0.28, "yellow")], ()),
    ("United States", "US", 10 / 19, _usa(), ("America", "USA")),
]
assert len({name for name, *_ in FLAGS}) == len(FLAGS)
assert len({code for _, code, *_ in FLAGS}) == len(FLAGS)

FLAG_Y = 800           # flag bottom, above cap height
FLAG_MAX_H = 760


def forms_of(country, code, aliases):
    """Recognised typed forms: name, lowercase name, uppercase
    code, and aliases (names also lowercase, codes as given)."""
    forms = [country, country.lower(), code]
    for alias in aliases:
        forms.append(alias)
        if alias != alias.upper():
            forms.append(alias.lower())
    return forms


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def shape_glyph(f, name, shape, x0, y0, flag_w, flag_h):
    """Bake one flag shape into a layer glyph at absolute position."""
    kind, geom, _colour = shape
    pen = TTGlyphPen(None)
    if kind == "rect":
        rx0, ry0, rx1, ry1 = geom
        pts = [(x0 + rx0 * flag_w, y0 + ry0 * flag_h),
               (x0 + rx1 * flag_w, y0 + ry0 * flag_h),
               (x0 + rx1 * flag_w, y0 + ry1 * flag_h),
               (x0 + rx0 * flag_w, y0 + ry1 * flag_h)]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
        lsb = round(min(p[0] for p in pts))
    elif kind == "poly":
        pts = [(x0 + px * flag_w, y0 + py * flag_h) for px, py in geom]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
        lsb = round(min(p[0] for p in pts))
    elif kind in ("disc", "star"):
        cx, cy, r = geom
        cx, cy, r = x0 + cx * flag_w, y0 + cy * flag_h, r * flag_h
        if kind == "disc":
            # glyf outlines are quadratic; a 28-gon reads as a disc
            pts = [(cx + r * math.cos(i * math.pi / 14),
                    cy + r * math.sin(i * math.pi / 14))
                   for i in range(28)]
            pen.moveTo(pts[0])
            for p in pts[1:]:
                pen.lineTo(p)
            pen.closePath()
        else:
            pts = []
            for i in range(10):
                angle = math.pi / 2 + i * math.pi / 5
                radius = r if i % 2 == 0 else r * 0.382
                pts.append((cx + radius * math.cos(angle),
                            cy + radius * math.sin(angle)))
            pen.moveTo(pts[0])
            for p in pts[1:]:
                pen.lineTo(p)
            pen.closePath()
        lsb = round(cx - r)
    else:                                    # pragma: no cover
        raise ValueError(kind)
    return add_glyph(f, name, pen.glyph(), 0, lsb=lsb)


def build_flag_quiz(base_path, out_path, family):
    f = load(base_path)
    palette_names = list(COLOURS)
    palette_idx = {name: i for i, name in enumerate(palette_names)}
    layers = {}
    twins = {}               # typed form -> twin glyph name
    for country, code, ratio, shapes, aliases in FLAGS:
        slug = re.sub(r"[^a-z0-9]", "", country.lower())
        for form_idx, form in enumerate(forms_of(country, code, aliases)):
            word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in form)
            flag_w = max(900, min(1400, round(word_w * 0.55)))
            flag_h = round(flag_w * ratio)
            if flag_h > FLAG_MAX_H:
                flag_h = FLAG_MAX_H
                flag_w = round(flag_h / ratio)
            x0 = round((word_w - flag_w) / 2)
            flag_layers = []
            for shape_idx, shape in enumerate(shapes):
                gname = f"flag.{slug}.{form_idx}.s{shape_idx}"
                shape_glyph(f, gname, shape, x0, FLAG_Y, flag_w, flag_h)
                flag_layers.append((gname, palette_idx[shape[2]]))
            frame = frame_glyph(f, f"flag.{slug}.{form_idx}.frame",
                                x0, FLAG_Y, x0 + flag_w, FLAG_Y + flag_h,
                                9, 0)
            flag_layers.append((frame, palette_idx["frame"]))
            first = glyph_for(f, form[0])
            twin = f"{first}.flag{slug}{form_idx}"
            composite(f, twin,
                      [(first, 0, 0)] + [(gname, 0, 0)
                                         for gname, _ in flag_layers],
                      f["hmtx"][first][0])
            f["hmtx"][twin] = (f["hmtx"][first][0], f["hmtx"][first][1])
            layers[twin] = [(first, 0xFFFF)] + flag_layers
            twins[form] = twin

    boundary = [glyph_for(f, c) for c in " .,;:!?)]'\""]
    boundary = [b for b in boundary if b]
    guard = [glyph_for(f, c)
             for c in "abcdefghijklmnopqrstuvwxyz"
                      "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
                      "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
                      "äöüßàâçèêëîïôùûÿñøåæœãÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ"
                      "αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
                      "абвгдежзийклмнопрстуфхцчшщъыьэюя"
                      "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"]
    guard = [x for x in guard if x]
    fea = "@guard = [" + " ".join(guard) + "];\n"
    fea += "@boundary = [" + " ".join(boundary) + "];\n"
    fea += "feature calt {\n"
    ordered = sorted(twins, key=len, reverse=True)
    for form in ordered:
        rest = " ".join(glyph_for(f, ch) for ch in form[1:])
        fea += (f"  ignore sub @guard {glyph_for(f, form[0])}'"
                f"{' ' + rest if rest else ''} @boundary;\n")
    for form in ordered:
        rest = " ".join(glyph_for(f, ch) for ch in form[1:])
        fea += (f"  sub {glyph_for(f, form[0])}'"
                f"{' ' + rest if rest else ''} @boundary "
                f"by {twins[form]};\n")
    # end of text also confirms the word (not glued to a letter/digit)
    for form in ordered:
        rest = " ".join(glyph_for(f, ch) for ch in form[1:])
        fea += (f"  ignore sub @guard {glyph_for(f, form[0])}'"
                f"{' ' + rest if rest else ''};\n")
        fea += (f"  ignore sub {glyph_for(f, form[0])}'"
                f"{' ' + rest if rest else ''} @guard;\n")
        fea += (f"  sub {glyph_for(f, form[0])}'"
                f"{' ' + rest if rest else ''} "
                f"by {twins[form]};\n")
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [COLOURS[name] for name in palette_names])
    fix_component_flags(f)
    # COLR layer glyphs are positioned by their lsb; it must equal
    # xMin or renderers (FreeType) shift the layer.
    for name in list(f.getGlyphOrder()):
        if name.startswith("flag."):
            g = f["glyf"][name]
            g.recalcBounds(f["glyf"])
            adv, _ = f["hmtx"][name]
            f["hmtx"][name] = (adv, getattr(g, "xMin", 0))
    for glyph in f["glyf"].glyphs.values():
        if not getattr(glyph, "components", None) and \
                getattr(glyph, "numberOfContours", 0) == 0:
            glyph.numberOfContours = 0   # empty glyphs, for WOFF2
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent,
                                    FLAG_Y + FLAG_MAX_H + 40)
    f.save(out_path)
    return out_path


LINES = ["France Germany Japan ", "Czechia Sweden Canada ",
         "Greece Switzerland Brazil ", "FR   DE   JP   CZ "]
SAMPLE = "France Germany Japan "


def make_proof(font_path, proof_path):
    """Shape with HarfBuzz; draw glyph outlines with COLR colours
    into SVG, rasterised by resvg (PIL alone renders COLR fonts
    monochrome)."""
    import io

    import resvg_py
    import uharfbuzz as hb
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFont

    tt = TTFont(font_path)
    palette = [(c.red, c.green, c.blue) for c in tt["CPAL"].palettes[0]]
    colr = {name: [(layer.name, layer.colorID) for layer in layers]
            for name, layers in tt["COLR"].ColorLayers.items()}
    glyphset = tt.getGlyphSet()
    face = hb.Face(open(font_path, "rb").read())
    hb_font = hb.Font(face)
    size, scale = 56, 56 / 1000
    img = Image.new("RGB", (1280, 170 + len(LINES) * 168), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 34), "SmartOT FlagQuiz — type a country, "
              "get its flag", font=title, fill=(110, 110, 110))
    for i, line in enumerate(LINES):
        baseline = 235 + i * 168
        buf = hb.Buffer()
        buf.add_str(line)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf, {"calt": True})
        parts = ['<svg xmlns="http://www.w3.org/2000/svg" '
                 'width="1184" height="150">']
        x = 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = hb_font.get_glyph_name(info.codepoint)
            for layer_name, color_id in colr.get(name, [(name, 0xFFFF)]):
                fill = ("#1b1b2f" if color_id == 0xFFFF else
                        "rgb(%d,%d,%d)" % palette[color_id])
                pen = SVGPathPen(glyphset)
                glyphset[layer_name].draw(pen)
                d = pen.getCommands()
                if d:
                    parts.append(
                        f'<path d="{d}" fill="{fill}" '
                        f'transform="translate({x + pos.x_offset * scale:.2f} '
                        f'{118 - pos.y_offset * scale:.2f}) '
                        f'scale({scale:.5f} {-scale:.5f})"/>')
            x += pos.x_advance * scale
        parts.append("</svg>")
        png = resvg_py.svg_to_bytes(svg_string="".join(parts))
        line_img = Image.open(io.BytesIO(bytes(png))).convert("RGBA")
        img.paste(line_img, (48, baseline - 118), line_img)
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT FlagQuiz")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-FlagQuiz.ttf"))
    ap.add_argument("--family", default="SmartOT FlagQuiz")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print(build_flag_quiz(args.base, args.out, args.family))
    if args.proof:
        print(make_proof(args.out, _os.path.join(_here, "proof.png")))
