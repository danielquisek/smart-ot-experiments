#!/usr/bin/env python3
"""SmartOT Variables: formula variables keep consistent colours.

x blue, y green, z purple, a orange, b teal, c red, π magenta, Ω brown,
α dark gold, β sky blue, γ olive, θ rose, λ indigo. (The base cmap
has the full Greek block, so α β γ θ λ colour like any other variable;
existing colours keep their palette indices.)

How: stage 1 (Protect) marks a variable letter glued to another letter
as .safe, so words stay ink (max, box, cat, jazz, xy, αβ). Latin
variables check non-Greek neighbours, Greek variables check Greek
neighbours (Greek block + Greek Extended), so πx and αx still count
as a formula, while α glued to a non-variable Greek letter (αδ) is
protected like a word. Stage 2 (Colour) colours an unprotected
variable only with a formula neighbour: an operator, bracket, digit
or = glued or one space away on either side (2α colours like 2x), a
glued , ; or ^ on the right, or another variable one space away
(x y, α β). Stages are separate named lookups, applied in order.

Limits (approximation): spaces alone are not formula context, so the
standalone Czech/English word "a" stays ink — but "a + b" colours, and
"x - ray" colours x (hyphen reads as minus). Glued implicit
multiplication xy / αβ is indistinguishable from a word and stays
ink; write x·y, x×y or x y. Only the 13 listed variables colour:
uppercase X/Y/Z/A/B/C and other Greek letters (δ, ε, μ, σ, φ, ω…)
are not coloured. Text layer untouched.
"""
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, fea_class

# char -> palette index (existing indices unchanged, Greek appended)
VARS = {"x": 0, "y": 1, "z": 2, "a": 3, "b": 4, "c": 5, "π": 6, "Ω": 7,
        "α": 8, "β": 9, "γ": 10, "θ": 11, "λ": 12}
PALETTE = [(0x00, 0x57, 0xB8, 0xFF),   # x blue
           (0x0E, 0x7A, 0x3D, 0xFF),   # y green
           (0x7B, 0x2C, 0xBF, 0xFF),   # z purple
           (0xE8, 0x8A, 0x00, 0xFF),   # a orange
           (0x00, 0x8A, 0x8A, 0xFF),   # b teal
           (0xD9, 0x2B, 0x2B, 0xFF),   # c red
           (0xC2, 0x18, 0x8B, 0xFF),   # π magenta
           (0x8A, 0x5A, 0x2B, 0xFF),   # Ω brown
           (0xB5, 0x89, 0x00, 0xFF),   # α dark gold
           (0x00, 0x96, 0xC7, 0xFF),   # β sky blue
           (0x5F, 0x8D, 0x00, 0xFF),   # γ olive
           (0xD6, 0x33, 0x6C, 0xFF),   # θ rose
           (0x5A, 0x4F, 0xCF, 0xFF)]   # λ indigo
GREEK = "αβγθλπΩ"


def build_variables(base_path, out_path, family):
    f = load(base_path)
    cm = f.getBestCmap()
    var_glyphs = {ch: glyph_for(f, ch) for ch in VARS}
    assert all(var_glyphs.values()), var_glyphs
    layers = {}
    for ch, g in var_glyphs.items():
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.var", [(g, 0, 0)], adv)
        composite(f, f"{g}.safe", [(g, 0, 0)], adv)
        layers[f"{g}.var"] = [(g, VARS[ch])]

    # Greek neighbours = Greek block + Greek Extended, so a Greek
    # variable glued to any Greek letter (αδ, not just αβ) is
    # protected; everything else counts as a Latin-side neighbour
    latin_letters, greek_letters = [], []
    for cp, gname in sorted(cm.items()):
        if not unicodedata.category(chr(cp)).startswith("L"):
            continue
        if 0x0370 <= cp <= 0x03FF or 0x1F00 <= cp <= 0x1FFF:
            if gname not in greek_letters:
                greek_letters.append(gname)
        elif gname not in latin_letters:
            latin_letters.append(gname)
    latin_vars = [var_glyphs[c] for c in VARS if c not in GREEK]
    greek_vars = [var_glyphs[c] for c in GREEK]
    # protected twins count as letters for the next position in Protect
    latin_letters_p = latin_letters + [f"{g}.safe" for g in latin_vars]
    greek_letters_p = greek_letters + [f"{g}.safe" for g in greek_vars]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    space, nbsp = glyph_for(f, " "), glyph_for(f, "\u00a0")
    spaces = [g for g in (space, nbsp) if g]
    ops = [glyph_for(f, c) for c in "+-*/×÷=< >≤≥≠≈^%()[]{}|·±−√".replace(" ", "")]
    ops = [g for g in ops if g]
    left_ctx = ops + digits + [glyph_for(f, c) for c in ",;:"]
    right_glued = ops + digits + [glyph_for(f, c) for c in ",;"]
    right_spaced = ops  # x + / x = / x ) ; not "x ," or "x 2"

    fea = fea_class("latinLetters", latin_letters_p)
    fea += fea_class("greekLetters", greek_letters_p)
    fea += fea_class("latinVar", latin_vars)
    fea += fea_class("greekVar", greek_vars)
    fea += fea_class("var", latin_vars + greek_vars)
    fea += fea_class("varAny", latin_vars + greek_vars
                     + [f"{g}.var" for g in var_glyphs.values()])
    fea += fea_class("leftCtx", left_ctx)
    fea += fea_class("rightGlued", right_glued)
    fea += fea_class("rightSpaced", right_spaced)
    fea += fea_class("spaces", spaces)
    fea += ("lookup toSafe {\n"
            + "".join(f"  sub {g} by {g}.safe;\n" for g in var_glyphs.values())
            + "} toSafe;\n")
    fea += ("lookup toVar {\n"
            + "".join(f"  sub {g} by {g}.var;\n" for g in var_glyphs.values())
            + "} toVar;\n")
    fea += ("lookup Protect {\n"
            "  sub @latinLetters @latinVar' lookup toSafe;\n"
            "  sub @latinVar' lookup toSafe @latinLetters;\n"
            "  sub @greekLetters @greekVar' lookup toSafe;\n"
            "  sub @greekVar' lookup toSafe @greekLetters;\n"
            "} Protect;\n")
    fea += "lookup Colour {\n"
    fea += "  sub @leftCtx @var' lookup toVar;\n"
    fea += "  sub @leftCtx @spaces @var' lookup toVar;\n"
    fea += "  sub @var' lookup toVar @rightGlued;\n"
    fea += "  sub @var' lookup toVar @spaces @rightSpaced;\n"
    fea += "  sub @var' lookup toVar @spaces @varAny;\n"
    fea += "  sub @varAny @spaces @var' lookup toVar;\n"
    # glued Greek+Latin (πx, αx): same-script pairs were protected
    fea += "  sub @var' lookup toVar @varAny;\n"
    fea += "  sub @varAny @var' lookup toVar;\n"
    fea += "} Colour;\n"
    fea += "feature calt {\n  lookup Protect;\n  lookup Colour;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["x + y = z;  a + b = c",
           "2x + 3y = 10,  x = 4",
           "f(x) = a·x + b,  c^2 = a^2 + b^2",
           "π ≈ 3,14;  2π,  R = 5 Ω",
           "α + β = γ;  θ = 2λ,  π, Ω",
           "max box cat a jazz — slova zůstávají černá"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Variables")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Variables.ttf"))
    ap.add_argument("--family", default="SmartOT Variables")
    args = ap.parse_args()
    print(build_variables(args.base, args.out, args.family))
