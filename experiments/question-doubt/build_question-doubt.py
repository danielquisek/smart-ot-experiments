#!/usr/bin/env python3
"""SmartOT QuestionDoubt: doubt leans, light and unsure.

Doubt words (maybe, perhaps, possibly, probably, unsure, guess;
Czech možná, asi, snad) and every question mark render wght 300
with a shear slant. The word before a "?" is NOT slanted unless it
is itself a doubt word -- only the "?" leans, which keeps ordinary
questions ("Really?") upright apart from the mark. Text layer
untouched: calt substitutions only.

Technique (variable axes): calt cannot change variation coordinates
per glyph -- and this Inter variable font has no ital axis anyway
(only opsz/wght) -- so the doubt-word letters and "?" / "¿" are
duplicated instanced from Inter variable (base/Inter-Variable.ttf,
OFL, from google/fonts) at wght 300 / opsz 14 and sheared
(x += 0.18*y, about 10 degrees, an oblique approximation of
italic), outlines scaled UPM 2048 -> 1000 into the base font as
.doubt twins (the Noto Markdown trick). Boundary staging:
(1) markMid -- a Latin letter/digit preceded by a Latin
letter/digit becomes a .mid twin, so only a word-initial glyph
stays plain; (2) markInner -- a .mid followed by another .mid
becomes .inner, so only a word-final glyph stays .mid;
(3) dictWords -- a doubt word is exactly plain + .inner* + .mid,
so "guessed", "maybeish" and "asistent" can never match.
Lowercase, Capitalised and ALL-CAPS forms are listed.

Honest limits: shear is not a true italic (letterforms do not
change, just lean). The shear is centred, sidebearings protect
slanted contours, and kerning follows the original light Inter instance; the dictionary is the nine
listed words only ("perhaps" leans, "perchance" does not), in the
three listed case forms (mixed case like "mAyBe" does not);
boundaries are Latin letters/digits only, so a doubt word glued
to a non-Latin letter can still fire; every "?" leans, including
in "what??" and after a confident statement.
Size cost: 236 KB TTF / 82 KB WOFF2, +308 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import add_axis_twins, composite, glyph_for, load, rename

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýžàâäèêëìîïòôöùûüÿñçßæøå'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ'
LETTERS = LOWER + UPPER
DIGITS = "0123456789"
WORDS = ("maybe perhaps possibly probably unsure guess "
         "možná asi snad").split()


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


def forms(word):
    return (word, word.capitalize(), word.upper())


def build_question_doubt(base_path, out_path, family):
    f = load(base_path)
    chars = "".join(dict.fromkeys(
        "".join(form for w in WORDS for form in forms(w)) + "?¿"))
    twins = add_axis_twins(f, base_path, "doubt", wght=300, shear=0.18,
                           chars=chars, here=HERE, styled_kerning=True, slant_spacing=True)
    # boundary staging twins (regular outlines, distinct glyphs)
    boundary = plain(f, LETTERS + DIGITS)
    for g in boundary:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.mid", [(g, 0, 0)], adv)
        composite(f, f"{g}.inner", [(g, 0, 0)], adv)
    mid = [f"{g}.mid" for g in boundary]
    fea = cls("wordAll", boundary + mid) + cls("mid", mid)
    fea += ("lookup markMid {\n"
            + "".join(f"  sub @wordAll {g}' by {g}.mid;\n"
                      for g in boundary)
            + "} markMid;\n")
    fea += ("lookup markInner {\n"
            + "".join(f"  sub {g}.mid' @mid by {g}.inner;\n"
                      for g in boundary)
            + "} markInner;\n")
    # styled substitution from any staged form of a doubt letter
    pairs = []
    for ch, twin in twins.items():
        g = glyph_for(f, ch)
        pairs.append((g, twin))
        if g in boundary:
            pairs += [(f"{g}.mid", twin), (f"{g}.inner", twin)]
    fea += simple_lookup("toDoubt", pairs)
    fea += "lookup dictWords {\n"
    for w in WORDS:
        for form in forms(w):
            gs = [glyph_for(f, ch) for ch in form]
            seq = [gs[0]] + [f"{g}.inner" for g in gs[1:-1]] \
                + [f"{gs[-1]}.mid"]
            fea += "  sub " + " ".join(
                f"{g}' lookup toDoubt" for g in seq) + ";\n"
    fea += "} dictWords;\n"
    fea += ("lookup questionMark {\n"
            + "".join(f"  sub {glyph_for(f, ch)}' lookup toDoubt;\n"
                      for ch in "?¿" if ch in twins)
            + "} questionMark;\n")
    fea += ("feature calt {\n"
            "  lookup markMid;\n  lookup markInner;\n"
            "  lookup dictWords;\n  lookup questionMark;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "maybe perhaps possibly? asi možná?",
    "Probably unsure, I guess. Snad?",
    "Really? This stays upright?",
    "guessed maybeish asistent snadný",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT QuestionDoubt")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-QuestionDoubt.ttf"))
    ap.add_argument("--family", default="SmartOT QuestionDoubt")
    args = ap.parse_args()
    print(build_question_doubt(args.base, args.out, args.family))
