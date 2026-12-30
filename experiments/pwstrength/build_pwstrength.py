#!/usr/bin/env python3
"""SmartOT PWStrength: password character classes coloured in-font.

lowercase = ink, UPPERCASE = blue, digits = green, symbols = orange.
Red overrides: same character 3+ times in a row, and the common sequences
123 / abc / qwerty / heslo / password / admin (lower, Capitalised, UPPER).
COLR twins for printable ASCII + Czech letters; text layer untouched."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

INK = (0x1B, 0x1B, 0x2F, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
PALETTE = [INK, BLUE, GREEN, ORANGE, RED]  # 0..4

CZECH_LOWER = "áčďéěíňóřšťúůýž"
CZECH_UPPER = "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
SEQUENCES = ["123", "abc", "qwerty", "heslo", "password", "admin"]


def class_index(ch):
    if ch.islower():
        return 0
    if ch.isupper():
        return 1
    if ch.isdigit():
        return 2
    return 3  # symbol


def build_pwstrength(base_path, out_path, family):
    f = load(base_path)
    chars = [chr(c) for c in range(33, 127)] + list(CZECH_LOWER + CZECH_UPPER)
    glyphs = {}   # char -> base glyph name
    layers = {}
    for ch in chars:
        g = glyph_for(f, ch)
        if not g or ch in glyphs:
            continue
        glyphs[ch] = g
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.pw", [(g, 0, 0)], adv)
        layers[f"{g}.pw"] = [(g, class_index(ch))]
        composite(f, f"{g}.bad", [(g, 0, 0)], adv)
        layers[f"{g}.bad"] = [(g, 4)]

    fea = ""
    # red override lookup (base -> .bad) and class lookup (base -> .pw)
    fea += "lookup toBad {\n" + "".join(
        f"  sub {g} by {g}.bad;\n" for g in glyphs.values()) + "} toBad;\n"

    def marked(seq):
        return " ".join(f"{glyphs[c]}' lookup toBad" for c in seq)

    # common sequences, longest first so e.g. password wins over any sub-run
    variants = []
    for seq in SEQUENCES:
        for v in {seq, seq.upper(), seq.capitalize()}:
            if all(c in glyphs for c in v):
                variants.append(v)
    variants.sort(key=len, reverse=True)
    fea += "lookup badSeq {\n" + "".join(
        f"  sub {marked(v)};\n" for v in variants) + "} badSeq;\n"

    # same char 3+ in a row: triple rule + propagation past a .bad twin
    # (a run of any length; keeps the lookup small enough for GSUB)
    fea += "lookup badRepeat {\n"
    for ch, g in glyphs.items():
        fea += f"  sub {g}' lookup toBad {g}' lookup toBad {g}' lookup toBad;\n"
        fea += f"  sub {g}.bad {g}' lookup toBad;\n"
    fea += "} badRepeat;\n"

    # defined last: GSUB applies feature lookups in definition order,
    # so the red overrides above must be defined before the class pass
    fea += "lookup toClass {\n" + "".join(
        f"  sub {g} by {g}.pw;\n" for g in glyphs.values()) + "} toClass;\n"
    fea += ("feature calt {\n"
            "  lookup badSeq;\n"
            "  lookup badRepeat;\n"
            "  lookup toClass;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["heslo123", "Tr0ub4dor&3", "aaaBBB111!!!", "KorrectHorse9!",
           "KxQz 409 !@#&  admin2026"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT PWStrength")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-PWStrength.ttf"))
    ap.add_argument("--family", default="SmartOT PWStrength")
    args = ap.parse_args()
    print(build_pwstrength(args.base, args.out, args.family))
