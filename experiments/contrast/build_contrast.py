#!/usr/bin/env python3
"""SmartOT Contrast: WCAG contrast verdicts above hex colour pairs
(calt + COLR).

Type a foreground/background pair such as "#777777 on #FFFFFF" or
"#777/#FFF" and, once a boundary (space or punctuation) follows,
the foreground value recolours itself and a verdict appears above:
"PASS AAA", "PASS AA" or "FAIL" with the WCAG 2.x contrast ratio
to two decimals, plus foreground/background swatches. The verdict
is judged on the exact ratio (>= 7 AAA, >= 4.5 AA for normal text);
the displayed ratio is rounded, so a FAIL can read 4.48:1. Large
text only needs 3:1 for AA -- a FAIL between 3 and 4.5 still passes
for large text, which the verdict does not spell out. Text layer
untouched.

Scoped table (a font cannot compute luminance): foregrounds are
the 16 step-17 greys (#000, #111, ... #FFF), two extra greys that
bracket the AA threshold on white (#767676, #595959), and 14 common
saturated colours (#FF0000, #00FF00, #0000FF, #FFFF00, #FF00FF,
#00FFFF, #FF8000, #8000FF, #008000, #000080, #800000, #808000,
#008080, #800080); backgrounds are white and black only. Each pair
works in 3- and 6-digit hex (where the colour compresses), mixed
lengths, upper or lower case (not mixed case), with " on " or "/"
as separator. Anything outside the table simply does nothing.

Limits: the pair must be followed by a boundary, so a pair at the
very end of a text block shows nothing until a space is typed; a
pair glued to a preceding word still triggers. Very light
foregrounds (#EEE, #FFF) are near-invisible on a white page once
coloured -- that is rather the point, and the swatches above stay
readable. The background value itself stays ink (white text would
vanish); its colour is shown by the framed swatch.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, set_colr, rename

INK = (0x11, 0x18, 0x26, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
FRAME = (0x99, 0x99, 0x99, 0xFF)


def _hex(rgb):
    return "#%02X%02X%02X" % rgb


def _short(rgb):
    """3-digit form if every channel is a doubled nibble, else None."""
    if all(v % 17 == 0 for v in rgb):
        return "#" + "".join("%X" % (v // 17) for v in rgb)
    return None


def foregrounds():
    greys = [(v, v, v) for v in range(0, 256, 17)]
    extras = [(0x76, 0x76, 0x76), (0x59, 0x59, 0x59)]
    colours = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
               (255, 0, 255), (0, 255, 255), (255, 128, 0), (128, 0, 255),
               (0, 128, 0), (0, 0, 128), (128, 0, 0), (128, 128, 0),
               (0, 128, 128), (128, 0, 128)]
    return greys + extras + colours


BACKGROUNDS = [(255, 255, 255), (0, 0, 0)]


def luminance(rgb):
    def chan(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (chan(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(fg, bg):
    l1, l2 = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def verdict(fg, bg):
    r = ratio(fg, bg)
    label = "PASS AAA" if r >= 7 else "PASS AA" if r >= 4.5 else "FAIL"
    return f"{label} {r:.2f}:1", r >= 4.5


def typed_forms():
    """Yield (typed string, fg rgb, bg rgb) for the whole table."""
    for fg in foregrounds():
        fg_forms = {_hex(fg), _hex(fg).lower()}
        if _short(fg):
            fg_forms |= {_short(fg), _short(fg).lower()}
        for bg in BACKGROUNDS:
            bg_forms = {_hex(bg), _hex(bg).lower(), _short(bg), _short(bg).lower()}
            for ff in sorted(fg_forms):
                for bf in sorted(bg_forms):
                    for sep in (" on ", "/"):
                        yield ff + sep + bf, fg, bg


def build_contrast(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    palette = [INK, GREEN, RED, FRAME]
    pal_index = {}

    def pal(rgb):
        if rgb not in pal_index:
            pal_index[rgb] = len(palette)
            palette.append((rgb[0], rgb[1], rgb[2], 0xFF))
        return pal_index[rgb]

    def scaled_twin(gname, scale=0.38):
        name = f"{gname}.small38"
        if name in f.getGlyphOrder():
            return name
        pen = TTGlyphPen(f.getGlyphSet())
        f.getGlyphSet()[gname].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
        add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
        return name

    layers = {}
    variants = {}   # typed -> first-glyph variant name
    entry_fg = {}   # typed -> fg rgb
    # shared annotation glyphs: many typed forms share verdict text
    # and swatch geometry, so cache by shape/position
    rect_cache = {}
    small_cache = {}

    def cached_rect(x0, y0, x1, y1):
        key = (x0, y0, x1, y1)
        if key not in rect_cache:
            name = f"ctrect{len(rect_cache)}"
            rect_glyph(f, name, x0, y0, x1, y1, 0)
            rect_cache[key] = name
        return rect_cache[key]

    def cached_small(small, tx, y):
        key = (small, tx, y)
        if key not in small_cache:
            name = f"{small}.ctx{tx}"
            composite(f, name, [(small, tx, y)], 0)
            small_cache[key] = name
        return small_cache[key]
    for i, (typed, fg, bg) in enumerate(typed_forms()):
        first = glyph_for(f, typed[0])
        assert first
        name = f"{first}.ct{i}"
        typed_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in typed)
        text, ok = verdict(fg, bg)
        y = int(0.86 * upm)
        text_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * 0.38) for ch in text)
        sw = int(0.24 * upm)          # swatch size
        gap = int(0.06 * upm)
        total_w = sw * 2 + gap * 2 + text_w
        x = (typed_w - total_w) // 2
        comps = [(first, 0, 0)]
        baked = []
        # framed background swatch behind, then fg + bg swatches
        frame = cached_rect(x + sw + gap - 14, y - 14,
                            x + sw * 2 + gap + 14, y + sw + 14)
        comps.append((frame, 0, 0)); baked.append((frame, 3))
        for j, rgb in enumerate((fg, bg)):
            sx = x + j * (sw + gap)
            sname = cached_rect(sx, y, sx + sw, y + sw)
            comps.append((sname, 0, 0)); baked.append((sname, pal(rgb)))
        tx = x + sw * 2 + gap * 2
        for ch in text:
            g = glyph_for(f, ch)
            small = scaled_twin(g)
            lname = cached_small(small, tx, y)
            comps.append((small, tx, y))
            baked.append((lname, 1 if ok else 2))
            tx += int(f["hmtx"][g][0] * 0.38)
        baked.append((first, pal(fg)))
        composite(f, name, comps, f["hmtx"][first][0])
        layers[name] = baked
        variants[typed] = name
        entry_fg[typed] = fg

    # coloured twins for the foreground characters; the separator
    # (space / o / n / slash) is never coloured, which stops the
    # colour propagating into the background value.
    fg_chars = "#0123456789ABCDEFabcdef"
    fg_glyphs = sorted({glyph_for(f, c) for c in fg_chars})
    twins = {}
    for rgb in sorted(set(entry_fg.values())):
        for g in fg_glyphs:
            tname = f"{g}.ctcol{pal(rgb)}"
            composite(f, tname, [(g, 0, 0)], f["hmtx"][g][0])
            layers[tname] = [(tname, pal(rgb))]
            twins[(g, rgb)] = tname

    boundary = [glyph_for(f, c) for c in " .,!?;:)"]
    bclass = " ".join(b for b in boundary if b)
    rgbs = sorted(set(entry_fg.values()))
    fea = ""
    for rgb in rgbs:
        firsts = [variants[t] for t in variants if entry_fg[t] == rgb]
        fea += f"@first_{pal(rgb)} = [{' '.join(firsts)}];\n"
        cols = [twins[(g, rgb)] for g in fg_glyphs]
        fea += f"@col_{pal(rgb)} = [{' '.join(cols)}];\n"
    fea += "feature calt {\n"
    items = sorted(variants.items(), key=lambda kv: -len(kv[0]))
    for ci in range(0, len(items), 150):
        fea += f"  lookup First{ci // 150} {{\n"
        for typed, name in items[ci:ci + 150]:
            glyphs = [glyph_for(f, ch) for ch in typed]
            rest = " ".join(glyphs[1:])
            fea += f"    sub {glyphs[0]}' {rest} [{bclass}] by {name};\n"
        fea += f"  }} First{ci // 150};\n"
    for ci in range(0, len(rgbs), 24):
        fea += f"  lookup Colour{ci // 24} {{\n"
        for rgb in rgbs[ci:ci + 24]:
            p = pal(rgb)
            for g in fg_glyphs:
                fea += f"    sub [@first_{p} @col_{p}] {g}' by {twins[(g, rgb)]};\n"
        fea += f"  }} Colour{ci // 24};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, palette)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Contrast")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Contrast.ttf"))
    ap.add_argument("--family", default="SmartOT Contrast")
    args = ap.parse_args()
    print(build_contrast(args.base, args.out, args.family))
