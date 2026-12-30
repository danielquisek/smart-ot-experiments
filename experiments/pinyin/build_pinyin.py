#!/usr/bin/env python3
"""SmartOT Pinyin: Mandarin tone-marked vowels coloured by tone
(static calt single substitutions to COLR twins). Text untouched.

  tone 1 (a macron)  blue      tone 2 (a acute)  green
  tone 3 (a caron)   orange    tone 4 (a grave)  red
  neutral (unmarked a e i o u u-umlaut)  grey

All 24 tone-marked vowels (a e i o u u-umlaut x 4 tones), lowercase
and uppercase, plus the unmarked vowels as neutral grey. Verified
against the base cmap: every one of these glyphs is present in
SmartOT-Base (Inter), including the u-umlaut tone series
(U+01D5-U+01DC) -- nothing is missing, so no glyph is synthesised.

Limits: precomposed characters only -- a vowel typed as base letter +
combining macron/acute/caron/grave may or may not colour depending on
whether the shaper normalises to precomposed forms; colouring is by
letter, not by syllable, so unmarked vowels in ordinary English or
Czech text also go grey (that is the neutral-tone colour), and a
tone-marked vowel in e.g. Czech (a-acute, e-caron) colours as if it
were pinyin tone 2/3. No tone numbers (ma1) and no hanzi support.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

# tone 1, 2, 3, 4, neutral
COLOURS = [(0x00, 0x57, 0xB8, 0xFF), (0x0E, 0x7A, 0x3D, 0xFF),
           (0xD9, 0x6C, 0x00, 0xFF), (0xD9, 0x2B, 0x2B, 0xFF),
           (0x8A, 0x8A, 0x8A, 0xFF)]
TONES = [
    "āēīōūǖĀĒĪŌŪǕ",   # tone 1, macron
    "áéíóúǘÁÉÍÓÚǗ",   # tone 2, acute
    "ǎěǐǒǔǚǍĚǏǑǓǙ",   # tone 3, caron
    "àèìòùǜÀÈÌÒÙǛ",   # tone 4, grave
    "aeiouüAEIOUÜ",    # neutral, unmarked
]


def build_pinyin(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    fea = "feature calt {\n"
    missing = []
    for tone, chars in enumerate(TONES):
        for ch in chars:
            g = glyph_for(f, ch)
            if g is None:
                missing.append(ch)
                continue
            twin = f"{g}.tone{tone + 1}" if tone < 4 else f"{g}.neutral"
            composite(f, twin, [(g, 0, 0)], f["hmtx"][g][0])
            layers[twin] = [(g, tone)]
            fea += f"  sub {g} by {twin};\n"
    fea += "} calt;\n"
    if missing:
        print("MISSING from base cmap:", "".join(missing))
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, COLOURS)
    rename(f, family)
    f.save(out_path)
    print(out_path, len(layers), "coloured vowels, missing:", missing or "none")
    return out_path


LINES = ["mā má mǎ mà ma",
         "Nǐ hǎo! Wǒ xué Hànyǔ.",
         "Zhōngguó, Běijīng, xièxie.",
         "ǖ ǘ ǚ ǜ ü   Ā Á Ǎ À"]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Pinyin")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Pinyin.ttf"))
    ap.add_argument("--family", default="SmartOT Pinyin")
    args = ap.parse_args()
    print(build_pinyin(args.base, args.out, args.family))
