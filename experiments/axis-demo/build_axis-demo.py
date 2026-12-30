#!/usr/bin/env python3
"""SmartOT AxisDemo: type an axis setting, the next word wears it.

Type ``wght=700 Heavy`` or ``opsz=32 Display`` and the following word
renders at that variable-font setting while the spec itself turns
blue, like syntax highlighting. Weight steps are 100..900 by 100,
optical-size steps are 14/18/22/26/32 (Inter's opsz range). The text
layer is untouched: delete the spec and the word is plain again.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so every letter/digit is duplicated instanced from Inter
variable (base/Inter-Variable.ttf, OFL) at each of the 14 settings
(9 weights at opsz 14, 5 optical sizes at wght 400), outlines scaled
UPM 2048 -> 1000 into the base font as .w100-.w900 / .o14-.o32 twins
(the Noto Markdown trick). A calt lookup first spots a literal spec
``wght=NNN `` / ``opsz=NN ``, recolours it blue and turns its
trailing space into an invisible state glyph for that setting; a
second lookup then propagates the setting through the following run
of letters/digits, swapping in that setting's twins until a space or
punctuation ends the word. Because specs are marked before
propagation runs, ``wght=700 opsz=32 Word`` works too: the second
spec is already blue twins, so the first setting stops there and the
second one styles the word.

Honest limits: only the enumerated steps exist -- wght=750 or
opsz=20 does nothing, and there is no combined wght+opsz setting for
one word (the last spec before the word wins). Exactly one space
after the value, lowercase axis names only, and only the one
following word is styled (letters incl. Czech diacritics and digits;
a hyphen or apostrophe ends the word). A spec glued to a preceding
letter (xwght=700) does not fire. Optical size at a fixed point size
is genuinely subtle -- x-height, spacing and aperture shift, the
word does not grow. Size cost: see builder report (14 twin sets).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (BLUE, add_axis_twins, composite, glyph_for,
                             load, rename, set_colr)

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
DIGITS = "0123456789"
CHARSET = LETTERS + DIGITS

# (spec text, twin suffix, wght, opsz)
SETTINGS = ([(f"wght={w}", f"w{w}", w, 14) for w in range(100, 1000, 100)]
            + [(f"opsz={o}", f"o{o}", 400, o) for o in (14, 18, 22, 26, 32)])


def cls(name, glyphs):
    glyphs = list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n"


def build_axis_demo(base_path, out_path, family):
    f = load(base_path)
    space = glyph_for(f, " ")
    plain = {c: glyph_for(f, c) for c in CHARSET}
    assert all(plain.values())

    # one instanced twin set per setting
    twins = {}
    for _spec, suffix, wght, opsz in SETTINGS:
        twins[suffix] = add_axis_twins(f, base_path, suffix, wght=wght,
                                       opsz=opsz, chars=CHARSET, styled_kerning=True, here=HERE)

    # blue twins for the spec text itself (w g h t o p s z = digits)
    layers = {}
    blue = {}
    for ch in "wghtopsz=" + DIGITS:
        g = glyph_for(f, ch)
        name = f"{g}.spec"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        layers[name] = [(g, 0)]
        blue[ch] = name

    # invisible state space per setting: carries the setting into the word
    state = {}
    for _spec, suffix, _w, _o in SETTINGS:
        name = f"{space}.ax{suffix}"
        composite(f, name, [(space, 0, 0)], f["hmtx"][space][0])
        state[suffix] = name

    fea = cls("plain", [plain[c] for c in CHARSET])
    for _spec, suffix, _w, _o in SETTINGS:
        fea += cls(f"ax{suffix}", [twins[suffix][c] for c in CHARSET
                                   if c in twins[suffix]])
    # nested single-sub lookups: spec chars -> blue, space -> state,
    # plain char -> that setting's twin
    fea += "lookup ToSpec {\n" + "".join(
        f"  sub {glyph_for(f, ch)} by {blue[ch]};\n" for ch in blue)
    fea += "} ToSpec;\n"
    for _spec, suffix, _w, _o in SETTINGS:
        fea += f"lookup ToState{suffix} {{\n  sub {space} by {state[suffix]};\n}} ToState{suffix};\n"
        fea += f"lookup To{suffix} {{\n" + "".join(
            f"  sub {plain[c]} by {twins[suffix][c]};\n"
            for c in CHARSET if c in twins[suffix])
        fea += f"}} To{suffix};\n"

    fea += "feature calt {\n"
    # stage 1: spot a literal spec, blue it, state-space after it.
    # Ignore a spec glued to a preceding letter/digit (xwght=700).
    fea += "  lookup Spec {\n"
    for spec, suffix, _w, _o in SETTINGS:
        glyphs = [glyph_for(f, c) for c in spec]
        fea += ("    ignore sub [@plain " + glyph_for(f, "_") + "] "
                + glyphs[0] + "' "
                + " ".join(glyphs[1:]) + f" {space};\n")
    for spec, suffix, _w, _o in SETTINGS:
        marked = " ".join(f"{glyph_for(f, c)}' lookup ToSpec" for c in spec)
        fea += f"    sub {marked} {space}' lookup ToState{suffix};\n"
    fea += "  } Spec;\n"
    # stage 2: propagate the setting through the following word
    fea += "  lookup Propagate {\n"
    for _spec, suffix, _w, _o in SETTINGS:
        fea += f"    sub {state[suffix]} @plain' lookup To{suffix};\n"
        fea += f"    sub @ax{suffix} @plain' lookup To{suffix};\n"
    fea += "  } Propagate;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "wght=100 Thin wght=300 Light wght=400 Regular",
    "wght=600 Semibold wght=900 Black",
    "opsz=14 Optical opsz=32 Optical",
    "wght=750 Nope, plain text stays plain.",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT AxisDemo")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-AxisDemo.ttf"))
    ap.add_argument("--family", default="SmartOT AxisDemo")
    args = ap.parse_args()
    print(build_axis_demo(args.base, args.out, args.family))
