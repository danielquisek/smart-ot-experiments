#!/usr/bin/env python3
"""SmartOT ReadingLevel: word length you can see.

Short words (1-3 letters) render wght 300 light; long words
(9+ letters) render wght 600 with a uniform mono advance, a
technical/code feel; mid-length words (4-8 letters) stay regular.
Pure length rule, no dictionary. Text layer untouched: calt only.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so Latin letters are duplicated instanced from Inter
variable (base/Inter-Variable.ttf, OFL, from google/fonts) at
wght 300 / opsz 14 as .light twins and at wght 600 / opsz 14 as
.mono twins with a uniform 680-unit advance (outlines centred in
the cell, with wide glyph outlines fitted to the cell so W/m cannot overlap -- simulated
mono, the Noto Markdown trick), outlines scaled UPM 2048 -> 1000.
Staging: (1) markMid -- a Latin letter preceded by a Latin letter
becomes a .mid twin, so only a run-initial letter stays plain;
(2) markInner -- a .mid followed by another .mid becomes .inner,
so only a run-final letter stays .mid; a run is then exactly
plain + .inner* + .mid (or a lone plain). (3) classifyLong -- a
plain letter followed by 8 marked letters starts a 9+ run and
turns .mono; (4) propagateMono spreads .mono rightwards through
the marked letters in one pass, so there is no length cap;
(5) short3 / short2 / short1 turn exact 3-, 2- and 1-letter runs
.light (separate lookups: short1 needs ignore rules so a lone
letter is not the start of a longer run).

Honest limits: length is letter-run length -- hyphen and
apostrophe split a word and each part is judged alone
("mother-in-law": mother regular, in/law light; "don't": don and
t both light, apostrophe regular; "photosynthesis-based": mono
+ regular), and digits split runs too ("abc123": abc light, the
digits regular); this is mono-spaced Inter, not a real monospace
design, and the uniform advance makes long words much wider than
the same word set normally; only the Latin letter set (incl.
Czech diacritics) is measured -- a run containing a non-Latin
letter is judged as its Latin parts; length is a crude proxy for
difficulty ("strengths" is mono, "queue" is regular).
Size cost: 263 KB TTF / 88 KB WOFF2, +500 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import add_axis_twins, composite, glyph_for, load, rename
from smartot_repertoire import cased_letters

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýžàâäèêëìîïòôöùûüÿñçßæøå'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ'
LETTERS = LOWER + UPPER
MONO_ADV = 680
LONG_MIN = 9
SHORT_MAX = 3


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


def build_reading_level(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f, scripts=("LATIN",))
    light = add_axis_twins(f, base_path, "light", wght=300,
                           chars=LETTERS, here=HERE, styled_kerning=True)
    mono = add_axis_twins(f, base_path, "mono", wght=600,
                          chars=LETTERS, mono_adv=MONO_ADV, here=HERE, styled_kerning=True, fit_mono=True)
    letters = plain(f, LETTERS)
    for g in letters:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.mid", [(g, 0, 0)], adv)
        composite(f, f"{g}.inner", [(g, 0, 0)], adv)
    mid = [f"{g}.mid" for g in letters]
    inner = [f"{g}.inner" for g in letters]
    fea = (cls("letters", letters) + cls("mid", mid)
           + cls("inner", inner) + cls("marked", inner + mid)
           + cls("wordAll", letters + mid)
           + cls("mono", [mono[c] for c in LETTERS if c in mono]))
    fea += ("lookup markMid {\n"
            + "".join(f"  sub @wordAll {g}' by {g}.mid;\n"
                      for g in letters)
            + "} markMid;\n")
    fea += ("lookup markInner {\n"
            + "".join(f"  sub {g}.mid' @mid by {g}.inner;\n"
                      for g in letters)
            + "} markInner;\n")
    for lookup, twins in (("toLight", light), ("toMono", mono)):
        pairs = []
        for ch, twin in twins.items():
            g = glyph_for(f, ch)
            pairs += [(g, twin), (f"{g}.mid", twin),
                      (f"{g}.inner", twin)]
        fea += simple_lookup(lookup, pairs)
    # long: run-initial plain + 8 marked letters = 9+ letters,
    # then propagate rightwards through the rest of the run
    fea += ("lookup classifyLong {\n"
            "  sub @letters' lookup toMono"
            + " @marked" * (LONG_MIN - 1) + ";\n"
            "} classifyLong;\n")
    fea += ("lookup propagateMono {\n"
            "  sub @mono @marked' lookup toMono;\n"
            "} propagateMono;\n")
    # short: exact run lengths 3, 2, 1 (mid = run-final letter)
    fea += ("lookup short3 {\n"
            "  sub @letters' lookup toLight @inner' lookup toLight"
            " @mid' lookup toLight;\n"
            "} short3;\n")
    fea += ("lookup short2 {\n"
            "  sub @letters' lookup toLight @mid' lookup toLight;\n"
            "} short2;\n")
    fea += ("lookup short1 {\n"
            "  ignore sub @letters' @marked;\n"
            "  sub @letters' lookup toLight;\n"
            "} short1;\n")
    fea += ("feature calt {\n"
            "  lookup markMid;\n  lookup markInner;\n"
            "  lookup classifyLong;\n  lookup propagateMono;\n"
            "  lookup short3;\n  lookup short2;\n  lookup short1;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "a cat sat, photosynthesis complicated",
    "the quick brown fox jumps over",
    "mother-in-law don't abc123 x",
    "příliš žluťoučký kůň úpěl ďábelské",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT ReadingLevel")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-ReadingLevel.ttf"))
    ap.add_argument("--family", default="SmartOT ReadingLevel")
    args = ap.parse_args()
    print(build_reading_level(args.base, args.out, args.family))
