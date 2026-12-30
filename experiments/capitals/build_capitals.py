#!/usr/bin/env python3
"""SmartOT Capitals: sentence-capitalisation checker (calt + COLR).

Three flags, all live while typing, text layer untouched:
  * a lowercase letter after a sentence end (. ! ? + space) renders
    orange with a small crown dot above it -- the sentence should have
    started with a capital;
  * a sentence-ending . ! ? renders green;
  * a capital letter after lowercase + space (mid-sentence) renders
    pale red -- it probably should not be capitalised there.

How: three separate named lookups in application order.
  1. flagLower:  letter/closing-punct [. ! ?] space lowercase' ->
                 lowercase.flag (digit + . is an ordinal, "1. místo",
                 so it does not flag; digit + ! ? does)
  2. greenEnd:   letter/closing-punct [. ! ?]' -> .green, digit
                 [! ?]' -> .green, and digit .' with a space + capital
                 after it (so "3.5" decimals and "1. místo" ordinals
                 stay ink, "400. Další" still greens)
  3. flagUpper:  lowercase space capital' -> capital.pale
     (backtrack includes .flag twins, so ". a B" flags both a and B;
     "a. B" is safe because the glyph before the space is period.green,
     not a lowercase letter)
Lowercase/uppercase sets are all Latin letters (cp < 0x180), so Czech
diacritics are covered. The crown dot is a per-letter dot glyph placed
above the letter's own top (higher over ascenders and diacritics).

Limits / false positives (by design, it only sees spelling):
  * Proper nouns mid-sentence flag pale red even when correct:
    "Šel do Prahy a Daniel zůstal doma." flags P and D. Same for the
    English pronoun "I", acronyms after a lowercase word, and quoted
    sentence starts.
  * Abbreviations look like sentence ends: "např. toto" flags t orange
    and greens the full stop; "e.g. this" likewise.
  * The very first letter of the text run is not checked (no sentence
    end before it), and neither is a lowercase after an opening quote
    or bracket following the full stop (". „ano" -- the quote breaks
    the . + space pattern). Only a single space / NBSP is recognised
    between the full stop and the next letter.
  * A sentence ending in a number followed by a lowercase start
    ("Stálo 400. další den") is not flagged and its stop stays ink:
    spelling alone cannot tell it from the ordinal "1. místo", and
    ordinals win. Ellipsis sentence ends ("... další") are likewise
    not flagged.
"""
import math
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import (load, cmap, glyph_for, add_glyph, composite,
                              set_colr, rename, fea_class)

HERE = os.path.dirname(os.path.abspath(__file__))
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
PALE_RED = (0xE5, 0x73, 0x73, 0xFF)
PALETTE = [ORANGE, GREEN, PALE_RED]


def dot_glyph(f, name, cx, cy, r, advance):
    pen = TTGlyphPen(None)
    pts = [(cx + r * math.cos(2 * math.pi * i / 24),
            cy + r * math.sin(2 * math.pi * i / 24)) for i in range(24)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), advance, lsb=int(cx - r))


def build_capitals(base_path, out_path, family):
    f = load(base_path)
    cm = cmap(f)
    lower = []
    upper = []
    for cp, g in sorted(cm.items()):
        if cp >= 0x180:
            continue
        cat = unicodedata.category(chr(cp))
        if cat == "Ll" and g not in lower:
            lower.append(g)
        elif cat == "Lu" and g not in upper:
            upper.append(g)
    space = glyph_for(f, " ")
    nbsp = glyph_for(f, "\u00a0")
    spaces = [g for g in (space, nbsp) if g]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    ends = [glyph_for(f, c) for c in ".!?"]
    assert all(ends) and space

    layers = {}
    # orange crown-dot twins for lowercase letters
    for g in lower:
        adv = f["hmtx"][g][0]
        gl = f["glyf"][g]
        gl.recalcBounds(f["glyf"])
        cy = min(880, max(640, gl.yMax + 95))
        dot = f"{g}.flagdot"
        dot_glyph(f, dot, adv / 2, cy, 46, adv)
        composite(f, f"{g}.flag", [(g, 0, 0), (dot, 0, 0)], adv)
        layers[f"{g}.flag"] = [(g, 0), (dot, 0)]
    # pale-red twins for capitals
    for g in upper:
        composite(f, f"{g}.pale", [(g, 0, 0)], f["hmtx"][g][0])
        layers[f"{g}.pale"] = [(g, 2)]
    # green twins for sentence-ending punctuation
    for g in ends:
        composite(f, f"{g}.green", [(g, 0, 0)], f["hmtx"][g][0])
        layers[f"{g}.green"] = [(g, 1)]

    fea = fea_class("lower", lower)
    fea += fea_class("lowerFlag", [f"{g}.flag" for g in lower])
    fea += fea_class("upper", upper)
    fea += fea_class("spaces", spaces)
    fea += fea_class("digits", digits)
    fea += fea_class("ends", ends)
    fea += fea_class("letters", lower + upper)
    bang = [glyph_for(f, c) for c in "!?"]
    fea += fea_class("bang", bang)
    closing = [glyph_for(f, c) for c in ")]}" + '"' + "”’»'"]
    fea += fea_class("endPre", lower + upper
                     + [f"{g}.flag" for g in lower]
                     + [g for g in closing if g])
    # simple substitution lookups used by the contextual stages
    fea += "lookup toFlag {\n" + "".join(
        f"  sub {g} by {g}.flag;\n" for g in lower) + "} toFlag;\n"
    fea += "lookup toGreen {\n" + "".join(
        f"  sub {g} by {g}.green;\n" for g in ends) + "} toGreen;\n"
    fea += "lookup toPale {\n" + "".join(
        f"  sub {g} by {g}.pale;\n" for g in upper) + "} toPale;\n"

    # stage 1: lowercase after . ! ? + space -> orange crown dot
    # stage 2: sentence-ending . ! ? -> green (after a letter, or after
    #          a digit when a new sentence follows; decimals stay ink)
    # stage 3: capital after lowercase + space -> pale red
    fea += (
        "lookup flagLower {\n"
        "  sub @endPre @ends @spaces @lower' lookup toFlag;\n"
        "  sub @digits @bang @spaces @lower' lookup toFlag;\n"
        "} flagLower;\n"
        "lookup greenEnd {\n"
        "  sub @endPre @ends' lookup toGreen;\n"
        "  sub @digits @bang' lookup toGreen;\n"
        f"  sub @digits {ends[0]}' lookup toGreen @spaces @upper;\n"
        "} greenEnd;\n"
        "lookup flagUpper {\n"
        "  sub @lower @spaces @upper' lookup toPale;\n"
        "  sub @lowerFlag @spaces @upper' lookup toPale;\n"
        "} flagUpper;\n"
        "feature calt {\n"
        "  lookup flagLower;\n"
        "  lookup greenEnd;\n"
        "  lookup flagUpper;\n"
        "} calt;\n"
    )
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


def glyphs(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "šel domů. pak spal! opravdu? ano.",
    "Správně velká písmena. Další věta je v pořádku.",
    "Šel do Prahy a Daniel zůstal doma.",
    "the cat sat. then it ran! why? because.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Capitals")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Capitals.ttf"))
    ap.add_argument("--family", default="SmartOT Capitals")
    args = ap.parse_args()
    print(build_capitals(args.base, args.out, args.family))
