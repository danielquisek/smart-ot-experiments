#!/usr/bin/env python3
"""SmartOT Sort: bubble sort drawn as bars above the numbers.

Type the digits 1-4 in any order and a space: "3142 " grows a
stack of bar rows above the digits, one row per swap, generation
order bottom-to-top, bar heights by value, the pair just swapped
highlighted orange (the rest blue). The top row is sorted; an
already-sorted "1234 " shows a single green row. The typed digits
re-space into a monospace grid aligned with the bars; the text
layer is untouched (calt only).

Mechanism (pattern table, calt only): the 24 permutations of
1234 are enumerated at build time and bubble-sorted in Python
(left-to-right passes, swap adjacent out-of-order pairs, record
the row after each swap; the builder asserts each step is one
adjacent inverted swap, the step count equals the inversion
count, and the last row is 1234). A Protect stage swaps a digit
preceded by a digit/letter for an identical .prot twin, so a
permutation cannot start inside a longer number or word.
Annotate fires on digit + 3 .prot digits + boundary and swaps
the first digit for a variant composite carrying the whole bar
stack (rect layer glyphs per row/column/value, COLR blue/orange,
composite as mono fallback); Claim then swaps the remaining
digits for centred .mono twins so they sit under their bars and
no shorter pattern can re-fire inside the span.

Honest limits: only the digits 1, 2, 3, 4, each exactly once, no
spaces or commas between them, and a following space/punctuation
is needed to fire ("3142" at the very end of a run, "31425",
"1123" and "3 1 4 2" all stay plain). Reverse order 4321 needs
6 swaps, so its stack is tall and protrudes well above the line.
Size cost: 24 variant glyphs and ~100 bar layer glyphs.
Size: 231 KB TTF / 80 KB WOFF2 (base 336 KB).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import itertools
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                             set_colr, rename)

DIGITS = "1234"
COL_ADV = 560           # mono advance per digit column
BAR_X = 130             # bar inset inside its column
BAR_W = 300
UNIT = 85               # bar height per unit of value
ROW_Y0 = 785            # first (bottom) row baseline
ROW_PITCH = 385
BOUNDARY = " .,!?;:)]}%\"\u201d\u2019'/-"
# palette: 0 = bar blue, 1 = swapped orange, 2 = sorted green,
# 3 = row baseline grey
PALETTE = [(0x00, 0x57, 0xB8, 0xFF), (0xE8, 0x6B, 0x00, 0xFF),
           (0x0E, 0x7A, 0x3D, 0xFF), (0xD8, 0xD8, 0xE0, 0xFF)]


def bubble_steps(perm):
    """[(row tuple, swapped pair or None)] after each swap."""
    a = list(perm)
    steps = []
    swapped = True
    while swapped:
        swapped = False
        for i in range(len(a) - 1):
            if a[i] > a[i + 1]:
                a[i], a[i + 1] = a[i + 1], a[i]
                steps.append((tuple(a), (i, i + 1)))
                swapped = True
    return steps or [(tuple(a), None)]


def assert_steps():
    for perm in itertools.permutations((1, 2, 3, 4)):
        steps = bubble_steps(perm)
        inversions = sum(1 for i in range(4) for j in range(i + 1, 4)
                         if perm[i] > perm[j])
        if inversions == 0:
            assert steps == [(perm, None)]
            continue
        assert len(steps) == inversions, perm
        prev = perm
        for row, pair in steps:
            i, j = pair
            assert j == i + 1 and prev[i] > prev[j], (perm, row)
            want = list(prev)
            want[i], want[j] = want[j], want[i]
            assert tuple(want) == row, (perm, row)
            prev = row
        assert prev == (1, 2, 3, 4), perm


def build_font(base_path, out_path, family):
    assert_steps()
    f = load(base_path)
    G = {c: glyph_for(f, c) for c in DIGITS}
    mono_dx = {}
    for c in DIGITS:
        g = G[c]
        composite(f, g + ".prot", [(g, 0, 0)], f["hmtx"][g][0])
        mono_dx[c] = (COL_ADV - f["hmtx"][g][0]) // 2
        composite(f, g + ".mono", [(g, mono_dx[c], 0)], COL_ADV)
    # bar + baseline layer glyphs (row 0 = first swap, bottom)
    max_rows = max(len(bubble_steps(p))
                   for p in itertools.permutations((1, 2, 3, 4)))
    for r in range(max_rows):
        y = ROW_Y0 + r * ROW_PITCH
        rect_glyph(f, f"sortBase{r}", 60, y - 30, 4 * COL_ADV - 60, y - 12, 0)
        for col in range(4):
            for v in (1, 2, 3, 4):
                x0 = col * COL_ADV + BAR_X
                rect_glyph(f, f"bar.r{r}c{col}v{v}",
                           x0, y, x0 + BAR_W, y + v * UNIT, 0)
    # one variant per permutation, baked over the first digit
    layers = {}
    variants = {}
    for perm in itertools.permutations((1, 2, 3, 4)):
        src = "".join(map(str, perm))
        first = G[src[0]]
        name = f"{first}.sort{src}"
        comps = [(first, mono_dx[src[0]], 0)]
        colr = [(first, 0xFFFF)]
        for r, (row, pair) in enumerate(bubble_steps(perm)):
            comps.append((f"sortBase{r}", 0, 0))
            colr.append((f"sortBase{r}", 3))
            for col, v in enumerate(row):
                bar = f"bar.r{r}c{col}v{v}"
                comps.append((bar, 0, 0))
                if pair is None:
                    idx = 2
                elif col in pair:
                    idx = 1
                else:
                    idx = 0
                colr.append((bar, idx))
        composite(f, name, comps, COL_ADV)
        layers[name] = colr
        variants[src] = name
    # --- feature file ---
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    all_digits = [glyph_for(f, str(d)) for d in range(10)]
    glue = letters + all_digits + [G[c] + ".prot" for c in DIGITS]
    fea = "@glue = [" + " ".join(glue) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    bclass = "[" + " ".join(b for b in boundary if b) + "]"
    fea += "feature calt {\n  lookup Protect {\n"
    for c in DIGITS:
        fea += f"    sub @glue {G[c]}' by {G[c]}.prot;\n"
    fea += "  } Protect;\n  lookup Annotate {\n"
    for src, name in variants.items():
        rest = " ".join(G[c] + ".prot" for c in src[1:])
        fea += f"    sub {G[src[0]]}' {rest} {bclass} by {name};\n"
    fea += "  } Annotate;\n  lookup Claim {\n"
    for src, name in variants.items():
        done = [name]
        for c in src[1:]:
            fea += (f"    sub {' '.join(done)} {G[c]}.prot' "
                    f"by {G[c]}.mono;\n")
            done.append(G[c] + ".mono")
    fea += "  } Claim;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "permutations:", len(variants), "max rows:", max_rows)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Sort")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Sort.ttf"))
    ap.add_argument("--family", default="SmartOT Sort")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
