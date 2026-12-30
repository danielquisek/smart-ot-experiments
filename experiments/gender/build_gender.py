#!/usr/bin/env python3
"""SmartOT 44 determiners and articles coloured by a fixed gender cue across nine European languages.

Type listed German, Spanish, French, Italian, Czech, Dutch, Portuguese, Slovak or Swedish determiner forms: masculine blue, feminine red and neuter green. Whole-token matching supports lowercase, title and uppercase forms, including accented letters.

Limits: 44 listed form spellings only. Language is not detected, and articles can be ambiguous by language, gender, case and number. Colours are fixed cues, not grammatical analysis; Dutch de remains excluded.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                              set_colr, rename, letters_of, fea_class, word_guard)

BLUE = (0x00, 0x57, 0xB8, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
ARTICLES = {}
for _w in "der den dem des ein einen einem eines".split():
    ARTICLES[_w] = "masc"
for _w in "die einer eine".split():
    ARTICLES[_w] = "fem"
ARTICLES["das"] = "neut"
for _w in "el los un le les il lo gli ten".split():   # ES/FR/IT/CZ masc
    ARTICLES[_w] = "masc"
for _w in "la las una une ta".split():                # ES/FR/IT/CZ fem
    ARTICLES[_w] = "fem"
for _w in "to het".split():                           # CZ/NL neut
    ARTICLES[_w] = "neut"
# Additional determiner forms in Portuguese, Slovak and Swedish.
# Shared spellings retain the existing deterministic colour.
for _w in "os um uns tento onen".split():
    ARTICLES.setdefault(_w, "masc")
for _w in "as uma umas tá táto oná".split():
    ARTICLES.setdefault(_w, "fem")
for _w in "toto ono detta ett det".split():
    ARTICLES.setdefault(_w, "neut")
PALETTE_INDEX = {"masc": 0, "fem": 1, "neut": 2}


def forms(word):
    return [word, word.capitalize(), word.upper()]


def build_gender(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    letters = letters_of(f)
    digits = [glyph_for(f, c) for c in "0123456789"]
    bar_y, bar_t = -int(0.09 * upm), max(20, int(0.035 * upm))
    layers = {}
    # coloured underlined twins per gender for a-zA-Z
    colour_letters = sorted({glyph_for(f,c) for w in ARTICLES for form in forms(w) for c in form})
    for g in colour_letters:
        adv, lsb = f["hmtx"][g]
        bar = f"{g}.genderbar"
        rect_glyph(f, bar, lsb, bar_y,
                   adv - lsb if adv - lsb > lsb else adv, bar_y + bar_t, adv)
        for suffix, idx in PALETTE_INDEX.items():
            composite(f, f"{g}.{suffix}", [(g, 0, 0), (bar, 0, 0)], adv)
            layers[f"{g}.{suffix}"] = [(g, idx), (bar, idx)]

    fea=fea_class("guard",word_guard(f))
    for suffix in PALETTE_INDEX:
        fea+=f"lookup To{suffix.capitalize()} {{\n"+"".join(f"sub {g} by {g}.{suffix};\n" for g in colour_letters)+f"}} To{suffix.capitalize()};\n"
    fea+="lookup GenderWords useExtension {\n"
    for word,suffix in sorted(ARTICLES.items(),key=lambda entry:-len(entry[0])):
        for form in dict.fromkeys(forms(word)):
            gs=[glyph_for(f,c) for c in form]
            marked=" ".join(g+"'" for g in gs)
            lk="To"+suffix.capitalize()
            fea+=f"ignore sub @guard {marked}, {marked} @guard;\n"
            fea+="sub "+" ".join(g+"' lookup "+lk for g in gs)+";\n"
    fea+="} GenderWords; feature calt { lookup GenderWords; } calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE, RED, GREEN])
    rename(f, family)
    f.save(out_path)
    print(out_path, len(ARTICLES), "articles")
    return out_path


LINES = [
    "Der Mann und die Frau sehen das Kind.",
    "El hombre y la mujer, le chat",
    "et la maison, ten pes a ta kočka.",
    "Il cane, lo zaino, gli amici, het huis.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Gender")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Gender.ttf"))
    ap.add_argument("--family", default="SmartOT Gender")
    args = ap.parse_args()
    print(build_gender(args.base, args.out, args.family))
