#!/usr/bin/env python3
"""SmartOT Formality: formal words stand wide, slang squeezes in.

Formal words (therefore, furthermore, however, nevertheless,
regarding, sincerely; Czech vážený, dovoluji) render wght 600 at
opsz 32, expanded 1.10x horizontally. Slang (yeah, gonna, wanna,
lol, cool, hey; Czech jo, hele, fakt) renders wght 300, condensed
0.85x horizontally. Everything else stays regular, so register
shows as width + weight. Text layer untouched: calt only.

Technique (variable axes): calt cannot change variation coordinates
per glyph -- and this Inter variable font has no width axis anyway
(only opsz/wght) -- so the listed words' letters are duplicated
instanced from Inter variable (base/Inter-Variable.ttf, OFL, from
google/fonts): formal at wght 600 / opsz 32 (the display optical
size) scaled x1.10 horizontally (advances included, a simulated
expanded width), slang at wght 300 / opsz 14 scaled x0.85
horizontally (simulated condensed), outlines scaled UPM 2048 ->
1000 into the base font as .formal / .slang twins (the Noto
Markdown trick). Boundary staging: (1) markMid -- a Latin
letter/digit preceded by a Latin letter/digit becomes a .mid
twin, so only a word-initial glyph stays plain; (2) markInner --
a .mid followed by another .mid becomes .inner, so only a
word-final glyph stays .mid; (3) dictWords -- a listed word is
exactly plain + .inner* + .mid, so "cooling", "heyday" and
"faktura" can never match. Lowercase, Capitalised and ALL-CAPS
forms are listed ("LOL", "Therefore", "Vážený", "Jo").

Honest limits: horizontal scaling is not a true width axis --
stems thicken/thin sideways with the letters, which reads fine at
1.10/0.85 but is a simulation; the dictionary is the 17 listed
words only, in the three listed case forms (mixed case does not
fire, and "vážená" / "dovolujeme" are not listed); short slang
collides with ordinary words -- Czech "jo" fires even as a name
("Jo"), "cool" fires for temperature, "hey" for hay-making
interjections alike; boundaries are Latin letters/digits only,
so a listed word glued to a non-Latin letter can still fire.
Size cost: 240 KB TTF / 84 KB WOFF2, +344 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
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
FORMAL = ("therefore furthermore however nevertheless regarding "
          "sincerely vážený dovoluji").split()
SLANG = "yeah gonna wanna lol cool hey jo hele fakt".split()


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


def word_chars(words):
    return "".join(dict.fromkeys(
        "".join(form for w in words for form in forms(w))))


def build_formality(base_path, out_path, family):
    f = load(base_path)
    formal = add_axis_twins(f, base_path, "formal", wght=600, opsz=32,
                            chars=word_chars(FORMAL), xscale=1.10,
                            styled_kerning=True, here=HERE)
    slang = add_axis_twins(f, base_path, "slang", wght=300,
                           chars=word_chars(SLANG), xscale=0.85,
                           styled_kerning=True, here=HERE)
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
    # styled substitution from any staged form of a listed letter;
    # a letter in both dictionaries gets one rule per lookup, and
    # dictWords picks the lookup, so there is no clash
    for lookup, twins in (("toFormal", formal), ("toSlang", slang)):
        pairs = []
        for ch, twin in twins.items():
            g = glyph_for(f, ch)
            pairs.append((g, twin))
            if g in boundary:
                pairs += [(f"{g}.mid", twin), (f"{g}.inner", twin)]
        fea += simple_lookup(lookup, pairs)
    fea += "lookup dictWords {\n"
    for words, lookup in ((FORMAL, "toFormal"), (SLANG, "toSlang")):
        for w in words:
            for form in forms(w):
                gs = [glyph_for(f, ch) for ch in form]
                if len(gs) == 1:
                    seq = gs
                else:
                    seq = [gs[0]] + [f"{g}.inner" for g in gs[1:-1]] \
                        + [f"{gs[-1]}.mid"]
                fea += "  sub " + " ".join(
                    f"{g}' lookup {lookup}" for g in seq) + ";\n"
    fea += "} dictWords;\n"
    fea += ("feature calt {\n"
            "  lookup markMid;\n  lookup markInner;\n"
            "  lookup dictWords;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "therefore sincerely vážený",
    "yeah gonna lol jo hele fakt",
    "However, dovoluji — hey, cool!",
    "cooling heyday faktura joke",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Formality")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Formality.ttf"))
    ap.add_argument("--family", default="SmartOT Formality")
    args = ap.parse_args()
    print(build_formality(args.base, args.out, args.family))
