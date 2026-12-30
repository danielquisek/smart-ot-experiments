#!/usr/bin/env python3
"""SmartOT Homophones: easily confused English words are coloured by
confusion set, with a short meaning hint above each (calt + COLR).
Text untouched.

  their/there/they're  blue      your/you're   purple
  its/it's             teal      to/too/two    orange
  then/than            green     affect/effect red
  loose/lose           magenta   advice/advise brown

18 forms, lowercase and Capitalised, straight (') and curly (')
apostrophes. A hint appears once a word boundary (space/punctuation)
follows the word. Boundary-safe via a protect stage (a letter/digit
preceded by a letter/digit/apostrophe becomes an identical .safe
twin, so only a genuine word-initial letter stays plain): "their"
inside "theirs", "to" inside "tomato" and "loose" inside "loosely"
never trigger, and neither do inflections.

Limits: fixed list only (no there/their variants like theirs/there's,
no weather/whether, principal/principle ...); ALL-CAPS forms do not
trigger; the hint is a memory hook, not a definition -- affect is
usually the verb and effect usually the noun, but both can be the
other part of speech; the font cannot tell whether the word typed is
actually the right one, it only labels what was typed.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, letters_of, fea_class

SCALE = 0.34
# (colour, [(word, hint), ...]) -- one colour per confusion set
SETS = [
    ((0x00, 0x57, 0xB8, 0xFF), [("their", "possessive"), ("there", "place"),
                                ("they're", "they are")]),
    ((0x6D, 0x28, 0xA8, 0xFF), [("your", "possessive"), ("you're", "you are")]),
    ((0x00, 0x7A, 0x7A, 0xFF), [("its", "possessive"), ("it's", "it is")]),
    ((0xD9, 0x6C, 0x00, 0xFF), [("to", "toward"), ("too", "also"),
                                ("two", "number 2")]),
    ((0x0E, 0x7A, 0x3D, 0xFF), [("then", "time"), ("than", "compare")]),
    ((0xD9, 0x2B, 0x2B, 0xFF), [("affect", "verb"), ("effect", "noun")]),
    ((0xB8, 0x00, 0x6E, 0xFF), [("loose", "not tight"), ("lose", "misplace")]),
    ((0x8A, 0x5A, 0x00, 0xFF), [("advice", "noun"), ("advise", "verb")]),
]
PALETTE = [colour for colour, _ in SETS]


def scaled_twin(f, gname):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    # decompose first: a composite glyph (i, colon, periodcentered)
    # drawn through TransformPen keeps unscaled components
    rec = DecomposingRecordingPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(rec)
    rec.replay(TransformPen(pen, (SCALE, 0, 0, SCALE, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * SCALE))
    return name


def forms(word):
    """Lowercase + Capitalised, straight and curly apostrophe."""
    out = []
    for form in (word, word.capitalize()):
        out.append(form)
        if "'" in form:
            out.append(form.replace("'", "’"))
    return out


def build_homophones(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    # quoteright/quotedblright sit in letters_of (via U+02BC/U+02DD);
    # they must stay plain or curly-apostrophe/boundary forms break
    quotes = {glyph_for(f, c) for c in "’”"}
    letters = [g for g in letters_of(f) if g not in quotes]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    apos = [glyph_for(f, c) for c in "'’"]
    for g in letters + digits:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])

    layers = {}
    # coloured twins for every letter + apostrophe, per set colour
    twin = {}
    colourable = [glyph_for(f, c) for c in
                  "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'’"]
    for idx in range(len(SETS)):
        for g in colourable:
            name = f"{g}.hp{idx}"
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            layers[name] = [(g, idx)]
            twin[(g, idx)] = name

    variants = {}   # form -> (annotated first-letter glyph, set index)
    counter = 0
    for idx, (_, words) in enumerate(SETS):
        for word, hint in words:
            for form in forms(word):
                first = glyph_for(f, form[0])
                name = f"{first}.hpnote{counter}"
                counter += 1
                word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in form)
                hint_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * SCALE)
                             for ch in hint)
                x = (word_w - hint_w) // 2
                y = int(0.77 * upm)
                comps = [(first, 0, 0)]
                baked = []
                for ch in hint:
                    g = glyph_for(f, ch)
                    small = scaled_twin(f, g)
                    comps.append((small, x, y))
                    lname = f"{small}.at{name}_{len(baked)}"
                    composite(f, lname, [(small, x, y)], 0)
                    baked.append((lname, idx))
                    x += int(f["hmtx"][g][0] * SCALE)
                composite(f, name, comps, f["hmtx"][first][0])
                layers[name] = [(first, idx)] + baked
                variants[form] = (name, idx)

    def seq(form):
        """Glyph sequence after the protect stage."""
        out, prev = [], False
        for ch in form:
            g = glyph_for(f, ch)
            out.append(f"{g}.safe" if prev and ch.isalnum() else g)
            prev = ch.isalnum() or ch in "'’"
        return out

    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"-–/”"]
    boundary = [b for b in boundary if b]
    fea = fea_class("letters", letters)
    fea += fea_class("safeLetters", [f"{g}.safe" for g in letters])
    fea += fea_class("digits", digits)
    fea += fea_class("safeDigits", [f"{g}.safe" for g in digits])
    fea += fea_class("apos", apos)
    fea += fea_class("bnd", boundary)
    fea += "lookup protect {\n" + "".join(
        f"  sub [@letters @safeLetters @digits @safeDigits @apos] {g}' by {g}.safe;\n"
        for g in letters + digits) + "} protect;\n"
    # one nested colour lookup per set: plain/.safe/apostrophe -> twin
    for idx in range(len(SETS)):
        fea += f"lookup toSet{idx} {{\n"
        for g in colourable:
            fea += f"  sub {g} by {twin[(g, idx)]};\n"
            if g not in apos:
                fea += f"  sub {g}.safe by {twin[(g, idx)]};\n"
        fea += f"}} toSet{idx};\n"
    # stage A: first letter -> annotated twin; stage B: colour the rest
    # (a rule cannot mix an explicit "by" with nested lookups, hence two)
    fea += "lookup annotate {\n"
    for form in sorted(variants, key=len, reverse=True):
        name, idx = variants[form]
        s = seq(form)
        fea += f"  sub {s[0]}' {' '.join(s[1:])} @bnd by {name};\n"
    fea += "} annotate;\n"
    fea += "lookup colourRest {\n"
    for form in sorted(variants, key=len, reverse=True):
        name, idx = variants[form]
        s = seq(form)
        rest = " ".join(f"{g}' lookup toSet{idx}" for g in s[1:])
        fea += f"  sub {name} {rest} @bnd;\n"
    fea += "} colourRest;\n"
    fea += ("feature calt {\n  lookup protect;\n  lookup annotate;\n"
            "  lookup colourRest;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, len(variants), "forms")
    return out_path


LINES = ["Their house is over there; they're home.",
         "Your bag — you're sure it's its strap?",
         "Two tickets to Prague, too.",
         "First this, then that — bigger than before.",
         "Advice: advise loose screws, don't lose them.",
         "The effect can affect its colour."]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Homophones")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Homophones.ttf"))
    ap.add_argument("--family", default="SmartOT Homophones")
    args = ap.parse_args()
    print(build_homophones(args.base, args.out, args.family))
