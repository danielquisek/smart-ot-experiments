#!/usr/bin/env python3
"""SmartOT Syllable: Czech syllable colouring (calt + COLR).

Syllables alternate ink/blue, resetting to ink at each word. Consonants
take the colour of their syllable. Text layer untouched.

How: every letter is pre-marked .o1, then one left-to-right calt lookup
rewrites it to .o/.n/.d + colour (onset / nucleus / coda), using the
previous glyph's variant as state and bounded lookahead to decide where
a consonant cluster between vowels splits: a single consonant is the
next onset, in a cluster the last consonant is the onset (rest coda),
except common onset pairs (br, kl, tř, ch, ...) where the last two are
the onset. Vowel nuclei: a e i o u y á é í ó ú ů ý ě (+ other Latin
vowels); ou/au/eu count as one nucleus, other vowel sequences are
hiatus (one syllable each). Syllabic r/l between consonants or after a
consonant at word end is a nucleus (Petr, Brno, vlk, čtvrtek).

Limits (approximation): onset-pair list is a heuristic, so e.g. jablko
colours jab-lko instead of ja-blko (syllabic l after a coda cluster is
missed), loanword clusters and ch as separate c+h in foreign words can
split wrongly, and colour resets per word rather than alternating
through the sentence.
"""
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (INK, BLUE, load, cmap, glyph_for, composite,
                              set_colr, rename, fea_class)

HERE = os.path.dirname(os.path.abspath(__file__))
VOWELS = set("aeiouyáéíóúůýěäëïöüÿàèìòùâêîôûãõåæœ")
VOWELS |= {c.upper() for c in list(VOWELS)}
# intervocalic onset pairs: obstruent + liquid, ch, kv/gv
PAIRS = ("br dr gr kr pr tr vr zr žr šr fr "
         "bl dl gl kl pl vl zl žl fl "
         "bř dř kř př tř vř zř ch kv gv").split()
SUFFIXES = ("o1", "o2", "n1", "n2", "d1", "d2")


def build_syllable(base_path, out_path, family):
    f = load(base_path)
    cm = cmap(f)
    letters = [(chr(cp), g) for cp, g in sorted(cm.items())
               if cp < 0x180 and unicodedata.category(chr(cp)).startswith("L")]
    glyphs = [g for _, g in letters]
    vowels = [g for ch, g in letters if ch in VOWELS]
    consonants = [g for ch, g in letters if ch not in VOWELS]
    rl = [glyph_for(f, c) for c in "rlRL"]

    layers = {}
    for g in glyphs:
        adv = f["hmtx"][g][0]
        for suf in SUFFIXES:
            composite(f, f"{g}.{suf}", [(g, 0, 0)], adv)
            layers[f"{g}.{suf}"] = [(g, 0 if suf.endswith("1") else 1)]

    fea = fea_class("V0", [f"{g}.o1" for g in vowels])
    fea += fea_class("C0", [f"{g}.o1" for g in consonants])
    fea += fea_class("RL0", [f"{g}.o1" for g in rl])
    for suf in SUFFIXES:
        fea += fea_class(suf.upper(), [f"{g}.{suf}" for g in glyphs])
    fea += fea_class("ND1", [f"{g}.n1" for g in glyphs]
                     + [f"{g}.d1" for g in glyphs])
    fea += fea_class("ND2", [f"{g}.n2" for g in glyphs]
                     + [f"{g}.d2" for g in glyphs])
    nonl = [glyph_for(f, c) for c in " .,!?:;)\"'„“”»"]
    fea += fea_class("nonL", [g for g in nonl if g])

    # simple substitution lookups: pre-mark .o1, then .o1 -> state variant
    fea += "lookup markO1 {\n" + "".join(
        f"  sub {g} by {g}.o1;\n" for g in glyphs) + "} markO1;\n"
    for suf in SUFFIXES:
        if suf == "o1":
            continue
        name = "to" + suf.upper()
        fea += f"lookup {name} {{\n" + "".join(
            f"  sub {g}.o1 by {g}.{suf};\n" for g in glyphs) + f"}} {name};\n"
    fea += "lookup toO1 {\n" + "".join(
        f"  sub {g}.o1 by {g}.o1;\n" for g in glyphs) + "} toO1;\n"

    rules = []
    for k, flip in ((1, 2), (2, 1)):
        # previous glyph is an onset: vowel = its nucleus, consonants
        # keep building the onset, syllabic r/l = nucleus
        rules.append(f"  sub @O{k} @V0' lookup toN{k};\n")
        rules.append(f"  sub @O{k} @RL0' lookup toO{k} @V0;\n")
        rules.append(f"  sub @O{k} @RL0' lookup toN{k};\n")
        rules.append(f"  sub @O{k} @C0' lookup toO{k};\n")
    for k, flip in ((1, 2), (2, 1)):
        # diphthongs ou/au/eu: second vowel stays in the same nucleus
        for v1, v2 in (("o", "u"), ("a", "u"), ("e", "u")):
            for c1 in (v1, v1.upper()):
                for c2 in (v2, v2.upper()):
                    rules.append(
                        f"  sub {glyph_for(f, c1)}.n{k} "
                        f"{glyph_for(f, c2)}.o1' lookup toN{k};\n")
        # other vowel after a nucleus/coda: hiatus, next syllable
        rules.append(f"  sub @N{k} @V0' lookup toN{flip};\n")
        rules.append(f"  sub @D{k} @V0' lookup toN{flip};\n")
    for k, flip in ((1, 2), (2, 1)):
        # consonant after nucleus/coda: coda or next onset?
        for pair in PAIRS:  # onset pair before a vowel: both onset
            for c1 in (pair[0], pair[0].upper()):
                for c2 in (pair[1], pair[1].upper()):
                    g1, g2 = glyph_for(f, c1), glyph_for(f, c2)
                    if g1 and g2:
                        rules.append(
                            f"  sub @ND{k} {g1}.o1' lookup toO{flip} "
                            f"{g2}.o1 @V0;\n")
        # single consonant before a vowel: onset
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @V0;\n")
        # single consonant before a syllabic r/l nucleus: onset
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @RL0 @C0;\n")
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @RL0 @nonL;\n")
        # cluster of 2 before a vowel (not an onset pair): first is coda
        rules.append(f"  sub @ND{k} @C0' lookup toD{k} @C0 @V0;\n")
        # 3+ consonants ahead: coda (re-evaluate the rest next step)
        rules.append(f"  sub @ND{k} @C0' lookup toD{k} @C0 @C0;\n")
        # consonant before syllabic r/l at end of string: onset
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @RL0;\n")
        # word-final cluster: coda
        rules.append(f"  sub @ND{k} @C0' lookup toD{k};\n")
    # fallbacks: word start (or after space/punctuation/digit)
    rules.append("  sub @RL0' lookup toN1 @C0;\n")   # initial syllabic r/l
    rules.append("  sub @V0' lookup toN1;\n")          # initial vowel
    # initial consonant stays .o1 (onset, colour 1)

    fea += "lookup syllable {\n" + "".join(rules) + "} syllable;\n"
    fea += ("feature calt {\n"
            "  lookup markO1;\n"
            "  lookup syllable;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [INK, BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


def glyphs(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "Babička peče buchty, Petr běží do parku.",
    "Rychlá hnědá liška skáče přes líného psa.",
    "Louka, Brno, vlk a čtvrtek.",
    "Dobrá sestra nese buchtu domů.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Syllable")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Syllable.ttf"))
    ap.add_argument("--family", default="SmartOT Syllable")
    args = ap.parse_args()
    print(build_syllable(args.base, args.out, args.family))
