#!/usr/bin/env python3
"""SmartOT FalseFriends: 60 English words that betray Czech speakers
(actually != aktuálně, chef != šéf, fabric != fabrika ...) are flagged
red with an underline bar by calt + COLR. Exact word forms only
(lowercase, Capitalised, UPPER); a listed word inside a longer word
(factual, actuallyy, controls) does not trigger. Text untouched.

Word-boundary engine (multi-stage, separate named lookups in order):
 1. protect: a letter preceded by a letter/digit -> identical .safe twin,
    so only a word-initial letter stays plain.
 2. long-protect (longest words first): a listed word followed by another
    letter/digit has its first letter -> .longsafe (or .extsafe when the
    word is a prefix of a longer listed word, e.g. actual in actually,
    so the longer word can still match from .extsafe).
 3. colour (longest first): exact sequence plain/.extsafe + .safe rest
    -> red underlined .flag twins. No trailing space needed: a word at
    end of text or before punctuation flags too."""
import os
import unicodedata
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                              set_colr, rename, letters_of, fea_class)

RED = (0xD9, 0x2B, 0x2B, 0xFF)
WORDS = ["actually", "eventually", "sensible", "sympathetic", "gymnasium",
         "chef", "fabric", "novel", "pregnant", "preservative", "control",
         "demand", "receipt", "scholar", "brave", "concrete", "eventual",
         "actual", "promotion", "realise", "realize", "assist", "attend",
         "library", "magazine",
         # billion != bilion (10^9 vs 10^12), chief != šéf, sympathy != sympatie,
         # pathetic != patetický, genial != geniální, ordinary != ordinární,
         # college != kolej, lecture != lekce, artist != artista,
         # camera != kamera, objective != objektiv, term != termín,
         # action != akce, evidence != evidence, argument != argument,
         # audience != audience, exhibition != exhibice, antique != antický,
         # stage != stáž, dress != dres, notebook != notebook (laptop),
         # ambulance != ambulance, confident != konfident,
         # ignorant != ignorant, heroine != heroin, paragraph != paragraf,
         # desert != dezert, host != host (guest), pension != penzion,
         # court != kurt, promote != promovat, affect != afekt,
         # particular != partikulární, gym != gymnázium
         "billion", "trillion", "chief", "sympathy", "pathetic", "genial",
         "ordinary", "college", "lecture", "artist", "camera", "objective",
         "term", "action", "evidence", "argument", "audience", "exhibition",
         "antique", "stage", "dress", "notebook", "ambulance", "confident",
         "ignorant", "heroine", "paragraph", "desert", "host", "pension",
         "court", "promote", "affect", "particular", "gym"]


def forms(word):
    return [word, word.capitalize(), word.upper()]


def build_falsefriends(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    letters = letters_of(f)
    digits = [glyph_for(f, c) for c in "0123456789"]
    bar_y, bar_t = -int(0.09 * upm), max(20, int(0.035 * upm))
    layers = {}
    # identical twins: .safe (non-initial), .extsafe/.longsafe (first letter)
    for g in letters:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    first_letters = sorted({glyph_for(f, form[0])
                            for w in WORDS for form in forms(w)})
    for g in first_letters:
        for suffix in ("extsafe", "longsafe"):
            composite(f, f"{g}.{suffix}", [(g, 0, 0)], f["hmtx"][g][0])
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

    all_forms = [form for w in WORDS for form in forms(w)]
    is_prefix = {form: any(other != form and other.startswith(form)
                           for other in all_forms) for form in all_forms}
    is_extension = {form: any(other != form and form.startswith(other)
                              for other in all_forms) for form in all_forms}

    def seq(form):
        """Glyph sequence as it looks after the protect stage."""
        return [glyph_for(f, form[0])] + \
               [f"{glyph_for(f, c)}.safe" for c in form[1:]]

    fea = fea_class("letters", letters)
    fea += fea_class("safeLetters", [f"{g}.safe" for g in letters])
    fea += fea_class("digits", digits)
    fea += "lookup toFlag {\n" + "".join(
        f"  sub {g} by {g}.flag;\n  sub {g}.safe by {g}.flag;\n"
        for g in flag_letters)
    fea += "".join(f"  sub {g}.extsafe by {g}.flag;\n"
                   for g in first_letters)
    fea += "} toFlag;\n"
    # stage 1: protect non-initial letters
    fea += "lookup protect {\n" + "".join(
        f"  sub [@letters @safeLetters @digits] {g}' by {g}.safe;\n"
        for g in letters) + "} protect;\n"
    # stage 2: long-protect, longest words first, one lookup per length
    long_lookups = []
    for length in sorted({len(x) for x in all_forms}, reverse=True):
        name = f"longProtect{length}"
        long_lookups.append(name)
        fea += f"lookup {name} {{\n"
        for form in all_forms:
            if len(form) != length:
                continue
            g0 = glyph_for(f, form[0])
            first = f"[{g0} {g0}.extsafe]" if is_extension[form] else g0
            rest = " ".join(seq(form)[1:])
            if is_prefix[form]:
                # extra letter continues a longer listed word -> .extsafe
                # (longer word may still match); any other extra letter
                # -> .longsafe (this word must not match either, e.g.
                # einex where eine is both prefix and extension)
                ext = sorted({f"{glyph_for(f, o[len(form)])}.safe"
                              for o in all_forms
                              if o != form and o.startswith(form)})
                dev = [f"{g}.safe" for g in letters
                       if f"{g}.safe" not in ext] + digits
                fea += (f"  sub {first}' {rest} [{' '.join(ext)}] "
                        f"by {g0}.extsafe;\n")
                fea += (f"  sub {first}' {rest} [{' '.join(dev)}] "
                        f"by {g0}.longsafe;\n")
            else:
                fea += (f"  sub {first}' {rest} [@safeLetters @digits] "
                        f"by {g0}.longsafe;\n")
        fea += f"}} {name};\n"
    # stage 3: colour exact words, longest first, one lookup per length
    colour_lookups = []
    for length in sorted({len(x) for x in all_forms}, reverse=True):
        name = f"flagWords{length}"
        colour_lookups.append(name)
        fea += f"lookup {name} {{\n"
        for form in all_forms:
            if len(form) != length:
                continue
            g0 = glyph_for(f, form[0])
            first = f"[{g0} {g0}.extsafe]" if is_extension[form] else g0
            marked = [f"{first}' lookup toFlag"] + \
                     [f"{g}' lookup toFlag" for g in seq(form)[1:]]
            fea += "  sub " + " ".join(marked) + ";\n"
        fea += f"}} {name};\n"
    fea += ("feature calt {\n  lookup protect;\n"
            + "".join(f"  lookup {n};\n" for n in long_lookups)
            + "".join(f"  lookup {n};\n" for n in colour_lookups)
            + "} calt;\n")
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
