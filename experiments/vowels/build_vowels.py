#!/usr/bin/env python3
"""SmartOT 609 supported orthographic vowel glyphs turn blue, including extended Latin, Greek and modern Cyrillic letter families.

Type supported Latin, Greek or Cyrillic text. Vowel letters turn blue; consonants stay in ink. Precomposed accented Latin vowels are classified from their Unicode base letter, including Vietnamese tones, macrons and breves. Greek and Cyrillic vowels use explicit base-letter sets.

Limits: Orthographic classification only; plain Latin y stays ink while the original selected accented-y forms stay coloured. Cyrillic й and ў remain consonants. Other scripts, IPA and context-dependent vocalic consonants are not analysed.
"""
import os

import unicodedata
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename, cmap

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
    # Extend from the actual cmap rather than a fixed accent list.
    # This is orthographic classification, not a sound or language detector.
    seen=set()
    for cp,g in sorted(cmap(f).items()):
        ch=chr(cp); name=unicodedata.name(ch,"")
        base=unicodedata.normalize("NFD",ch)[0].lower()
        latin=("LATIN" in name and unicodedata.category(ch).startswith("L")
               and base in "aeiouæœøı")
        greek=("GREEK" in name and unicodedata.category(ch).startswith("L")
               and base in "αεηιουω")
        cyrillic=("CYRILLIC" in name and unicodedata.category(ch).startswith("L")
                  and base in "аеёиоуыэюяєіїәөүұӕ" and ch.lower() not in "йў")
        if not (ch in VOWEL_CHARS or latin or greek or cyrillic) or g in seen:continue
        seen.add(g)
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
