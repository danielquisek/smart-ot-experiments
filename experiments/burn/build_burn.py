#!/usr/bin/env python3
"""SmartOT Burn: sentences char from the edges in, then turn to ash.

The first and last letter of every word glow ember orange (with a
few sparks above them early on) while the centre letters are
charred near-black, as if each word were burning in from both ends.
Word by word through the sentence the fire dies: the embers dull
through rust to grey and the centres lighten, until the sixth word
on is uniform ash grey. A full stop, question or exclamation mark
relights the next sentence. It is position, not meaning: the font
cannot tell a fire from a shopping list, so any sentence burns.

Mechanism: calt + COLR/CPAL, text layer untouched. encoded Latin, Greek and Cyrillic letters are seeded to identical .seed twins and boundary
characters (space, punctuation, quotes, brackets) get state twins
that carry the next word's burn stage; one left-to-right scan then
decides each letter from its neighbours: a seed behind a boundary
state or at the start of a run is a first letter (ember), a seed
behind a letter and in front of a boundary is a last letter (ember),
any other seed behind a letter is a centre (char). The boundary
after a word increments the stage (capped at 5, ash); sentence
punctuation resets it to 0, apostrophes and hyphens keep it. COLR
layers colour letters by stage and role and the sparks amber; where
COLR is unsupported the sparks still show, in the text colour.

Honest limits: only encoded Latin, Greek and Cyrillic letters burn, and a digit or an
unsupported letter resets the sentence count; the last word
of a text needs trailing punctuation for its final letter to glow
(without it the letter is treated as a centre); apostrophes and
hyphens split a word into two burning pieces ("don't" glows at d, n
and t); one- and two-letter words are all ember, with no centre;
the stage caps at the sixth word, so long sentences stay ash until
the next full stop; a forced line break (and in some engines a soft
wrap) relights the fire at the start of the next line.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import add_glyph, composite, glyph_for, load, rename, set_colr

from smartot_repertoire import cased_letters

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
ENDERS = '.!?'
KEEPERS = "'’-"
BOUNDARY = " .,!?;:'’‘“”\"()-—–/"
STAGES = 6  # word stages 0 (fresh fire) .. 5 (ash)
# COLR palette: (edge, centre) per stage, then the sparks
PALETTE = [(0xFF, 0x6A, 0x00, 0xFF), (0x17, 0x10, 0x0B, 0xFF),
           (0xE6, 0x51, 0x00, 0xFF), (0x24, 0x1A, 0x12, 0xFF),
           (0xC7, 0x43, 0x1F, 0xFF), (0x3A, 0x2E, 0x28, 0xFF),
           (0xB8, 0x4A, 0x20, 0xFF), (0x4A, 0x3A, 0x30, 0xFF),
           (0xA8, 0x5A, 0x38, 0xFF), (0x65, 0x58, 0x4F, 0xFF),
           (0xA8, 0xA2, 0x9B, 0xFF), (0xA8, 0xA2, 0x9B, 0xFF),
           (0xFF, 0xB0, 0x3A, 0xFF)]
SPARKS = {0: 3, 1: 2, 2: 1}  # spark dots above edge letters, by stage


def spark_glyph(f, name, cx, top, stage):
    """Small ember dots rising above an edge letter."""
    pen = TTGlyphPen(None)
    spots = [(cx - 66, top + 84, 36), (cx + 12, top + 146, 28),
             (cx + 76, top + 62, 22)][:SPARKS[stage]]
    for x, y, r in spots:
        pen.moveTo((x, y + r))
        pen.lineTo((x + r, y))
        pen.lineTo((x, y - r))
        pen.lineTo((x - r, y))
        pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0, lsb=int(cx - 89))


def build_burn(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f)
    plain = {c: glyph_for(f, c) for c in LETTERS + BOUNDARY}
    adv = {c: f["hmtx"][plain[c]][0] for c in plain}
    layers = {}
    twins = {}  # (char, stage, role) -> twin name; role e=edge, c=centre
    for ch in LETTERS:
        g = plain[ch]
        gl = f["glyf"][g]
        gl.recalcBounds(f["glyf"])
        cx = (gl.xMin + gl.xMax) / 2
        top = min(gl.yMax, 768)
        for stage in range(STAGES):
            for role in "ec":
                name = f"{g}.b{stage}{role}"
                parts = [(g, 0, 0)]
                layer = [(g, stage * 2 + (0 if role == "e" else 1))]
                if role == "e" and stage in SPARKS:
                    spark = spark_glyph(f, f"{g}.spark{stage}", cx, top, stage)
                    parts.append((spark, 0, 0))
                    layer.append((spark, len(PALETTE) - 1))
                composite(f, name, parts, adv[ch])
                layers[name] = layer
                twins[(ch, stage, role)] = name
    # seed twins for letters; state twins for boundary characters
    # (a boundary twin .w<stage> means "the next word burns at stage")
    for ch in LETTERS:
        composite(f, f"{plain[ch]}.seed", [(plain[ch], 0, 0)], adv[ch])
    for ch in BOUNDARY:
        if ch in ENDERS:
            # colour remembers the finished sentence's stage, while
            # the state it hands on is always a fresh stage 0
            for stage in range(STAGES):
                name = f"{plain[ch]}.w0s{stage}"
                composite(f, name, [(plain[ch], 0, 0)], adv[ch])
                layers[name] = [(plain[ch], stage * 2 + 1)]
        else:
            for stage in range(STAGES):
                name = f"{plain[ch]}.w{stage}"
                composite(f, name, [(plain[ch], 0, 0)], adv[ch])
                layers[name] = [(plain[ch], stage * 2 + 1)]

    def cls(name, glyphs):
        glyphs = list(dict.fromkeys(g for g in glyphs if g))
        return f"@{name} = [{' '.join(glyphs)}];\n"

    fea = cls("seed", [f"{plain[c]}.seed" for c in LETTERS])
    fea += cls("plainE", [plain[c] for c in ENDERS])
    fea += cls("plainK", [plain[c] for c in KEEPERS])
    fea += cls("plainB", [plain[c] for c in BOUNDARY
                          if c not in ENDERS + KEEPERS])
    # what may follow a last letter: a boundary, or a digit (which
    # then resets the count, as documented)
    fea += cls("afterWord", [plain[c] for c in BOUNDARY]
               + [glyph_for(f, c) for c in "0123456789"])
    for stage in range(STAGES):
        fea += cls(f"let{stage}", [twins[(c, stage, r)]
                                   for c in LETTERS for r in "ec"])
        bnd = [f"{plain[c]}.w{stage}" for c in BOUNDARY if c not in ENDERS]
        if stage == 0:
            bnd += [f"{plain[c]}.w0s{s}" for c in ENDERS
                    for s in range(STAGES)]
        fea += cls(f"bnd{stage}", bnd)
    for stage in range(STAGES):
        for role, lookup in (("e", "Edge"), ("c", "Centre")):
            fea += f"lookup to{lookup}{stage} {{\n" + "".join(
                f"  sub {plain[c]}.seed by {twins[(c, stage, role)]};\n"
                for c in LETTERS)
            fea += f"}} to{lookup}{stage};\n"
        fea += f"lookup toBnd{stage} {{\n" + "".join(
            f"  sub {plain[c]} by {plain[c]}.w{stage};\n"
            for c in BOUNDARY if c not in ENDERS)
        fea += f"}} toBnd{stage};\n"
        fea += f"lookup toEnd{stage} {{\n" + "".join(
            f"  sub {plain[c]} by {plain[c]}.w0s{stage};\n"
            for c in ENDERS)
        fea += f"}} toEnd{stage};\n"
    fea += "lookup Seed {\n" + "".join(
        f"  sub {plain[c]} by {plain[c]}.seed;\n" for c in LETTERS)
    fea += "} Seed;\n"
    fea += "lookup Scan {\n"
    # last letter: behind a letter, in front of a boundary
    for stage in range(STAGES):
        fea += (f"  sub @let{stage} @seed' lookup toEdge{stage} "
                f"@afterWord;\n")
    # centre letter: behind a letter, anything else ahead
    for stage in range(STAGES):
        fea += f"  sub @let{stage} @seed' lookup toCentre{stage};\n"
    # first letter: behind a boundary state
    for stage in range(STAGES):
        fea += f"  sub @bnd{stage} @seed' lookup toEdge{stage};\n"
    # boundary behind a word: enders reset, keepers keep, rest advance
    for stage in range(STAGES):
        fea += f"  sub @let{stage} @plainE' lookup toEnd{stage};\n"
    for stage in range(STAGES):
        fea += f"  sub @let{stage} @plainK' lookup toBnd{stage};\n"
    for stage in range(STAGES):
        nxt = min(stage + 1, STAGES - 1)
        fea += f"  sub @let{stage} @plainB' lookup toBnd{nxt};\n"
    # boundary behind a boundary state: inherit, enders reset
    for stage in range(STAGES):
        fea += f"  sub @bnd{stage} @plainE' lookup toEnd{stage};\n"
    for stage in range(STAGES):
        fea += f"  sub @bnd{stage} @plainB' lookup toBnd{stage};\n"
        fea += f"  sub @bnd{stage} @plainK' lookup toBnd{stage};\n"
    # start of a run (or after an unsupported glyph): fresh fire
    fea += "  sub @seed' lookup toEdge0;\n"
    fea += "  sub @plainE' lookup toEnd0;\n"
    fea += "  sub @plainB' lookup toBnd0;\n"
    fea += "  sub @plainK' lookup toBnd0;\n"
    fea += "} Scan;\n"
    fea += "feature calt {\n  lookup Seed;\n  lookup Scan;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins), "glyphs:", len(f.getGlyphOrder()))
    return out_path


SAMPLE = ("Fire catches dry timber, flames climb higher, "
          "then only grey ash remains.")
# wrap points of one shaped run; shaping line 2 alone relights it
LINES = ["Fire catches dry timber, flames",
         "climb higher, then only grey ash remains."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Burn")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Burn.ttf"))
    ap.add_argument("--family", default="SmartOT Burn")
    args = ap.parse_args()
    print(build_burn(args.base, args.out, args.family))
