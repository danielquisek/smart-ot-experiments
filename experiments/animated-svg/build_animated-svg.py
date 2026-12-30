#!/usr/bin/env python3
"""SmartOT AnimatedSVG: five words whose letters actually move.

Type ``wave``, ``spin``, ``pulse``, ``bounce`` or ``rainbow`` as a
standalone lowercase word and its letters animate -- bobbing in a
travelling wave, rocking, pulsing, bouncing, or cycling through the
rainbow -- each letter phase-shifted from its neighbour. Everything
else, including ``waving``, ``Wave`` and ``awave``, stays plain ink.
The text layer is untouched.

Technique (SVG-in-OpenType): a calt lookup spots one of the five
exact words (guarded on both sides against glued letters) and swaps
each letter for a twin glyph. The twin's ordinary glyf outline is a
composite of the plain letter, so any renderer without SVG support
shows the word reading plainly in ink. On top of that, each twin
carries an SVG document in the font's ``SVG `` table: the letter's
real outline extracted as an SVG path (y flipped into SVG's y-down,
baseline-at-0 glyph space), filled with colour, with SMIL
``animateTransform`` / ``animate`` elements for the motion and a
negative ``begin`` per letter position so the word is already
mid-animation when it appears. No JavaScript, no webfont tricks --
the animation lives inside the font file.

Renderer support, honestly: Firefox renders and animates
SVG-in-OpenType glyphs, SMIL included -- that is where this
experiment actually moves. Chrome ignores the SVG table.
Safari nominally supports OT-SVG, but on Daniel's iPhone the
glyphs paint nothing at all (WebKit iOS 27 OT-SVG regression),
and the plain fallback outline is not used. So the twins also
carry COLR v0 layers in their word colours, and the specimen
ships a second file (SmartOT-AnimatedSVG-fallback) with the
COLR v0 layers but no SVG table; CSS font-tech(color-SVG)
plus an iOS override serve the animated file only where it
paints, and the coloured static file everywhere else --
Chrome and iPhone included. Print/PDF pipelines use the
plain outlines.

Limits: only the five listed lowercase words animate, exactly as
spelled, standing alone (punctuation next to them is fine, a glued
letter on either side blocks it). Animation timing is fixed in the
font; it cannot be paused or retimed from CSS, and reduced-motion
preferences are not visible to the font. Size cost: one small SVG
document per letter-of-word (26 documents).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
import re

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.misc.transform import Transform
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import newTable
from fontTools.ttLib.tables.S_V_G_ import SVGDocument

from smartot_helpers import composite, glyph_for, load, rename, set_colr

HERE = os.path.dirname(os.path.abspath(__file__))
LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ")

# word -> (kind, base fill, seconds of phase shift per letter position)
WORDS = {
    "wave":    ("bob",     "#0057b8", 0.15),
    "spin":    ("rock",    "#7a3db8", 0.20),
    "pulse":   ("pulse",   "#d92b2b", 0.12),
    "bounce":  ("bounce",  "#0e7a3d", 0.08),
    "rainbow": ("rainbow", "#d92b2b", 0.20),
}
RAINBOW = "#d92b2b;#e67e22;#d9b82b;#0e7a3d;#0057b8;#7a3db8;#d92b2b"
RAINBOW_LIST = RAINBOW.split(";")[:-1]


def _rgba(hex_colour):
    h = hex_colour.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 0xFF)


# COLR v0 palette: every word colour plus the rainbow steps, so
# the static fallback is coloured exactly like the animation's
# base fills (rainbow letters take successive rainbow colours).
PALETTE_HEX = []
for _kind, _fill, _step in WORDS.values():
    if _fill not in PALETTE_HEX:
        PALETTE_HEX.append(_fill)
for _fill in RAINBOW_LIST:
    if _fill not in PALETTE_HEX:
        PALETTE_HEX.append(_fill)
PALETTE = [_rgba(c) for c in PALETTE_HEX]


def twin_colour(word, i):
    if word == "rainbow":
        return PALETTE_HEX.index(RAINBOW_LIST[i % len(RAINBOW_LIST)])
    return PALETTE_HEX.index(WORDS[word][1])


def svg_doc(glyph_id, path_d, advance, kind, fill, phase):
    """One OT-SVG document: id=glyph<id>, y-down, baseline y=0."""
    cx = advance // 2
    begin = f'begin="-{phase:.2f}s" repeatCount="indefinite"'
    if kind == "bob":
        anim = (f'<animateTransform attributeName="transform" type="translate" '
                f'values="0 0;0 -70;0 0" dur="1.2s" {begin}/>')
        inner = f'<path d="{path_d}" fill="{fill}"/>'
        body = f"<g>{anim}{inner}</g>"
    elif kind == "bounce":
        anim = (f'<animateTransform attributeName="transform" type="translate" '
                f'values="0 0;0 -115;0 0;0 -45;0 0" '
                f'keyTimes="0;0.35;0.6;0.8;1" dur="0.9s" {begin}/>')
        body = f'<g>{anim}<path d="{path_d}" fill="{fill}"/></g>'
    elif kind == "rock":
        anim = (f'<animateTransform attributeName="transform" type="rotate" '
                f'values="-14 {cx} -320;14 {cx} -320;-14 {cx} -320" '
                f'dur="1.6s" {begin}/>')
        body = f'<g>{anim}<path d="{path_d}" fill="{fill}"/></g>'
    elif kind == "pulse":
        # scale about the letter centre: translate out, scale, path back
        anim = (f'<animateTransform attributeName="transform" type="scale" '
                f'values="1;1.22;1" dur="1s" {begin}/>')
        body = (f'<g transform="translate({cx} -320)"><g>{anim}'
                f'<path transform="translate({-cx} 320)" '
                f'd="{path_d}" fill="{fill}"/></g></g>')
    elif kind == "rainbow":
        anim = (f'<animateTransform attributeName="transform" type="translate" '
                f'values="0 0;0 -45;0 0" dur="1.4s" {begin}/>')
        fill_anim = (f'<animate attributeName="fill" values="{RAINBOW}" '
                     f'dur="2.4s" {begin}/>')
        body = f'<g>{anim}<path d="{path_d}" fill="{fill}">{fill_anim}</path></g>'
    else:  # pragma: no cover
        raise ValueError(kind)
    return (f'<svg xmlns="http://www.w3.org/2000/svg">'
            f'<g id="glyph{glyph_id}">{body}</g></svg>')


def outline_path(f, glyph_name):
    """Glyph outline as SVG path data in y-down glyph space."""
    glyphset = f.getGlyphSet()
    pen = SVGPathPen(glyphset)
    glyphset[glyph_name].draw(
        TransformPen(pen, Transform(1, 0, 0, -1, 0, 0)))
    d = pen.getCommands()
    # round coordinates to 1 decimal to keep the table small
    return re.sub(r"-?\d+\.\d+",
                  lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."),
                  d)


def build_animated_svg(base_path, out_path, family, fallback=False):
    f = load(base_path)
    twins = {}  # (word, index) -> twin glyph name
    for word in WORDS:
        for i, ch in enumerate(word):
            g = glyph_for(f, ch)
            name = f"{g}.{word}{i}"
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            twins[(word, i)] = name

    # calt: exact standalone word -> animated twins
    letter_glyphs = [glyph_for(f, c) for c in LETTERS + "0123456789"]
    fea = f"@animLetters = [{' '.join(letter_glyphs)}];\n"
    for word in WORDS:
        fea += f"lookup To{word.capitalize()} {{\n"
        for i, ch in enumerate(word):
            fea += f"  sub {glyph_for(f, ch)} by {twins[(word, i)]};\n"
        fea += f"}} To{word.capitalize()};\n"
    fea += "feature calt {\n  lookup AnimWords {\n"
    for word in sorted(WORDS, key=len, reverse=True):
        glyphs = [glyph_for(f, c) for c in word]
        seq = " ".join(glyphs)
        fea += f"    ignore sub @animLetters {glyphs[0]}' " + " ".join(glyphs[1:]) + ";\n"
        fea += f"    ignore sub {glyphs[0]}' " + " ".join(glyphs[1:]) + " @animLetters;\n"
        marked = " ".join(f"{g}' lookup To{word.capitalize()}"
                          for g in glyphs)
        fea += f"    sub {marked};\n"
    fea += "  } AnimWords;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)

    # COLR v0 layers on every twin, in both files: coloured
    # static rendering wherever the SVG table is ignored
    # (Chrome) or paints nothing (iOS). Layer glyph is the twin
    # itself, drawn at the origin, so no offset issues.
    set_colr(f, {name: [(name, twin_colour(word, i))]
                 for (word, i), name in twins.items()}, PALETTE)

    if fallback:
        # No SVG table at all: iOS WebKit routes OT-SVG glyphs
        # to a path that paints nothing, so the file served
        # there must not contain one.
        print(f"animated-svg fallback: {len(twins)} COLR v0 "
              f"twins, no SVG table")
        rename(f, family)
        f.save(out_path)
        return out_path

    # SVG table: one document per twin glyph, sorted by glyph ID
    order = f.getGlyphOrder()
    docs = []
    for (word, i), name in twins.items():
        gid = order.index(name)
        kind, fill, step = WORDS[word]
        ch = word[i]
        d = outline_path(f, glyph_for(f, ch))
        adv = f["hmtx"][name][0]
        docs.append(SVGDocument(svg_doc(gid, d, adv, kind, fill, i * step),
                                gid, gid, False))
    docs.sort(key=lambda doc: doc.startGlyphID)
    svg = newTable("SVG ")
    svg.version = 0
    svg.docList = docs
    f["SVG "] = svg
    print(f"animated-svg: {len(docs)} SVG documents, "
          f"{sum(len(d.data) for d in docs)} bytes of SVG")

    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "wave spin pulse",
    "bounce rainbow",
    "waving spins stay plain",
]


def make_proof(font_path, proof_path):
    """Static frame: letters tinted/offset as mid-animation, plus the
    plain fallback line. PIL cannot render OT-SVG, so the frame is
    composited from glyph masks following the same motion specs."""
    import math
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1280, 440), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 34), "SmartOT AnimatedSVG — animated glyphs "
              "(static frame)", font=title, fill=(110, 110, 110))
    size = 92
    font = ImageFont.truetype(font_path, size)
    rainbow = [(217, 43, 43), (230, 126, 34), (217, 184, 43),
               (14, 122, 61), (0, 87, 184), (122, 61, 184)]
    fills = {"wave": (0, 87, 184), "spin": (122, 61, 184),
             "pulse": (217, 43, 43), "bounce": (14, 122, 61)}
    rows = [(["wave", "spin", "pulse"], 175),
            (["bounce", "rainbow"], 305)]
    for words, baseline in rows:
        x = 48
        for word in words:
            for i, ch in enumerate(word):
                adv = font.getlength(ch)
                mask = Image.new("L", (int(adv) + 60, size + 90), 0)
                ImageDraw.Draw(mask).text((30, size + 20), ch, font=font,
                                          fill=255, anchor="ls")
                colour = (rainbow[i % len(rainbow)] if word == "rainbow"
                          else fills[word])
                dy = angle = 0
                scale = 1.0
                if word == "wave":
                    dy = -14 * (0.5 + 0.5 * math.sin(i * 1.1))
                elif word == "bounce":
                    dy = -22 * abs(math.sin(i * 0.9))
                elif word == "rainbow":
                    dy = -9 * (0.5 + 0.5 * math.sin(i * 1.0))
                elif word == "spin":
                    angle = 11 * math.sin(i * 1.3)
                elif word == "pulse":
                    scale = 1 + 0.16 * (0.5 + 0.5 * math.sin(i * 1.2))
                if scale != 1.0:
                    mask = mask.resize(
                        (int(mask.width * scale), int(mask.height * scale)),
                        Image.LANCZOS)
                if angle:
                    mask = mask.rotate(angle, resample=Image.BILINEAR,
                                       center=(30 + adv / 2, size - 12))
                layer = Image.new("RGB", mask.size, colour)
                img.paste(layer, (int(x - 30 - (mask.width - adv - 60) / 2),
                                  int(baseline - (size + 20) + dy
                                      - (mask.height - size - 90) / 2)),
                          mask)
                x += adv
            x += font.getlength(" ")
    draw.text((48, 392), LINES[2], font=ImageFont.truetype(font_path, 40),
              fill=(27, 27, 47), anchor="ls")
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT AnimatedSVG")
    ap.add_argument("--base", default=os.path.join(
        _here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=os.path.join(
        _here, "SmartOT-AnimatedSVG.ttf"))
    ap.add_argument("--family", default="SmartOT AnimatedSVG")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print(build_animated_svg(args.base, args.out, args.family))
    # COLRv0-only twin file for iOS/Chrome (see docstring);
    # src/build_all.py converts it to WOFF2 alongside the main.
    fallback_out = args.out.replace(".ttf", "-fallback.ttf")
    print(build_animated_svg(args.base, fallback_out, args.family,
                             fallback=True))
    if args.proof:
        print(make_proof(args.out, os.path.join(_here, "proof.png")))
