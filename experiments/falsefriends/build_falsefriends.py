#!/usr/bin/env python3
"""SmartOT 77 English false-friend warning cues for Czech, German, Polish, Spanish and French readers.

Type actually, chef, fabric, gift or carpet and a listed potential cross-language trap flags red. The dictionary contains 77 authored whole-word cues with lowercase, title and uppercase forms and explicit Unicode token boundaries.

Limits: Potential false friends, not definitive errors or a translation; context and language can make some words valid. Only listed exact forms colour; inflections and embedded tokens stay plain.
"""
import os
import unicodedata
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                              set_colr, rename, letters_of, fea_class, word_guard)

RED = (0xD9, 0x2B, 0x2B, 0xFF)
WORDS = ["actually", "eventually", "sensible", "sympathetic", "gymnasium",
         "chef", "fabric", "novel", "pregnant", "preservative", "control",
         "demand", "receipt", "scholar", "brave", "concrete", "eventual",
         "actual", "promotion", "realise", "realize", "assist", "attend",
         "library", "magazine",
         # billion != bilion (10^9 vs 10^12), chief != šéf, sympathy != sympatie,
         # pathetic != patetický, genial != geniální, ordinary != ordinární,
         # college != kolej, lecture != lekce, artist != artista (circus
         # performer, not umělec), camera != kamera (video camera, not
         # fotoaparát), evidence != evidence, audience != audience,
         # exhibition != exhibice, antique != antický, stage != stáž,
         # dress != dres, notebook != notebook (laptop),
         # ambulance != ambulance, confident != konfident,
         # ignorant != ignorant, heroine != heroin, paragraph != paragraf,
         # desert != dezert, host != host (guest), pension != penzion,
         # court != kurt, promote != promovat
         "billion", "trillion", "chief", "sympathy", "pathetic", "genial",
         "ordinary", "college", "lecture", "artist", "camera", "evidence",
         "audience", "exhibition", "antique", "stage", "dress", "notebook",
         "ambulance", "confident", "ignorant", "heroine", "paragraph",
         "desert", "host", "pension", "court", "promote"]

WORDS += ['gift', 'mist', 'fast', 'rat', 'bald', 'brand', 'chef', 'become', 'also', 'brat', 'embarrassed', 'exit', 'success', 'carpet', 'rope', 'soap', 'large', 'lecture', 'pretend', 'journey', 'coin', 'habit', 'location', 'deception', 'confection', 'brigade']

WORDS = list(dict.fromkeys(WORDS))


def forms(word):
    return [word, word.capitalize(), word.upper()]


def build_falsefriends(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    letters = letters_of(f)
    digits = [glyph_for(f, c) for c in "0123456789"]
    bar_y, bar_t = -int(0.09 * upm), max(20, int(0.035 * upm))
    layers = {}
    # red underlined flag twins for a-zA-Z
    flag_letters = [glyph_for(f, c) for c in
                    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    for g in flag_letters:
        adv, lsb = f["hmtx"][g]
        bar = f"{g}.flagbar"
        rect_glyph(f, bar, lsb, bar_y,
                   adv - lsb if adv - lsb > lsb else adv, bar_y + bar_t, adv)
        composite(f, f"{g}.flag", [(g, 0, 0), (bar, 0, 0)], adv)
        layers[f"{g}.flag"] = [(g, 0), (bar, 0)]

    fea=fea_class("guard",word_guard(f))
    fea+="lookup toFlag {\n"+"".join(f"sub {g} by {g}.flag;\n" for g in flag_letters)+"} toFlag;\n"
    fea+="lookup FlagWords useExtension {\n"
    for w in sorted(WORDS,key=len,reverse=True):
        for form in dict.fromkeys(forms(w)):
            gs=[glyph_for(f,c) for c in form]
            marked=" ".join(g+"'" for g in gs)
            fea+=f"ignore sub @guard {marked}, {marked} @guard;\n"
            fea+="sub "+" ".join(g+"' lookup toFlag" for g in gs)+";\n"
    fea+="} FlagWords; feature calt { lookup FlagWords; } calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [RED])
    rename(f, family)
    f.save(out_path)
    print(out_path, len(WORDS), "words")
    return out_path


def flagged(path, text):
    _, g = shape(path, text)
    return [x[0] for x in g]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT FalseFriends")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-FalseFriends.ttf"))
    ap.add_argument("--family", default="SmartOT FalseFriends")
    args = ap.parse_args()
    print(build_falsefriends(args.base, args.out, args.family))
