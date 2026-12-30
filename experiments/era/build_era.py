#!/usr/bin/env python3
"""SmartOT Era: years wear their age -- old light and small, new bold.

Four-digit years are styled by bucket: before 1900 wght 300 at
0.92 scale (small, light, old-print feel), 1900-1999 regular,
2000-2019 wght 600 expanded x1.02, 2020-2099 wght 800 at opsz 32
expanded x1.05. Text layer untouched: calt substitutions only.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so digit glyphs are duplicated instanced from Inter
variable (base/Inter-Variable.ttf, OFL, from google/fonts; axes
wght 100-900 and opsz 14-32, no width axis) at wght 300 / 600 /
800, outlines scaled UPM 2048 -> 1000 into the base font as .old /
.y600 / .y800 twins (the Noto Markdown trick). The old bucket also
scales uniformly 0.92, the newer buckets simulate a width axis
with a horizontal outline scale (xscale 1.02 / 1.05), and the
2020s use the display optical size opsz 32. Matching is four
digit-class patterns (0xxx and 1[0-8]xx, 20[01]x, 20[2-9]x) with
ignore-rule guards: a letter, digit or underscore glued to either
side blocks the match, so five-digit numbers and identifiers stay
regular, and a decimal tail blocks it too ("2026.5" is a number,
not a year).

Honest limits: any four-digit number is read as a year, so "1500
Kč" goes light and small and "2500" stays regular only because
2100 and later are outside the buckets (future years past 2099 and
amounts alike); three-digit years ("848") and years with era marks
("1348 AD" styles the digits only) get no special treatment beyond
the bucket; "12.2026" reads as the year 2026, and a range like
"1918-89" styles only the full year. Size cost: 223 KB TTF / 80 KB WOFF2, +30 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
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
# (suffix, wght, opsz, scale, xscale, digit-class pattern)
BUCKETS = [
    ("old", 300, 14, 0.92, 1.0, ["d0", "digit", "digit", "digit"]),
    ("old", 300, 14, 0.92, 1.0, ["d1", "d08", "digit", "digit"]),
    ("y600", 600, 14, 1.0, 1.02, ["d2", "d0", "d01", "digit"]),
    ("y800", 800, 32, 1.0, 1.05, ["d2", "d0", "d29", "digit"]),
]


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


def build_era(base_path, out_path, family):
    f = load(base_path)
    twins = {}
    for suffix, wght, opsz, scale, xscale, _pat in BUCKETS:
        if suffix not in twins:
            twins[suffix] = add_axis_twins(
                f, base_path, suffix, wght=wght, opsz=opsz, scale=scale,
                xscale=xscale, chars=DIGITS, styled_kerning=True, here=HERE)
    fea = cls("digit", plain(f, DIGITS))
    fea += cls("d0", plain(f, "0")) + cls("d1", plain(f, "1"))
    fea += cls("d2", plain(f, "2")) + cls("d08", plain(f, "012345678"))
    fea += cls("d01", plain(f, "01")) + cls("d29", plain(f, "23456789"))
    fea += cls("sep", plain(f, ".,"))
    # boundary guard: letter/digit/underscore glued to either side
    # means a longer number or an identifier, not a year; twins are
    # included so an already-styled neighbour still counts
    alnum = (plain(f, LOWER + UPPER + DIGITS + "_")
             + [g for tw in twins.values() for g in tw.values()])
    fea += cls("alnum", alnum)
    for suffix in twins:
        fea += simple_lookup("to" + suffix.capitalize(),
                             [(glyph_for(f, c), twins[suffix][c])
                              for c in twins[suffix]])
    fea += "lookup EraYears {\n"
    for suffix, _w, _o, _s, _x, pat in BUCKETS:
        lookup = "to" + suffix.capitalize()
        rest = " ".join("@" + c for c in pat[1:])
        # ignore rules first, anchored on the first digit
        fea += f"  ignore sub @alnum @{pat[0]}' {rest};\n"
        fea += f"  ignore sub @{pat[0]}' {rest} @alnum;\n"
        fea += f"  ignore sub @{pat[0]}' {rest} @sep @digit;\n"
        marked = " ".join(f"@{c}' lookup {lookup}" for c in pat)
        fea += f"  sub {marked};\n"
    fea += "} EraYears;\n"
    fea += "feature calt {\n  lookup EraYears;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "1348  1918  1989  2010  2026",
    "1066, 1848, 1968, 2004, 2024",
    "Praha 1348, republika 1918, dnes 2026",
    "12345 and 999 stay plain",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Era")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Era.ttf"))
    ap.add_argument("--family", default="SmartOT Era")
    args = ap.parse_args()
    print(build_era(args.base, args.out, args.family))
