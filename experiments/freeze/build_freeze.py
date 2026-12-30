#!/usr/bin/env python3
"""SmartOT Freeze: words frost over as they go.

Each successive letter of a word turns lighter and bluer and grows
taller crystalline spikes from its top, like frost creeping along a
windowpane: the first letter is barely chilled with one small shard,
by the seventh the letter is pale ice blue under a fan of three
crystals. The frost caps at stage 7 (the eighth letter on) and the
next word starts unfrozen. Sentence punctuation glued to a word
frosts in colour with it, without spikes of its own.

Mechanism: calt + COLR/CPAL, text layer untouched. encoded Latin, Greek and Cyrillic letters are seeded to identical .seed twins, then one
left-to-right scan propagates the position stage through glyph
identity (a seed behind a stage-k letter becomes stage k+1, behind a
boundary or at the start of a run stage 1). Each stage twin is a
composite of the plain letter plus a spike glyph drawn at that
letter's own top (x-height, ascender, cap or diacritic height, capped
so tall accents stay inside the ascent); COLR layers colour the
letter by stage and the crystals ice blue. Where COLR is unsupported
the spikes still show, in the text colour.

Honest limits: only encoded Latin, Greek and Cyrillic letters frost, so an unsupported glyph stays plain and restarts the frost; apostrophes, hyphens and
digits are boundaries, so "don't" and "well-known" frost in two
pieces; the frost caps at stage 7, so very long words level out
fully frozen; closing quotes and brackets stay unfrosted; spikes sit
on the letter's highest point, so on i and j they grow from the dot.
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
PUNCT = '.,!?;:'
BOUNDARY = " .,!?;:'’‘“”\"()-—–/0123456789"
STAGES = 7  # position stages 1..7
SPIKE_H = {1: 60, 2: 92, 3: 124, 4: 156, 5: 186, 6: 214, 7: 240}
# COLR palette: letter colour per stage, then the crystals
PALETTE = [(0x26, 0x32, 0x4D, 0xFF), (0x2E, 0x45, 0x62, 0xFF),
           (0x37, 0x5A, 0x7A, 0xFF), (0x42, 0x6F, 0x92, 0xFF),
           (0x4F, 0x83, 0xA6, 0xFF), (0x5E, 0x93, 0xB5, 0xFF),
           (0x6F, 0xA3, 0xBF, 0xFF), (0x2F, 0xA8, 0xD8, 0xFF)]


def spike_glyph(f, name, cx, top, stage):
    """Crystal fan growing from (cx, top): one shard, then three."""
    h = SPIKE_H[stage]
    w = 16 + 4 * stage  # half-width of the centre shard's base
    pen = TTGlyphPen(None)

    def shard(bx, by, tipx, tipy, half):
        pen.moveTo((bx - half, by))
        pen.lineTo((tipx, tipy))
        pen.lineTo((bx + half, by))
        pen.closePath()

    if stage >= 3:  # side shards lean outwards
        shard(cx - w * 1.15, top - 14, cx - w * 2.5, top + h * 0.62, w * 0.72)
        shard(cx + w * 1.15, top - 14, cx + w * 2.5, top + h * 0.62, w * 0.72)
    elif stage == 2:
        shard(cx + w * 1.1, top - 12, cx + w * 2.3, top + h * 0.58, w * 0.7)
    shard(cx, top - 16, cx, top + h, w)
    if stage >= 5:  # a small diamond crystal beside the fan
        dx, dy, r = cx + w * 3.1, top + h * 0.42, 13 + 2 * stage
        pen.moveTo((dx, dy + r))
        pen.lineTo((dx + r * 0.62, dy))
        pen.lineTo((dx, dy - r))
        pen.lineTo((dx - r * 0.62, dy))
        pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0, lsb=int(cx - w * 2.5))


def build_freeze(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f)
    plain = {c: glyph_for(f, c) for c in LETTERS + PUNCT}
    adv = {c: f["hmtx"][plain[c]][0] for c in plain}
    layers = {}
    twins = {}  # (char, stage) -> twin name
    for ch in LETTERS:
        g = plain[ch]
        gl = f["glyf"][g]
        gl.recalcBounds(f["glyf"])
        cx = (gl.xMin + gl.xMax) / 2
        top = min(gl.yMax, 730)  # keep spikes inside the ascent
        for stage in range(1, STAGES + 1):
            spike = spike_glyph(f, f"{g}.sp{stage}", cx, top, stage)
            name = f"{g}.f{stage}"
            composite(f, name, [(g, 0, 0), (spike, 0, 0)], adv[ch])
            layers[name] = [(g, stage - 1), (spike, len(PALETTE) - 1)]
            twins[(ch, stage)] = name
    for ch in PUNCT:  # punctuation frosts in colour only
        for stage in range(1, STAGES + 1):
            name = f"{plain[ch]}.f{stage}"
            composite(f, name, [(plain[ch], 0, 0)], adv[ch])
            layers[name] = [(plain[ch], stage - 1)]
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
        fea += cls(f"stage{stage}", [twins[(c, stage)] for c in LETTERS])
    for stage in range(1, STAGES + 1):
        fea += f"lookup toF{stage} {{\n" + "".join(
            f"  sub {plain[c]}.seed by {twins[(c, stage)]};\n"
            for c in LETTERS)
        fea += f"}} toF{stage};\n"
        fea += f"lookup toP{stage} {{\n" + "".join(
            f"  sub {plain[c]} by {twins[(c, stage)]};\n" for c in PUNCT)
        fea += f"}} toP{stage};\n"
    fea += "lookup Seed {\n" + "".join(
        f"  sub {plain[c]} by {plain[c]}.seed;\n" for c in LETTERS)
    fea += "} Seed;\n"
    fea += "lookup Scan {\n"
    for stage in range(1, STAGES + 1):
        nxt = min(stage + 1, STAGES)
        fea += f"  sub @stage{stage} @seed' lookup toF{nxt};\n"
    for stage in range(1, STAGES + 1):
        fea += f"  sub @stage{stage} @plainP' lookup toP{stage};\n"
    fea += "  sub @boundary @seed' lookup toF1;\n"
    fea += "  sub @seed' lookup toF1;\n"
    fea += "} Scan;\n"
    fea += "feature calt {\n  lookup Seed;\n  lookup Scan;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins), "glyphs:", len(f.getGlyphOrder()))
    return out_path


SAMPLE = "Winter frost slowly freezes everything solid."
LINES = ["Winter frost slowly freezes",
         "everything solid and silent."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Freeze")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Freeze.ttf"))
    ap.add_argument("--family", default="SmartOT Freeze")
    args = ap.parse_args()
    print(build_freeze(args.base, args.out, args.family))
