#!/usr/bin/env python3
"""SmartOT Cases: Czech grammatical cases colour-coded for foreigners.

HEAVY APPROXIMATION, by design -- a font has no parser, no dictionary and
no morphology. What it can do:
  * colour a governing preposition by the case it governs
    (bez/od/do orange=genitive, v/ve/na green=locative,
     s/se teal=instrumental, k/ke blue=dative), and
  * propagate a hidden "case state" through the ONE word immediately
    following that preposition (invisible .ctx twins), then colour that
    word's final ending if it looks like the governed case, and
  * colour distinctive endings anywhere else: -em/-ou teal (instrumental),
    -ovi/-e-with-caron blue (dative/locative).
What it cannot do: know the noun's gender/declension, tell homographs
apart (-u is genitive AND dative; -e/-i/-y serve several cases), reach
the noun behind an adjective ("v krasne Praze" colours the adjective's
ending, not Praze), handle case governed by a verb, or colour a final
word until a boundary (space/punctuation) is typed after it. Endings are
pattern guesses: e.g. any word after v/na ending -e/-i/-u goes green
whether or not it is really locative. Text layer untouched.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

TEAL = (0x00, 0x7A, 0x7A, 0xFF)    # instrumental
BLUE = (0x00, 0x57, 0xB8, 0xFF)    # dative
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)  # genitive
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)   # locative
PALETTE = [TEAL, BLUE, ORANGE, GREEN]
COLOUR_IDX = {"teal": 0, "blue": 1, "orange": 2, "green": 3}

# (preposition, colour, context-state) -- lower case; capitalised added too
PREPS = [("bez", "orange", "Gen"), ("od", "orange", "Gen"),
         ("do", "orange", "Gen"),
         ("v", "green", "Loc"), ("ve", "green", "Loc"),
         ("na", "green", "Loc"),
         ("s", "teal", "Instr"), ("se", "teal", "Instr"),
         ("k", "blue", "Dat"), ("ke", "blue", "Dat")]
CTX_COLOUR = {"Gen": "orange", "Loc": "green", "Instr": "teal", "Dat": "blue"}
# endings coloured on the word right after a governing preposition
CTX_ENDINGS = {
    "Gen": ["ého", "u", "a", "y", "e", "í", "ů"],
    "Loc": ["ách", "ech", "ích", "ě", "e", "i", "u"],
    "Dat": ["ému", "ovi", "ě", "e", "i", "u"],
    "Instr": ["ami", "emi", "imi", "em", "ou", "ím"],
}
# distinctive endings coloured anywhere (no preposition needed)
GENERAL_ENDINGS = [("ovi", "blue"), ("em", "teal"), ("ou", "teal"),
                   ("ě", "blue")]

LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "ěščřžýáíéúůďťňóĚŠČŘŽÝÁÍÉÚŮĎŤŇÓ")


def build_cases(base_path, out_path, family):
    f = load(base_path)
    letters = [glyph_for(f, c) for c in LETTERS]
    assert all(letters)
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, "\u00a0")) if g]
    boundary = spaces + [g for g in (glyph_for(f, c) for c in
                         ".,!?;:)]}\"-–/”’") if g]
    opening = spaces + [g for g in (glyph_for(f, c) for c in
                        "([{„“‚‘\"") if g]

    layers = {}
    # colour twins + invisible context-state twins for every letter
    for g in letters:
        adv = f["hmtx"][g][0]
        for colour, idx in COLOUR_IDX.items():
            composite(f, f"{g}.{colour}", [(g, 0, 0)], adv)
            layers[f"{g}.{colour}"] = [(g, idx)]
        for ctx in CTX_COLOUR:
            composite(f, f"{g}.ctx{ctx}", [(g, 0, 0)], adv)

    fea = ""
    fea += f"@letters = [{' '.join(letters)}];\n"
    fea += f"@bnd = [{' '.join(boundary)}];\n"
    fea += f"@open = [{' '.join(opening)}];\n"
    for ctx in CTX_COLOUR:
        fea += f"@ctx{ctx} = [{' '.join(g + '.ctx' + ctx for g in letters)}];\n"
    # stage lookups (separate, named, in application order below)
    for colour in COLOUR_IDX:
        fea += f"lookup To{colour.capitalize()} {{\n"
        for g in letters:
            fea += f"  sub {g} by {g}.{colour};\n"
            for ctx in CTX_COLOUR:
                fea += f"  sub {g}.ctx{ctx} by {g}.{colour};\n"
        fea += f"}} To{colour.capitalize()};\n"
    for ctx in CTX_COLOUR:
        fea += f"lookup ToCtx{ctx} {{\n"
        fea += "".join(f"  sub {g} by {g}.ctx{ctx};\n" for g in letters)
        fea += f"}} ToCtx{ctx};\n"

    def marked(word, lookup):
        return " ".join(f"{glyph_for(f, ch)}' lookup {lookup}" for ch in word)

    # 1. colour the preposition itself (whole word: boundary before for
    #    lower case, capitalised forms may start a sentence)
    fea += "lookup PrepColour {\n"
    for prep, colour, _ctx in PREPS:
        lk = f"To{colour.capitalize()}"
        for sp in spaces:
            fea += f"  sub @open {marked(prep, lk)} {sp};\n"
            fea += f"  sub {marked(prep.capitalize(), lk)} {sp};\n"
    fea += "} PrepColour;\n"

    # 2. propagate the governed-case state through the next word only
    fea += "lookup MarkCtx {\n"
    for ctx in CTX_COLOUR:
        fea += f"  sub @ctx{ctx} @letters' lookup ToCtx{ctx};\n"
    for prep, colour, ctx in PREPS:
        coloured = " ".join(f"{glyph_for(f, ch)}.{colour}" for ch in prep)
        coloured_cap = " ".join(
            f"{glyph_for(f, ch)}.{colour}" for ch in prep.capitalize())
        for sp in spaces:
            fea += f"  sub {coloured} {sp} @letters' lookup ToCtx{ctx};\n"
            fea += f"  sub {coloured_cap} {sp} @letters' lookup ToCtx{ctx};\n"
    fea += "} MarkCtx;\n"

    # 3. colour the ending of that word if it fits the governed case
    fea += "lookup CtxEnding {\n"
    for ctx, endings in CTX_ENDINGS.items():
        lk = f"To{CTX_COLOUR[ctx].capitalize()}"
        for ending in endings:  # longest first
            seq = " ".join(f"{glyph_for(f, ch)}.ctx{ctx}' lookup {lk}"
                           for ch in ending)
            fea += f"  sub @ctx{ctx} {seq} @bnd;\n"
    fea += "} CtxEnding;\n"

    # 4. distinctive endings anywhere else
    fea += "lookup GeneralEnding {\n"
    for ending, colour in GENERAL_ENDINGS:
        fea += (f"  sub @letters {marked(ending, 'To' + colour.capitalize())}"
                f" @bnd;\n")
    fea += "} GeneralEnding;\n"

    fea += ("feature calt {\n"
            "  lookup PrepColour;\n"
            "  lookup MarkCtx;\n"
            "  lookup CtxEnding;\n"
            "  lookup GeneralEnding;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = ["Jdu s Petrem a s ženou domů.",
         "Dám to Petrovi, jdu k domu.",
         "Bez vody, od Petra, do Prahy.",
         "V Praze, na stole, v domě, v parku."]
LABEL = ("SmartOT Cases — s+instr teal · k/dat blue · "
         "bez,od,do/gen orange · v,na/loc green")


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Cases")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Cases.ttf"))
    ap.add_argument("--family", default="SmartOT Cases")
    args = ap.parse_args()
    print(build_cases(args.base, args.out, args.family))
