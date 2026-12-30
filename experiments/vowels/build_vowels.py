#!/usr/bin/env python3
"""SmartOT Vowels: Montessori vowel/consonant colouring (calt + COLR).

Vowels render blue, consonants stay ink. Pan-Latin vowel set (both
cases, 80 letters): a e i o u, the Czech á é í ó ú ů ý ě, plus
ä ö ü, à â ã å, æ œ, è ê ë, ì î ï, ò ô õ ø, ù û, ÿ, ą ę, ő ű and
dotless ı / dotted İ. Plain y/Y is a consonant (ink); ý/Ý/ÿ/Ÿ are
vowels (blue). Static calt single substitutions
to blue twins, so it works identically while typing or on finished text.
Consonants are the untouched base glyphs, so they follow the text
colour (ink by default). Text layer untouched.

Limits: only the 80 listed vowels colour; vowel letters outside the
list (macron/breve/tilde forms such as ā, ă, ẽ, or Vietnamese stacked
diacritics) stay ink, and the colouring is by letter, not sound, so
the u in "quick" or the e in "the" colours even where it is barely
sounded. Plain y/Y counts as a consonant.
"""
import os

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename

HERE = os.path.dirname(_os.path.abspath(__file__))
BLUE = (0x00, 0x57, 0xB8, 0xFF)
VOWEL_CHARS = ("aeiouáéíóúůýě"          # plain + Czech
               "äöüàâãåæœèêëìîïòôõøùûÿąęőűı"   # pan-Latin additions
               "AEIOUÁÉÍÓÚŮÝĚ"
               "ÄÖÜÀÂÃÅÆŒÈÊËÌÎÏÒÔÕØÙÛŸĄĘŐŰİ")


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
    "Schön, niña, façade, Łódź",
    "Máma má mísu a táta pije čaj.",
    "ä ö ü à æ œ è ë ì ï ò ø ù ÿ ą ę ő ű ı",
    "Ä Ö Ü À Æ Œ È Ë Ì Ï Ò Ø Ù Ÿ Ą Ę Ő Ű İ",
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
