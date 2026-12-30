#!/usr/bin/env python3
"""SmartOT Compass: type a bearing or a wind, a compass rose appears
above it with the needle pointing that way (calt + COLR). Text
untouched.

  45°   SW   135°   NE   NNE   270°   ...

Scope: every bearing that is a multiple of 15 degrees, written with
a degree sign -- 0°, 15°, 30°, ..., 345° (the ones under 100 also
work zero-padded to three figures: 000°, 045°, 090°) -- and the 16
compass winds in capitals: N NNE NE ENE E ESE SE SSE S SSW SW WSW
W WNW NW NNW. The token must not be glued to a letter or digit on
either side; end of text is fine, so the rose appears as soon as
the token is complete. "x45°", "45°x", "360°", "7°", a decimal
like "45.0°" and lowercase "ne" never trigger. The needle is baked
artwork, one rotated polygon pair per direction (32 directions:
the 24 fifteen-degree bearings plus the 8 odd winds at 22.5-degree
offsets); the red half points along the bearing, the dark half is
the tail, and a red triangle marks north on the ring.

Limits: only the bearings and winds above -- no other angles, no
lowercase or spelled-out winds ("north-east"), no bearing without
the degree sign. The rose is centred over the token and rises well
above the cap height: use a generous line-height (about 1.9) or
roses will crowd the line above, and tokens typed close together
will have overlapping roses. Single-letter winds mean a lone "S"
or "E" followed by a space also gets a rose.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             set_colr, rename)

SLATE = (0x5B, 0x6B, 0x82, 0xFF)     # ring and ticks
RED = (0xD9, 0x2B, 0x2B, 0xFF)       # needle head, north mark
INK = (0x1B, 0x1B, 0x2F, 0xFF)       # needle tail, hub
PALE = (0xEE, 0xF2, 0xF7, 0xFF)      # disc behind the rose
PALETTE = [SLATE, RED, INK, PALE]

WINDS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
         "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
TOKENS = {}                          # token -> bearing in degrees
for _deg in range(0, 360, 15):
    TOKENS[f"{_deg}°"] = float(_deg)
    if _deg < 100:
        TOKENS[f"{_deg:03d}°"] = float(_deg)
for _i, _wind in enumerate(WINDS):
    TOKENS[_wind] = _i * 22.5

R_OUT = 430                          # rose radius, units (UPM 1000)
R_IN = 392
CENTRE_Y = 1280                      # rose centre above the baseline

ALNUM_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "0123456789áčďéěíňóřšťúůýžäöüàâçèêëîïôùûÿñøåæœã"
               "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ")


def _poly(pen, pts):
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def _circle_pts(r, n=64, reverse=False):
    pts = [(round(r * math.sin(2 * math.pi * i / n)),
            round(r * math.cos(2 * math.pi * i / n))) for i in range(n)]
    return pts[::-1] if reverse else pts


def _dir(deg):
    """Unit vector along a bearing (clockwise from north) and its
    clockwise perpendicular."""
    t = math.radians(deg)
    return (math.sin(t), math.cos(t)), (math.cos(t), -math.sin(t))


def disc_glyph(f):
    pen = TTGlyphPen(None)
    _poly(pen, _circle_pts(R_OUT))
    return add_glyph(f, "cmpDisc", pen.glyph(), 0)


def rose_glyph(f):
    """Ring plus 16 ticks, origin at the rose centre."""
    pen = TTGlyphPen(None)
    _poly(pen, _circle_pts(R_OUT))
    _poly(pen, _circle_pts(R_IN, reverse=True))
    for i in range(16):
        deg = i * 22.5
        if i % 4 == 0:               # cardinal: longest, widest
            r0, half = 296, 15
        elif i % 2 == 0:             # intercardinal
            r0, half = 326, 11
        else:                        # secondary wind
            r0, half = 350, 8
        (ux, uy), (vx, vy) = _dir(deg)
        pts = [(round(r * ux + s * half * vx),
                round(r * uy + s * half * vy))
               for r, s in ((r0, -1), (r0, 1), (R_IN, 1), (R_IN, -1))]
        _poly(pen, pts)
    return add_glyph(f, "cmpRose", pen.glyph(), 0)


def north_glyph(f):
    """Red triangle just inside the ring at north."""
    pen = TTGlyphPen(None)
    _poly(pen, [(0, R_IN - 2), (-48, 288), (48, 288)])
    return add_glyph(f, "cmpNorth", pen.glyph(), 0)


def hub_glyph(f):
    pen = TTGlyphPen(None)
    _poly(pen, _circle_pts(44, n=32))
    return add_glyph(f, "cmpHub", pen.glyph(), 0)


def needle_glyphs(f, deg):
    """(head, tail) triangles for one bearing, origin at centre."""
    (ux, uy), (vx, vy) = _dir(deg)
    base = [(round(60 * vx), round(60 * vy)),
            (round(-60 * vx), round(-60 * vy))]
    head = TTGlyphPen(None)
    _poly(head, [(round(338 * ux), round(338 * uy))] + base)
    tail = TTGlyphPen(None)
    _poly(tail, [(round(-262 * ux), round(-262 * uy))] + base[::-1])
    code = int(round(deg * 2))
    return (add_glyph(f, f"cmpHead{code}", head.glyph(), 0),
            add_glyph(f, f"cmpTail{code}", tail.glyph(), 0))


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


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def build_compass(base_path, out_path, family):
    f = load(base_path)
    original_order = set(f.getGlyphOrder())
    adv = lambda g: f["hmtx"][g][0]
    disc = disc_glyph(f)
    rose = rose_glyph(f)
    north = north_glyph(f)
    hub = hub_glyph(f)
    needles = {deg: needle_glyphs(f, deg)
               for deg in sorted(set(TOKENS.values()))}

    # protect twins for characters used in tokens
    token_chars = sorted({c for tok in TOKENS for c in tok if c != "°"})
    for ch in token_chars:
        g = glyph_for(f, ch)
        composite(f, f"{g}.safe", [(g, 0, 0)], adv(g))

    layers = {}
    variants = {}
    for i, (tok, deg) in enumerate(TOKENS.items()):
        first = glyph_for(f, tok[0])
        token_w = sum(adv(glyph_for(f, c)) for c in tok)
        cx = token_w // 2
        head, tail = needles[deg]
        tag = f"cmp{i}"
        placed = {}
        for role, src in (("disc", disc), ("rose", rose),
                          ("north", north), ("head", head),
                          ("tail", tail), ("hub", hub)):
            placed[role] = composite(f, f"{src}.at{tag}",
                                     [(src, cx, CENTRE_Y)], 0)
        # twin name encodes the bearing (x2) for verification
        twin = f"{first}.cmp{int(round(deg * 2))}x{cx}"
        composite(f, twin,
                  [(first, 0, 0), (placed["disc"], 0, 0),
                   (placed["rose"], 0, 0), (placed["north"], 0, 0),
                   (placed["tail"], 0, 0), (placed["head"], 0, 0),
                   (placed["hub"], 0, 0)],
                  adv(first))
        layers[twin] = [(first, 0xFFFF), (placed["disc"], 3),
                        (placed["rose"], 0), (placed["north"], 1),
                        (placed["tail"], 2), (placed["head"], 1),
                        (placed["hub"], 2)]
        variants[tok] = twin

    def seq(tok):
        """Glyph sequence after the protect stage."""
        out, prev_alnum = [], False
        for ch in tok:
            g = glyph_for(f, ch)
            out.append(f"{g}.safe" if prev_alnum and ch != "°" else g)
            prev_alnum = ch.isalnum()
        return out

    alnum = [glyph_for(f, c) for c in dict.fromkeys(ALNUM_CHARS)]
    alnum = [g for g in alnum if g]
    safe = [f"{glyph_for(f, c)}.safe" for c in token_chars]
    boundary = [glyph_for(f, c) for c in " \u00a0.,!?;:)]}\"-–/”’"]
    boundary = [b for b in boundary if b]
    fea = "@cmpAlnum = [" + " ".join(alnum) + "];\n"
    fea += "@cmpSafe = [" + " ".join(safe) + "];\n"
    fea += "@cmpBnd = [" + " ".join(boundary) + "];\n"
    dec = [glyph_for(f, c) for c in ".,"]
    fea += "@cmpDec = [" + " ".join(x for x in dec if x) + "];\n"
    fea += "lookup cmpProtect {\n" + "".join(
        f"  sub [@cmpAlnum @cmpSafe @cmpDec] {glyph_for(f, c)}' "
        f"by {glyph_for(f, c)}.safe;\n" for c in token_chars) + "} cmpProtect;\n"
    fea += "lookup cmpAnnotate {\n"
    for tok in sorted(variants, key=len, reverse=True):
        s = seq(tok)
        fea += f"  sub {s[0]}' {' '.join(s[1:])} @cmpBnd by {variants[tok]};\n"
    for tok in sorted(variants, key=len, reverse=True):
        s = seq(tok)
        fea += (f"  ignore sub {s[0]}' {' '.join(s[1:])} "
                "[@cmpAlnum @cmpSafe];\n")
        fea += f"  sub {s[0]}' {' '.join(s[1:])} by {variants[tok]};\n"
    fea += "} cmpAnnotate;\n"
    fea += "feature calt {\n  lookup cmpProtect;\n  lookup cmpAnnotate;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_component_flags(f)
    fix_lsbs(f, original_order)
    rename(f, family)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent,
                                CENTRE_Y + R_OUT + 40)
    f.save(out_path)
    print(out_path, len(TOKENS), "tokens,", len(needles), "needle directions")
    return out_path


LINES = [
    "45° SW 135° NE ",
    "0° 90° 180° 270° ",
    "NNE ESE SSW WNW ",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Compass")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Compass.ttf"))
    ap.add_argument("--family", default="SmartOT Compass")
    args = ap.parse_args()
    print(build_compass(args.base, args.out, args.family))
