#!/usr/bin/env python3
"""SmartOT HeadingOptical: "# " lines become optical-size headings.

Text after a "# " trigger (up to 40 chars) renders with opsz 32 +
wght 700 twins scaled 1.15x; the # dims pale. Text layer untouched:
delete the # and it is plain text again, copy keeps the markdown.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so glyphs are duplicated instanced from Inter variable
(base/Inter-Variable.ttf, OFL, from google/fonts) at wght 700 /
opsz 32 (the display optical size: tighter spacing, finer detail),
outlines scaled UPM 2048 -> 1000 and a further 1.15x into the base
font as .head twins (the Noto Markdown trick). Matching is chunked
contextual rules, one per heading length 40..1 (longest first), so
the 40-char propagation cap is exact.

Honest limits: a font cannot see line starts, so "# " triggers
anywhere -- "issue # 5 fixed" styles "5 fixed" as a heading; only
the single-# form works ("## " does not); a heading longer than 40
chars, or body text in the same shaping run after a short heading,
is styled for the first 40 chars after "# " and then stops; line
height does not grow with the 1.15x glyphs, so tight leading can
clip; characters outside the twin set (mapped Latin letters including precomposed accents, digits, basic punctuation) end the heading early.
Size cost: 247 KB TTF / 85 KB WOFF2, +179 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import add_axis_twins, composite, glyph_for, load, rename, set_colr

HERE = os.path.dirname(os.path.abspath(__file__))
PALE = (0xBE, 0xBE, 0xC9, 0xFF)
from smartot_repertoire import cased_letters

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýžàâäèêëìîïòôöùûüÿñçßæøå'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ'
LETTERS = LOWER + UPPER
DIGITS = "0123456789"
PUNCT = '.,;:!?()[]{}-–—/&%@#*+=<>|~^_$€£\'’‘“”„«»`"'
CHARSET = LETTERS + DIGITS + PUNCT + " "


def dim_twin(f, ch, layers):
    """Pale COLR twin of a marker glyph; palette index 0 must be PALE."""
    gname = glyph_for(f, ch)
    name = f"{gname}.dim"
    composite(f, name, [(gname, 0, 0)], f["hmtx"][gname][0])
    layers[name] = [(gname, 0)]
    return name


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


def span_content(n, twin_lookup):
    """Marked content glyphs for a span of n chars (non-space at edges)."""
    if n == 1:
        return [f"@edge' lookup {twin_lookup}"]
    return ([f"@edge' lookup {twin_lookup}"]
            + [f"@content' lookup {twin_lookup}"] * (n - 2)
            + [f"@edge' lookup {twin_lookup}"])


CAP = 40


def build_heading_optical(base_path, out_path, family):
    f = load(base_path)
    LOWER = cased_letters(f, scripts=("LATIN",), case="lower")
    UPPER = cased_letters(f, scripts=("LATIN",), case="upper")
    LETTERS = LOWER + UPPER
    CHARSET = LETTERS + DIGITS + PUNCT + " "
    twins = add_axis_twins(f, base_path, "head", wght=700, opsz=32,
                           scale=1.15, chars=CHARSET, styled_kerning=True, here=HERE)
    layers = {}
    dim_twin(f, "#", layers)
    edge = plain(f, "".join(c for c in CHARSET if c not in "# "))
    content = edge + plain(f, " ")
    fea = cls("edge", edge) + cls("content", content)
    fea += simple_lookup("toHead", [(glyph_for(f, c), twins[c])
                                    for c in twins])
    fea += simple_lookup("toDim", [(glyph_for(f, "#"),
                                    glyph_for(f, "#") + ".dim")])
    fea += "feature calt {\n"
    # chunked by heading length, longest first (propagation cap 40);
    # no closing marker, so the longest available length wins
    fea += "  lookup Heading {\n"
    hash_g, space = glyph_for(f, "#"), glyph_for(f, " ")
    # only the single-# form: a # directly after another # cannot trigger
    fea += f"    ignore sub {hash_g} {hash_g}' {space};\n"
    for n in range(CAP, 0, -1):
        body = [f"@edge' lookup toHead"] + \
            [f"@content' lookup toHead"] * (n - 1)
        fea += (f"    sub {hash_g}' lookup toDim {space}' lookup toHead "
                + " ".join(body) + ";\n")
    fea += "  } Heading;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [PALE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "# Chapter heading",
    "Ordinary text under the heading.",
    "# Second heading 123",
    "Price # 5 is not a heading (approx)",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT HeadingOptical")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-HeadingOptical.ttf"))
    ap.add_argument("--family", default="SmartOT HeadingOptical")
    args = ap.parse_args()
    print(build_heading_optical(args.base, args.out, args.family))
