#!/usr/bin/env python3
"""SmartOT Stego: ordinary text secretly carries a hidden word.

Every scoped lowercase letter (a-z + Czech diacritics) is swapped
for a near-identical twin whose subtle variant encodes one bit:
bit 0 is the plain letter, bit 1 is the same letter instanced at
wght 460 and raised 14 units -- invisible at reading size, visible
when zoomed. The bits cycle through a 25-bit pattern, the word
HELLO in 5-bit code (H=01000 E=00101 L=01100 L=01100 O=01111), one
bit per scoped character: spaces and punctuation advance the
pattern but carry no visible bit, so any sentence you type is
quietly carrying "HELLO HELLO HELLO..." in its letterforms.
Add a question mark and the font confesses: the bit above each
letter appears in blue (spaces and punctuation show no bit) and
the decoded word HELLO floats above the question mark -- even
above a lone "?", since the font cannot know how much carrier
text came before it. The text layer is untouched throughout
(calt only); copy the sentence and you get plain text, no hidden
payload.

How: the bit position is carried in glyph identity. Scoped glyphs
are seeded to .p0 twins, then one left-to-right lookup propagates
position: a .p0 glyph behind a position-k glyph becomes
.p(k+1 mod 25), its outline chosen by bit k+1 of the pattern.
Reveal is a second stage: the question mark becomes a decoded-word glyph and
24 right-to-left passes (one glyph per pass, the only direction
calt state can walk backwards) swap each preceding character for a
twin carrying its bit digit above it.

Honest limits: capitals, digits and anything outside the scoped set
break the chain and restart the pattern at H; the reveal reaches
exactly 24 glyphs back from the question mark, and any
question mark triggers it (a genuine question confesses too); the
hidden word is fixed in the font -- typing a different payload is
impossible, only the carrier text is yours.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import (BLUE, GREEN, add_axis_twins, add_glyph,
                             composite, glyph_for, load, rename, set_colr)

HERE = os.path.dirname(os.path.abspath(__file__))
LETTERS = "abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž"
SEPS = " .,!?;:"
SCOPED = LETTERS + SEPS
HIDDEN = "HELLO"
BITS = "".join(f"{ord(c) - 64:05b}" for c in HIDDEN)  # 25 bits
PERIOD = len(BITS)
REVEAL_PASSES = 24
SMALL = 0.42
ANN_Y = 800
WORD_Y = 1120


def cls(name, glyphs):
    glyphs = list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n"


def scaled_twin(f, gname):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (SMALL, 0, 0, SMALL, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * SMALL))
    return name


def build_stego(base_path, out_path, family):
    f = load(base_path)
    scoped = [c for c in dict.fromkeys(SCOPED) if glyph_for(f, c)]
    letters = [c for c in LETTERS if glyph_for(f, c)]
    plain = {c: glyph_for(f, c) for c in scoped}
    adv = {c: f["hmtx"][plain[c]][0] for c in scoped}
    layers = {}
    baked = {}

    def baked_layer(small, x, y):
        key = (small, x, y)
        if key not in baked:
            name = f"{small}.at{x}_{y}"
            if name not in f.getGlyphOrder():
                composite(f, name, [(small, x, y)], 0)
            baked[key] = name
        return baked[key]

    # bit-1 letterforms: slightly heavier, raised a hair
    heavy = add_axis_twins(f, base_path, "b1", wght=460,
                           chars="".join(letters), here=HERE)

    def carrier(ch, bit):
        """(glyph, dy) drawing ch with the given bit."""
        if bit == "1" and ch in heavy:
            return heavy[ch], 14
        return plain[ch], 0

    # position twins .p0-.p24 for every scoped glyph
    for ch in scoped:
        for k in range(PERIOD):
            src, dy = carrier(ch, BITS[k])
            composite(f, f"{plain[ch]}.p{k}", [(src, 0, dy)], adv[ch])
    # reveal twins: letter + its bit digit above, centred
    for ch in letters:
        for bit in "01":
            src, dy = carrier(ch, bit)
            digit = scaled_twin(f, glyph_for(f, bit))
            dw = int(f["hmtx"][glyph_for(f, bit)][0] * SMALL)
            x = (adv[ch] - dw) // 2
            name = f"{plain[ch]}.r{bit}"
            composite(f, name, [(src, 0, dy), (digit, x, ANN_Y)], adv[ch])
            # COLR layers draw at the origin: bake the bit-1 raise in
            carrier_layer = baked_layer(src, 0, dy) if dy else src
            layers[name] = [(carrier_layer, 0xFFFF),
                            (baked_layer(digit, x, ANN_Y), 0)]
    # separator reveal twins (plain, just carry the reveal leftwards)
    for ch in SEPS:
        if ch in plain:
            composite(f, f"{plain[ch]}.rev", [(plain[ch], 0, 0)], adv[ch])
    # question mark confesses: decoded word above, right-aligned to it
    q = plain["?"]
    comps = [(q, 0, 0)]
    colr = [(q, 0xFFFF)]
    widths = [int(f["hmtx"][glyph_for(f, c)][0] * SMALL) for c in HIDDEN]
    x = adv["?"] - sum(widths)
    for ch, w in zip(HIDDEN, widths):
        small = scaled_twin(f, glyph_for(f, ch))
        comps.append((small, x, WORD_Y))
        colr.append((baked_layer(small, x, WORD_Y), 1))
        x += w
    composite(f, f"{q}.reveal", comps, adv["?"])
    layers[f"{q}.reveal"] = colr

    fea = ""
    fea += cls("scopedP0", [f"{plain[c]}.p0" for c in scoped])
    fea += cls("sepState", [f"{plain[c]}.p{k}" for c in SEPS if c in plain
                            for k in range(PERIOD)])
    fea += cls("questionState", [f"{q}.p{k}" for k in range(PERIOD)])
    fea += cls("revealed", [f"{plain[c]}.r{b}" for c in letters
                            for b in "01"]
               + [f"{plain[c]}.rev" for c in SEPS if c in plain]
               + [f"{q}.reveal"])
    for k in range(PERIOD):
        fea += cls(f"pos{k}", [f"{plain[c]}.p{k}" for c in scoped])
        fea += cls(f"letterP{k}", [f"{plain[c]}.p{k}" for c in letters])
    # nested lookups: move to position k / reveal bit of position k
    for k in range(PERIOD):
        fea += f"lookup ToP{k} {{\n" + "".join(
            f"  sub {plain[c]}.p0 by {plain[c]}.p{k};\n"
            for c in scoped) + f"}} ToP{k};\n"
        fea += f"lookup RevealBit{k} {{\n" + "".join(
            f"  sub {plain[c]}.p{k} by {plain[c]}.r{BITS[k]};\n"
            for c in letters) + f"}} RevealBit{k};\n"
    fea += "lookup ToSepRev {\n" + "".join(
        f"  sub {plain[c]}.p{k} by {plain[c]}.rev;\n"
        for c in SEPS if c in plain for k in range(PERIOD))
    fea += "} ToSepRev;\n"
    fea += "lookup ToRevealWord {\n" + "".join(
        f"  sub {q}.p{k} by {q}.reveal;\n" for k in range(PERIOD))
    fea += "} ToRevealWord;\n"
    # seed + propagate position left to right
    fea += "lookup Seed {\n" + "".join(
        f"  sub {plain[c]} by {plain[c]}.p0;\n" for c in scoped)
    fea += "} Seed;\n"
    fea += "lookup Propagate {\n" + "".join(
        f"  sub @pos{k} @scopedP0' lookup ToP{(k + 1) % PERIOD};\n"
        for k in range(PERIOD))
    fea += "} Propagate;\n"
    # reveal: question mark first, then walk left one glyph per pass
    fea += ("lookup RevealMark {\n"
            "  sub @questionState' lookup ToRevealWord;\n"
            "} RevealMark;\n")
    for i in range(REVEAL_PASSES):
        fea += f"lookup RevealPass{i} {{\n"
        fea += "".join(
            f"  sub @letterP{k}' lookup RevealBit{k} @revealed;\n"
            for k in range(PERIOD))
        fea += "  sub @sepState' lookup ToSepRev @revealed;\n"
        fea += f"}} RevealPass{i};\n"
    fea += "feature calt {\n  lookup Seed;\n  lookup Propagate;\n"
    fea += "  lookup RevealMark;\n"
    fea += "".join(f"  lookup RevealPass{i};\n"
                   for i in range(REVEAL_PASSES))
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE, GREEN])
    for name in list(f.getGlyphOrder()):
        if ".at" in name:
            g = f["glyf"][name]
            g.recalcBounds(f["glyf"])
            adv_g, _ = f["hmtx"][name]
            f["hmtx"][name] = (adv_g, getattr(g, "xMin", 0))
    rename(f, family)
    f.save(out_path)
    print(out_path, "glyphs:", len(f.getGlyphOrder()), "bits:", BITS)
    return out_path


SAMPLE = "the forest sleeps?"
LINES = [SAMPLE, "the forest sleeps."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Stego")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Stego.ttf"))
    ap.add_argument("--family", default="SmartOT Stego")
    args = ap.parse_args()
    print(build_stego(args.base, args.out, args.family))
