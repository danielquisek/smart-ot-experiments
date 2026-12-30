#!/usr/bin/env python3
"""SmartOT Ligature: fi/fl/ff sequences glow as units (calt + COLR).

The sequences ffi, ffl, fi, fl and ff (longest first, so ffi wins
over ff+fi) turn green with a shared underbar and end ticks, showing
where a ligature would normally be set. The letters themselves stay
separate glyphs -- this marks the spot, it does not substitute a
ligature glyph -- and the text layer is untouched. A space breaks a
sequence naturally, so nothing joins across words; no boundary
confirmation is needed, the mark appears as soon as the sequence is
typed.

Note on liga: the Inter base carries no `liga` feature (only
`dlig`), and like every Smart OT builder this one replaces the GSUB
table with its calt feature, so no ligature substitution happens in
this font at all. The calt marking therefore always runs on the
plain letters. If these rules were ported into a font that keeps a
real `liga`, feature order would matter: run this calt before liga,
or the ligature glyph would replace the letters before they could
be marked.

Limits: lowercase f-sequences only (Fi, FI, st, ct, long-s forms
stay ink). Overlapping runs (ffff, fffi) mark in chunks -- the
first sequence wins and the remainder is judged on its own -- and
the mark says nothing about whether a ligature is desirable in a
given language or word (e.g. across a compound boundary).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import GREEN, load, glyph_for, composite, rect_glyph, set_colr, rename

SEQUENCES = ["ffi", "ffl", "fi", "fl", "ff"]  # longest first


def build_ligature(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    bar_y, bar_t = -int(0.11 * upm), int(0.028 * upm)
    tick_h = int(0.07 * upm)
    layers = {}
    # roles: L = first letter, M = middle of ffi/ffl, R = last letter.
    # The underbar runs edge to edge between letters so the sequence
    # reads as one joined unit; L and R carry a small upward end tick.
    for ch in "fil":
        g = glyph_for(f, ch)
        assert g, ch
        adv, lsb = f["hmtx"][g]
        right = max(adv - lsb, lsb + 1)
        for role, (x0, x1) in {"L": (lsb, adv), "M": (0, adv),
                               "R": (0, right)}.items():
            bar = f"{g}.ligbar{role}"
            rect_glyph(f, bar, x0, bar_y, x1, bar_y + bar_t, adv)
            comps = [(g, 0, 0), (bar, 0, 0)]
            lay = [(g, 0), (bar, 0)]
            if role in "LR":
                tx = lsb if role == "L" else right - int(0.022 * upm)
                tick = f"{g}.ligtick{role}"
                rect_glyph(f, tick, tx, bar_y, tx + int(0.022 * upm),
                           bar_y + bar_t + tick_h, adv)
                comps.append((tick, 0, 0))
                lay.append((tick, 0))
            twin = f"{g}.lig{role}"
            composite(f, twin, comps, adv)
            layers[twin] = lay

    fea = ""
    for role in "LMR":
        fea += f"lookup lig{role} {{\n"
        for ch in "fil":
            g = glyph_for(f, ch)
            fea += f"  sub {g} by {g}.lig{role};\n"
        fea += f"}} lig{role};\n"

    fea += "feature calt {\n"
    for seq in SEQUENCES:
        glyphs = [glyph_for(f, c) for c in seq]
        roles = ["L"] + ["M"] * (len(seq) - 2) + ["R"]
        rule = " ".join(f"{g}' lookup lig{r}" for g, r in zip(glyphs, roles))
        fea += f"  sub {rule};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREEN])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Ligature")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Ligature.ttf"))
    ap.add_argument("--family", default="SmartOT Ligature")
    args = ap.parse_args()
    print(build_ligature(args.base, args.out, args.family))
