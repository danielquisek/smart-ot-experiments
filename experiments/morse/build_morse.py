#!/usr/bin/env python3
"""SmartOT Morse: Morse code above every character, always on.

Each character is calt-substituted by a composite of itself
(foreground ink) plus its dot/dash pattern drawn as small circles/rects
centred above it in blue (COLR), layer glyphs baked at their final
position. No boundary needed: the pattern appears as soon as the
character is typed. Patterns are scaled down to fit narrow glyphs
(j, l, f, full stop...). Text layer untouched.

Coverage (ITU codes): a-z/A-Z, digits 0-9, punctuation . , ? and
ä ö ü ß ñ with their capitals Ä Ö Ü ẞ Ñ.

Limits: only the listed characters -- other punctuation and accented
letters stay plain; uppercase shows the same pattern as lowercase;
five- and six-symbol codes (digits, . , ?, ß) are squeezed to the
glyph's advance, so the pattern over . and , is small; the pattern
sits in the ascender space above the glyph, so tight line spacing
may crowd the line above.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

MORSE = {
    "a": ".-", "b": "-...", "c": "-.-.", "d": "-..", "e": ".",
    "f": "..-.", "g": "--.", "h": "....", "i": "..", "j": ".---",
    "k": "-.-", "l": ".-..", "m": "--", "n": "-.", "o": "---",
    "p": ".--.", "q": "--.-", "r": ".-.", "s": "...", "t": "-",
    "u": "..-", "v": "...-", "w": ".--", "x": "-..-", "y": "-.--",
    "z": "--..",
    # digits (ITU)
    "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..",
    "9": "----.", "0": "-----",
    # punctuation (ITU)
    ".": ".-.-.-", ",": "--..--", "?": "..--..",
    # accented letters (ITU)
    "ä": ".-.-", "ö": "---.", "ü": "..--", "ß": "...--..",
    "ñ": "--.--",
}
# capital form per character (ß capitalises to ẞ, not "SS")
CAPITALS = {"ä": "Ä", "ö": "Ö", "ü": "Ü", "ß": "ẞ", "ñ": "Ñ"}
BLUE = (0x00, 0x57, 0xB8, 0xFF)
DOT_W, DASH_W, GAP = 84, 196, 48   # nominal pattern metrics (UPM 1000)
Y = 870                            # pattern centre height


def symbol_glyph(f, name, cx, sym, scale):
    """One drawn dot (circle) or dash (rect) centred at (cx, Y)."""
    pen = TTGlyphPen(None)
    if sym == ".":
        # width scales to fit the letter, height stays chunky/readable
        rx, ry = DOT_W / 2 * scale, 52
        pts = [(cx + rx * math.cos(a), Y + ry * math.sin(a))
               for a in [i * math.pi / 8 for i in range(16)]]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
    else:
        hw, hh = DASH_W / 2 * scale, 44
        pen.moveTo((cx - hw, Y - hh)); pen.lineTo((cx + hw, Y - hh))
        pen.lineTo((cx + hw, Y + hh)); pen.lineTo((cx - hw, Y + hh))
    pen.closePath()
    glyph = pen.glyph()
    glyph.recalcBounds(f["glyf"])
    # COLR layers are drawn at the glyph origin: the artwork must carry
    # its final position, with lsb == xMin, or renderers that honour
    # the left side bearing shift every symbol back to the origin.
    return add_glyph(f, name, glyph, 0, lsb=glyph.xMin)




def build_morse(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    rules = {"lower": [], "upper": []}
    for ch, code in MORSE.items():
        cap = CAPITALS.get(ch, ch.upper())
        forms = (ch,) if cap == ch else (ch, cap)
        for form in forms:
            g = glyph_for(f, form)
            assert g, form
            adv = f["hmtx"][g][0]
            total = sum(DOT_W if s == "." else DASH_W for s in code) \
                + GAP * (len(code) - 1)
            scale = min(1.0, max(260, adv - 10) / total, 580 / total)
            name = f"{g}.morse"
            x = (adv - total * scale) / 2
            comps, baked = [(g, 0, 0)], []
            for i, sym in enumerate(code):
                w = (DOT_W if sym == "." else DASH_W) * scale
                sname = symbol_glyph(f, f"{g}.m{i}", x + w / 2, sym, scale)
                comps.append((sname, 0, 0))
                baked.append((sname, 0))
                x += w + GAP * scale
            composite(f, name, comps, adv)
            layers[name] = [(g, 0xFFFF)] + baked
            rules["lower" if form == ch else "upper"].append(
                f"  sub {g}' by {name};\n")
    fea = ""
    for key, chunk in rules.items():
        fea += f"lookup Morse{key.capitalize()} {{\n" + "".join(chunk) \
            + f"}} Morse{key.capitalize()};\n"
    fea += ("feature calt {\n  lookup MorseLower;\n  lookup MorseUpper;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = ["sos 123 help radio", "0123456789", "ä ö ü ß ñ . , ?",
         "abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Morse")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Morse.ttf"))
    ap.add_argument("--family", default="SmartOT Morse")
    args = ap.parse_args()
    print(build_morse(args.base, args.out, args.family))
