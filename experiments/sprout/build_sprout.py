#!/usr/bin/env python3
"""SmartOT Sprout: spring words grow shoots and roots.

Seventy-four spring and nature words -- forty-four English (spring,
rain, sunshine, seed, sprout, tulip, bloom, meadow, bee and their
kin) and thirty Czech (jaro, semínko, květ, strom, včela, motýl,
louka, řeka, hnízdo and their kin) -- turn green
and grow: a shoot with two leaves rises from the top of every letter,
taller towards the end of the word as if the word itself were
growing left to right, and brown roots branch below the baseline.
Every other word stays plain ink, so in an ordinary sentence only
the spring words sprout.

Mechanism: calt + COLR/CPAL, text layer untouched. The listed words
(lowercase, Capitalised and UPPER forms) are matched by one
contextual rule each, longest first, with ignore-rule guards so a
listed word inside a longer word never fires ("greenhouse" and
"seeding" stay plain). Letters of listed words swap for twins by
growth stage (first letter seedling, second taller, third on full):
a composite of the plain letter, a shoot glyph drawn at that
letter's own top and a root glyph under its centre; COLR layers
colour the letter green by stage, the shoot bright green and the
roots brown. Where COLR is unsupported the shoots and roots still
show, in the text colour.

Honest limits: the list is the whole intelligence -- unlisted nature
("oak", "pond", "April") stays plain, listed words sprout in
any context ("spring" the coil included),
and only the three case forms match, so "SpRiNg" stays plain; a
hyphen or apostrophe counts as a word boundary ("spring-clean"
sprouts), but a digit or underscore glued to the word blocks it
("spring2" stays plain); roots hang below the baseline, so tight
line spacing can clip them or tangle with the line below.
Size cost: 275 KB TTF / 89 KB WOFF2 (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import add_glyph, composite, glyph_for, load, rename, set_colr

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
DIGITS = "0123456789"
WORDS = ["spring", "rain", "sunshine", "sun", "warm", "breeze",
         "seed", "seeds", "sprout", "sprouts", "shoot", "shoots",
         "root", "roots", "garden", "grass", "green",
         "leaf", "leaves", "bud", "buds", "bloom", "blooms", "blossom",
         "flower", "flowers", "tulip", "tulips",
         "daisy", "daisies", "meadow", "meadows", "forest", "tree",
         "trees", "river", "grow", "grows", "growing", "bee", "bees",
         "bird", "birds", "nest",
         # Czech nature words, same artwork and case forms
         "jaro", "semínko", "květ", "list", "strom", "zahrada",
         "déšť", "slunce", "včela", "motýl", "tráva", "kořen",
         "pupen", "rosa", "louka", "les", "řeka", "pták", "hnízdo",
         "vejce", "sníh", "led", "vítr", "mrak", "duha", "houba",
         "mech", "kapradí", "žalud", "šiška"]
STAGES = 3  # growth stages by letter position: 0, 1, 2+
SHOOT_H = {0: 110, 1: 165, 2: 220}
ROOT_H = {0: 110, 1: 145, 2: 180}
# COLR palette: letter green per stage, then shoot, then roots
PALETTE = [(0x2E, 0x6B, 0x34, 0xFF), (0x25, 0x7A, 0x38, 0xFF),
           (0x1B, 0x8A, 0x3C, 0xFF), (0x35, 0xB5, 0x58, 0xFF),
           (0x7A, 0x4A, 0x26, 0xFF)]


def variants(word):
    """Lowercase, Capitalised and UPPER forms of a listed word."""
    return list(dict.fromkeys([word.lower(), word.capitalize(),
                               word.upper()]))


def shoot_glyph(f, name, cx, top, stage):
    """Stem rising from the letter top with two leaves."""
    h = SHOOT_H[stage]
    leaf = 48 + 22 * stage  # leaf reach sideways
    pen = TTGlyphPen(None)
    # stem: a tapered quad leaning slightly right as it grows
    sway = 8 * stage
    pen.moveTo((cx - 15, top - 18))
    pen.lineTo((cx + sway - 8, top + h))
    pen.lineTo((cx + sway + 8, top + h))
    pen.lineTo((cx + 15, top - 18))
    pen.closePath()
    # leaves: pointed ovals either side of the stem tip
    for sign in (-1, 1):
        base_y = top + h * (0.52 if sign < 0 else 0.72)
        tip = (cx + sway + sign * leaf, base_y + 30 + 10 * stage)
        pen.moveTo((cx + sway, base_y))
        pen.lineTo((cx + sway + sign * leaf * 0.55, base_y + 34 + 8 * stage))
        pen.lineTo(tip)
        pen.lineTo((cx + sway + sign * leaf * 0.5, base_y - 6))
        pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0, lsb=int(cx - leaf))


def root_glyph(f, name, cx, stage):
    """Three tapered roots branching below the baseline."""
    h = ROOT_H[stage]
    pen = TTGlyphPen(None)
    for dx, length, half in ((-92, 0.72, 17), (0, 1.0, 21), (92, 0.8, 17)):
        pen.moveTo((cx + dx * 0.25 - half, 14))
        pen.lineTo((cx + dx, -h * length))
        pen.lineTo((cx + dx * 0.25 + half, 14))
        pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0, lsb=int(cx - 76))


def build_sprout(base_path, out_path, family):
    f = load(base_path)
    forms = [v for w in WORDS for v in variants(w)]
    chars = sorted(set("".join(forms)))
    plain = {c: glyph_for(f, c) for c in chars}
    adv = {c: f["hmtx"][plain[c]][0] for c in chars}
    layers = {}
    twins = {}  # (char, growth stage) -> twin name
    for ch in chars:
        g = plain[ch]
        gl = f["glyf"][g]
        gl.recalcBounds(f["glyf"])
        cx = (gl.xMin + gl.xMax) / 2
        top = min(gl.yMax, 725)
        for stage in range(STAGES):
            shoot = shoot_glyph(f, f"{g}.shoot{stage}", cx, top, stage)
            root = root_glyph(f, f"{g}.root{stage}", cx, stage)
            name = f"{g}.spr{stage}"
            composite(f, name, [(g, 0, 0), (shoot, 0, 0), (root, 0, 0)],
                      adv[ch])
            layers[name] = [(g, stage), (shoot, 3), (root, 4)]
            twins[(ch, stage)] = name

    def cls(name, glyphs):
        glyphs = list(dict.fromkeys(g for g in glyphs if g))
        return f"@{name} = [{' '.join(glyphs)}];\n"

    # boundary guard: a letter, digit or underscore glued to either
    # side means the listed word is part of a longer word; twins are
    # included so an already-sprouted neighbour still counts
    alnum = ([glyph_for(f, c) for c in LOWER + UPPER + DIGITS + "_"]
             + list(twins.values()))
    fea = cls("alnum", alnum)
    for stage in range(STAGES):
        fea += f"lookup toSpr{stage} {{\n" + "".join(
            f"  sub {plain[c]} by {twins[(c, stage)]};\n" for c in chars)
        fea += f"}} toSpr{stage};\n"
    fea += "lookup SproutWords {\n"
    for word in sorted(forms, key=lambda w: -len(w)):
        glyphs = [glyph_for(f, c) for c in word]
        rest = " ".join(glyphs[1:])
        fea += f"  ignore sub @alnum {glyphs[0]}' {rest};\n"
        fea += f"  ignore sub {glyphs[0]}' {rest} @alnum;\n"
        marked = " ".join(
            f"{g}' lookup toSpr{min(i, STAGES - 1)}"
            for i, g in enumerate(glyphs))
        fea += f"  sub {marked};\n"
    fea += "} SproutWords;\n"
    fea += "feature calt {\n  lookup SproutWords;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "words:", len(WORDS), "twins:", len(twins),
          "glyphs:", len(f.getGlyphOrder()))
    return out_path


SAMPLE = "Spring rain, warm sunshine, seeds sprout, tulips bloom."
LINES = ["Spring rain, warm sunshine,",
         "seeds sprout, tulips bloom,",
         "green leaves grow, bees nest."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Sprout")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Sprout.ttf"))
    ap.add_argument("--family", default="SmartOT Sprout")
    args = ap.parse_args()
    print(build_sprout(args.base, args.out, args.family))
