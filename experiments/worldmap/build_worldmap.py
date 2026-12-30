#!/usr/bin/env python3
"""SmartOT WorldMap: type a city, a dotted world map appears above it
with a red dot where the city is (calt + COLR). Text untouched.

  Praha   London   New York   Tokyo   Sydney   ...

The map is a schematic dot matrix, drawn in this builder: a 36x13
grid (one column per 10 degrees of longitude, one row per 10 degrees
of latitude, 75N at the top to 45S at the bottom) with dots where
land roughly is. Continents are coarse blobs -- Britain merges into
Europe, Indonesia is three dots, small islands and coastlines are
not attempted -- and the red dot is placed from the city's real
coordinates on the same grid, so it can sit a dot or two off the
drawn land. It answers "which part of the world?", not "where
exactly?".

Cities (exact spelling and capitalisation, then a boundary --
space or punctuation -- so the map appears once the next character
is typed; "PrahaX" and "xPraha" never trigger): Praha, London,
Paris, Berlin, Reykjavík/Reykjavik, New York, Los Angeles, Toronto,
Mexico City, São Paulo/Sao Paulo, Buenos Aires, Cairo, Nairobi,
Cape Town, Dubai, Mumbai, Bangkok, Singapore, Tokyo, Sydney,
Auckland.

Limits: only the cities above; no coordinates, no other spellings
or lowercase forms. The map is centred over the city name and rises
well above the cap height: use a generous line-height (about 1.85)
or maps will crowd the line above.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             rect_glyph, frame_glyph, set_colr, rename)

SLATE = (0x5B, 0x6B, 0x82, 0xFF)     # continent dots
FRAME = (0xC3, 0xCC, 0xDA, 0xFF)     # map border
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)     # halo under the city dot
RED = (0xD9, 0x2B, 0x2B, 0xFF)       # city dot
PALETTE = [SLATE, FRAME, WHITE, RED]

# Dotted continents, north row first. 36 columns = longitude
# -180..+180 in 10-degree steps; 13 rows = latitude 75N..45S.
GRID = [
    "  ###  ##### ###  #    ###########  ",   # 75N arctic coasts
    "  ##########  ###  #################",   # 65N Canada / Russia
    "     #######     ###############    ",   # 55N Canada / Europe-Asia
    "     #######     #############  #   ",   # 45N USA / Europe / Japan
    "      ######     ############## #   ",   # 35N USA / Med / China
    "       ###      ########  #####     ",   # 25N Mexico / Sahara / India
    "        ##      #######  ####       ",   # 15N C.America / Sahel
    "          ####   ######    # # #    ",   #  5N N.S.America / Indonesia
    "          #####  ######     #####   ",   #  5S Brazil / C.Africa
    "           ####   ##### #    ####   ",   # 15S Brazil / S.Africa / Aus
    "           ###    ####  #    #####  ",   # 25S S.America / Australia
    "           ##      ##          ### #",   # 35S Argentina / NZ
    "           #                      # ",   # 45S Patagonia / NZ
]
COLS, ROWS = 36, 13
DX, DY = 66, 56                 # dot pitch
DOT_W, DOT_H = 34, 27
MAP_W = (COLS - 1) * DX + DOT_W         # 2344
MAP_H = (ROWS - 1) * DY + DOT_H         # 699
MAP_Y = 825                             # map bottom, above cap height

# name -> (latitude, longitude)
CITIES = {
    "Praha": (50.1, 14.4), "London": (51.5, -0.1), "Paris": (48.9, 2.3),
    "Berlin": (52.5, 13.4), "Reykjavík": (64.1, -21.9),
    "Reykjavik": (64.1, -21.9), "New York": (40.7, -74.0),
    "Los Angeles": (34.1, -118.2), "Toronto": (43.7, -79.4),
    "Mexico City": (19.4, -99.1), "São Paulo": (-23.5, -46.6),
    "Sao Paulo": (-23.5, -46.6), "Buenos Aires": (-34.6, -58.4),
    "Cairo": (30.0, 31.2), "Nairobi": (-1.3, 36.8),
    "Cape Town": (-33.9, 18.4), "Dubai": (25.2, 55.3),
    "Mumbai": (19.1, 72.9), "Bangkok": (13.8, 100.5),
    "Singapore": (1.35, 103.8), "Tokyo": (35.7, 139.7),
    "Sydney": (-33.9, 151.2), "Auckland": (-36.8, 174.8),
}

ALNUM_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "0123456789áčďéěíňóřšťúůýžäöüàâçèêëîïôùûÿñøåæœã"
               "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ")


def map_glyph(f):
    """All continent dots as one multi-contour glyph, origin bottom-left."""
    pen = TTGlyphPen(None)
    for r, row in enumerate(GRID):
        assert len(row) == COLS, (r, len(row), row)
        y = (ROWS - 1 - r) * DY
        for c, cell in enumerate(row):
            if cell == "#":
                x = c * DX
                pen.moveTo((x, y)); pen.lineTo((x + DOT_W, y))
                pen.lineTo((x + DOT_W, y + DOT_H)); pen.lineTo((x, y + DOT_H))
                pen.closePath()
    return add_glyph(f, "worldmap.dots", pen.glyph(), 0)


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


def build_worldmap(base_path, out_path, family):
    f = load(base_path)
    original_order = set(f.getGlyphOrder())
    adv = lambda g: f["hmtx"][g][0]
    dots = map_glyph(f)
    frame = frame_glyph(f, "worldmap.frame", -20, -20,
                        MAP_W + 20, MAP_H + 20, 6, 0)

    # protect twins for letters used in city names
    name_chars = sorted({c for name in CITIES for c in name if c.isalnum()})
    for ch in name_chars:
        g = glyph_for(f, ch)
        composite(f, f"{g}.safe", [(g, 0, 0)], adv(g))

    layers = {}
    variants = {}
    for i, (name, (lat, lon)) in enumerate(CITIES.items()):
        first = glyph_for(f, name[0])
        word_w = sum(adv(glyph_for(f, c)) for c in name)
        dx = (word_w - MAP_W) // 2
        # city point on the same grid the dots were drawn on
        px = dx + (lon + 180) / 360 * MAP_W
        py = MAP_Y + DOT_H / 2 + (lat + 45) / 120 * (ROWS - 1) * DY
        px = max(dx + 30, min(dx + MAP_W - 30, px))
        tag = f"wm{i}"
        frame_at = composite(f, f"{frame}.at{tag}",
                             [(frame, dx, MAP_Y)], 0)
        dots_at = composite(f, f"{dots}.at{tag}", [(dots, dx, MAP_Y)], 0)
        halo = rect_glyph(f, f"worldmap.halo.{tag}",
                          round(px - 32), round(py - 32),
                          round(px + 32), round(py + 32), 0)
        dot = rect_glyph(f, f"worldmap.city.{tag}",
                         round(px - 21), round(py - 21),
                         round(px + 21), round(py + 21), 0)
        twin = f"{first}.{tag}"
        composite(f, twin, [(first, 0, 0)], adv(first))
        layers[twin] = [(first, 0xFFFF), (frame_at, 1), (dots_at, 0),
                        (halo, 2), (dot, 3)]
        variants[name] = twin

    def seq(form):
        """Glyph sequence after the protect stage."""
        out, prev_alnum = [], False
        for ch in form:
            g = glyph_for(f, ch)
            out.append(f"{g}.safe" if prev_alnum and ch.isalnum() else g)
            prev_alnum = ch.isalnum()
        return out

    alnum = [glyph_for(f, c) for c in dict.fromkeys(ALNUM_CHARS)]
    alnum = [g for g in alnum if g]
    safe = [f"{glyph_for(f, c)}.safe" for c in name_chars]
    boundary = [glyph_for(f, c) for c in " \u00a0.,!?;:)]}\"-–/”’"]
    boundary = [b for b in boundary if b]
    fea = "@wmAlnum = [" + " ".join(alnum) + "];\n"
    fea += "@wmSafe = [" + " ".join(safe) + "];\n"
    fea += "@wmBnd = [" + " ".join(boundary) + "];\n"
    fea += "lookup wmProtect {\n" + "".join(
        f"  sub [@wmAlnum @wmSafe] {glyph_for(f, c)}' "
        f"by {glyph_for(f, c)}.safe;\n" for c in name_chars) + "} wmProtect;\n"
    fea += "lookup wmAnnotate {\n"
    for name in sorted(variants, key=len, reverse=True):
        s = seq(name)
        fea += f"  sub {s[0]}' {' '.join(s[1:])} @wmBnd by {variants[name]};\n"
    fea += "} wmAnnotate;\n"
    fea += "feature calt {\n  lookup wmProtect;\n  lookup wmAnnotate;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_lsbs(f, original_order)
    rename(f, family)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, MAP_Y + MAP_H + 65)
    f.save(out_path)
    print(out_path, len(CITIES), "city names,",
          sum(r.count("#") for r in GRID), "continent dots")
    return out_path


LINES = [
    "Praha, London, New York, Tokyo ",
    "Sydney, Cairo, São Paulo, Reykjavík ",
    "Singapore, Cape Town, Los Angeles. ",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT WorldMap")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-WorldMap.ttf"))
    ap.add_argument("--family", default="SmartOT WorldMap")
    args = ap.parse_args()
    print(build_worldmap(args.base, args.out, args.family))
