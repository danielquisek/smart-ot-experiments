#!/usr/bin/env python3
"""SmartOT Life: a typed row of Game of Life cells evolves above itself.

Type exactly 10 cells, '#' alive and '.' dead, then a space:
"...###.... " (a blinker) grows three stacked rows above the typed
row -- generation 1 nearest the text, generation 3 on top, greens
fading with time, dead cells as faint frames so the grid reads.
The typed cells re-space into a monospace grid when the row fires;
the text layer is untouched (calt only).

Mechanism (contextual state propagation, no 1024-entry table): the
centre row of generation k at column i depends only on the typed
cells within radius k, so radius 3 (7 cells) decides all three
generations for a column. A Protect stage swaps any cell preceded
by a cell/letter/digit for an identical .prot twin, so only the
first cell of a run stays plain. Pos0 then fires only on plain +
9 .prot cells + boundary (exactly 10 cells; longer/shorter runs
never fire) and swaps it for one of 16 position-specific variants encoding
(typed state, gen1, gen2, gen3). Pos1..Pos9 follow one column per
lookup: backtrack variant classes give the left neighbours' typed
states, lookahead .prot cells the right neighbours', cells outside
the typed row count as dead. The variant glyph is a composite of
the typed cell plus three squares; COLR paints the squares, the
composite is the mono fallback. The builder asserts the
per-column neighbourhood function against a full 2-D simulation
for all 1024 typed rows.

Honest limits: exactly 10 cells, and the stacked rows are the
centre row of each generation -- cells born above/below the typed
row are not drawn, though they do affect later generations (full
2-D rules, infinite plane, everything outside the typed row starts
dead). The row needs a following space/punctuation to fire, and a
letter/digit glued to its left blocks it; ten dots in a row fire
an all-dead grid. Size cost: 160 variant glyphs and ~800
contextual rules. Size: 249 KB TTF / 82 KB WOFF2 (base 336 KB).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import itertools
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             rect_glyph, frame_glyph, set_colr, rename)

WIDTH = 10
CELL_ADV = 520          # mono advance of a fired cell
SQ_X0, SQ_X1 = 60, 460  # square span inside the cell
ROW_Y = [800, 1130, 1460]   # generation 1..3 square baselines
SQ_H = 260
BOUNDARY = " !?;:)]}%\"\u201d\u2019'/-"
# palette: 0..2 = generation 1..3 greens, 3 = dead frame
PALETTE = [(0x0E, 0x7A, 0x3D, 0xFF), (0x2F, 0xA8, 0x4F, 0xFF),
           (0x7A, 0xC7, 0x4F, 0xFF), (0xD8, 0xD8, 0xE0, 0xFF)]


def step(live):
    cand = {(x + dx, y + dy) for x, y in live
            for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    out = set()
    for p in cand:
        n = sum((p[0] + dx, p[1] + dy) in live
                for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
        if n == 3 or (p in live and n == 2):
            out.add(p)
    return out


def centre_gens(row):
    """Centre row of generations 1..3 for a typed row (full 2-D)."""
    live = {(x, 0) for x, c in enumerate(row) if c == "#"}
    gens = []
    for _ in range(3):
        live = step(live)
        gens.append("".join("#" if (x, 0) in live else "."
                            for x in range(len(row))))
    return gens


def neighbourhood_bits(cells7):
    """(gen1, gen2, gen3) bits at the centre of a 7-cell typed row."""
    row = "".join("#" if b else "." for b in cells7)
    return tuple(1 if g[3] == "#" else 0 for g in centre_gens(row))


def assert_all_rows():
    for bits in itertools.product((0, 1), repeat=WIDTH):
        row = "".join("#" if b else "." for b in bits)
        gens = centre_gens(row)
        for i in range(WIDTH):
            cells7 = [bits[j] if 0 <= j < WIDTH else 0
                      for j in range(i - 3, i + 4)]
            want = tuple(1 if g[i] == "#" else 0 for g in gens)
            assert neighbourhood_bits(cells7) == want, (row, i)


def build_font(base_path, out_path, family):
    assert_all_rows()
    f = load(base_path)
    g_hash, g_dot = glyph_for(f, "#"), glyph_for(f, ".")
    # protected twins (identical, original advance: unfired text is plain)
    for g in (g_hash, g_dot):
        composite(f, g + ".prot", [(g, 0, 0)], f["hmtx"][g][0])
    # typed-cell bases centred in the mono cell; '#' scaled to fit
    glyf = f["glyf"][g_hash]
    s = 0.72
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[g_hash].draw(TransformPen(pen, (s, 0, 0, s, 0, 0)))
    add_glyph(f, g_hash + ".lifeBase", pen.glyph(), CELL_ADV)
    hash_dx = round((CELL_ADV - (glyf.xMax - glyf.xMin) * s) / 2
                    - glyf.xMin * s)
    dot_dx = (CELL_ADV - f["hmtx"][g_dot][0]) // 2
    # square layer glyphs, one alive/dead pair per generation row
    for r, y in enumerate(ROW_Y):
        rect_glyph(f, f"lifeAlive{r}", SQ_X0, y, SQ_X1, y + SQ_H, 0)
        frame_glyph(f, f"lifeDead{r}", SQ_X0, y, SQ_X1, y + SQ_H, 26, 0)
    # variants per position: typed state x (gen1, gen2, gen3) bits.
    # Position-specific names matter: a Pos lookup scanning left to
    # right must not cascade onto the next column in the same pass,
    # and backtrack classes of position-specific variants prevent it.
    layers = {}
    for pos in range(WIDTH):
        for centre, g, base, dx in ((1, g_hash, g_hash + ".lifeBase", hash_dx),
                                    (0, g_dot, g_dot, dot_dx)):
            for bits in itertools.product((0, 1), repeat=3):
                name = f"{g}.life{pos}_{''.join(map(str, bits))}"
                comps = [(base, dx, 0)]
                colr = [(base, 0xFFFF)]
                for r, b in enumerate(bits):
                    sq = f"lifeAlive{r}" if b else f"lifeDead{r}"
                    comps.append((sq, 0, 0))
                    colr.append((sq, r if b else 3))
                composite(f, name, comps, CELL_ADV)
                layers[name] = colr
    # --- feature file ---
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    glue = letters + digits + [g_hash, g_dot,
                               g_hash + ".prot", g_dot + ".prot"]
    fea = "@glue = [" + " ".join(glue) + "];\n"
    fea += "@cellProt = [%s.prot %s.prot];\n" % (g_hash, g_dot)
    for pos in range(WIDTH):
        fea += f"@aliveVar{pos} = [" + " ".join(
            f"{g_hash}.life{pos}_{''.join(map(str, b))}"
            for b in itertools.product((0, 1), repeat=3)) + "];\n"
        fea += f"@deadVar{pos} = [" + " ".join(
            f"{g_dot}.life{pos}_{''.join(map(str, b))}"
            for b in itertools.product((0, 1), repeat=3)) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    bclass = "[" + " ".join(b for b in boundary if b) + "]"
    fea += "feature calt {\n  lookup Protect {\n"
    for g in (g_hash, g_dot):
        fea += f"    sub @glue {g}' by {g}.prot;\n"
    fea += "  } Protect;\n"
    for i in range(WIDTH):
        left = list(range(max(0, i - 3), i))
        right = list(range(i + 1, min(WIDTH, i + 4)))
        known = left + [i] + right
        fea += f"  lookup Pos{i} {{\n"
        for assign in itertools.product((0, 1), repeat=len(known)):
            state = dict(zip(known, assign))
            cells7 = [state.get(j, 0) for j in range(i - 3, i + 4)]
            bits = neighbourhood_bits(cells7)
            centre_g = g_hash if state[i] else g_dot
            variant = f"{centre_g}.life{i}_{''.join(map(str, bits))}"
            back = " ".join(f"@aliveVar{j}" if state[j] else f"@deadVar{j}"
                            for j in left)
            target = centre_g if i == 0 else centre_g + ".prot"
            look = " ".join((g_hash if state[j] else g_dot) + ".prot"
                            for j in right)
            if i == 0:  # validate exactly WIDTH cells + boundary
                look += " " + " ".join(["@cellProt"] * (WIDTH - 1 - len(right)))
                look += " " + bclass
            rule = " ".join(t for t in (back, target + "'", look) if t)
            fea += f"    sub {rule} by {variant};\n"
        fea += f"  }} Pos{i};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "width:", WIDTH, "asserted rows: 1024")
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Life")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Life.ttf"))
    ap.add_argument("--family", default="SmartOT Life")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
