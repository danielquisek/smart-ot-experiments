#!/usr/bin/env python3
"""SmartOT Phonics: grapheme teams coloured as units (calt + COLR).

Digraph teams are coloured as one unit, rotating blue -> orange -> green
through the text; everything else stays ink. Teams:
  EN consonant: sh ch th wh ph ck ng qu
  EN vowel:     ee ea oo ai ay oa
  CZ:           ch, dz-caron (dž), diphthongs ou au eu
  DE:           ei ie äu (eu already above, shared with CZ)
  ES:           ll rr
23 teams in total; no trigraphs (sch, eau, ... do not colour).
Case variants: lower, Sentence-start (Sh, Ch, Dž, Ou ...) and ALL CAPS.
Silent e (word-final e/E after a consonant, with a space/punctuation
boundary after it) renders pale lavender-grey and does not advance the
colour rotation. Text layer untouched: copy/paste keeps the words.

How: stage 1 pre-marks every carrier glyph (Latin letters, digits, space,
common punctuation) as .s0. Stage 2 is one left-to-right contextual lookup
whose rules are ordered team-first: second-of-team, then team-start
(colour = next in rotation after the state encoded in the previous
glyph's suffix .s0-.s3 / .t1-.t3 / .p0-.p3), then silent-e, then plain
state inheritance through ink letters. So matching is greedy
left-to-right ("ooa" = oo + a, "school" = s + ch + oo + l) and the
rotation carries across spaces and punctuation.

Limits: teams are matched by spelling, not pronunciation, so they also
fire across morpheme boundaries (mishap, hothouse, uphill) and in words
where the letters are not one sound (chaos, choir, bread vs bead both
colour ea; the German/Spanish teams likewise fire in English hello,
field and eight). Silent-e needs a following space/punctuation glyph, so an
e at the very end of the text run is not paled yet (it pales as soon as
the next character is typed); it also pales short words like "the"/"be".
A glyph outside the carrier set (e.g. an emoji or another script)
resets the rotation to blue for the next team.
"""
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (INK, load, cmap, glyph_for, composite,
                              set_colr, rename, fea_class)

HERE = os.path.dirname(_os.path.abspath(__file__))
BLUE = (0x00, 0x57, 0xB8, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
PALE = (0xA8, 0x9E, 0xC2, 0xFF)          # silent e
PALETTE = [INK, BLUE, ORANGE, GREEN, PALE]

BASE_TEAMS = ("sh ch th wh ph ck ng qu "          # EN consonant teams
              "ee ea oo ai ay oa "                # EN vowel teams
              "dž ou au eu "                      # CZ (ch already above)
              "ei ie äu "                         # DE (eu shared with CZ)
              "ll rr").split()                    # ES
VOWELS = set("aeiouyáéíóúůýěäëïöüÿàèìòùâêîôûãõåæœ")
VOWELS |= {c.upper() for c in list(VOWELS)}
# y counts as a consonant for the silent-e check ("bye"), ý does not
VOWELS.discard("y")
VOWELS.discard("Y")
BOUNDARY_CHARS = " .,!?:;)\"'„“”‚‘’«»-–—…"


def team_forms():
    forms = []
    for t in BASE_TEAMS:
        for form in (t, t.capitalize(), t.upper()):
            if form not in forms:
                forms.append(form)
    return forms


def build_phonics(base_path, out_path, family):
    f = load(base_path)
    cm = cmap(f)
    letters = [(chr(cp), g) for cp, g in sorted(cm.items())
               if cp < 0x180 and unicodedata.category(chr(cp)).startswith("L")]
    carriers = []
    for _, g in letters:
        if g not in carriers:
            carriers.append(g)
    for ch in "0123456789 \u00a0.,!?:;'\"()[]{}„“”‚‘’«»-–—…/\\@#%&*+=<>|~^_°€$£":
        g = glyph_for(f, ch)
        if g and g not in carriers:
            carriers.append(g)
    consonants = [g for ch, g in letters if ch not in VOWELS]

    forms = team_forms()
    teams = []
    for form in forms:
        pair = tuple(glyph_for(f, c) for c in form)
        assert all(pair), form
        teams.append(pair)
    first_letters = sorted({a for a, _ in teams})
    second_letters = sorted({b for _, b in teams})
    second_consonants = [g for g in second_letters if g in consonants]
    e_glyphs = [glyph_for(f, "e"), glyph_for(f, "E")]
    boundary = []
    for ch in BOUNDARY_CHARS + "\u00a0":
        g = glyph_for(f, ch)
        if g and g not in boundary:
            boundary.append(g)

    layers = {}
    for g in carriers:                       # ink carriers, state 0-3
        adv = f["hmtx"][g][0]
        for k in range(4):
            composite(f, f"{g}.s{k}", [(g, 0, 0)], adv)
            layers[f"{g}.s{k}"] = [(g, 0)]
    for g in first_letters:                  # team first letter, colour 1-3
        adv = f["hmtx"][g][0]
        for k in (1, 2, 3):
            composite(f, f"{g}.f{k}", [(g, 0, 0)], adv)
            layers[f"{g}.f{k}"] = [(g, k)]
    for g in second_letters:                 # team second letter, colour 1-3
        adv = f["hmtx"][g][0]
        for k in (1, 2, 3):
            composite(f, f"{g}.t{k}", [(g, 0, 0)], adv)
            layers[f"{g}.t{k}"] = [(g, k)]
    for g in e_glyphs:                       # silent e, pale, keeps state
        adv = f["hmtx"][g][0]
        for k in range(4):
            composite(f, f"{g}.p{k}", [(g, 0, 0)], adv)
            layers[f"{g}.p{k}"] = [(g, 4)]

    fea = ""
    fea += fea_class("Carrier0", [f"{g}.s0" for g in carriers])
    fea += fea_class("Second0", [f"{g}.s0" for g in second_letters])
    fea += fea_class("Boundary0", [f"{g}.s0" for g in boundary])
    for k in range(4):
        state = [f"{g}.s{k}" for g in carriers] + [f"{g}.p{k}" for g in e_glyphs]
        if k:
            state += [f"{g}.t{k}" for g in second_letters]
        fea += fea_class(f"State{k}", state)
        cons = [f"{g}.s{k}" for g in consonants]
        if k:
            cons += [f"{g}.t{k}" for g in second_consonants]
        fea += fea_class(f"Cons{k}", cons)
    for k in (1, 2, 3):
        fea += fea_class(f"F{k}", [f"{g}.f{k}" for g in first_letters])

    # stage 1: pre-mark carriers .s0
    fea += "lookup markS0 {\n" + "".join(
        f"  sub {g} by {g}.s0;\n" for g in carriers) + "} markS0;\n"
    # simple substitution lookups used by the contextual stage
    for k in (1, 2, 3):
        fea += f"lookup toS{k} {{\n" + "".join(
            f"  sub {g}.s0 by {g}.s{k};\n" for g in carriers) + f"}} toS{k};\n"
        fea += f"lookup toF{k} {{\n" + "".join(
            f"  sub {g}.s0 by {g}.f{k};\n" for g in first_letters) + f"}} toF{k};\n"
        fea += f"lookup toT{k} {{\n" + "".join(
            f"  sub {g}.s0 by {g}.t{k};\n" for g in second_letters) + f"}} toT{k};\n"
    for k in range(4):
        fea += f"lookup toP{k} {{\n" + "".join(
            f"  sub {g}.s0 by {g}.p{k};\n" for g in e_glyphs) + f"}} toP{k};\n"

    rules = []
    # 1. second letter of a team takes the first letter's colour
    for k in (1, 2, 3):
        rules.append(f"  sub @F{k} @Second0' lookup toT{k};\n")
    # 2. team start: colour rotates after the previous glyph's state
    for prev in range(4):
        k = prev % 3 + 1
        for a, b in teams:
            rules.append(f"  sub @State{prev} {a}.s0' lookup toF{k} {b}.s0;\n")
    # 2b. team at the very start of the run (or after a non-carrier): blue
    for a, b in teams:
        rules.append(f"  sub {a}.s0' lookup toF1 {b}.s0;\n")
    # 3. silent e: after a consonant, before a boundary; state unchanged
    for prev in range(4):
        for g in e_glyphs:
            rules.append(
                f"  sub @Cons{prev} {g}.s0' lookup toP{prev} @Boundary0;\n")
    # 4. ink letters inherit the rotation state (state 0 is identity)
    for prev in (1, 2, 3):
        rules.append(f"  sub @State{prev} @Carrier0' lookup toS{prev};\n")
    fea += "lookup phonics {\n" + "".join(rules) + "} phonics;\n"
    fea += ("feature calt {\n"
            "  lookup markS0;\n"
            "  lookup phonics;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


def glyphs(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "Sheep in the shop, cheese on toast.",
    "mein Freund, la llave, el perro.",
    "Häuser, Liebe, Zeit, calle, carro.",
    "Chata u louky, džem a auto.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Phonics")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Phonics.ttf"))
    ap.add_argument("--family", default="SmartOT Phonics")
    args = ap.parse_args()
    print(build_phonics(args.base, args.out, args.family))
