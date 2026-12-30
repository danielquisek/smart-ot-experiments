#!/usr/bin/env python3
"""SmartOT Moon: actual primary phase dates in UTC, 2020–2035.

Type a standalone ISO date for a new, first-quarter, full or last-quarter
moon, followed by punctuation/space. A disc illustrates the phase in a
northern-hemisphere view. Dates come from the bundled US Naval Observatory
UTC almanac snapshot, not an approximate mean lunation. Local calendar dates
can differ near midnight. Only the exact primary phase day is annotated.
"""
import math
import os as _os, sys as _sys
import json
from pathlib import Path
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, word_guard

AMBER = (0xF2, 0xA9, 0x00, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)
PALE = (0xE3, 0xE8, 0xF2, 0xFF)
R = 145            # moon disc radius
CY = 915           # disc centre height
def phase_dates():
    """Primary phase dates from the frozen USNO UTC calendar."""
    data=json.loads((Path(__file__).parent/"moon-phases-usno.json").read_text())
    return [(date,phase) for date,phase,time in data["phases"]]


def _circle(pen, r, reverse=False):
    steps = range(24, -1, -1) if reverse else range(25)
    pts = [(r * math.cos(i * math.pi / 12), r * math.sin(i * math.pi / 12))
           for i in steps]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def disc_glyph(f, name):
    pen = TTGlyphPen(None)
    _circle(pen, R)
    return add_glyph(f, name, pen.glyph(), 0)


def ring_glyph(f, name):
    pen = TTGlyphPen(None)
    _circle(pen, R)
    _circle(pen, R - 15, reverse=True)
    return add_glyph(f, name, pen.glyph(), 0)


def half_glyph(f, name, side):
    """Lit half-disc: side=+1 right (first quarter), -1 left (last)."""
    pen = TTGlyphPen(None)
    pts = [(side * R * math.sin(i * math.pi / 12),
            R * math.cos(i * math.pi / 12)) for i in range(13)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)




def build_moon(base_path, out_path, family):
    f = load(base_path)
    original_order=set(f.getGlyphOrder())
    disc = disc_glyph(f, "moon.disc")
    ring = ring_glyph(f, "moon.ring")
    half_r = half_glyph(f, "moon.halfR", +1)
    half_l = half_glyph(f, "moon.halfL", -1)
    # COLR layer recipes per phase: (primitive, palette index)
    recipe = {
        "new": [(disc, 2), (ring, 1)],
        "full": [(disc, 0), (ring, 1)],
        "first": [(disc, 2), (half_r, 0), (ring, 1)],
        "last": [(disc, 2), (half_l, 0), (ring, 1)],
    }
    layers = {}
    variants = {}
    for iso, phase in phase_dates():
        glyphs = [glyph_for(f, ch) for ch in iso]
        first = glyphs[0]
        date_w = sum(f["hmtx"][g][0] for g in glyphs)
        cx = date_w // 2
        name = f"{first}.moon{iso.replace('-', '')}"
        comps = [(first, 0, 0)]
        baked = []
        for prim, idx in recipe[phase]:
            lname = f"{prim}.at{iso.replace('-', '')}"
            if lname not in f.getGlyphOrder():
                composite(f, lname, [(prim, cx, CY)], 0)
            comps.append((lname, 0, 0))
            baked.append((lname, idx))
        composite(f, name, comps, f["hmtx"][first][0])
        layers[name] = [(first, 0xFFFF)] + baked
        variants[iso] = (glyphs, name)
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, " ")) if g]
    boundary = spaces + [g for g in (glyph_for(f, c) for c in
                         ".,!?;:)]}\"–/”’") if g]
    guard = word_guard(f) + [glyph_for(f,"-")]
    fea = f"@bnd = [{' '.join(boundary)}];\n"
    fea += f"@guard = [{' '.join(sorted({g for g in guard if g}))}];\n"
    items = list(variants.items())
    lookups = []
    for start in range(0, len(items), 12):   # chunk the big table
        lname = f"Moon{start // 12}"
        lookups.append(lname)
        fea += f"lookup {lname} {{\n"
        for iso, (glyphs, name) in items[start:start + 12]:
            rest = " ".join(glyphs[1:])
            fea += f"  ignore sub @guard {glyphs[0]}' {rest} @bnd;\n"
        for iso, (glyphs, name) in items[start:start + 12]:
            rest = " ".join(glyphs[1:])
            fea += f"  sub {glyphs[0]}' {rest} @bnd by {name};\n"
        fea += f"}} {lname};\n"
    fea += "feature calt {\n" + "".join(f"  lookup {n};\n" for n in lookups) \
        + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [AMBER, INK, PALE])
    for name in set(f.getGlyphOrder())-original_order:
        g=f["glyf"][name];g.recalcBounds(f["glyf"]);adv,_=f["hmtx"][name];f["hmtx"][name]=(adv,getattr(g,"xMin",0))
    rename(f, family)
    f.save(out_path)
    return out_path


# full, new, first quarter, last quarter (official UTC dates)
LINES = ["Full 2026-01-03, new 2026-01-18,",
         "first 2026-01-26, last 2026-01-10.",
         "Full 2026-12-24, new 2026-12-09,",
         "ordinary 2026-01-05 stays plain."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Moon")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Moon.ttf"))
    ap.add_argument("--family", default="SmartOT Moon")
    args = ap.parse_args()
    print(build_moon(args.base, args.out, args.family))
