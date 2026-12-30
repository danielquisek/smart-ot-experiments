#!/usr/bin/env python3
"""SmartOT 74 supported tone-bearing or neutral Mandarin Pinyin letters coloured by tone, including syllabic n/m and ê forms.

Type mā má mǎ mà or syllabic ń ḿ ň ǹ. Precomposed tone letters turn blue, green, orange or red for tones 1–4; ordinary vowels including ê are neutral grey. Circumflex-vowel forms ế/ề are supported.

Limits: Precomposed supported tone letters only. This is not language detection or syllable parsing: Czech á and ě also count as tones. Unmarked m/n remain consonants, and combining-only marks may not compose.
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
    "áéíóúǘÁÉÍÓÚǗńŃḿḾếẾ",   # tone 2, acute
    "ǎěǐǒǔǚǍĚǏǑǓǙňŇ",   # tone 3, caron
    "àèìòùǜÀÈÌÒÙǛǹǸềỀ",   # tone 4, grave
    "aeiouüAEIOUÜêÊ",    # neutral, unmarked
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
