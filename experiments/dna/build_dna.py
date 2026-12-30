#!/usr/bin/env python3
"""SmartOT DNA: DNA sequences coloured by base, codons framed
(calt + COLR).

In a run of 4 or more A/C/G/T letters (either case, mixed case too),
each base colours: A green, C blue, G orange, T red. A start codon
ATG gets a dark-green frame (top/bottom bars with end caps, joining
across the three letters); stop codons TAA, TAG and TGA get a red
frame. Text layer untouched.

Run-length rule: colouring needs a run of at least 4 base letters
starting at a word boundary, so CAT, ATG alone and the ACGT inside
XACGT stay ink, and a 4-run glued to another letter (ACGTx) stays
ink too. Once a run is established it colours to its end, however
long, and codon frames are marked wherever ATG / TAA / TAG / TGA
occur inside it, in any reading frame.

How: letters after a letter are pre-marked .cont, so only a
word-initial base can start a run. It is tagged by lookahead over the
next three bases plus a suffix check (another base or a boundary
accepts, a non-base letter guards to a dead variant, end-of-string
accepts last); ATG/TAA/TAG/TGA at the start tag straight into their
frame variants. One left-to-right calt lookup then propagates along
the run, checking each A for ATG ahead and each T for a stop codon
ahead before colouring it plainly, so frames win over plain colour
and an earlier codon wins over an overlapping later one.

Limits: U is not a base here, so RNA (ACGU) breaks the run. The
right-hand boundary is only checked at the fifth letter: a run of 5+
bases glued to a non-base letter (ACGTACx) still colours. Lowercase
words made only of base letters colour as sequence (tata, gata).
Codon frames ignore reading frame and overlap (ATGA frames the ATG,
not the TGA). A run after a digit colours (5ACGT); a run after a
letter does not.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import (load, glyph_for, add_glyph, composite,
                              set_colr, rename, fea_class)

BASE_COLOURS = {
    "A": (0x0E, 0x7A, 0x3D, 0xFF),   # green
    "C": (0x00, 0x57, 0xB8, 0xFF),   # blue
    "G": (0xE0, 0x6A, 0x00, 0xFF),   # orange
    "T": (0xD9, 0x2B, 0x2B, 0xFF),   # red
}
START_FRAME = (0x0B, 0x4D, 0x2E, 0xFF)  # dark green
STOP_FRAME = (0xB0, 0x1B, 0x1B, 0xFF)   # dark red
PALETTE = [BASE_COLOURS[b] for b in "ACGT"] + [START_FRAME, STOP_FRAME]
BASE_IDX = {b: i for i, b in enumerate("ACGT")}
BASES = "ACGTacgt"
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BOUNDARY = " .,;:!?)]}\"'/([{<>=*&%$#@~`^|\\+-0123456789"
# codon variant suffixes per base letter
CODON_VARIANTS = {
    "A": ("start1", "stop2", "stop3"),
    "C": (),
    "G": ("start3", "stop2", "stop3"),
    "T": ("start2", "stop1"),
}


def build_dna(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    glyph = {c: glyph_for(f, c) for c in LETTERS}
    letters = [glyph[c] for c in LETTERS]
    layers = {}

    def frame_part(g, position):
        """Top/bottom bars spanning the advance (so neighbours join),
        plus an end cap on the first/last letter of the codon."""
        adv = f["hmtx"][g][0]
        name = f"{g}.frame{position}"
        if name in f.getGlyphOrder():
            return name
        pen = TTGlyphPen(None)
        top_y, bot_y, t = int(0.80 * upm), -int(0.12 * upm), int(0.045 * upm)
        for x0, y0, x1, y1 in ((0, top_y, adv, top_y + t),
                               (0, bot_y, adv, bot_y + t)):
            pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
            pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()
        if position in (1, 3):
            x0 = 0 if position == 1 else adv - t
            pen.moveTo((x0, bot_y)); pen.lineTo((x0 + t, bot_y))
            pen.lineTo((x0 + t, top_y + t)); pen.lineTo((x0, top_y + t))
            pen.closePath()
        return add_glyph(f, name, pen.glyph(), adv)

    # ---- variants -------------------------------------------------------
    for g in letters:
        composite(f, f"{g}.cont", [(g, 0, 0)], f["hmtx"][g][0])
        composite(f, f"{g}.dead", [(g, 0, 0)], f["hmtx"][g][0])
    for c in BASES:
        g = glyph[c]
        idx = BASE_IDX[c.upper()]
        name = f"{g}.dna"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        layers[name] = [(g, idx)]
        for suf in CODON_VARIANTS[c.upper()]:
            position = int(suf[-1])
            frame_idx = 4 if suf.startswith("start") else 5
            part = frame_part(g, position)
            vname = f"{g}.{suf}"
            composite(f, vname, [(g, 0, 0), (part, 0, 0)],
                      f["hmtx"][g][0])
            layers[vname] = [(g, idx), (part, frame_idx)]

    # ---- classes --------------------------------------------------------
    fea = fea_class("letter", letters)
    fea += fea_class("letterAny", letters + [f"{g}.cont" for g in letters])
    fea += fea_class("Base", [glyph[c] for c in BASES])
    fea += fea_class("Basec", [f"{glyph[c]}.cont" for c in BASES])
    other = [c for c in LETTERS if c not in BASES]
    fea += fea_class("Otherc", [f"{glyph[c]}.cont" for c in other])
    bnd = [glyph_for(f, c) for c in BOUNDARY]
    fea += fea_class("BND", [g for g in bnd if g])
    for c in "ACGT":
        fea += fea_class(f"{c}c", [f"{glyph[c]}.cont",
                                   f"{glyph[c.lower()]}.cont"])
    tagged = []
    for c in BASES:
        tagged.append(f"{glyph[c]}.dna")
        tagged += [f"{glyph[c]}.{s}" for s in CODON_VARIANTS[c.upper()]]
    fea += fea_class("tagged", tagged)
    for suf in ("start1", "start2", "stop1", "stop2"):
        src = [c for c in BASES if suf in CODON_VARIANTS[c.upper()]]
        fea += fea_class("prev" + suf, [f"{glyph[c]}.{suf}" for c in src])

    # ---- simple substitution lookups ------------------------------------
    def simple_lookup(name, pairs):
        out = f"lookup {name} {{\n"
        out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
        return out + f"}} {name};\n"

    fea += simple_lookup("toCont", [(g, f"{g}.cont") for g in letters])
    fea += simple_lookup("toDead", [(g, f"{g}.dead") for g in letters])
    for suf in ("dna", "start1", "start2", "start3",
                "stop1", "stop2", "stop3"):
        src = [c for c in BASES
               if suf == "dna" or suf in CODON_VARIANTS[c.upper()]]
        pairs = []
        for c in src:
            pairs.append((glyph[c], f"{glyph[c]}.{suf}"))
            pairs.append((f"{glyph[c]}.cont", f"{glyph[c]}.{suf}"))
        fea += simple_lookup("to" + suf[0].upper() + suf[1:], pairs)

    fea += ("lookup markLetters { sub @letterAny @letter' lookup toCont; } "
            "markLetters;\n")

    # ---- run start --------------------------------------------------------
    # Codon starts first (they need only one more base to reach the
    # 4-run), then generic accepts, the non-base guard, end accept.
    rules = []
    for c in "Aa":
        rules.append(f"  sub {glyph[c]}' lookup toStart1 @Tc @Gc @Basec;\n")
    for c in "Tt":
        for second, third in (("A", "A"), ("A", "G"), ("G", "A")):
            rules.append(f"  sub {glyph[c]}' lookup toStop1 "
                         f"@{second}c @{third}c @Basec;\n")
    for suf in ("@Basec", "@BND"):
        rules.append(f"  sub @Base' lookup toDna @Basec @Basec @Basec "
                     f"{suf};\n")
    rules.append("  sub @Base' lookup toDead @Basec @Basec @Basec "
                 "@Otherc;\n")
    rules.append("  sub @Base' lookup toDna @Basec @Basec @Basec;\n")
    fea += "lookup tagRun {\n" + "".join(rules) + "} tagRun;\n"

    # ---- propagation ------------------------------------------------------
    rules = []
    # codon continuations first: an open frame beats a new codon
    rules.append("  sub @prevstart1 @Tc' lookup toStart2;\n")
    rules.append("  sub @prevstart2 @Gc' lookup toStart3;\n")
    rules.append("  sub @prevstop1 @Ac' lookup toStop2;\n")
    rules.append("  sub @prevstop1 @Gc' lookup toStop2;\n")
    rules.append("  sub @prevstop2 @Ac' lookup toStop3;\n")
    rules.append("  sub @prevstop2 @Gc' lookup toStop3;\n")
    # new codons inside the run
    rules.append("  sub @tagged @Ac' lookup toStart1 @Tc @Gc;\n")
    for second, third in (("A", "A"), ("A", "G"), ("G", "A")):
        rules.append(f"  sub @tagged @Tc' lookup toStop1 "
                     f"@{second}c @{third}c;\n")
    # plain base
    rules.append("  sub @tagged @Basec' lookup toDna;\n")
    fea += "lookup propagate {\n" + "".join(rules) + "} propagate;\n"

    fea += ("feature calt {\n"
            "  lookup markLetters;\n"
            "  lookup tagRun;\n"
            "  lookup propagate;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "ATGACGTACGTAA",
    "acgtacgt   ATGTGA",
    "CAT   ACGTX   hello",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT DNA")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-DNA.ttf"))
    ap.add_argument("--family", default="SmartOT DNA")
    args = ap.parse_args()
    print(build_dna(args.base, args.out, args.family))
