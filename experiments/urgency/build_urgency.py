#!/usr/bin/env python3
"""SmartOT Urgency: urgent words swell bold, calm words shrink light.

A fixed bilingual word list drives the axes: urgent words (urgent,
asap, now, deadline, immediately, hurry, critical, emergency, today
and Czech ihned, hned, rychle, pozor, termín) render wght 800
expanded x1.08; calm words (calm, relax, later, slowly, gentle,
whenever and Czech klid, pomalu, později) render wght 300 condensed
x0.92. Everything else stays regular. Text layer untouched: calt
substitutions only.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so the letters of the listed words are duplicated
instanced from Inter variable (base/Inter-Variable.ttf, OFL, from
google/fonts; axes wght 100-900 and opsz 14-32, no width axis) at
wght 800 / 300, opsz 14, outlines scaled UPM 2048 -> 1000 into the
base font as .urg / .calm twins (the Noto Markdown trick). Width is
simulated with a horizontal outline scale (xscale 1.08 / 0.92,
advances scaled to match), since Inter has no width axis to
instance. Matching is one contextual rule per word in lowercase,
Capitalised and UPPER form, longest first, with ignore-rule guards
so a listed word inside a longer word never fires ("snow" and
"nowadays" stay regular, "ihned" wins over the "hned" inside it).

Honest limits: the list is the whole intelligence -- unlisted
urgency ("fire!", "quick!") stays regular and listed words fire in
any context ("a calm deadline" gets both treatments); only the
three case forms match, so "UrGeNt" and "ASAP."-style mixed case
stay regular (trailing punctuation is fine); a hyphen or apostrophe
counts as a word boundary ("deadline-driven" fires, "now's" too),
but a digit or underscore glued to the word blocks it ("now2",
"urgent_now" stay regular). Size cost: 236 KB TTF / 85 KB WOFF2, +88 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import add_axis_twins, glyph_for, load, rename

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýžàâäèêëìîïòôöùûüÿñçßæøå'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ'
DIGITS = "0123456789"
URGENT = ["urgent", "asap", "now", "deadline", "immediately", "hurry",
          "critical", "emergency", "today",
          "ihned", "hned", "rychle", "pozor", "termín"]
CALM = ["calm", "relax", "later", "slowly", "gentle", "whenever",
        "klid", "pomalu", "později"]


def variants(word):
    """Lowercase, Capitalised and UPPER forms of a listed word."""
    return [word, word.capitalize(), word.upper()]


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


def build_urgency(base_path, out_path, family):
    f = load(base_path)
    urg_forms = [v for w in URGENT for v in variants(w)]
    calm_forms = [v for w in CALM for v in variants(w)]
    urg = add_axis_twins(f, base_path, "urg", wght=800, xscale=1.08,
                         chars="".join(urg_forms), styled_kerning=True, here=HERE)
    calm = add_axis_twins(f, base_path, "calm", wght=300, xscale=0.92,
                          chars="".join(calm_forms), styled_kerning=True, here=HERE)
    # boundary guard: a letter, digit or underscore glued to either
    # side means the listed word is part of a longer word; twins are
    # included so an already-styled neighbour still counts
    alnum = (plain(f, LOWER + UPPER + DIGITS + "_")
             + list(urg.values()) + list(calm.values()))
    fea = cls("alnum", alnum)
    fea += simple_lookup("toUrg", [(glyph_for(f, c), urg[c]) for c in urg])
    fea += simple_lookup("toCalm", [(glyph_for(f, c), calm[c])
                                    for c in calm])
    fea += "lookup UrgencyWords {\n"
    forms = ([(w, "toUrg") for w in urg_forms]
             + [(w, "toCalm") for w in calm_forms])
    for word, lookup in sorted(forms, key=lambda t: -len(t[0])):
        glyphs = [glyph_for(f, c) for c in word]
        rest = " ".join(glyphs[1:])
        # ignore rules first, anchored on the first glyph: glued to
        # a longer word on either side, the word must not fire
        fea += f"  ignore sub @alnum {glyphs[0]}' {rest};\n"
        fea += f"  ignore sub {glyphs[0]}' {rest} @alnum;\n"
        marked = " ".join(f"{g}' lookup {lookup}" for g in glyphs)
        fea += f"  sub {marked};\n"
    fea += "} UrgencyWords;\n"
    fea += "feature calt {\n  lookup UrgencyWords;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "urgent: send it now, deadline today.",
    "relax, later, calm and gentle.",
    "Pozor, ihned! Hned, rychle, termín!",
    "klid, pomalu, později, whenever",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Urgency")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Urgency.ttf"))
    ap.add_argument("--family", default="SmartOT Urgency")
    args = ap.parse_args()
    print(build_urgency(args.base, args.out, args.family))
