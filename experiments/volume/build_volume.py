#!/usr/bin/env python3
"""SmartOT Volume: punctuation and stretched letters turn up the weight.

A word glued to exclamation marks gets louder with the marks: word!
wght 600, word!! wght 750 expanded x1.03, word!!! (or more) wght
900 expanded x1.06, marks included. A word with a letter repeated
3+ times in a row (nooo, yeees, pleeease) renders wght 800 expanded
x1.04. The louder treatment wins when both apply: nooo! and nooo!!
stay 800, nooo!!! goes 900. Plain words stay regular. Text layer
untouched: calt substitutions only.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so letters, digits, apostrophe, hyphen and ! are
duplicated instanced from Inter variable (base/Inter-Variable.ttf,
OFL, from google/fonts; axes wght 100-900 and opsz 14-32, no width
axis) at wght 600 / 750 / 800 / 900, opsz 14, outlines scaled UPM
2048 -> 1000 into the base font as .v600 / .v750 / .v800 / .v900
twins (the Noto Markdown trick); the slight expansion is a
horizontal outline scale simulating a width axis. Staging: (1) a
triple letter seeds .v800 and propagates through the contiguous
letter run; (2) exclamation runs are classified longest first
(!!!+ then !! then !, with the .v800 word keeping its tier against
one or two marks); (3) the mark tier propagates leftwards through
the word, one letter per lookup pass, so the lookup is applied 24
times under distinct names (feaLib deduplicates repeated
references to one lookup, which would collapse the passes).

Honest limits: marks must be glued to the word ("yes !" and a lone
"!!!" stay regular) and a normal sentence-final "!" still lifts its
word to 600; mapped common European and Vietnamese Latin letters get twins, so a word with
ä or ß breaks at that letter; the triple must be the same letter in
the same case ("nOoO" stays regular) and natural triples fire too
("brrr", "shhh"); propagation caps at about 24 letters left of the
marks (or of the triple), so a longer word is only partly loud;
digits join an exclaimed word ("abc123!") but a repeated digit
alone never seeds ("1000" stays regular); an apostrophe or hyphen
glued to an exclaimed word rides along, so the opening quote in
'yes!' bolds with the word. Size cost: 270 KB TTF / 92 KB WOFF2, +384 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import add_axis_twins, glyph_for, load, rename

HERE = os.path.dirname(os.path.abspath(__file__))
from smartot_repertoire import practical_latin

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
DIGITS = "0123456789"
# apostrophe and hyphen ride along so don't! and well-known! style
# as one word; they never seed the repeated-letter rule
WORDCHARS = LETTERS + DIGITS + "'’-"
CHARSET = WORDCHARS + "!"
TIERS = [("v600", 600, 1.0), ("v750", 750, 1.03),
         ("v800", 800, 1.04), ("v900", 900, 1.06)]
PASSES = 24


def cls(name, glyphs):
    glyphs = list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n"


def plain(f, chars):
    return [glyph_for(f, ch) for ch in dict.fromkeys(chars)
            if glyph_for(f, ch)]


def simple_lookup(name, pairs):
    out = f"lookup {name} {{\n"
    out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
    return out + f"}} {name};\n"


def build_volume(base_path, out_path, family):
    f = load(base_path)
    LETTERS = practical_latin(f)
    WORDCHARS = LETTERS + DIGITS + "'’-"
    CHARSET = WORDCHARS + "!"
    twins = {suffix: add_axis_twins(f, base_path, suffix, wght=wght,
                                    xscale=xscale, chars=CHARSET,
                                    styled_kerning=True, here=HERE)
             for suffix, wght, xscale in TIERS}
    bang = glyph_for(f, "!")
    fea = cls("letters", plain(f, LETTERS))
    fea += cls("word", plain(f, WORDCHARS))
    for suffix, _wght, _x in TIERS:
        fea += cls(suffix, [twins[suffix][c] for c in CHARSET
                            if c in twins[suffix]])
        fea += cls(suffix + "Letters",
                   [twins[suffix][c] for c in LETTERS
                    if c in twins[suffix]])
    for suffix, _wght, _x in TIERS:
        pairs = [(glyph_for(f, c), twins[suffix][c])
                 for c in twins[suffix]]
        if suffix == "v900":
            # a repeated-letter word is upgraded by !!!
            pairs += [(twins["v800"][c], twins["v900"][c])
                      for c in twins["v800"] if c in twins["v900"]]
        fea += simple_lookup("to" + suffix.capitalize(), pairs)
    # stage 1: triple letter seeds .v800, then propagate through the
    # contiguous letter run (rightwards chains in one pass, leftwards
    # is one letter per pass, hence the repeated distinct lookups)
    fea += "lookup SeedRepeat {\n"
    for ch in LETTERS:
        g = glyph_for(f, ch)
        if g:
            fea += f"  sub {g}' lookup toV800 {g} {g};\n"
            fea += f"  sub {g} {g}' lookup toV800 {g};\n"
            fea += f"  sub {g} {g} {g}' lookup toV800;\n"
    fea += "} SeedRepeat;\n"
    for i in range(PASSES):
        fea += (f"lookup SpreadRepeat{i} {{\n"
                "  sub @v800Letters @letters' lookup toV800;\n"
                "  sub @letters' lookup toV800 @v800Letters;\n"
                f"}} SpreadRepeat{i};\n")
    # stage 2: classify exclamation runs, longest first; the first
    # mark must be glued to a word letter/digit (plain or .v800)
    b900, b800, b750 = (twins[s]["!"] for s in ("v900", "v800", "v750"))
    fea += ("lookup Bang900 {\n"
        f"  sub @word {bang}' lookup toV900 {bang} {bang};\n"
        f"  sub @v800Letters {bang}' lookup toV900 {bang} {bang};\n"
        # later marks only convert behind an already-converted
        # first mark, so a lone "!!!" with no word stays regular
        f"  sub {b900} {bang}' lookup toV900 {bang};\n"
        f"  sub {b900} {b900} {bang}' lookup toV900;\n"
        "} Bang900;\n"
        # one or two marks after a .v800 word keep the louder tier
        "lookup Bang800 {\n"
        f"  sub @v800Letters {bang}' lookup toV800 {bang};\n"
        f"  sub @v800Letters {bang}' lookup toV800;\n"
        f"  sub {b800} {bang}' lookup toV800;\n"
        "} Bang800;\n"
        "lookup Bang750 {\n"
        f"  sub @word {bang}' lookup toV750 {bang};\n"
        f"  sub {b750} {bang}' lookup toV750;\n"
        "} Bang750;\n"
        "lookup Bang600 {\n"
        f"  sub @word {bang}' lookup toV600;\n"
        "} Bang600;\n")
    # stage 3: mark tier propagates leftwards through the word;
    # .v800 letters only ever upgrade to .v900 (the !!! case)
    for i in range(PASSES):
        fea += (f"lookup SpreadBang{i} {{\n"
                "  sub @word' lookup toV900 @v900;\n"
                "  sub @v800Letters' lookup toV900 @v900;\n"
                "  sub @word' lookup toV750 @v750;\n"
                "  sub @word' lookup toV600 @v600;\n"
                f"}} SpreadBang{i};\n")
    fea += "feature calt {\n  lookup SeedRepeat;\n"
    fea += "".join(f"  lookup SpreadRepeat{i};\n" for i in range(PASSES))
    fea += ("  lookup Bang900;\n  lookup Bang800;\n"
            "  lookup Bang750;\n  lookup Bang600;\n")
    fea += "".join(f"  lookup SpreadBang{i};\n" for i in range(PASSES))
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "yes! yes!! yes!!!",
    "nooo pleeease, waaaait",
    "ticho. Pozor! POZOR!! POZOR!!!",
    "hello, don't shout!",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Volume")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Volume.ttf"))
    ap.add_argument("--family", default="SmartOT Volume")
    args = ap.parse_args()
    print(build_volume(args.base, args.out, args.family))
