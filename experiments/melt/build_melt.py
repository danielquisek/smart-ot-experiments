#!/usr/bin/env python3
"""SmartOT Melt: words sag and drip, vowels first.

Every word starts almost solid and melts as it goes: each successive
letter sits lower, squashes vertically, spreads slightly, warms from
ink through brown to ember orange and grows a longer amber drip under
the baseline. Vowels (a e i o u y and Czech á é ě í ó ú ů ý, both
cases) melt two stages ahead of their position, so in "Warm" the a is
already dripping while r and m are only softening; consonants then
catch up. The melt caps at stage 7 (the eighth letter on), and the
next word starts solid again. Sentence punctuation glued to a word
sinks and warms with it, without a drip of its own.

Mechanism: calt + COLR/CPAL, text layer untouched. encoded Latin letters are seeded to identical .seed twins, then one
left-to-right scan propagates the position stage through glyph
identity (a seed behind a stage-k letter becomes stage k+1, behind a
boundary or at the start of a run stage 1). Each stage twin is a
composite of a decomposed outline with the drop/squash/spread baked
in plus a shared drip glyph sized to the letter's width; COLR layers
colour the letter by stage and the drip amber. Where COLR is
unsupported the sag and drip still show, in the text colour.

Honest limits: only encoded Latin letters melt, so an unsupported glyph stays solid and restarts the melt; apostrophes, hyphens and digits are
boundaries, so "don't" and "well-known" melt in two pieces; the melt
caps at stage 7, so very long words level out fully liquid instead of
dissolving forever; closing quotes and brackets stay on the baseline.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import add_glyph, composite, glyph_for, load, rename, set_colr

from smartot_repertoire import cased_letters
import unicodedata

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
VOWELS = 'aeiouyáéěíóúůýAEIOUYÁÉĚÍÓÚŮÝ'
PUNCT = '.,!?;:'
BOUNDARY = " .,!?;:'’‘“”\"()-—–/0123456789"
STAGES = 7  # position stages 1..7 (display stage may run ahead)
# per display stage: drop below baseline, vertical squash, drip length
DROP = {1: 16, 2: 36, 3: 60, 4: 88, 5: 118, 6: 150, 7: 182}
SQUASH = {1: 0.965, 2: 0.935, 3: 0.905, 4: 0.875, 5: 0.845, 6: 0.815, 7: 0.785}
DRIP = {1: 40, 2: 70, 3: 104, 4: 140, 5: 176, 6: 210, 7: 244}
# COLR palette: letter colour per display stage, then the drip
PALETTE = [(0x2A, 0x24, 0x38, 0xFF), (0x4A, 0x2C, 0x3A, 0xFF),
           (0x7A, 0x3B, 0x2E, 0xFF), (0xA8, 0x4E, 0x24, 0xFF),
           (0xC8, 0x5A, 0x1E, 0xFF), (0xDE, 0x6B, 0x1F, 0xFF),
           (0xEE, 0x7B, 0x21, 0xFF), (0xF5, 0x9A, 0x3C, 0xFF)]


def display(ch, stage):
    """Vowels melt two stages ahead of their position in the word."""
    if unicodedata.normalize("NFD", ch)[0].lower() in "aeiouy":
        return min(stage + 2, STAGES)
    return stage


def drip_glyph(f, stage, cx):
    """Teardrop hanging below the baseline, centred near cx (bucketed)."""
    bucket = round(cx / 60) * 60
    name = f"drip.m{stage}w{bucket}"
    if name in f["glyf"]:
        return name
    top = -DROP[stage] + 36
    length = DRIP[stage]
    half = 18 + 5 * stage
    pen = TTGlyphPen(None)
    # pointed top tucked into the letter, round heavy bottom
    pts = [(bucket, top), (bucket + half * 0.55, top - length * 0.38),
           (bucket + half, top - length * 0.72),
           (bucket + half * 0.62, top - length * 0.94),
           (bucket, top - length),
           (bucket - half * 0.62, top - length * 0.94),
           (bucket - half, top - length * 0.72),
           (bucket - half * 0.55, top - length * 0.38)]
    pen.moveTo(pts[0])
    for pt in pts[1:]:
        pen.lineTo(pt)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0, lsb=bucket - half)


def build_melt(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f, scripts=("LATIN",))
    glyphset = f.getGlyphSet()
    plain = {c: glyph_for(f, c) for c in LETTERS + PUNCT}
    adv = {c: f["hmtx"][plain[c]][0] for c in plain}
    layers = {}
    twins = {}  # (char, position stage) -> twin name

    # melted outline shapes, shared between position stages that
    # display at the same stage (vowels near the cap)
    shapes = {}
    for ch in LETTERS + PUNCT:
        g = plain[ch]
        gl = f["glyf"][g]
        gl.recalcBounds(f["glyf"])
        cx = (gl.xMin + gl.xMax) / 2
        for stage in range(1, STAGES + 1):
            d = display(ch, stage) if ch in LETTERS else stage
            if (ch, d) not in shapes:
                sx = 1 + 0.008 * d
                pen = TTGlyphPen(glyphset)
                glyphset[g].draw(TransformPen(
                    pen, (sx, 0, 0, SQUASH[d],
                          -(sx - 1) * adv[ch] / 2, -DROP[d])))
                name = f"{g}.ms{d}"
                glyph = pen.glyph()
                glyph.recalcBounds(f["glyf"])
                add_glyph(f, name, glyph, adv[ch], lsb=glyph.xMin)
                shapes[(ch, d)] = name
            shape = shapes[(ch, d)]
            name = f"{g}.m{stage}"
            if ch in LETTERS:
                drip = drip_glyph(f, d, cx)
                composite(f, name, [(shape, 0, 0), (drip, 0, 0)], adv[ch])
                layers[name] = [(shape, d - 1), (drip, len(PALETTE) - 1)]
            else:  # punctuation sinks and warms, but does not drip
                composite(f, name, [(shape, 0, 0)], adv[ch])
                layers[name] = [(shape, d - 1)]
            twins[(ch, stage)] = name

    # seed twins: every letter starts as an identical plain copy, so
    # the scan can tell a word-initial letter from a mid-word one
    for ch in LETTERS:
        composite(f, f"{plain[ch]}.seed", [(plain[ch], 0, 0)], adv[ch])

    def cls(name, glyphs):
        glyphs = list(dict.fromkeys(g for g in glyphs if g))
        return f"@{name} = [{' '.join(glyphs)}];\n"

    fea = cls("seed", [f"{plain[c]}.seed" for c in LETTERS])
    fea += cls("boundary", [glyph_for(f, c) for c in BOUNDARY]
               + [twins[(c, s)] for c in PUNCT for s in range(1, STAGES + 1)])
    fea += cls("plainP", [plain[c] for c in PUNCT])
    for stage in range(1, STAGES + 1):
        fea += cls(f"stage{stage}",
                   [twins[(c, stage)] for c in LETTERS])
    for stage in range(1, STAGES + 1):
        fea += f"lookup toM{stage} {{\n" + "".join(
            f"  sub {plain[c]}.seed by {twins[(c, stage)]};\n"
            for c in LETTERS)
        fea += f"}} toM{stage};\n"
        fea += f"lookup toP{stage} {{\n" + "".join(
            f"  sub {plain[c]} by {twins[(c, stage)]};\n" for c in PUNCT)
        fea += f"}} toP{stage};\n"
    fea += "lookup Seed {\n" + "".join(
        f"  sub {plain[c]} by {plain[c]}.seed;\n" for c in LETTERS)
    fea += "} Seed;\n"
    fea += "lookup Scan {\n"
    for stage in range(1, STAGES + 1):
        nxt = min(stage + 1, STAGES)
        fea += f"  sub @stage{stage} @seed' lookup toM{nxt};\n"
    for stage in range(1, STAGES + 1):
        fea += f"  sub @stage{stage} @plainP' lookup toP{stage};\n"
    fea += "  sub @boundary @seed' lookup toM1;\n"
    fea += "  sub @seed' lookup toM1;\n"
    fea += "} Scan;\n"
    fea += "feature calt {\n  lookup Seed;\n  lookup Scan;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins), "glyphs:", len(f.getGlyphOrder()))
    return out_path


SAMPLE = "Warm sunshine slowly melts frozen butter."
LINES = ["Warm sunshine slowly melts",
         "frozen butter and honey."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Melt")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Melt.ttf"))
    ap.add_argument("--family", default="SmartOT Melt")
    args = ap.parse_args()
    print(build_melt(args.base, args.out, args.family))
