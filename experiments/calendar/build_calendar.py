#!/usr/bin/env python3
"""SmartOT Calendar: a mini month grid above a typed year-month.

Type 2026-01 .. 2027-12 (followed by a space or punctuation) and that
month's calendar appears centred above it: month name and year, weekday
initials (Monday first, as in Czech calendars), a 7x6 grid of tiny day
numbers with Saturday/Sunday cells tinted pink and their numbers red.
The typed text stays foreground ink; the text layer is untouched.
Weekdays are computed with Python's calendar module at build time and
baked in as COLR outline layers (one layer glyph per colour per month).

Limits, plainly: only the 24 months 2026-01 to 2027-12 exist -- a font
cannot compute weekdays, so each month is a generated pattern. Only
exact YYYY-MM matches (2026-1, 01/2026, a full date 2026-01-15 and
month names show nothing), a boundary character must follow, there is
no "today" highlight (the font does not know the date), no public
holidays, and week numbers are not shown. The grid is drawn about
2 em tall, so line spacing grows and the day numbers need a largish
text size to read.
"""
import calendar as _calendar
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, set_colr, rename

INK = (0x1B, 0x1B, 0x2F, 0xFF)
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
GREY = (0x8A, 0x8A, 0x96, 0xFF)

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]
WEEKDAYS = "MTWTFSS"          # Monday first
CELL_W, CELL_H = 400, 270
GRID_Y = 820                  # bottom of the 6-row grid
HEADER_SCALE = 0.42
DAY_SCALE = 0.30
WD_SCALE = 0.28

# sanity: 1 Jan 2026 is a Thursday, Feb 2026 has 28 days, Feb 2028 leap
assert _calendar.monthrange(2026, 1) == (3, 31)
assert _calendar.monthrange(2026, 2) == (6, 28)
assert _calendar.monthrange(2027, 12) == (2, 31)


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

def draw_text(pen, f, text, x, y, scale):
    """Append scaled outlines of text at baseline (x, y); return width."""
    cx = x
    for ch in text:
        g = glyph_for(f, ch)
        assert g, ch
        tpen = TransformPen(pen, (scale, 0, 0, scale, cx, y))
        f.getGlyphSet()[g].draw(tpen)
        cx += f["hmtx"][g][0] * scale
    return cx - x


def text_width(f, text, scale):
    return sum(f["hmtx"][glyph_for(f, ch)][0] for ch in text) * scale


def rect(pen, x0, y0, x1, y1, reverse=False):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if reverse:
        pts = pts[::-1]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def build_calendar(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    variants = {}
    grid_w = 7 * CELL_W
    grid_top = GRID_Y + 6 * CELL_H
    wd_y = grid_top + 45                    # weekday initials baseline
    header_y = wd_y + 330                   # month-name baseline
    top = header_y + 330
    for year in (2026, 2027):
        for month in range(1, 13):
            token = f"{year}-{month:02d}"
            first_wd, ndays = _calendar.monthrange(year, month)
            token_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in token)
            x0 = (token_w - grid_w) / 2
            tag = f"{year}{month:02d}"

            bg = rect_glyph(f, f"cal.bg{tag}", x0 - 45, GRID_Y - 45,
                            x0 + grid_w + 45, top, 0)

            # weekend cell fills + grid lines
            fill_pen, grid_pen = TTGlyphPen(None), TTGlyphPen(None)
            for row in range(6):
                for col in range(7):
                    cx, cy = x0 + col * CELL_W, GRID_Y + (5 - row) * CELL_H
                    if col >= 5:
                        rect(fill_pen, cx, cy, cx + CELL_W, cy + CELL_H)
                    rect(grid_pen, cx, cy, cx + CELL_W, cy + CELL_H)
                    rect(grid_pen, cx + 7, cy + 7,
                         cx + CELL_W - 7, cy + CELL_H - 7, reverse=True)
            fills = add_glyph(f, f"cal.wknd{tag}", fill_pen.glyph(), 0)
            grid = add_glyph(f, f"cal.grid{tag}", grid_pen.glyph(), 0)

            # header + weekday initials
            head_pen = TTGlyphPen(f.getGlyphSet())
            header = f"{MONTHS[month - 1]} {year}"
            draw_text(head_pen, f, header,
                      x0 + (grid_w - text_width(f, header, HEADER_SCALE)) / 2,
                      header_y, HEADER_SCALE)
            head = add_glyph(f, f"cal.head{tag}", head_pen.glyph(), 0)

            wd_ink, wd_red = TTGlyphPen(f.getGlyphSet()), TTGlyphPen(f.getGlyphSet())
            for col, initial in enumerate(WEEKDAYS):
                w = text_width(f, initial, WD_SCALE)
                draw_text(wd_red if col >= 5 else wd_ink, f, initial,
                          x0 + col * CELL_W + (CELL_W - w) / 2, wd_y, WD_SCALE)
            wd_i = add_glyph(f, f"cal.wd{tag}", wd_ink.glyph(), 0)
            wd_r = add_glyph(f, f"cal.wdr{tag}", wd_red.glyph(), 0)

            # day numbers
            day_ink, day_red = TTGlyphPen(f.getGlyphSet()), TTGlyphPen(f.getGlyphSet())
            for day in range(1, ndays + 1):
                cell = first_wd + day - 1
                row, col = divmod(cell, 7)
                assert row < 6, (token, day)
                label = str(day)
                w = text_width(f, label, DAY_SCALE)
                draw_text(day_red if col >= 5 else day_ink, f, label,
                          x0 + col * CELL_W + (CELL_W - w) / 2,
                          GRID_Y + (5 - row) * CELL_H + 62, DAY_SCALE)
            days_i = add_glyph(f, f"cal.days{tag}", day_ink.glyph(), 0)
            days_r = add_glyph(f, f"cal.daysr{tag}", day_red.glyph(), 0)

            first = glyph_for(f, token[0])
            name = f"{first}.cal{tag}"
            # non-COLR fallback: digit + grid + numbers, no fills/background
            composite(f, name, [(first, 0, 0), (grid, 0, 0),
                                (head, 0, 0), (days_i, 0, 0), (days_r, 0, 0)],
                      f["hmtx"][first][0])
            layers[name] = [(first, 0xFFFF), (bg, 1), (fills, 4), (grid, 5),
                            (head, 2), (wd_i, 5), (wd_r, 3),
                            (days_i, 0), (days_r, 3)]
            variants[token] = name
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, " ")) if g]
    boundary = spaces + [glyph_for(f, c) for c in ".,!?;:)]}\"/”’"
                         if glyph_for(f, c)]
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    fea = f"@bnd = [{' '.join(boundary)}];\n"
    fea += f"@guard = [{' '.join(sorted({g for g in guard if g}))}];\n"
    items = list(variants.items())
    lookups = []
    for start in range(0, len(items), 12):   # chunk the table
        lname = f"Calendar{start // 12}"
        lookups.append(lname)
        fea += f"lookup {lname} {{\n"
        for token, name in items[start:start + 12]:
            rest = " ".join(glyph_for(f, ch) for ch in token[1:])
            fea += f"  ignore sub @guard {glyph_for(f, token[0])}' {rest} @bnd;\n"
        for token, name in items[start:start + 12]:
            rest = " ".join(glyph_for(f, ch) for ch in token[1:])
            fea += f"  sub {glyph_for(f, token[0])}' {rest} @bnd by {name};\n"
        fea += f"}} {lname};\n"
    fea += ("feature calt {\n" + "".join(f"  lookup {n};\n" for n in lookups)
            + "} calt;\n")
    print("calendar rules", len(items))
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [INK, WHITE, BLUE, RED, PINK, GREY])
    fix_component_flags(f)
    round_coords(f)
    rename(f, family)
    f["hhea"].ascent = max(f["hhea"].ascent, int(top) + 60)
    f["OS/2"].sTypoAscender = max(f["OS/2"].sTypoAscender, int(top) + 60)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, int(top) + 60)
    f.save(out_path)
    return out_path


LINES = ["2026-01 ", "2026-12 ", "2027-02 ", "2027-08 "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Calendar")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Calendar.ttf"))
    ap.add_argument("--family", default="SmartOT Calendar")
    args = ap.parse_args()
    print(build_calendar(args.base, args.out, args.family))
