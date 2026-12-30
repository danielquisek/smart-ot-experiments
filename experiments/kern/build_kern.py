#!/usr/bin/env python3
"""SmartOT Kern: classic kerning-problem pairs flag themselves
(calt + COLR).

When one of the ~36 listed pairs occurs (AV VA AW WA AY YA, To Ta Te
Ty Tr Tu, Pa Pe Po Pu, Va Ve Vo Vu, Wa We Wo, Ya Ye Yo, Ly Lv,
Fa Fe Fo, and r. r, v. w. y. before punctuation), both letters turn
orange and a shared underbar joins them, with a small red tick at
the join marking the gap that wants kerning. It is a highlighter,
not a kerning engine: spacing itself is unchanged (the base GPOS
kern feature, if any, still applies as usual), and the text layer
is untouched.

Limits: only the listed pairs flag -- it is a pattern table, not
shape analysis, so pairs in other scripts/cases (av, Av, \u00c4V ...)
and unlisted combinations (LT, F,) stay ink. In runs like AVA or
WAVE a letter shared by two pairs gets the joined "both" twin
where the contextual rules can see it; very long overlapping runs
may mark in chunks rather than as one span.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, rect_glyph, set_colr, rename

ORANGE = (0xE8, 0x6A, 0x00, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)

PAIRS = (
    "AV VA AW WA AY YA "
    "To Ta Te Ty Tr Tu "
    "Pa Pe Po Pu "
    "Va Ve Vo Vu "
    "Wa We Wo "
    "Ya Ye Yo "
    "Ly Lv "
    "Fa Fe Fo "
    "r. r, v. w. y."
).split()


def build_kern(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    bar_y, bar_t = -int(0.11 * upm), int(0.028 * upm)
    chars = sorted({c for pair in PAIRS for c in pair})
    layers = {}
    # three roles per character: L = left of a pair (bar runs to the
    # right edge), R = right of a pair (bar from the left edge, red
    # tick at the join), B = both (shared letter in a run like AVA).
    for ch in chars:
        g = glyph_for(f, ch)
        assert g, ch
        adv, lsb = f["hmtx"][g]
        right = max(adv - lsb, lsb + 1)
        bars = {}
        for role, (x0, x1) in {"L": (lsb, adv), "R": (0, right),
                               "B": (0, adv)}.items():
            bar = f"{g}.kernbar{role}"
            rect_glyph(f, bar, x0, bar_y, x1, bar_y + bar_t, adv)
            bars[role] = bar
        tick = f"{g}.kerntick"
        rect_glyph(f, tick, 0, bar_y - int(0.05 * upm),
                   int(0.022 * upm), bar_y + bar_t + int(0.05 * upm), adv)
        for role in "LRB":
            twin = f"{g}.kern{role}"
            comps = [(g, 0, 0), (bars[role], 0, 0)]
            lay = [(g, 0), (bars[role], 0)]
            if role in "RB":
                comps.append((tick, 0, 0))
                lay.append((tick, 1))
            composite(f, twin, comps, adv)
            layers[twin] = lay

    fea = ""
    for role in "LRB":
        fea += f"lookup kern{role} {{\n"
        for ch in chars:
            g = glyph_for(f, ch)
            # a plain glyph, or an already-marked one, becomes role
            fea += f"  sub {g} by {g}.kern{role};\n"
            for prev in "LRB":
                if prev != role:
                    fea += f"  sub {g}.kern{prev} by {g}.kern{role};\n"
        fea += f"}} kern{role};\n"

    # Separate lookups per stage: a contextual lookup skips past its
    # match, so one lookup alone would mark WA in WAVE but miss the
    # overlapping AV. Each stage rescans the whole run; repeating
    # the marked stages lets the marking propagate along long runs.
    fea += "lookup kernPairs1 {\n"
    for pair in PAIRS:
        a, b = (glyph_for(f, c) for c in pair)
        fea += f"  sub {a}' lookup kernL {b}' lookup kernR;\n"
    fea += "} kernPairs1;\n"
    fea += "lookup kernPairs2 {\n"
    for pair in PAIRS:
        a, b = (glyph_for(f, c) for c in pair)
        # left already marked as right-of-previous-pair -> both
        fea += f"  sub {a}.kernR' lookup kernB {b}' lookup kernR;\n"
        fea += f"  sub {a}.kernB' lookup kernB {b}' lookup kernR;\n"
        # right already marked as left-of-next-pair -> both
        fea += f"  sub {a}' lookup kernL {b}.kernL' lookup kernB;\n"
        fea += f"  sub {a}' lookup kernL {b}.kernB' lookup kernB;\n"
        # both already marked from neighbouring pairs -> both
        fea += f"  sub {a}.kernR' lookup kernB {b}.kernL' lookup kernB;\n"
        fea += f"  sub {a}.kernR' lookup kernB {b}.kernB' lookup kernB;\n"
        fea += f"  sub {a}.kernB' lookup kernB {b}.kernL' lookup kernB;\n"
    fea += "} kernPairs2;\n"
    fea += ("feature calt {\n"
            "  lookup kernPairs1;\n"
            "  lookup kernPairs2;\n"
            "  lookup kernPairs2;\n"
            "  lookup kernPairs2;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [ORANGE, RED])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Kern")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Kern.ttf"))
    ap.add_argument("--family", default="SmartOT Kern")
    args = ap.parse_args()
    print(build_kern(args.base, args.out, args.family))
