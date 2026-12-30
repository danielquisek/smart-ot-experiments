#!/usr/bin/env python3
"""SmartOT BaseConv: hex/binary literals show decimal above.

Type 0xFF, 0xA5, 0b1010 or 0b10101010 followed by a boundary (space or
punctuation) and "=255" / "=165" / "=10" / "=170" appears in small blue
digits centred above the literal. The
annotation appears once the boundary is typed, so a literal at the very
end of the text shows nothing until you type past it. Text untouched.

Coverage is a generated pattern table, not computation: every hex value
0x0-0xFF (1-2 hex digits, x/X prefix, a-f/A-F digits, leading zero
allowed, e.g. 0x0F =15) and every binary value of 1-8 bits
(0b0-0b11111111, b/B prefix). That is ~2,000 contextual rules; the twin
of the leading 0 carries the baked annotation, centred using the real
advances of the glyphs typed.

Limits: 3+ hex digits (0x1FF) and 9+ bits get no annotation at all --
the required boundary stops a shorter pattern matching inside them, so
they fail clean rather than showing a wrong value. No octal (0o), no
0x with a sign or suffix (0xFFu shows nothing: u is not a boundary),
no underscores. A literal glued to a preceding letter still annotates
(x0xFF ) -- the font cannot see word boundaries on the left.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import itertools

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

BLUE = (0x00, 0x57, 0xB8, 0xFF)
SCALE = 0.42
ANN_Y = 780


def scaled_twin(f, gname, scale=SCALE):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    tpen = TransformPen(pen, (scale, 0, 0, scale, 0, 0))
    f.getGlyphSet()[gname].draw(tpen)
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name


def build_baseconv(base_path, out_path, family):
    f = load(base_path)
    zero = glyph_for(f, "0")
    layers = {}
    baked = {}

    def annotation_twin(token_glyphs, value):
        """Twin of leading 0 with '=value' centred above the token."""
        # round width so representations of one value share twins;
        # centring is off by <50 units, invisible at annotation size
        token_w = round(sum(f["hmtx"][g][0] for g in token_glyphs) / 100) * 100
        ann = "=" + str(value)
        ann_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * SCALE) for ch in ann)
        name = f"{zero}.bc{value}w{token_w}"
        if name in layers:
            return name
        comps = [(zero, 0, 0)]
        lay = [(zero, 0xFFFF)]
        x = round(((token_w - ann_w) // 2) / 20) * 20
        for ch in ann:
            g = glyph_for(f, ch)
            small = scaled_twin(f, g)
            comps.append((small, x, ANN_Y))
            lname = f"{small}.at{x}"
            if lname not in baked:
                composite(f, lname, [(small, x, ANN_Y)], 0)
                baked[lname] = True
            lay.append((lname, 0))
            x += int(f["hmtx"][g][0] * SCALE)
        composite(f, name, comps, f["hmtx"][zero][0])
        layers[name] = lay
        return name

    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\u00a0\"'"]
    boundary = [b for b in boundary if b]
    bclass = "[" + " ".join(boundary) + "]"

    # token patterns: (glyph sequence after leading 0, value), longest first
    patterns = []
    hex_chars = "0123456789abcdefABCDEF"
    for prefix in "xX":
        for length in (2, 1):
            for combo in itertools.product(hex_chars, repeat=length):
                s = "".join(combo)
                patterns.append((prefix + s, int(s, 16)))
    for prefix in "bB":
        for length in range(8, 0, -1):
            for combo in itertools.product("01", repeat=length):
                s = "".join(combo)
                patterns.append((prefix + s, int(s, 2)))
    # longest token first so a shorter pattern never wins at a position
    patterns.sort(key=lambda p: -len(p[0]))

    fea = "feature calt {\n"
    for suffix, value in patterns:
        glyphs = [zero] + [glyph_for(f, ch) for ch in suffix]
        twin = annotation_twin(glyphs, value)
        rest = " ".join(glyphs[1:])
        fea += f"  sub {zero}' {rest} {bclass} by {twin};\n"
    fea += "} calt;\n"
    print("baseconv rules", len(patterns), "twins", len(layers))
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path






LINES = [
    "0xFF   0x10   0xA5   0x7F   0x00 ",
    "0b1010   0b1111   0b10101010 ",
    "Adresa 0x2A, maska 0b1100; max 0xFF.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT BaseConv")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-BaseConv.ttf"))
    ap.add_argument("--family", default="SmartOT BaseConv")
    args = ap.parse_args()
    print(build_baseconv(args.base, args.out, args.family))
