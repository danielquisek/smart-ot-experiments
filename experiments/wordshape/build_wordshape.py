#!/usr/bin/env python3
"""SmartOT WordShape: word-shape colouring for early readers
(calt + COLR). Ascender letters (b d f h k l t) and all capitals are
blue, descenders (g j p q y) are orange, x-height letters stay ink.
Diacritic variants follow their base letter (d' blue, y' orange,
c' ink, capitals blue). Text layer untouched: copy/paste keeps text.

Limits: colour is per letter, not per word, so it shows the shape
pattern rather than checking it; i stays ink (its dot is above
x-height but it is not in the ascender set), f/t are blue although
they are shorter than full ascenders, and digits/punctuation stay ink.
"""
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, cmap, composite, set_colr, rename

HERE = os.path.dirname(os.path.abspath(__file__))
INK = (0x1B, 0x1B, 0x2F, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
ASCENDERS = set("bdfhklt")
DESCENDERS = set("gjpqy")
SPECIAL_BASE = {"æ": "a", "œ": "o", "ø": "o", "đ": "d", "ł": "l",
                "ß": "s", "þ": "t", "ð": "d", "ı": "i", "ŋ": "n",
                "ħ": "h", "ŧ": "t"}


def colour_of(ch):
    """0=blue, 1=orange, None=ink."""
    if unicodedata.category(ch) in ("Lu", "Lt"):
        return 0
    base = unicodedata.normalize("NFD", ch)[0].lower()
    base = SPECIAL_BASE.get(base, base)
    if base in ASCENDERS:
        return 0
    if base in DESCENDERS:
        return 1
    return None


def build_wordshape(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    rules = []
    seen = set()
    for cp, g in sorted(cmap(f).items()):
        ch = chr(cp)
        if not unicodedata.category(ch).startswith("L") or g in seen:
            continue
        seen.add(g)
        colour = colour_of(ch)
        if colour is None:
            continue
        suffix = "blue" if colour == 0 else "orange"
        twin = f"{g}.{suffix}"
        composite(f, twin, [(g, 0, 0)], f["hmtx"][g][0])
        layers[twin] = [(g, colour)]
        rules.append(f"  sub {g} by {twin};\n")
    fea = "feature calt {\n  lookup wordShape {\n" + "".join(rules) \
        + "  } wordShape;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE, ORANGE])
    rename(f, family)
    f.save(out_path)
    return out_path


def glyphs(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "The quick brown fox jumps",
    "over the lazy dog. Babička",
    "peče buchty, děda spí pod lípou.",
    "Příliš žluťoučký kůň úpěl",
    "ďábelské ódy. Gypsy puppy!",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT WordShape")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-WordShape.ttf"))
    ap.add_argument("--family", default="SmartOT WordShape")
    args = ap.parse_args()
    print(build_wordshape(args.base, args.out, args.family))
