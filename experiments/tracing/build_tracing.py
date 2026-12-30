#!/usr/bin/env python3
"""SmartOT Tracing: letter-formation tracing (calt + COLR).
Text layer untouched: copy/paste keeps the letters.

Lowercase a-z render as a light-grey letter with a row of ink dots
along a hand-defined centreline-ish stroke path (polyline points in
em space, x-height 519, ascender 731) and a larger green start dot at
the entry point. Uppercase A-Z and Czech diacritic letters render as
light-grey twins with a green start dot only (no dotted path).

Approximation, honestly: the dotted paths are simplified print
letter skeletons drawn by eye against the base font metrics, not a
true skeletonisation and not a handwriting model. Double-storey a/g
are simplified (a = bowl + stem, g = upper bowl + stem + lower loop),
stroke order follows common print teaching (stem first for b/h/k/l,
bowl first for d/q, bar first for e) but schools differ, and the
i/j tittle is a single ink dot. Diacritic letters get the base
letter's start dot, which for d'/t' sits on the stem, not the caron.
Digits and punctuation stay ink.
"""
import math
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import (load, glyph_for, add_glyph, composite,
                              set_colr, rename)

HERE = os.path.dirname(os.path.abspath(__file__))
GREY = (0xC3, 0xC9, 0xD4, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
DOT_R = 28
START_R = 48
SPACING = 82


def arc(cx, cy, rx, ry, a0, a1, step=18):
    """Ellipse arc points, angles in degrees (y up), a0 -> a1."""
    n = max(2, int(abs(a1 - a0) / step) + 1)
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


# Stroke paths per lowercase letter: list of strokes, each a polyline
# of (x, y) em points. Baseline centre ~28, x-height centre ~492,
# ascender centre ~698, descender centre ~-158.
BOWL_B = [(97, 460)] + arc(305, 260, 215, 232, 120, -120) + [(97, 60)]
BOWL_D = [(455, 465)] + arc(262, 260, 195, 232, 60, 300) + [(455, 55)]
PATHS = {
    "a": [[(400, 465)] + arc(232, 258, 168, 234, 50, 310) + [(405, 95)],
          [(418, 492), (418, 55), (448, 28)]],
    "b": [[(97, 698), (97, 28)], BOWL_B],
    "c": [arc(265, 260, 200, 234, 55, 305)],
    "d": [BOWL_D, [(489, 698), (489, 28)]],
    "e": [[(75, 298), (458, 298)],
          arc(268, 258, 202, 234, 40, 310)],
    "f": [[(252, 688), (185, 705), (152, 640), (152, 28)],
          [(35, 435), (288, 435)]],
    "g": [[(425, 460)] + arc(252, 352, 188, 143, 50, 310) + [(425, 245)],
          [(440, 492), (440, -60), (380, -148), (252, -170),
           (112, -145), (64, -70), (150, -5), (300, 5), (425, -25)]],
    "h": [[(97, 698), (97, 28)],
          [(97, 300), (97, 430), (180, 492), (330, 492), (430, 430),
           (462, 300), (462, 28)]],
    "i": [[(97, 492), (97, 28)], [(97, 665)]],
    "j": [[(112, 492), (112, -70), (85, -145), (25, -162)],
          [(112, 665)]],
    "k": [[(97, 698), (97, 28)],
          [(460, 492), (145, 250)],
          [(200, 320), (465, 28)]],
    "l": [[(97, 698), (97, 28)]],
    "m": [[(97, 492), (97, 28)],
          [(97, 320), (97, 435), (190, 492), (350, 492), (440, 435),
           (440, 28)],
          [(440, 320), (440, 435), (535, 492), (700, 492), (790, 435),
           (790, 28)]],
    "n": [[(97, 492), (97, 28)],
          [(97, 300), (97, 430), (180, 492), (330, 492), (430, 430),
           (462, 300), (462, 28)]],
    "o": [arc(284, 260, 218, 234, 90, 450)],
    "p": [[(97, 492), (97, -158)], BOWL_B],
    "q": [BOWL_D, [(489, 492), (489, -158)]],
    "r": [[(97, 492), (97, 28)],
          [(97, 300), (100, 440), (175, 492), (265, 470), (295, 390),
           (285, 330)]],
    "s": [[(355, 445), (270, 495), (145, 485), (70, 400), (85, 305),
           (200, 250), (330, 205), (385, 120), (325, 40), (185, 25),
           (70, 75)]],
    "t": [[(160, 610), (160, 90), (200, 35), (278, 30)],
          [(35, 435), (292, 435)]],
    "u": [[(92, 492), (92, 160), (140, 55), (270, 28), (395, 55),
           (462, 160), (462, 492)],
          [(462, 492), (462, 28)]],
    "v": [[(45, 492), (237, 28), (430, 492)]],
    "w": [[(45, 492), (185, 28), (370, 492), (555, 28), (695, 492)]],
    "x": [[(35, 492), (405, 28)], [(405, 492), (35, 28)]],
    "y": [[(45, 492), (240, 170), (430, 492)],
          [(240, 170), (215, -60), (160, -150), (70, -168)]],
    "z": [[(55, 492), (405, 492), (70, 28), (410, 28)]],
}

# Entry point for capitals (grey twin + green start dot only).
UPPER_START = {
    "A": (328, 705), "B": (102, 690), "C": (590, 560), "D": (102, 690),
    "E": (102, 690), "F": (102, 690), "G": (590, 560), "H": (102, 690),
    "I": (113, 690), "J": (422, 690), "K": (102, 690), "L": (102, 690),
    "M": (102, 690), "N": (102, 690), "O": (384, 692), "P": (102, 690),
    "Q": (384, 692), "R": (102, 690), "S": (440, 590), "T": (45, 690),
    "U": (97, 690), "V": (40, 690), "W": (45, 690), "X": (30, 690),
    "Y": (45, 690), "Z": (45, 690),
}
CZECH_DIACRITICS = "áčďéěíňóřšťúůýž"


def sample_stroke(points):
    """Dot centres along a polyline, SPACING apart, ends included."""
    if len(points) == 1:
        return [points[0]]
    dots = [points[0]]
    carry = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        d = SPACING - carry
        while d < seg:
            t = d / seg
            dots.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            d += SPACING
        carry = (carry + seg) % SPACING
    if math.hypot(points[-1][0] - dots[-1][0],
                  points[-1][1] - dots[-1][1]) > 40:
        dots.append(points[-1])
    return dots


def dots_glyph(f, name, centres, radius, advance):
    pen = TTGlyphPen(None)
    for cx, cy in centres:
        pts = [(cx + radius * math.cos(2 * math.pi * i / 16),
                cy + radius * math.sin(2 * math.pi * i / 16))
               for i in range(16)]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    # lsb must equal glyph xMin or the outline shifts on save
    lsb = int(round(min(cx for cx, _ in centres) - radius))
    return add_glyph(f, name, pen.glyph(), advance, lsb=lsb)


def build_tracing(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    rules = []

    def add_twin(ch, start, strokes=None):
        g = glyph_for(f, ch)
        assert g, ch
        adv = f["hmtx"][g][0]
        components = [(g, 0, 0)]
        layer_list = [(g, 0)]
        if strokes:
            centres = []
            for s in strokes:
                for c in sample_stroke(s):
                    # drop near-duplicates where strokes overlap (u stem)
                    if all(math.hypot(c[0] - d[0], c[1] - d[1]) >= 38
                           for d in centres):
                        centres.append(c)
            dots = dots_glyph(f, f"{g}.dots", centres, DOT_R, adv)
            components.append((dots, 0, 0))
            layer_list.append((dots, 1))
        start_glyph = dots_glyph(f, f"{g}.start", [start], START_R, adv)
        components.append((start_glyph, 0, 0))
        layer_list.append((start_glyph, 2))
        twin = f"{g}.trace"
        composite(f, twin, components, adv)
        layers[twin] = layer_list
        rules.append(f"  sub {g} by {twin};\n")

    for ch, strokes in PATHS.items():
        add_twin(ch, strokes[0][0], strokes)
    for ch, start in UPPER_START.items():
        add_twin(ch, start)
    for ch in CZECH_DIACRITICS + CZECH_DIACRITICS.upper():
        if not glyph_for(f, ch):
            continue
        base = unicodedata.normalize("NFD", ch)[0]
        if base in PATHS:
            start = PATHS[base][0][0]
        else:
            start = UPPER_START[base]
        add_twin(ch, start)

    fea = "feature calt {\n  lookup tracing {\n" + "".join(rules) \
        + "  } tracing;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREY, INK, GREEN])
    rename(f, family)
    f.save(out_path)
    return out_path


def glyphs(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "abcdefghijklm",
    "nopqrstuvwxyz",
    "ABCDEFGHIJKLM",
    "NOPQRSTUVWXYZ",
    "mama, táta, babička",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Tracing")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Tracing.ttf"))
    ap.add_argument("--family", default="SmartOT Tracing")
    args = ap.parse_args()
    print(build_tracing(args.base, args.out, args.family))
