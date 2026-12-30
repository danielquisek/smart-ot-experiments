#!/usr/bin/env python3
"""SmartOT Rhyme: rhyme-capable word endings coloured orange
when word-final (calt + COLR). Text layer untouched.

Endings (orthographic, lower/upper case): EN ight, ay, eep, oon, all,
ake, ine, ow, air, ore; CZ final a', y', i', ou, em.

How: two named lookups in application order. Lookup 1 (protect)
rewrites an ending that is followed by a letter/digit to an ink .safe
twin, so it cannot colour mid-word (nightly, days, mlyn). Lookup 2
(colour) then colours every remaining ending, whether followed by
space/punctuation or at end of string (OpenType has no end-of-string
match, hence the protect-first staging).

Limits, honestly: a font cannot compare lines, so it cannot know
whether two words actually rhyme with each other; it only highlights
endings that commonly rhyme. It is spelling-based, not sound-based:
low/cow and pine/machine highlight identically, love/move-style
rhymes are missed, and plurals/possessives that add a letter after
the ending (days, nights) do not highlight. An ending that is the
whole word (all, air, ow) highlights too.
"""
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (load, cmap, glyph_for, composite, set_colr,
                              rename, fea_class)

HERE = os.path.dirname(os.path.abspath(__file__))
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
ENDINGS = ["ight", "ay", "eep", "oon", "all", "ake", "ine", "ow",
           "air", "ore", "á", "ý", "í", "ou", "em"]
BOUNDARY_CHARS = " \u00a0.,!?;:)]}\"'’”»…-–/"


def build_rhyme(base_path, out_path, family):
    f = load(base_path)
    # twins for every letter that occurs in an ending (both cases)
    chars = sorted({c for e in ENDINGS for c in e}
                   | {c.upper() for e in ENDINGS for c in e})
    glyph_of = {}
    layers = {}
    for ch in chars:
        g = glyph_for(f, ch)
        assert g, ch
        glyph_of[ch] = g
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.safe", [(g, 0, 0)], adv)      # ink, no COLR
        composite(f, f"{g}.rhyme", [(g, 0, 0)], adv)
        layers[f"{g}.rhyme"] = [(g, 0)]

    def cls(prefix, ch):
        return f"{prefix}{ord(ch):04X}"

    fea = ""
    for ch in sorted({c for e in ENDINGS for c in e}):
        lo, up = glyph_of[ch], glyph_of[ch.upper()]
        # marked position: originals only
        fea += fea_class(cls("M", ch), [lo, up])
        # protect context: originals or already-protected
        fea += fea_class(cls("P", ch), [lo, up, f"{lo}.safe", f"{up}.safe"])
        # colour context: originals or already-coloured (never .safe)
        fea += fea_class(cls("C", ch),
                         [lo, up, f"{lo}.rhyme", f"{up}.rhyme"])
    letters = []
    for cp, g in sorted(cmap(f).items()):
        if unicodedata.category(chr(cp)).startswith("L") \
                and g not in letters:
            letters.append(g)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    fea += fea_class("nonBoundary", letters + digits)
    boundary = []
    for ch in BOUNDARY_CHARS:
        g = glyph_for(f, ch)
        if g and g not in boundary:
            boundary.append(g)
    fea += fea_class("boundary", boundary)

    fea += "lookup toSafe {\n" + "".join(
        f"  sub {glyph_of[ch]} by {glyph_of[ch]}.safe;\n" for ch in chars) \
        + "} toSafe;\n"
    fea += "lookup toRhyme {\n" + "".join(
        f"  sub {glyph_of[ch]} by {glyph_of[ch]}.rhyme;\n" for ch in chars) \
        + "} toRhyme;\n"

    endings = sorted(ENDINGS, key=len, reverse=True)
    # stage 1: protect non-final endings (followed by a letter/digit)
    fea += "lookup protectNonFinal {\n"
    for e in endings:
        for i, ch in enumerate(e):
            back = " ".join(f"@{cls('P', c)}" for c in e[:i])
            look = " ".join(f"@{cls('P', c)}" for c in e[i + 1:])
            fea += (f"  sub {back} @{cls('M', ch)}' lookup toSafe "
                    f"{look} @nonBoundary;\n").replace("  ", " ")
    fea += "} protectNonFinal;\n"
    # stage 2: colour remaining endings (boundary lookahead, then
    # no-lookahead for end of string; protected ones cannot match)
    fea += "lookup colourRhyme {\n"
    for with_boundary in (True, False):
        for e in endings:
            for i, ch in enumerate(e):
                back = " ".join(f"@{cls('C', c)}" for c in e[:i])
                look = " ".join(f"@{cls('C', c)}" for c in e[i + 1:])
                tail = " @boundary" if with_boundary else ""
                fea += (f"  sub {back} @{cls('M', ch)}' lookup toRhyme "
                        f"{look}{tail};\n").replace("  ", " ")
    fea += "} colourRhyme;\n"
    fea += ("feature calt {\n"
            "  lookup protectNonFinal;\n"
            "  lookup colourRhyme;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [ORANGE])
    rename(f, family)
    f.save(out_path)
    return out_path


def glyphs(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "night light bright, day way stay",
    "sleep deep, moon soon, ball tall",
    "cake lake, pine line, low snow",
    "fair hair, more shore, cow now",
    "krásná, tichý, mluví, jdou, srdcem",
    "nightly days: no rhyme inside",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Rhyme")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Rhyme.ttf"))
    ap.add_argument("--family", default="SmartOT Rhyme")
    args = ap.parse_args()
    print(build_rhyme(args.base, args.out, args.family))
