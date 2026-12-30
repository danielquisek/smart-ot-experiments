#!/usr/bin/env python3
"""SmartOT Distance: type "Prague-Berlin", the great-circle distance
and bearing appear above it (calt + COLR). Text untouched.

  Prague-Berlin        Paris-London
  (a red arrow and "280 km N" / "340 km NW" in small blue type,
  centred over the pair.)

Mechanism: 20 European cities with real coordinates are baked into
this builder, which computes the haversine distance and initial
bearing for all 380 ordered pairs at build time (distance rounded
to the nearest 10 km, bearing rounded to the nearest compass
octant, arrow glyph drawn rotated to that octant). Each pair's
first letter has a twin glyph carrying the annotation as scaled
glyph composites (also in the base glyph, as the mono fallback).
calt pattern-matches "City-City" (hyphen or en-dash, both
capitalised or both lowercase) once the pair is complete, at end
of text or when a boundary -- space or punctuation -- follows. In
a chain like Prague-Berlin-Prague only the last leg annotates. A protect lookup first twins any
letter that follows a letter or digit, so pairs glued inside
longer words never fire: "xPrague-Berlin ", "Prague-Berlinx " and
"Prague-Prague " stay plain.

Limits: only the 20 cities in the table, single-word names spelled
as listed (Prague not Praha, Vienna not Wien, Zurich without the
umlaut), both capitalised or both lowercase -- mixed case like
"Prague-berlin" does not trigger. End of text annotates too; a
newline alone is not a boundary. Distances are
straight-line great-circle between city centres, rounded to
10 km, not road, rail or flight distances; the arrow and compass
point show the initial bearing, rounded to 45-degree octants, so
they are a rough "which way?", not navigation. The annotation
rises above cap height: use a line-height of about 1.45 or more.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

# City -> (latitude, longitude) of the city centre, degrees.
CITIES = {
    "Prague": (50.0755, 14.4378),
    "Berlin": (52.5200, 13.4050),
    "Vienna": (48.2082, 16.3738),
    "Warsaw": (52.2297, 21.0122),
    "Budapest": (47.4979, 19.0402),
    "Bratislava": (48.1486, 17.1077),
    "London": (51.5074, -0.1278),
    "Paris": (48.8566, 2.3522),
    "Madrid": (40.4168, -3.7038),
    "Lisbon": (38.7223, -9.1393),
    "Rome": (41.9028, 12.4964),
    "Amsterdam": (52.3676, 4.9041),
    "Brussels": (50.8503, 4.3517),
    "Copenhagen": (55.6761, 12.5683),
    "Stockholm": (59.3293, 18.0686),
    "Oslo": (59.9139, 10.7522),
    "Helsinki": (60.1699, 24.9384),
    "Dublin": (53.3498, -6.2603),
    "Athens": (37.9838, 23.7275),
    "Zurich": (47.3769, 8.5417),
}

OCTANTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

BLUE = (0x00, 0x57, 0xB8, 0xFF)     # distance text
RED = (0xD9, 0x2B, 0x2B, 0xFF)      # bearing arrow
PALETTE = [BLUE, RED]
TEXT_SCALE, TEXT_Y = 0.45, 840      # baseline of the annotation
ARROW_W, ARROW_GAP = 300, 90        # arrow slot width, gap to text

ALNUM_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "0123456789áčďéěíňóřšťúůýžäöüàâçèêëîïôùûÿñøåæœã"
               "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ")


def distance_bearing(a, b):
    """Great-circle distance (km, rounded to 10) and initial bearing
    octant from city a to city b."""
    lat1, lon1 = map(math.radians, CITIES[a])
    lat2, lon2 = map(math.radians, CITIES[b])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = (math.sin(dlat / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2)
    km = 2 * 6371.0088 * math.asin(math.sqrt(h))
    theta = math.atan2(math.sin(dlon) * math.cos(lat2),
                       math.cos(lat1) * math.sin(lat2)
                       - math.sin(lat1) * math.cos(lat2) * math.cos(dlon))
    bearing = math.degrees(theta) % 360
    octant = OCTANTS[round(bearing / 45) % 8]
    return int(round(km / 10) * 10), octant


def annotation(a, b):
    km, octant = distance_bearing(a, b)
    return f"{km} km {octant}", octant


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def fix_lsbs(f, original_order):
    """COLR layer glyphs are positioned by their lsb; it must equal
    xMin or renderers (FreeType) shift the layer."""
    glyf = f["glyf"]
    for name in f.getGlyphOrder():
        if name in original_order:
            continue
        g = glyf[name]
        g.recalcBounds(glyf)
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def arrow_glyph(f, octant):
    """Arrow pointing along the octant, centred on the origin."""
    name = f"dist.arrow{octant}"
    if name in f.getGlyphOrder():
        return name
    theta = math.radians(OCTANTS.index(octant) * 45)
    # arrow pointing up (north), rotated clockwise by the bearing
    pts = [(-42, -170), (42, -170), (42, 40), (130, 40), (0, 190),
           (-130, 40), (-42, 40)]
    pen = TTGlyphPen(None)
    for i, (x, y) in enumerate(pts):
        rx = x * math.cos(theta) + y * math.sin(theta)
        ry = -x * math.sin(theta) + y * math.cos(theta)
        (pen.moveTo if i == 0 else pen.lineTo)((round(rx), round(ry)))
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)


def build_distance(base_path, out_path, family):
    f = load(base_path)
    original_order = set(f.getGlyphOrder())
    adv = lambda g: f["hmtx"][g][0]

    small_cache = {}

    def scaled_twin(gname, scale):
        key = (gname, scale)
        if key not in small_cache:
            pen = TTGlyphPen(f.getGlyphSet())
            f.getGlyphSet()[gname].draw(
                TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
            name = f"{gname}.s{round(scale * 100)}"
            add_glyph(f, name, pen.glyph(), round(adv(gname) * scale))
            small_cache[key] = name
        return small_cache[key]

    layer_cache = {}

    def layer_at(gname, x, y):
        """Baked COLR layer: glyph composited at (x, y), advance 0.
        Cached and x quantised so twins share layer glyphs."""
        x = round(x / 50) * 50
        key = (gname, x, y)
        if key not in layer_cache:
            tag = f"n{-x}" if x < 0 else str(x)
            name = f"{gname}.at{tag}_{y}"
            composite(f, name, [(gname, x, y)], 0)
            layer_cache[key] = name
        return layer_cache[key]

    # protect twins for every letter used in a city name, both cases
    name_chars = sorted({c for name in CITIES for c in name})
    protect_chars = sorted(set(name_chars + [c.lower() for c in name_chars]))
    for ch in protect_chars:
        g = glyph_for(f, ch)
        composite(f, f"{g}.safe", [(g, 0, 0)], adv(g))

    layers = {}
    variants = {}   # (form_a, form_b) -> twin glyph name
    for a in CITIES:
        for b in CITIES:
            if a == b:
                continue
            text, octant = annotation(a, b)
            for form_a, form_b in ((a, b), (a.lower(), b.lower())):
                first = glyph_for(f, form_a[0])
                word = f"{form_a}-{form_b}"
                word_w = sum(adv(glyph_for(f, ch)) for ch in word)
                twin = (f"{first}.dist_{form_a}_{form_b}_"
                        f"{text.replace(' ', '')}")
                glyphs = [glyph_for(f, ch) for ch in text]
                assert all(glyphs), text
                text_w = sum(round(adv(g) * TEXT_SCALE) for g in glyphs)
                total_w = ARROW_W + ARROW_GAP + text_w
                x = word_w // 2 - total_w // 2
                twin_layers = [(first, 0xFFFF),
                               (layer_at(arrow_glyph(f, octant),
                                         x + ARROW_W // 2, TEXT_Y + 140), 1)]
                x += ARROW_W + ARROW_GAP
                for g in glyphs:
                    if g != "space":
                        twin_layers.append(
                            (layer_at(scaled_twin(g, TEXT_SCALE),
                                      x, TEXT_Y), 0))
                    x += round(adv(g) * TEXT_SCALE)
                composite(f, twin, [(g, 0, 0) for g, _ in twin_layers],
                          adv(first))
                layers[twin] = twin_layers
                variants[(form_a, form_b)] = twin

    def seq(form):
        """Glyph sequence after the protect stage: a letter that
        follows a letter is .safe, the first letter and the one
        after the hyphen stay plain."""
        out, prev_alnum = [], False
        for ch in form:
            g = glyph_for(f, ch)
            out.append(f"{g}.safe" if prev_alnum and ch.isalnum() else g)
            prev_alnum = ch.isalnum()
        return out

    alnum = [glyph_for(f, c) for c in dict.fromkeys(ALNUM_CHARS)]
    alnum = [g for g in alnum if g]
    safe = [f"{glyph_for(f, c)}.safe" for c in protect_chars]
    boundary = [glyph_for(f, c) for c in " \u00a0.,!?;:)]}\"/”’"]
    boundary = [b for b in boundary if b]
    hyphen, endash = glyph_for(f, "-"), glyph_for(f, "–")
    fea = "@distAlnum = [" + " ".join(alnum) + "];\n"
    fea += "@distSafe = [" + " ".join(safe) + "];\n"
    fea += "@distBnd = [" + " ".join(boundary) + "];\n"
    fea += "lookup distProtect {\n" + "".join(
        f"  sub [@distAlnum @distSafe] {glyph_for(f, c)}' "
        f"by {glyph_for(f, c)}.safe;\n" for c in protect_chars) + "} distProtect;\n"
    # 1520 contextual rules overflow one GSUB subtable, so the
    # annotate stage is chunked into lookups of 200 rules; a twin
    # substituted by an earlier chunk matches no later context.
    rules = []
    ordered = sorted(variants.items(),
                     key=lambda kv: -len(kv[0][0]) - len(kv[0][1]))
    for (form_a, form_b), twin in ordered:
        sa, sb = seq(form_a), seq(form_b)
        for sep in (hyphen, endash):
            rest = " ".join(sa[1:] + [sep] + sb)
            rules.append(f"  sub {sa[0]}' {rest} @distBnd by {twin};\n")
    # end of text (ignore+sub pairs stay in one chunk: the boundary
    # rules above are an even count and chunks are 200)
    for (form_a, form_b), twin in ordered:
        sa, sb = seq(form_a), seq(form_b)
        for sep in (hyphen, endash):
            rest = " ".join(sa[1:] + [sep] + sb)
            rules.append(f"  ignore sub {sa[0]}' {rest} "
                         f"[@distAlnum @distSafe {hyphen} {endash}];\n")
            rules.append(f"  sub {sa[0]}' {rest} by {twin};\n")
    lookup_names = []
    for i in range(0, len(rules), 200):
        name = f"distAnnotate{i // 200}"
        lookup_names.append(name)
        fea += f"lookup {name} {{\n" + "".join(rules[i:i + 200]) + f"}} {name};\n"
    fea += ("feature calt {\n  lookup distProtect;\n"
            + "".join(f"  lookup {n};\n" for n in lookup_names)
            + "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_component_flags(f)
    fix_lsbs(f, original_order)
    rename(f, family)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1250)
    f.save(out_path)
    print(out_path, len(CITIES), "cities,",
          len(CITIES) * (len(CITIES) - 1), "ordered pairs")
    return out_path


SAMPLE = "Prague-Berlin \nParis-London "

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Distance")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Distance.ttf"))
    ap.add_argument("--family", default="SmartOT Distance")
    args = ap.parse_args()
    print(build_distance(args.base, args.out, args.family))
