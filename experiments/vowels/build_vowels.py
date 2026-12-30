#!/usr/bin/env python3
"""SmartOT Vowels: Montessori vowel/consonant colouring (calt + COLR).

Vowels render blue, consonants stay ink. Vowel set (both cases):
a e i o u and the Czech diacritic vowels á é í ó ú ů ý ě. Plain y/Y is a
consonant (ink); ý/Ý is a vowel (blue). Static calt single substitutions
to blue twins, so it works identically while typing or on finished text.
Consonants are the untouched base glyphs, so they follow the text
colour (ink by default). Text layer untouched.

Limits: only the listed vowels colour; other Latin vowels (ä, ö, ü, à,
æ, œ ...) stay ink, and the colouring is by letter, not sound, so the
u in "quick" or the e in "the" colours even where it is barely sounded.
"""
import os

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename

HERE = os.path.dirname(_os.path.abspath(__file__))
BLUE = (0x00, 0x57, 0xB8, 0xFF)
VOWEL_CHARS = "aeiouáéíóúůýěAEIOUÁÉÍÓÚŮÝĚ"


def build_vowels(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    fea = "feature calt {\n"
    for ch in VOWEL_CHARS:
        g = glyph_for(f, ch)
        assert g, ch
        twin = f"{g}.blue"
        composite(f, twin, [(g, 0, 0)], f["hmtx"][g][0])
        layers[twin] = [(g, 0)]
        fea += f"  sub {g} by {twin};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


def glyphs(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "Máma má mísu a táta pije čaj.",
    "The quick brown fox jumps over.",
    "Á É Í Ó Ú Ů Ý Ě   á é í ó ú ů ý ě",
    "y a Y souhlásky, ý a Ý samohlásky.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Vowels")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Vowels.ttf"))
    ap.add_argument("--family", default="SmartOT Vowels")
    args = ap.parse_args()
    print(build_vowels(args.base, args.out, args.family))
