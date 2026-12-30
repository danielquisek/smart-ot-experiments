#!/usr/bin/env python3
"""SmartOT 26 Czech prepositions and immediately following word-ending cues for four grammatical cases.

Type z domu, podle plánů or kvůli dětem: the preposition and a compatible ending of the next word colour orange for genitive, green for locative, blue for dative and teal for instrumental. Contextual state passes through the one following word only. Lowercase and uppercase forms work at a run start.

Limits: 26 prepositions, four grammatical cases and bounded spelling heuristics, not a declension parser. A final noun still needs a space/punctuation after it. Adjectives, ambiguity and case governed by verbs are not resolved.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, word_guard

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
         ("k", "blue", "Dat"), ("ke", "blue", "Dat"),
         # Unambiguously governed cases in Czech prepositional phrases.
         ("z", "orange", "Gen"), ("ze", "orange", "Gen"),
         ("u", "orange", "Gen"), ("podle", "orange", "Gen"),
         ("kolem", "orange", "Gen"), ("okolo", "orange", "Gen"),
         ("během", "orange", "Gen"), ("vedle", "orange", "Gen"),
         ("kromě", "orange", "Gen"), ("místo", "orange", "Gen"),
         ("proti", "blue", "Dat"), ("naproti", "blue", "Dat"),
         ("kvůli", "blue", "Dat"), ("díky", "blue", "Dat"),
         ("vůči", "blue", "Dat"), ("navzdory", "blue", "Dat")]
CTX_COLOUR = {"Gen": "orange", "Loc": "green", "Instr": "teal", "Dat": "blue"}
# endings coloured on the word right after a governing preposition
CTX_ENDINGS = {
    "Gen": ["ého", "ých", "ích", "é", "u", "a", "y", "e", "í", "ů"],
    "Loc": ["ách", "ech", "ích", "ých", "ém", "ím", "ě", "e", "i", "u"],
    "Dat": ["ému", "ovi", "ům", "ám", "ím", "em", "é", "ě", "e", "i", "u"],
    "Instr": ["ými", "ami", "emi", "imi", "em", "ou", "ím"],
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
    fea += f"@open = [{' '.join(opening)}];\n@guard = [{' '.join(word_guard(f))}];\n"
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
    for prep,colour,_ctx in sorted(PREPS,key=lambda entry:-len(entry[0])):
        lk=f"To{colour.capitalize()}"
        for form in dict.fromkeys((prep,prep.capitalize(),prep.upper())):
            guard=" ".join(glyph_for(f,ch)+"'" for ch in form)
            for sp in spaces:
                fea+=f"ignore sub @guard {guard} {sp};\n"
                fea+=f"sub {marked(form,lk)} {sp};\n"
    fea += "} PrepColour;\n"

    # 2. propagate the governed-case state through the next word only
    fea += "lookup MarkCtx {\n"
    for ctx in CTX_COLOUR:
        fea += f"  sub @ctx{ctx} @letters' lookup ToCtx{ctx};\n"
    for prep,colour,ctx in PREPS:
        for form in dict.fromkeys((prep,prep.capitalize(),prep.upper())):
            coloured=" ".join(f"{glyph_for(f,ch)}.{colour}" for ch in form)
            for sp in spaces:
                fea+=f"sub {coloured} {sp} @letters' lookup ToCtx{ctx};\n"
    fea += "} MarkCtx;\n"

    # 3. colour the ending of that word if it fits the governed case
    fea += "lookup CtxEnding {\n"
    for ctx, endings in CTX_ENDINGS.items():
        lk = f"To{CTX_COLOUR[ctx].capitalize()}"
        for ending in sorted(set(endings+[e.upper() for e in endings]),key=len,reverse=True):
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
