#!/usr/bin/env python3
"""SmartOT Maze: type a seed, get a solvable maze above it.

Typing a seed -- a number from 1 to 20, or the word maze or
labyrinth -- draws a 9x9 maze
above the seed, centred over it. Enter at the green dot (gap in the
top wall), leave at the red dot (gap in the bottom wall). Every
seed always draws the same maze: the 22 mazes are generated at
build time with a recursive-backtracker (perfect maze: exactly one
route between any two cells), seeded deterministically per seed,
and the builder verifies each one with a breadth-first search from
entry cell to exit cell, regenerating with the next attempt seed
until the solution is at least 20 steps long, so no seed is a
trivial straight run. The seed text itself stays untouched and
copyable; calt only.

Mechanism: pattern table + calt, the above-word annotation engine
(protect / annotate / claim, as in Tempo). The maze artwork is
baked over the first glyph of the seed as merged wall-segment
rectangles (one glyph of rect contours, wall thickness 28 units,
cell 124, maze 1116x1116 units sitting with its floor 760 units
above the baseline); COLR paints the entry dot green and the exit
dot red, the plain composite is the mono fallback.

Honest limits: only the 22 listed seeds draw a maze -- 21, 0, 007,
Maze and mazes stay plain; the maze appears as soon as the seed is
complete, including at end of text, and a boundary is needed on
the left too (start of text, a space, or punctuation other than
. , / : -- a seed glued to a letter or digit stays plain, and a
colon after the seed, as in 7:30, draws nothing, and neither
does a decimal or thousands separator, as in 7.30 or 1,000); the
maze is wider than a
one- or two-digit seed, so seeds typed close together overlap
their mazes; at small text sizes the walls get thin (about 0.9 px
at 32 px text), so the maze wants display sizes, and about 1.9
line-heights of clear space above the seed.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

import math
import random
import unicodedata
import zlib
from collections import deque

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import (GREEN, RED, add_glyph, composite, glyph_for,
                             load, rename, set_colr)

SEEDS = [str(n) for n in range(1, 21)] + ["maze", "labyrinth"]
GRID = 9          # cells per side
CELL = 124        # cell size, units (UPM 1000)
WALL = 28         # wall thickness
FLOOR_Y = 760     # maze bottom edge above the baseline
DOT_R = 36        # entry/exit dot radius
MIN_SOLUTION = 20  # BFS steps, entry cell to exit cell
BOUNDARY = " .,!?;)]}%\u201d\u2019-"
PALETTE = [GREEN, RED]  # 0 = entry dot, 1 = exit dot


def generate(seed_text):
    """Deterministic perfect maze for a seed; BFS-verified solvable
    with a non-trivial solution. Returns (passages, entry_col,
    exit_col, solution_steps). passages: set of ((r,c),(r,c))."""
    base_seed = (1000 + int(seed_text)) if seed_text.isdigit() \
        else zlib.crc32(seed_text.encode("utf-8"))
    best = None
    for attempt in range(200):
        rng = random.Random(base_seed * 1000 + attempt)
        visited = {(0, 0)}
        stack = [(0, 0)]
        passages = set()
        while stack:
            r, c = stack[-1]
            nbrs = [(r + dr, c + dc) for dr, dc in
                    ((-1, 0), (1, 0), (0, -1), (0, 1))
                    if 0 <= r + dr < GRID and 0 <= c + dc < GRID
                    and (r + dr, c + dc) not in visited]
            if not nbrs:
                stack.pop()
                continue
            nxt = rng.choice(nbrs)
            passages.add(frozenset(((r, c), nxt)))
            visited.add(nxt)
            stack.append(nxt)
        entry_col = rng.randrange(GRID)
        exit_col = rng.randrange(GRID)
        # BFS entry cell -> exit cell
        start, goal = (0, entry_col), (GRID - 1, exit_col)
        dist = {start: 0}
        queue = deque([start])
        while queue:
            r, c = queue.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nxt = (r + dr, c + dc)
                if (0 <= nxt[0] < GRID and 0 <= nxt[1] < GRID
                        and nxt not in dist
                        and frozenset(((r, c), nxt)) in passages):
                    dist[nxt] = dist[(r, c)] + 1
                    queue.append(nxt)
        assert goal in dist, f"maze for {seed_text!r} unsolvable"
        steps = dist[goal]
        if best is None or steps > best[3]:
            best = (passages, entry_col, exit_col, steps)
        if steps >= MIN_SOLUTION:
            return passages, entry_col, exit_col, steps
    return best


def wall_rects(passages, entry_col, exit_col, ox):
    """Merged wall segments as rects (x0, y0, x1, y1), maze centred
    at x offset ox over the seed, floor at FLOOR_Y."""
    def open_between(a, b):
        return frozenset((a, b)) in passages

    rects = []
    half = WALL // 2
    top = FLOOR_Y + GRID * CELL
    # horizontal walls on grid lines 0..GRID (0 = top)
    for line in range(GRID + 1):
        cols = []
        for c in range(GRID):
            if line == 0:
                wall = c != entry_col
            elif line == GRID:
                wall = c != exit_col
            else:
                wall = not open_between((line - 1, c), (line, c))
            if wall:
                cols.append(c)
        for start, end in _runs(cols):
            gy = top - line * CELL
            rects.append((ox + start * CELL - half, gy - half,
                          ox + (end + 1) * CELL + half, gy + half))
    # vertical walls on grid lines 0..GRID (0 = left)
    for line in range(GRID + 1):
        rows = []
        for r in range(GRID):
            if line == 0 or line == GRID:
                wall = True
            else:
                wall = not open_between((r, line - 1), (r, line))
            if wall:
                rows.append(r)
        for start, end in _runs(rows):
            gx = ox + line * CELL
            rects.append((gx - half, FLOOR_Y + (GRID - end - 1) * CELL - half,
                          gx + half, FLOOR_Y + (GRID - start) * CELL + half))
    return rects


def _runs(values):
    """[0,1,2,4] -> [(0,2),(4,4)]"""
    out = []
    for v in values:
        if out and v == out[-1][1] + 1:
            out[-1] = (out[-1][0], v)
        else:
            out.append((v, v))
    return out


def rects_glyph(f, name, rects):
    pen = TTGlyphPen(None)
    for x0, y0, x1, y1 in rects:
        pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
        pen.lineTo((x1, y1)); pen.lineTo((x0, y1))
        pen.closePath()
    glyph = pen.glyph()
    glyph.recalcBounds(f["glyf"])
    return add_glyph(f, name, glyph, 0, lsb=glyph.xMin)


def dot_glyph(f, name, cx, cy):
    pen = TTGlyphPen(None)
    pts = [(round(cx + DOT_R * math.cos(2 * math.pi * i / 16)),
            round(cy + DOT_R * math.sin(2 * math.pi * i / 16)))
           for i in range(16)]
    pen.moveTo(pts[0])
    for pt in pts[1:]:
        pen.lineTo(pt)
    pen.closePath()
    glyph = pen.glyph()
    glyph.recalcBounds(f["glyf"])
    return add_glyph(f, name, glyph, 0, lsb=glyph.xMin)


def pattern_glyphs(f, source):
    """Glyph sequence a source string has after the Protect stage."""
    out = []
    for i, ch in enumerate(source):
        g = glyph_for(f, ch)
        if (ch.isalnum() and i > 0
                and (source[i - 1].isalnum() or source[i - 1] in ".,/:")):
            g = g + ".prot"
        out.append(g)
    return out


def build_maze(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    items = sorted(SEEDS, key=lambda s: -len(s))
    prot_chars = sorted({c for src in items for c in src if c.isalnum()})
    for ch in prot_chars:
        g = glyph_for(f, ch)
        composite(f, g + ".prot", [(g, 0, 0)], f["hmtx"][g][0])
    variants = {}  # source -> (variant_name, glyph_seq)
    for i, src in enumerate(items):
        passages, entry_col, exit_col, steps = generate(src)
        first = glyph_for(f, src[0])
        seed_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in src)
        ox = (seed_w - GRID * CELL) // 2
        maze_name = rects_glyph(
            f, f"maze.art{i}",
            wall_rects(passages, entry_col, exit_col, ox))
        entry_dot = dot_glyph(
            f, f"maze.entry{i}",
            ox + entry_col * CELL + CELL // 2,
            FLOOR_Y + (GRID - 1) * CELL + CELL // 2)
        exit_dot = dot_glyph(
            f, f"maze.exit{i}",
            ox + exit_col * CELL + CELL // 2,
            FLOOR_Y + CELL // 2)
        name = f"{first}.maze{i}"
        composite(f, name,
                  [(first, 0, 0), (maze_name, 0, 0),
                   (entry_dot, 0, 0), (exit_dot, 0, 0)],
                  f["hmtx"][first][0])
        layers[name] = [(first, 0xFFFF), (maze_name, 0xFFFF),
                        (entry_dot, 0), (exit_dot, 1)]
        variants[src] = (name, pattern_glyphs(f, src))
        print(f"seed {src!r}: entry col {entry_col}, exit col "
              f"{exit_col}, solution {steps} steps")
    claim_twin = {}
    for src, (name, seq) in variants.items():
        for g in seq[1:]:
            if g not in claim_twin:
                base_g = g[:-5] if g.endswith(".prot") else g
                composite(f, g + ".claimed", [(base_g, 0, 0)],
                          f["hmtx"][base_g][0])
                claim_twin[g] = g + ".claimed"
    # --- feature file (protect / annotate / claim, as in Tempo) ---
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    glue = digits + letters + [glyph_for(f, c) + ".prot"
                               for c in prot_chars] + \
        [glyph_for(f, c) for c in ".,/:"]
    glue = [g for g in glue if g]
    fea = "@glue = [" + " ".join(glue) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    bclass = "[" + " ".join(b for b in boundary if b) + "]"
    fea += "feature calt {\n  lookup Protect {\n"
    for ch in prot_chars:
        g = glyph_for(f, ch)
        fea += f"    sub @glue {g}' by {g}.prot;\n"
    fea += "  } Protect;\n"
    by_len = {}
    for src in items:
        by_len.setdefault(len(src), []).append(src)
    # guard for end-of-text seeds: glued letter/digit (plain or
    # protected) or a colon (7:30) blocks the maze
    guard = glue + [glyph_for(f, ":")]
    gclass = "[" + " ".join(g for g in guard if g) + "]"
    dec = [glyph_for(f, c) for c in ".,"]
    dclass = "[" + " ".join(x for x in dec if x) + "]"
    digit_class = "[" + " ".join(digits + [glyph_for(f, c) + ".prot"
                                           for c in "0123456789"]) + "]"
    for length in sorted(by_len, reverse=True):
        fea += f"  lookup Annotate{length} {{\n"
        # 7.30 / 1,000 are numbers, not seeds
        for src in by_len[length]:
            name, seq = variants[src]
            rest = " ".join(seq[1:])
            fea += (f"    ignore sub {seq[0]}' {rest} "
                    f"{dclass} {digit_class};\n") if rest else \
                (f"    ignore sub {seq[0]}' {dclass} "
                 f"{digit_class};\n")
        for src in by_len[length]:
            name, seq = variants[src]
            rest = " ".join(seq[1:])
            fea += f"    sub {seq[0]}' {rest} {bclass} by {name};\n" \
                if rest else \
                f"    sub {seq[0]}' {bclass} by {name};\n"
        for src in by_len[length]:
            name, seq = variants[src]
            rest = " ".join(seq[1:])
            fea += f"    ignore sub {seq[0]}' {rest} {gclass};\n" \
                if rest else \
                f"    ignore sub {seq[0]}' {gclass};\n"
            fea += f"    sub {seq[0]}' {rest} by {name};\n" \
                if rest else \
                f"    sub {seq[0]}' by {name};\n"
        fea += f"  }} Annotate{length};\n"
        fea += f"  lookup Claim{length} {{\n"
        for src in by_len[length]:
            name, seq = variants[src]
            done = [name]
            for g in seq[1:]:
                fea += (f"    sub {' '.join(done)} {g}' "
                        f"by {claim_twin[g]};\n")
                done.append(claim_twin[g])
        fea += f"  }} Claim{length};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "seeds:", len(items))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Maze")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Maze.ttf"))
    ap.add_argument("--family", default="SmartOT Maze")
    args = ap.parse_args()
    print(build_maze(args.base, args.out, args.family))
