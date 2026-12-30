#!/usr/bin/env python3
"""SmartOT 155 repeated-word cues across ten languages, mixed decimal separators and spacing slips flag red.

Type the the, že že, il il or não não. The second exact repeated token flags red. The font contains 155 selected common tokens across Czech, English, German, Spanish, French, Italian, Portuguese, Dutch, Polish and Slovak, plus the original separator/quote/spacing checks.

Limits: Only listed repeated words; some repetitions are grammatical or intentional. Mixed-separator tests are shape-only and limited to the supported number shapes.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (RED, PINK, load, cmap, glyph_for, composite,
                              rect_glyph, frame_glyph, set_colr, rename,
                              fea_class)

WORDS = ["a", "i", "v", "se", "na", "je", "to",
         "the", "and", "of", "in", "is",
         "der", "die", "das", "und", "ist",      # German
         "el", "la", "de", "en",                 # Spanish
         "le", "et"]                             # French (la/de above)

WORDS += ['že', 'si', 'ale', 'aby', 'ani', 'bez', 'do', 'od', 'pro', 'při', 'za', 'z', 's', 'k', 'u', 'o', 'tohoto', 'ten', 'ta', 'jsou', 'jsme', 'jsem', 'bylo', 'byla', 'bude', 'a', 'an', 'but', 'or', 'for', 'with', 'from', 'at', 'on', 'as', 'if', 'it', 'we', 'you', 'they', 'that', 'which', 'this', 'was', 'were', 'are', 'be', 'ein', 'eine', 'einer', 'einem', 'einen', 'auf', 'aus', 'mit', 'zu', 'von', 'für', 'bei', 'im', 'am', 'nicht', 'los', 'las', 'un', 'una', 'unos', 'unas', 'y', 'o', 'con', 'por', 'para', 'del', 'al', 'que', 'es', 'son', 'les', 'des', 'du', 'une', 'un', 'au', 'aux', 'est', 'sont', 'avec', 'pour', 'dans', 'sur', 'mais', 'ou', 'il', 'lo', 'gli', 'uno', 'è', 'sono', 'della', 'del', 'nel', 'alla', 'da', 'che', 'non', 'na', 'não', 'um', 'uma', 'os', 'as', 'dos', 'das', 'com', 'sem', 'para', 'pelo', 'pela', 'de', 'het', 'een', 'van', 'met', 'bij', 'op', 'tot', 'voor', 'niet', 'i', 'w', 'z', 'na', 'do', 'od', 'po', 'że', 'nie', 'jest', 'są', 'sa', 'sú', 'že', 'aj', 'od', 'ku', 'pre', 'pri']

WORDS = list(dict.fromkeys(WORDS))
CLOSING = ".,!?:;"


def build_proof(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    cm = cmap(f)
    letters = [(chr(cp), g) for cp, g in sorted(cm.items())
               if cp < 0x250 and unicodedata.category(chr(cp)).startswith("L")]
    letter_glyphs = [g for _, g in letters]

    # word-position twins (identical rendering, no COLR)
    for _, g in letters:
        adv = f["hmtx"][g][0]
        for suf in ("pre", "mid", "final"):
            composite(f, f"{g}.{suf}", [(g, 0, 0)], adv)

    # red twins: letters of the doubled words, digits' separators,
    # closing punctuation, straight quote
    err_chars = set("".join(WORDS))
    err_chars |= {c.upper() for c in err_chars}
    err_sources = [glyph_for(f, c) for c in sorted(err_chars)]
    err_sources += [glyph_for(f, c) for c in ".," + CLOSING + '"']
    err_sources = list(dict.fromkeys(g for g in err_sources if g))
    layers = {}
    for g in err_sources:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.err", [(g, 0, 0)], adv)
        layers[f"{g}.err"] = [(g, 0)]
    # flagged space: pink band + red frame (frame shows without COLR)
    space = glyph_for(f, " ")
    sadv = f["hmtx"][space][0]
    rect_glyph(f, "space.errfill", 4, -int(0.14 * upm), sadv - 4,
               int(0.62 * upm), sadv)
    frame_glyph(f, "space.errframe", 4, -int(0.14 * upm), sadv - 4,
                int(0.62 * upm), max(10, int(0.014 * upm)), sadv)
    composite(f, "space.err", [("space.errframe", 0, 0)], sadv)
    layers["space.err"] = [("space.errfill", 1), ("space.errframe", 0)]

    fea = fea_class("letters", letter_glyphs)
    fea += fea_class("pre", [f"{g}.pre" for g in letter_glyphs])
    fea += fea_class("anyL", letter_glyphs
                     + [f"{g}.{s}" for g in letter_glyphs
                        for s in ("pre", "mid", "final")])
    digits = [glyph_for(f, c) for c in "0123456789"]
    fea += fea_class("digits", digits)
    fea += fea_class("closing", [glyph_for(f, c) for c in CLOSING])

    fea += "lookup toPre {\n" + "".join(
        f"  sub {g} by {g}.pre;\n" for g in letter_glyphs) + "} toPre;\n"
    fea += "lookup toMid {\n" + "".join(
        f"  sub {g}.pre by {g}.mid;\n" for g in letter_glyphs) + "} toMid;\n"
    fea += "lookup toFinal {\n" + "".join(
        f"  sub {g} by {g}.final;\n" for g in letter_glyphs) + "} toFinal;\n"
    # flagErr maps every variant form of an err source to its red twin
    fea += "lookup flagErr {\n"
    for g in err_sources:
        fea += f"  sub {g} by {g}.err;\n"
        for suf in ("pre", "mid", "final"):
            if f"{g}.{suf}" in f.getGlyphOrder():
                fea += f"  sub {g}.{suf} by {g}.err;\n"
    fea += f"  sub {space} by space.err;\n"
    fea += "} flagErr;\n"

    fea += "lookup markPre { sub @letters' lookup toPre @letters; } markPre;\n"
    fea += ("lookup markPos {\n"
            "  sub @anyL @pre' lookup toMid;\n"
            "  sub @anyL @letters' lookup toFinal;\n"
            "} markPos;\n")

    def word_form(word):
        """Glyph sequence encoding whole-word position for `word`."""
        gs = [glyph_for(f, c) for c in word]
        if len(gs) == 1:
            return gs
        return ([f"{gs[0]}.pre"] + [f"{g}.mid" for g in gs[1:-1]]
                + [f"{gs[-1]}.final"])

    double_lookups=[]
    for chunk in range(0,len(WORDS),10):
        name=f"flagDouble{chunk//10}"; double_lookups.append(name)
        fea+=f"lookup {name} useExtension {{\n"
        for word in WORDS[chunk:chunk+10]:
            forms=tuple(dict.fromkeys((word,word.capitalize(),word.upper())))
            for first in forms:
                for second in forms:
                    for spaces in (f"{space}",f"{space} {space}"):
                        marked=" ".join(f"{g}' lookup flagErr" for g in word_form(second))
                        fea+=f"sub {' '.join(word_form(first))} {spaces} {marked};\n"
            err_form=" ".join(f"{glyph_for(f,c)}.err" for c in word)
            for second in forms:
                marked=" ".join(f"{g}' lookup flagErr" for g in word_form(second))
                fea+=f"sub {err_form} {space} {marked};\n"
        fea+=f"}} {name};\n"
    # mixed separators: D{1,3} sep D{3} sep2 D{1,3}, flag both separators
    period, comma = glyph_for(f, "."), glyph_for(f, ",")
    fea += "lookup flagMixed {\n"
    for sep1, sep2 in ((period, comma), (comma, period)):
        for a in (1, 2, 3):
            for c in (1, 2, 3):
                # marked glyphs must be one contiguous run, so flag the
                # two separators in two rules; each tolerates the other
                # separator already being flagged
                fea += ("  sub " + " ".join(["@digits"] * a)
                        + f" {sep1}' lookup flagErr "
                        + " ".join(["@digits"] * 3)
                        + f" [{sep2} {sep2}.err] "
                        + " ".join(["@digits"] * c) + ";\n")
                fea += ("  sub " + " ".join(["@digits"] * a)
                        + f" [{sep1} {sep1}.err] "
                        + " ".join(["@digits"] * 3)
                        + f" {sep2}' lookup flagErr "
                        + " ".join(["@digits"] * c) + ";\n")
    fea += "} flagMixed;\n"

    quote = glyph_for(f, '"')
    fea += ("lookup flagSpaceQuote {\n"
            f"  sub {space}' lookup flagErr {space}' lookup flagErr @closing;\n"
            f"  sub {space} {space}' lookup flagErr;\n"
            f"  sub {space}' lookup flagErr @closing;\n"
            f"  sub {quote}' lookup flagErr;\n"
            "} flagSpaceQuote;\n")

    fea += ("feature calt {\n"
            "  lookup markPre;\n"
            "  lookup markPos;\n" +
            "".join(f"  lookup {n};\n" for n in double_lookups) +
            "  lookup flagMixed;\n"
            "  lookup flagSpaceQuote;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [RED, PINK])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "Se se to to stalo a a znovu.",
    "the the cat, der der Hund",
    "Die die Katze und und ist ist hier.",
    "El el gato, la la casa, le le chat.",
    "Cena 1.234,56 Kč, price 1,234.56.",
    'Řekl "ahoj"  a šel domů .',
    "Správně: 1 234,56 Kč, „ahoj“. Der Hund, le chat.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Proof")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Proof.ttf"))
    ap.add_argument("--family", default="SmartOT Proof")
    args = ap.parse_args()
    print(build_proof(args.base, args.out, args.family))
