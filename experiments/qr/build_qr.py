#!/usr/bin/env python3
"""SmartOT QR: real, scannable QR codes above typed payload words.

Type one of the twelve payload words below (followed by a space or
punctuation) and a genuine QR code -- modules generated with segno at
build time, error-correction level M, baked as rectangle outlines --
appears centred above the word, on a white quiet-zone background. The
typed word stays foreground ink; the text layer is untouched.

    qr:displaay  https://displaay.net
    qr:inter     https://rsms.me/inter/
    qr:github    https://github.com/rsms/inter   (the Inter repo)
    qr:example   https://example.com
    qr:hello     Hello from SmartOT!
    qr:smartot   SmartOT: calt + COLR
    qr:czech     Příliš žluťoučký kůň           (UTF-8 payload)
    qr:wifi      WIFI:T:WPA;S:SmartOT;P:opentype;;
    qr:tel       tel:+420123456789              (dummy number)
    qr:sms       sms:+420123456789?&body=Hello  (dummy number)
    qr:mail      mailto:rgb@displaay.net
    qr:praha     geo:50.0755,14.4378

Limits, plainly: a font cannot encode arbitrary text, so only these
twelve payloads exist -- qr:anything-else is ordinary text. Lowercase
only, and a boundary character must follow the word. The code is drawn
1800 units tall (1.8 em): at small text sizes the modules are far too
small to scan, so set the word large (roughly 72 pt and up) if a phone
should actually read it; the tall ascent also makes line spacing grow.
Build-time dependency: segno (pip install segno); the shipped font
needs nothing but calt + COLR support.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, set_colr, rename

import segno

INK = (0x1B, 0x1B, 0x2F, 0xFF)
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
BOX = 1800          # total drawn size incl. quiet zone, font units
BOX_Y = 820         # bottom of the box
QUIET = 4           # quiet-zone width in modules

PAYLOADS = {
    "qr:displaay": "https://displaay.net",
    "qr:inter": "https://rsms.me/inter/",
    "qr:github": "https://github.com/rsms/inter",
    "qr:example": "https://example.com",
    "qr:hello": "Hello from SmartOT!",
    "qr:smartot": "SmartOT: calt + COLR",
    "qr:czech": "Příliš žluťoučký kůň",
    "qr:wifi": "WIFI:T:WPA;S:SmartOT;P:opentype;;",
    "qr:tel": "tel:+420123456789",
    "qr:sms": "sms:+420123456789?&body=Hello",
    "qr:mail": "mailto:rgb@displaay.net",
    "qr:praha": "geo:50.0755,14.4378",
}


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004



def round_coords(f):
    """Baked offsets/scales can be fractional; glyf wants integers."""
    for g in f["glyf"].glyphs.values():
        if getattr(g, "coordinates", None) is not None:
            for i, (x, y) in enumerate(g.coordinates):
                g.coordinates[i] = (int(round(x)), int(round(y)))
        for c in getattr(g, "components", []):
            c.x, c.y = int(round(c.x)), int(round(c.y))
    for name, (adv, lsb) in list(f["hmtx"].metrics.items()):
        g = f["glyf"][name]
        g.recalcBounds(f["glyf"])
        # FreeType shifts a glyph by lsb - xMin; baked-offset layer
        # glyphs must therefore carry lsb == xMin to land where drawn.
        f["hmtx"].metrics[name] = (int(round(adv)), int(g.xMin))

def modules_glyph(f, name, matrix, x0, y_top, module):
    """Black modules as merged horizontal runs of rectangles."""
    pen = TTGlyphPen(None)
    n = len(matrix)
    for row_i, row in enumerate(matrix):
        y1 = y_top - row_i * module
        y0 = y1 - module
        run = None
        for col_i in range(n + 1):
            on = col_i < n and row[col_i]
            if on and run is None:
                run = col_i
            elif not on and run is not None:
                pen.moveTo((x0 + run * module, y0))
                pen.lineTo((x0 + col_i * module, y0))
                pen.lineTo((x0 + col_i * module, y1))
                pen.lineTo((x0 + run * module, y1))
                pen.closePath()
                run = None
    return add_glyph(f, name, pen.glyph(), 0)


def build_qr(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    variants = {}
    for word, payload in PAYLOADS.items():
        qr = segno.make(payload, error="m", micro=False, boost_error=False)
        matrix = [list(row) for row in qr.matrix]
        n = len(matrix)
        assert all(len(row) == n for row in matrix)
        print(f"{word}: version {qr.version}, {n}x{n} modules -> {payload}")
        module = BOX / (n + 2 * QUIET)
        word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in word)
        box_x = (word_w - BOX) / 2
        tag = word.split(":")[1]
        bg = rect_glyph(f, f"qr.bg{tag}", box_x, BOX_Y,
                        box_x + BOX, BOX_Y + BOX, 0)
        mods = modules_glyph(f, f"qr.mod{tag}", matrix,
                             box_x + QUIET * module,
                             BOX_Y + BOX - QUIET * module, module)
        first = glyph_for(f, word[0])
        name = f"{first}.qr{tag}"
        # non-COLR fallback: letter + modules, no white box
        composite(f, name, [(first, 0, 0), (mods, 0, 0)], f["hmtx"][first][0])
        layers[name] = [(first, 0xFFFF), (bg, 1), (mods, 0)]
        variants[word] = name
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, " ")) if g]
    boundary = spaces + [glyph_for(f, c) for c in ".,!?;:)]}\"/”’"
                         if glyph_for(f, c)]
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    fea = f"@bnd = [{' '.join(boundary)}];\n"
    fea += f"@guard = [{' '.join(sorted({g for g in guard if g}))}];\n"
    fea += "lookup QrAbove {\n"
    for word, name in variants.items():
        rest = " ".join(glyph_for(f, ch) for ch in word[1:])
        fea += f"  ignore sub @guard {glyph_for(f, word[0])}' {rest} @bnd;\n"
    for word, name in variants.items():
        rest = " ".join(glyph_for(f, ch) for ch in word[1:])
        fea += f"  sub {glyph_for(f, word[0])}' {rest} @bnd by {name};\n"
    fea += "} QrAbove;\nfeature calt {\n  lookup QrAbove;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [INK, WHITE])
    fix_component_flags(f)
    round_coords(f)
    rename(f, family)
    f["hhea"].ascent = max(f["hhea"].ascent, BOX_Y + BOX + 60)
    f["OS/2"].sTypoAscender = max(f["OS/2"].sTypoAscender, BOX_Y + BOX + 60)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, BOX_Y + BOX + 60)
    f.save(out_path)
    return out_path


LINES = ["qr:displaay ", "qr:hello ", "qr:wifi ", "qr:czech "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT QR")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-QR.ttf"))
    ap.add_argument("--family", default="SmartOT QR")
    args = ap.parse_args()
    print(build_qr(args.base, args.out, args.family))
