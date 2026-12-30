#!/usr/bin/env python3
"""SmartOT Chords: chord names coloured by quality (calt + COLR).
Text untouched.

  major  C  G  F#  Bb      blue       minor  Am  Dm  F#m     purple
  7th    G7  D7            orange     maj7   Cmaj7  GM7      teal
  dim/aug  Bdim  Caug      red        sus    Dsus4  Asus2    green
  (m7 counts as minor: Am7 purple)

Pattern: root A-G (capital only), optional sharp/flat (# after
F C G D A; b after B E A D G -- the common enharmonic spellings),
then a quality suffix: maj7, M7, dim, aug, sus2, sus4, sus, m7, m,
7, or nothing (major). Boundary-safe in three stages:
 1. protect: a letter/digit preceded by a letter/digit -> identical
    .safe twin, so only a word-initial root stays plain ("xAm",
    "2C" never trigger);
 2. colour: longest suffix first;
 3. guard: a coloured chord directly followed by another
    letter/digit reverts whole to ink -- so "Face",
    "Cab", "Amx", "C9" and "Cm9" end up uncoloured, while a chord at
    end of line or before punctuation keeps its colour. Slash chords
    colour both sides (C/E: both blue, slash ink).

Limits / ambiguity: a font cannot parse, so a bare capital A-G is
always read as a major chord -- the word "A", grades ("C"), "Am I
late?" (purple), "Be" is safe (trailing letter) but "D" in a list
colours blue. Compound/extended qualities are not covered (9, 6,
add9, 7sus4, m7b5, alt ...) and revert to ink via the guard;
"min"/"mi" spellings, lowercase roots, German H, and sharp/flat
signs (U+266F/U+266D, absent from the base) do not trigger -- type
F# and Bb. Chords must be space/punctuation separated: "CAm" as one
token stays ink.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, letters_of, fea_class

# quality index: 0 major, 1 minor, 2 seventh, 3 maj7, 4 dim/aug, 5 sus
COLOURS = [(0x00, 0x57, 0xB8, 0xFF), (0x6D, 0x28, 0xA8, 0xFF),
           (0xD9, 0x6C, 0x00, 0xFF), (0x00, 0x7A, 0x7A, 0xFF),
           (0xD9, 0x2B, 0x2B, 0xFF), (0x0E, 0x7A, 0x3D, 0xFF)]
ROOTS = "ABCDEFG"
SHARP_ROOTS = "FCGDA"
FLAT_ROOTS = "BEADG"
# suffix -> quality, longest first for rule order
SUFFIXES = [("maj7", 3), ("sus2", 5), ("sus4", 5), ("dim", 4),
            ("aug", 4), ("sus", 5), ("M7", 3), ("m7", 1),
            ("m", 1), ("7", 2), ("", 0)]


def build_chords(base_path, out_path, family):
    f = load(base_path)
    # quoteright/quotedblright sit in letters_of (via U+02BC/U+02DD);
    # they must stay plain or curly-apostrophe/boundary forms break
    quotes = {glyph_for(f, c) for c in "’”"}
    letters = [g for g in letters_of(f) if g not in quotes]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    for g in letters + digits:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])

    # coloured twins for every glyph that can occur inside a chord
    chord_chars = sorted(set(ROOTS + "#b" + "".join(s for s, _ in SUFFIXES)))
    layers, twin = {}, {}
    for q in range(len(COLOURS)):
        for ch in chord_chars:
            g = glyph_for(f, ch)
            name = f"{g}.q{q}"
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            layers[name] = [(g, q)]
            twin[(g, q)] = name

    fea = fea_class("letters", letters)
    fea += fea_class("safeLetters", [f"{g}.safe" for g in letters])
    fea += fea_class("digits", digits)
    fea += fea_class("safeDigits", [f"{g}.safe" for g in digits])
    fea += "lookup protect {\n" + "".join(
        f"  sub [@letters @safeLetters @digits @safeDigits] {g}' by {g}.safe;\n"
        for g in letters + digits) + "} protect;\n"
    # nested colour lookups, one per quality
    for q in range(len(COLOURS)):
        fea += f"lookup toQ{q} {{\n"
        for ch in chord_chars:
            g = glyph_for(f, ch)
            fea += f"  sub {g} by {twin[(g, q)]};\n"
            if ch.isalnum():
                fea += f"  sub {g}.safe by {twin[(g, q)]};\n"
        fea += f"}} toQ{q};\n"

    # every chord form, longest first: (text, quality)
    chord_forms = []
    for suffix, q in SUFFIXES:
        for root in ROOTS:
            for acc in ("#", "b", ""):  # accidental forms before bare root
                if acc == "#" and root not in SHARP_ROOTS:
                    continue
                if acc == "b" and root not in FLAT_ROOTS:
                    continue
                chord_forms.append((root + acc + suffix, q))
    chord_forms.sort(key=lambda tq: -len(tq[0]))

    def protected(text):
        # after '#', a suffix letter is NOT preceded by a letter/digit,
        # so it stays plain; after 'b' it is a .safe twin
        glyphs, prev_alnum = [], False
        for ch in text:
            g = glyph_for(f, ch)
            glyphs.append(f"{g}.safe" if prev_alnum and ch.isalnum() else g)
            prev_alnum = ch.isalnum()
        return glyphs

    fea += "lookup colour {\n"
    for text, q in chord_forms:
        marked = " ".join(f"{g}' lookup toQ{q}" for g in protected(text))
        fea += f"  sub {marked};\n"
    fea += "} colour;\n"
    # guard: a whole coloured chord directly followed by another
    # letter/digit was really a longer word -- revert every glyph to
    # ink in one rule (feaLib deduplicates repeated lookup references,
    # so a cascading one-glyph guard cannot be repeated). Follower may
    # be plain (after '#') or .safe (after a letter/digit).
    fea += "lookup revert {\n"
    for q in range(len(COLOURS)):
        for ch in chord_chars:
            g = glyph_for(f, ch)
            # root reverts to plain root, suffix glyphs to their .safe
            # twin (identical shape), '#' to plain '#'
            back = f"{g}.safe" if ch.isalnum() and ch not in ROOTS else g
            fea += f"  sub {twin[(g, q)]} by {back};\n"
    fea += "} revert;\n"
    fea += "lookup guard {\n"
    for text, q in chord_forms:
        coloured = [twin[(glyph_for(f, ch), q)] for ch in text]
        marked = " ".join(f"{g}' lookup revert" for g in coloured)
        fea += (f"  sub {marked} "
                f"[@letters @safeLetters @digits @safeDigits {glyph_for(f, "#")}];\n")
    fea += "} guard;\n"
    fea += ("feature calt {\n  lookup protect;\n  lookup colour;\n"
            "  lookup guard;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, COLOURS)
    rename(f, family)
    f.save(out_path)
    print(out_path)
    return out_path


LINES = ["C  Am  F  G7  Cmaj7",
         "Dm  Bb  F#m  Bdim  Dsus4",
         "E  A7  D  Gmaj7  Caug  Asus2",
         "Face the music: Am I late?"]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Chords")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Chords.ttf"))
    ap.add_argument("--family", default="SmartOT Chords")
    args = ap.parse_args()
    print(build_chords(args.base, args.out, args.family))
