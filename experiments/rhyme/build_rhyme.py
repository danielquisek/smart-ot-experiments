#!/usr/bin/env python3
"""SmartOT 39 common spelling-based word endings highlighted orange.

Type night, light, day, rain or sound: 39 orthographic suffixes highlight, using longest ending first. A contextual right boundary guard prevents non-final endings from colouring, including when a shorter listed ending occurs inside a longer one.

Limits: Spelling not sound; the font neither compares lines nor decides actual rhymes. Inflections, irregular spelling and unlisted suffixes stay plain.
"""
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (load, cmap, glyph_for, composite, set_colr,
                              rename, fea_class, word_guard)

HERE = os.path.dirname(os.path.abspath(__file__))
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
ENDINGS = ["ight", "ay", "eep", "oon", "all", "ake", "ine", "ow",
           "air", "ore", "á", "ý", "í", "ou", "em",
           # Additional orthographic endings, not phonetic equivalence.
           "ain", "eam", "eal", "eat", "ell", "end", "ice", "ick", "ill",
           "ink", "ing", "ip", "ock", "old", "ome", "ook", "op", "ound",
           "out", "own", "ust", "uck", "ance", "ost"]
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
    fea+=fea_class("nonBoundary",word_guard(f))
    fea+="lookup toRhyme {\n"+"".join(
        f"sub {glyph_of[ch]} by {glyph_of[ch]}.rhyme;\n" for ch in chars)+"} toRhyme;\n"
    # Check every complete ending atomically, longest first, with an explicit
    # right token guard. A non-final short spelling (ou in ound) cannot
    # hide a valid longer ending.
    fea+="lookup RhymeEnding useExtension {\n"
    for ending in sorted(ENDINGS,key=len,reverse=True):
        marked=" ".join(f"@{cls('M',c)}'" for c in ending)
        fea+=f"ignore sub {marked} @nonBoundary;\n"
        fea+="sub "+" ".join(f"@{cls('M',c)}' lookup toRhyme" for c in ending)+";\n"
    fea+="} RhymeEnding; feature calt { lookup RhymeEnding; } calt;\n"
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
