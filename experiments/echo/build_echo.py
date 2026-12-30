#!/usr/bin/env python3
"""SmartOT Echo: every word repeats above itself, twice, fading.

Each letter carries two smaller copies of itself stacked above it —
the first at 40% size in blue-grey, the second at 27% in pale
blue-grey, drifting slightly right as they rise — so a whole word
echoes above itself and then echoes again, fainter: "Hello, hello.
The canyon answers softly." No dictionary and no word-length table:
because every letter echoes itself, any word of any length works,
in the base font's encoded Latin, Greek or Cyrillic repertoire, the moment it is typed.

Mechanism: calt only, text layer untouched. Each encoded Latin, Greek or Cyrillic letter gets one annotation twin (.echo): a composite of the
plain letter plus its two scaled copies, with COLR/CPAL layers
painting the copies blue-grey and pale blue-grey while the letter
itself stays foreground ink. One calt lookup swaps every letter for
its echo twin. Where COLR is unsupported the echoes still show,
just in ink instead of fading greys.

Honest limits: only letters echo — digits, punctuation and spaces
stay single, so "2026!" does not repeat; the echo is stretched to
the word's full width (each small letter centred over its own
letter), so it reads letterspaced rather than like naturally set
small text; the second echo reaches about 1.2 em above the
baseline, so tight line-height will clip it or collide with the
line above — give it headroom; unsupported letters do not echo.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import (add_glyph, composite, glyph_for, load,
                             rename, set_colr)

from smartot_repertoire import cased_letters

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
# (scale, baseline y, rightward drift) for the two echoes
ECHOES = [(0.40, 790, 14), (0.27, 1085, 28)]
PALETTE = [(0x6E, 0x7C, 0x9E, 0xFF), (0xB9, 0xC2, 0xD6, 0xFF)]


def build_echo(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f)
    glyphset = f.getGlyphSet()
    layers = {}
    twins = {}
    for ch in LETTERS:
        g = glyph_for(f, ch)
        if not g:
            continue
        adv = f["hmtx"][g][0]
        comps = [(g, 0, 0)]
        baked = []
        for i, (scale, y, drift) in enumerate(ECHOES):
            small = f"{g}.e{i + 1}"
            pen = TTGlyphPen(glyphset)
            glyphset[g].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
            glyph = pen.glyph()
            glyph.recalcBounds(f["glyf"])
            add_glyph(f, small, glyph, round(adv * scale),
                      lsb=getattr(glyph, "xMin", 0))
            dx = round((adv - adv * scale) / 2) + drift
            comps.append((small, dx, y))
            # COLR v0 layers have no offsets: bake the position in
            layer_name = f"{small}.at"
            composite(f, layer_name, [(small, dx, y)], 0)
            baked.append((layer_name, i))
        name = f"{g}.echo"
        composite(f, name, comps, adv)
        layers[name] = [(g, 0xFFFF)] + baked
        twins[ch] = name

    fea = "lookup Echo {\n"
    for ch, name in twins.items():
        fea += f"  sub {glyph_for(f, ch)} by {name};\n"
    fea += "} Echo;\n"
    fea += "feature calt {\n  lookup Echo;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins))
    return out_path


SAMPLE = "Hello, hello. The canyon answers softly."


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Echo")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Echo.ttf"))
    ap.add_argument("--family", default="SmartOT Echo")
    args = ap.parse_args()
    print(build_echo(args.base, args.out, args.family))
