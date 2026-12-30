#!/usr/bin/env python3
"""SmartOT Timeline: years plot themselves on an axis above the text
(calt + COLR). Text layer untouched.

  1969 1989 2004 2026   ->   each year gets the same 1900-2030 axis
                             above it, red marker where the year falls

Every axis is identical -- fixed width, decade ticks (taller at 1900,
1950, 2000, 2030), "1900" and "2030" labelled at the ends -- so
markers in a list of years are directly comparable: 1969 sits just
past the middle, 2026 near the right end. The marker position is
snapped to the nearest five years (1969 -> 1970, 2004 -> 2005), so
neighbouring years share a marker spot; the scale is linear in years
across the full 1900-2030 span.

Trigger: a standalone four-digit year 1900-2030 followed by a
boundary (space, semicolon, bracket, ! ? : / -, or ". " / ", " so
decimals like 2026.5 never trigger). The axis appears once that
boundary is typed. A year inside a date still counts ("2026-12-30"
plots 2026), and a range plots both ends ("1969-1989").

Limits: 1900-2030 only -- 1899, 2031 and earlier/later years draw
nothing, and there is no BCE or circa handling. Any standalone
number in range is treated as a year, including quantities and IDs
("room 2026 " plots too). Five-year snapping means the marker is
approximate by up to two years. The axis sits above the cap height:
use a generous line-height (about 1.5) or axes will crowd the line
above.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             set_colr, rename)

SLATE = (0x5B, 0x6B, 0x82, 0xFF)     # axis and ticks
BLUE = (0x00, 0x57, 0xB8, 0xFF)      # end labels
RED = (0xD9, 0x2B, 0x2B, 0xFF)       # year marker
PALETTE = [SLATE, BLUE, RED]

YEAR_MIN, YEAR_MAX = 1900, 2030
AXIS_W = 1950
AXIS_Y = 850                 # axis line height above the baseline
AXIS_DX = 230                # axis offset from the year's first digit
LABEL_SCALE = 0.30
LABEL_Y = 56                 # end-label baseline above the axis line

ALNUM_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "0123456789áčďéěíňóřšťúůýžäöüàâçèêëîïôùûÿñøåæœã"
               "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ")


def x_of(year):
    return (year - YEAR_MIN) / (YEAR_MAX - YEAR_MIN) * AXIS_W


def bucket_of(year):
    """Snap to the nearest five years, clamped to the axis ends."""
    return min(YEAR_MAX, YEAR_MIN + round((year - YEAR_MIN) / 5) * 5)


def axis_glyph(f):
    """Axis line plus decade ticks as one multi-contour glyph."""
    pen = TTGlyphPen(None)

    def rect(x0, y0, x1, y1):
        pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
        pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()

    rect(0, -5, AXIS_W, 5)
    for year in range(YEAR_MIN, YEAR_MAX + 1, 10):
        x = round(x_of(year))
        major = year in (1900, 1950, 2000, 2030)
        rect(x - 4, -24 if major else -15, x + 4, 40 if major else 26)
    return add_glyph(f, "timeline.axis", pen.glyph(), 0)


def marker_glyph(f, bucket):
    """Red diamond on a stem, centred at the bucket position."""
    cx = round(x_of(bucket))
    pen = TTGlyphPen(None)
    pen.moveTo((cx - 4, 6)); pen.lineTo((cx + 4, 6))
    pen.lineTo((cx + 4, 48)); pen.lineTo((cx - 4, 48)); pen.closePath()
    pen.moveTo((cx, 46)); pen.lineTo((cx + 44, 108))
    pen.lineTo((cx, 170)); pen.lineTo((cx - 44, 108)); pen.closePath()
    return add_glyph(f, f"timeline.marker{bucket}", pen.glyph(), 0)


def scaled_twin(f, gname):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(
        TransformPen(pen, (LABEL_SCALE, 0, 0, LABEL_SCALE, 0, 0)))
    add_glyph(f, name, pen.glyph(),
              round(f["hmtx"][gname][0] * LABEL_SCALE))
    return name


def label_glyph(f, text):
    """Small '1900'/'2030' as one composite; returns (name, width)."""
    parts, x = [], 0
    for ch in text:
        g = glyph_for(f, ch)
        parts.append((scaled_twin(f, g), x, 0))
        x += round(f["hmtx"][g][0] * LABEL_SCALE)
    name = f"timeline.label{text}"
    return composite(f, name, parts, 0), x


def fix_lsbs(f, original_order):
    """New glyphs (twins, COLR layers far from the origin) need
    hmtx lsb = xMin, or some renderers misplace the layers."""
    glyf = f["glyf"]
    for name in f.getGlyphOrder():
        if name in original_order:
            continue
        g = glyf[name]
        g.recalcBounds(glyf)
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def build_timeline(base_path, out_path, family):
    f = load(base_path)
    original_order = set(f.getGlyphOrder())
    adv = lambda g: f["hmtx"][g][0]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    axis = axis_glyph(f)
    label_l, _ = label_glyph(f, str(YEAR_MIN))
    label_r, label_r_w = label_glyph(f, str(YEAR_MAX))
    markers = {b: marker_glyph(f, b)
               for b in range(YEAR_MIN, YEAR_MAX + 1, 5)}

    # protect twins: a digit preceded by a letter/digit is not a
    # year start ("12026", "abc2026" never trigger)
    for g in digits:
        composite(f, f"{g}.safe", [(g, 0, 0)], adv(g))

    # one annotated twin per (first digit, five-year bucket)
    layers = {}
    twins = {}
    for first_digit in (1, 2):
        for bucket in markers:
            # all combos: 1998/1999 snap to the 2000 bucket
            first = digits[first_digit]
            tag = f"tl{first_digit}_{bucket}"
            axis_at = composite(f, f"{axis}.at{tag}",
                                [(axis, AXIS_DX, AXIS_Y)], 0)
            ll_at = composite(f, f"{label_l}.at{tag}",
                              [(label_l, AXIS_DX, AXIS_Y + LABEL_Y)], 0)
            lr_at = composite(f, f"{label_r}.at{tag}",
                              [(label_r, AXIS_DX + AXIS_W - label_r_w,
                                AXIS_Y + LABEL_Y)], 0)
            mk_at = composite(f, f"{markers[bucket]}.at{tag}",
                              [(markers[bucket], AXIS_DX, AXIS_Y)], 0)
            twin = f"{first}.{tag}"
            composite(f, twin, [(first, 0, 0)], adv(first))
            layers[twin] = [(first, 0xFFFF), (axis_at, 0), (ll_at, 1),
                            (lr_at, 1), (mk_at, 2)]
            twins[(first_digit, bucket)] = twin

    alnum = [glyph_for(f, c) for c in dict.fromkeys(ALNUM_CHARS)]
    alnum = [g for g in alnum if g]
    boundary = [glyph_for(f, c) for c in " \u00a0;)]}!?:/-–"]
    boundary = [b for b in boundary if b]
    period, comma = glyph_for(f, "."), glyph_for(f, ",")
    bnd_variants = ["@tlBnd", f"{period} @tlBnd", f"{comma} @tlBnd"]

    fea = "@tlAlnum = [" + " ".join(alnum) + "];\n"
    fea += "@tlSafe = [" + " ".join(f"{g}.safe" for g in digits) + "];\n"
    fea += "@tlBnd = [" + " ".join(boundary) + "];\n"
    fea += "lookup tlProtect {\n" + "".join(
        f"  sub [@tlAlnum @tlSafe] {g}' by {g}.safe;\n"
        for g in digits) + "} tlProtect;\n"
    fea += "lookup tlAnnotate {\n"
    for year in range(YEAR_MIN, YEAR_MAX + 1):
        s = str(year)
        rest = " ".join(f"{digits[int(c)]}.safe" for c in s[1:])
        twin = twins[(int(s[0]), bucket_of(year))]
        for bnd in bnd_variants:
            fea += f"  sub {digits[int(s[0])]}' {rest} {bnd} by {twin};\n"
    fea += "} tlAnnotate;\n"
    fea += "feature calt {\n  lookup tlProtect;\n  lookup tlAnnotate;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_lsbs(f, original_order)
    rename(f, family)
    top = AXIS_Y + LABEL_Y + round(730 * LABEL_SCALE)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, top + 40)
    f.save(out_path)
    print(out_path, YEAR_MAX - YEAR_MIN + 1, "years,",
          len(markers), "marker buckets")
    return out_path


LINES = [
    "1969 1989 2004 2026 ",
    "1918, 1938, 1945, 1968, 1989. ",
    "Born 1950, retired 2015; room 2026 ",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Timeline")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Timeline.ttf"))
    ap.add_argument("--family", default="SmartOT Timeline")
    args = ap.parse_args()
    print(build_timeline(args.base, args.out, args.family))
