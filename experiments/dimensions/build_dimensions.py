#!/usr/bin/env python3
"""SmartOT Dimensions: number+unit coloured by physical dimension.

Length mm/cm/m/km blue, mass g/kg/t orange, time s/min/h green,
temperature °C/°F red, volume ml/l (also L, ℓ) purple. Czech spacing
"5 kg" and glued "5kg" both work, as do decimal comma/dot, a leading
minus and thousands spaces ("1 000 kg", numbers up to 6 digits).
Same colour = same dimension, so "5 kg + 3 m" visibly mismatches
while "5 kg + 3 g" and "2 m + 30 cm" match.

How (separate named lookups, applied in order):
1. Protect — a unit that is really the start of a word is marked .safe
   ("5 meters", "5 minut", "5 gramů", "5 kgx" stay ink), and digits
   glued to a preceding letter are protected (identifiers like a5kg).
   Ambiguity is handled by sequence-aware rules: m is protected before
   a letter unless it starts mm/ml/min with a boundary after it.
2. Units — longest unit first (min/mm/cm/km/kg/ml/°C/°F before
   m/g/t/s/h/l), requiring a digit before it (glued or one space).
   This is what keeps "5 min" green (time) and "5 m" blue (length),
   and "5 ml" purple vs "5 m" blue. l is the letter, 1 the digit:
   only a letter l after a number colours, "5 1" does nothing.
3. Numbers — the number before a coloured unit takes its colour via
   lookahead templates to the unit twin.

Limits: bare units without a number stay ink ("kg" alone); compound
units colour only the first part ("10 km/h": km blue, h ink); plain
"5 C" is not temperature (degree sign required); "5 t" always reads
as tonnes and "5 s" as seconds after a number; a number glued to a
preceding letter (a5 kg) is treated as an identifier and left ink.
Text layer untouched.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, fea_class

PALETTE = [(0x00, 0x57, 0xB8, 0xFF),   # length blue
           (0xE8, 0x8A, 0x00, 0xFF),   # mass orange
           (0x0E, 0x7A, 0x3D, 0xFF),   # time green
           (0xD9, 0x2B, 0x2B, 0xFF),   # temperature red
           (0x7B, 0x2C, 0xBF, 0xFF)]   # volume purple
# (unit, dimension) longest first within the Units lookup
UNITS = [("min", 2), ("mm", 0), ("cm", 0), ("km", 0), ("kg", 1),
         ("ml", 4), ("°C", 3), ("°F", 3),
         ("m", 0), ("g", 1), ("t", 1), ("s", 2), ("h", 2),
         ("l", 4), ("L", 4), ("ℓ", 4)]


def build_dimensions(base_path, out_path, family):
    f = load(base_path)
    cm = f.getBestCmap()
    digits = [glyph_for(f, str(d)) for d in range(10)]
    space, nbsp = glyph_for(f, " "), glyph_for(f, "\u00a0")
    spaces = [g for g in (space, nbsp) if g]
    seps = [glyph_for(f, c) for c in ",."]
    signs = [g for g in (glyph_for(f, "-"), glyph_for(f, "−")) if g]
    letters = []
    for cp, gname in sorted(cm.items()):
        if unicodedata.category(chr(cp)).startswith("L") and gname not in letters:
            letters.append(gname)

    unit_seqs = [(seq, dim, [glyph_for(f, c) for c in seq])
                 for seq, dim in UNITS]
    assert all(all(gs) for _, _, gs in unit_seqs), unit_seqs
    layers = {}
    # unit twins per dimension + protect twins for unit-initial glyphs
    unit_glyphs_by_dim = {d: [] for d in range(5)}
    for seq, dim, gs in unit_seqs:
        for g in gs:
            if g not in unit_glyphs_by_dim[dim]:
                unit_glyphs_by_dim[dim].append(g)
            name = f"{g}.u{dim}"
            if name not in layers:
                composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
                layers[name] = [(g, dim)]
    initials = []
    for seq, dim, gs in unit_seqs:
        if gs[0] not in initials:
            initials.append(gs[0])
    for g in initials:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    # number twins per dimension + digit protect twins
    # spaces included so thousands templates mark one contiguous run
    num_sources = digits + seps + signs + spaces
    for g in num_sources:
        for d in range(5):
            name = f"{g}.n{d}"
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            layers[name] = [(g, d)]
    for g in digits:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])

    def letters_except(chars):
        drop = {glyph_for(f, c) for c in chars}
        return [g for g in letters if g not in drop]

    fea = fea_class("digits", digits)
    fea += fea_class("letters", letters)
    fea += fea_class("spaces", spaces)
    fea += fea_class("seps", seps)
    fea += fea_class("safeDigits", [f"{g}.safe" for g in digits])
    fea += fea_class("lettersNoMLI", letters_except("mli"))
    fea += fea_class("lettersNoN", letters_except("n"))
    for d in range(5):
        firsts = []
        for seq, dim, gs in unit_seqs:
            if dim == d and f"{gs[0]}.u{d}" not in firsts:
                firsts.append(f"{gs[0]}.u{d}")
        fea += fea_class(f"unitFirst{d}", firsts)
    fea += ("lookup toSafe {\n"
            + "".join(f"  sub {g} by {g}.safe;\n" for g in initials)
            + "} toSafe;\n")
    fea += ("lookup toDigitSafe {\n"
            + "".join(f"  sub {g} by {g}.safe;\n" for g in digits)
            + "} toDigitSafe;\n")
    for d in range(5):
        fea += (f"lookup toU{d} {{\n"
                + "".join(f"  sub {g} by {g}.u{d};\n"
                          for g in unit_glyphs_by_dim[d])
                + f"}} toU{d};\n")
        fea += (f"lookup toN{d} {{\n"
                + "".join(f"  sub {g} by {g}.n{d};\n" for g in num_sources)
                + f"}} toN{d};\n")

    # ---- stage 1: protect word-starts and identifier digits
    m, i_g, n_g = glyph_for(f, "m"), glyph_for(f, "i"), glyph_for(f, "n")
    fea += "lookup Protect {\n"
    for seq, dim, gs in unit_seqs:
        if len(gs) > 1:  # valid unit glued to more letters = a word
            rest = " ".join(gs[1:])
            fea += f"  sub {gs[0]}' lookup toSafe {rest} @letters;\n"
    # single-letter units before a letter = a word, except m starting
    # mm/ml/min (handled above / by the mi rule below)
    fea += f"  sub {m}' lookup toSafe @lettersNoMLI;\n"
    fea += f"  sub {m}' lookup toSafe {i_g} @lettersNoN;\n"
    for ch in "gtshlL":
        g = glyph_for(f, ch)
        fea += f"  sub {g}' lookup toSafe @letters;\n"
    # unit glued to a digit is not a unit (5 m2, 5 kg2)
    for seq, dim, gs in unit_seqs:
        rest = " ".join(gs[1:])
        fea += f"  sub {gs[0]}' lookup toSafe {rest} @digits;\n".replace("  ", " ")
    # digit runs longer than the 6-digit templates: inert from digit 7,
    # and Numbers ignores below stop the tail colouring on its own
    fea += "  sub " + " ".join(["@digits"] * 6) + " @digits' lookup toDigitSafe;\n"
    fea += "  sub @letters @digits' lookup toDigitSafe;\n"
    fea += "  sub @safeDigits @digits' lookup toDigitSafe;\n"
    fea += "  sub @safeDigits @seps @digits' lookup toDigitSafe;\n"
    fea += "} Protect;\n"

    # ---- stage 2: colour units (longest first), digit before required
    fea += "lookup Units {\n"
    for seq, dim, gs in unit_seqs:
        marked = " ".join(f"{g}' lookup toU{dim}" for g in gs)
        fea += f"  sub @digits @spaces {marked};\n"
        fea += f"  sub @digits {marked};\n"
    fea += "} Units;\n"

    # ---- stage 3: colour the number by lookahead to the unit twin
    # templates: D digit, S separator, G sign, _ thousands space
    templates = []
    for nd in range(6, 0, -1):
        templates.append("D" * nd)
    for intd in range(3, 0, -1):
        for fracd in range(2, 0, -1):
            templates.append("D" * intd + "S" + "D" * fracd)
    templates += ["DD_DDD", "D_DDD"]
    templates += ["G" + t for t in list(templates) if "_" not in t]
    templates.sort(key=len, reverse=True)
    slot = {"D": "@digits", "S": "@seps",
            "G": "[" + " ".join(signs) + "]", "_": "@spaces"}
    fea += "lookup Numbers {\n"
    for d in range(5):
        for t in templates:
            marked = " ".join(f"{slot[c]}' lookup toN{d}" for c in t)
            plain = " ".join(f"{slot[c]}'" for c in t)
            fea += f"  ignore sub @digits {plain} @spaces @unitFirst{d};\n"
            fea += f"  ignore sub @digits {plain} @unitFirst{d};\n"
        for t in templates:
            marked = " ".join(f"{slot[c]}' lookup toN{d}" for c in t)
            fea += f"  sub {marked} @spaces @unitFirst{d};\n"
            fea += f"  sub {marked} @unitFirst{d};\n"
    fea += "} Numbers;\n"
    fea += ("feature calt {\n  lookup Protect;\n  lookup Units;\n"
            "  lookup Numbers;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["2 m + 30 cm = 2,3 m; 5 km, 250 mm",
           "5 kg + 3 g; 2 t, 500 g, 5kg",
           "90 min + 30 s; 2 h, 45s, 5 min ≠ 5 m",
           "36,6 °C, -5 °C, 72 °F; 500 ml + 1,5 l",
           "5 kg + 3 m  ← chyba: kg ≠ m",
           "5 meters, 5 minut, 5 gramů — nejednotky"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Dimensions")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Dimensions.ttf"))
    ap.add_argument("--family", default="SmartOT Dimensions")
    args = ap.parse_args()
    print(build_dimensions(args.base, args.out, args.family))
