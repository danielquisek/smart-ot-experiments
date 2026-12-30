#!/usr/bin/env python3
"""SmartOT Minesweeper: dig for mines inside the font.

Type a seed digit 1-6 and a 5x5 board appears above it, columns
a-e, rows 1-5 from the top. Then type coordinates to dig, back
to back or spaced: "3c3a1e5" digs c3, a1 and e5. Safe cells show
how many mines touch them, empty areas flood open, and digging
a mine ends the game with BOOM above the board. Reveal every
safe cell and you win. The centre cell is always safe, so "3c3"
is a good first dig. A new seed digit starts a new board, and
backspace undoes a dig. The typed text stays untouched and
copyable; calt only.

Mechanism: the seed digit expands into a sequence of board-cell
glyphs plus a verdict glyph. Each coordinate collapses to one
glyph, and contextual rules look ahead from every hidden cell
to the coordinate just typed: cells in that dig's flood area
flip to their revealed variant, in place, so one board evolves
as you type. The win rule matches the exact all-safe-revealed
cell sequence. Layouts are fixed per seed and asserted in the
builder against an independent simulation, flood fill included.

Honest limits: 5x5 board, five mines, six built-in layouts.
Coordinates are a-e plus 1-5; anything else stays plain. Digging
after BOOM keeps revealing cells, but the game is already lost. A seed
digit typed in ordinary text also spawns a board. The board
tracks roughly the first fifteen digs; later coordinates stay
plain text.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import random
from collections import deque

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (FrameKit, INK, RED, circle_pen, composite,
                             glyph_for, load, rect_pen, rename, set_colr)

W = H = 5
MINES = 5
SEEDS = 6
CELL = 240
ADV = W * CELL + 250
FLOOR_Y = 680
X0 = 170
MAX_EXTRA = 14          # glyphs allowed between verdict and a dig
# palette: 0 hidden tile, 1 revealed tile, 2 grid, 3 ink,
#          4 mine red, 5 boom red, 6 win green, 7.. number colours
PALETTE = [(0x8E, 0xA8, 0xC3, 0xFF), (0xED, 0xF1, 0xF6, 0xFF),
           (0xC9, 0xD4, 0xE2, 0xFF), INK, RED, RED,
           (0x0E, 0x7A, 0x3D, 0xFF),
           (0x00, 0x57, 0xB8, 0xFF), (0x0E, 0x7A, 0x3D, 0xFF),
           RED, (0x5B, 0x2E, 0x90, 0xFF), (0xB0, 0x5A, 0x00, 0xFF),
           (0x0E, 0x7A, 0x8A, 0xFF), (0x1B, 0x1B, 0x2F, 0xFF),
           (0x66, 0x66, 0x66, 0xFF)]


def layouts():
    out = []
    for seed in range(1, SEEDS + 1):
        rng = random.Random(9100 + seed)
        cells = [i for i in range(W * H) if i != 12]   # centre safe
        out.append(frozenset(rng.sample(cells, MINES)))
    return out


LAYOUTS = layouts()


def neighbours(i):
    x, y = i % W, i // W
    return [ny * W + nx for ny in range(max(0, y - 1), min(H, y + 2))
            for nx in range(max(0, x - 1), min(W, x + 2))
            if (nx, ny) != (x, y)]


def count(seed, i):
    return sum(n in LAYOUTS[seed - 1] for n in neighbours(i))


def flood(seed, start):
    """Cells revealed by digging start (empty if it is a mine)."""
    if start in LAYOUTS[seed - 1]:
        return frozenset()
    seen, queue = set(), deque([start])
    while queue:
        i = queue.popleft()
        if i in seen or i in LAYOUTS[seed - 1]:
            continue
        seen.add(i)
        if count(seed, i) == 0:
            queue.extend(neighbours(i))
    return frozenset(seen)


def simulate(seed, digs):
    """Independent simulation: revealed set, boom, win."""
    mines = LAYOUTS[seed - 1]
    revealed, boom = set(), False
    for d in digs:
        if d in mines:
            boom = True
            revealed.add(d)
            continue
        # flood by repeated expansion (different formulation)
        frontier = {d}
        while frontier:
            nxt = set()
            for i in frontier:
                if i in revealed or i in mines:
                    continue
                revealed.add(i)
                if count(seed, i) == 0:
                    nxt.update(neighbours(i))
            frontier = nxt
    win = not boom and len(revealed) == W * H - MINES
    return frozenset(revealed), boom, win


def assert_game():
    rng = random.Random(3)
    n = 0
    for seed in range(1, SEEDS + 1):
        for start in range(W * H):
            revealed, boom, _ = simulate(seed, [start])
            assert revealed == (flood(seed, start) or {start}), (seed, start)
            assert boom == (start in LAYOUTS[seed - 1])
            n += 1
        for _ in range(500):
            digs = [rng.randrange(W * H) for _ in range(rng.randint(1, 12))]
            revealed, boom, win = simulate(seed, digs)
            # recompute via flood() unions
            rev2, boom2 = set(), False
            for d in digs:
                if d in LAYOUTS[seed - 1]:
                    boom2 = True
                    rev2.add(d)
                    continue
                rev2 |= flood(seed, d)
            assert (revealed, boom) == (frozenset(rev2), boom2), (seed, digs)
            assert win == (not boom and len(revealed) == W * H - MINES)
            n += 1
    print("asserted games:", n)


def cell_xy(i):
    # cell glyphs follow the seed frame (advance ADV) in the
    # glyph sequence, so artwork offsets back by ADV to sit
    # over the seed frame's grid
    return X0 - ADV + (i % W) * CELL, FLOOR_Y + (H - 1 - i // W) * CELL


def build_font(base_path, out_path, family):
    assert_game()
    f = load(base_path)
    kit = FrameKit(f)

    # shared artwork baked at board coordinates
    def draw_grid(pen):
        t = 8
        for k in range(W + 1):
            rect_pen(pen, X0 + k * CELL - t // 2, FLOOR_Y,
                     X0 + k * CELL + t // 2, FLOOR_Y + H * CELL)
            rect_pen(pen, X0, FLOOR_Y + k * CELL - t // 2,
                     X0 + W * CELL, FLOOR_Y + k * CELL + t // 2)
    kit.merged("msGrid", draw_grid)
    label_w = {}
    for c in "abcde":
        label_w[c] = kit.text(f"msLab{c}", c, scale=0.26)
    for d in "12345":
        label_w[d] = kit.text(f"msLab{d}", d, scale=0.26)
    num_w = {n: kit.text(f"msNum{n}", str(n), scale=0.34)
             for n in range(1, 9)}
    boom_w = kit.text("msBoom", "BOOM!", scale=0.36)
    win_w = kit.text("msWin", "YOU WIN!", scale=0.30)
    kit.merged("msEmpty", lambda pen: None)

    def label_parts():
        parts = []
        for i, c in enumerate("abcde"):
            parts.append((kit.wrap(f"msLab{c}",
                                   X0 + i * CELL + (CELL - label_w[c]) // 2,
                                   FLOOR_Y + H * CELL + 36), 3))
        for j, d in enumerate("12345"):
            parts.append((kit.wrap(f"msLab{d}", X0 - 62,
                                   FLOOR_Y + (H - 1 - j) * CELL + 78), 3))
        return parts

    def tile(name, i, inset):
        x, y = cell_xy(i)
        kit.merged(name, lambda pen, x=x, y=y: rect_pen(
            pen, x + inset, y + inset, x + CELL - inset, y + CELL - inset))
        return name

    # cell variants per seed: hidden / revealed
    cell_hidden, cell_revealed = {}, {}
    for seed in range(1, SEEDS + 1):
        for i in range(W * H):
            x, y = cell_xy(i)
            hname = tile(f"msH{seed}_{i}", i, 10)
            cell_hidden[(seed, i)] = kit.variant(
                f"msCellH{seed}_{i}", [(hname, 0)], 0)
            rname = tile(f"msR{seed}_{i}", i, 6)
            parts = [(rname, 4 if i in LAYOUTS[seed - 1] else 1)]
            if i in LAYOUTS[seed - 1]:
                mname = f"msMine{seed}_{i}"
                def draw_mine(pen, x=x, y=y):
                    circle_pen(pen, x + CELL // 2, y + CELL // 2, 52)
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1),
                                   (1, 1), (1, -1), (-1, 1), (-1, -1)):
                        rect_pen(pen, x + CELL // 2 + dx * 44 - 9,
                                 y + CELL // 2 + dy * 44 - 9,
                                 x + CELL // 2 + dx * 44 + 9,
                                 y + CELL // 2 + dy * 44 + 9)
                kit.merged(mname, draw_mine)
                parts.append((mname, 3))
            elif count(seed, i):
                n = count(seed, i)
                parts.append((kit.wrap(
                    f"msNum{n}", x + (CELL - num_w[n]) // 2, y + 62),
                    6 + n))
            cell_revealed[(seed, i)] = kit.variant(
                f"msCellR{seed}_{i}", parts, 0)

    verdict = {}
    for seed in range(1, SEEDS + 1):
        verdict[(seed, "plain")] = kit.variant(
            f"msVerdict{seed}", [("msEmpty", 3)], 0)
        verdict[(seed, "boom")] = kit.variant(
            f"msVerdictBoom{seed}",
            [(kit.wrap("msBoom", (ADV - boom_w) // 2 - ADV,
                       FLOOR_Y + H * CELL + 150), 5)], 0)
        verdict[(seed, "win")] = kit.variant(
            f"msVerdictWin{seed}",
            [(kit.wrap("msWin", (ADV - win_w) // 2 - ADV,
                       FLOOR_Y + H * CELL + 150), 6)], 0)

    seed_frame = {}
    for seed in range(1, SEEDS + 1):
        parts = [kit.centred(str(seed), ADV, 3), ("msGrid", 2)]
        parts += label_parts()
        seed_frame[seed] = kit.variant(f"msSeed{seed}", parts, ADV)

    # coordinate glyphs: letter+digit ligature, scaled text
    coord = {}
    for i in range(W * H):
        text = "abcde"[i % W] + str(i // W + 1)
        w = kit.text(f"msCoordText{i}", text, scale=0.62)
        name = f"msCoord{i}"
        composite(f, name, [(kit.wrap(f"msCoordText{i}",
                                      (820 - w) // 2, 0), 0, 0)], 820)
        kit.layers[name] = [(kit.wrap(f"msCoordText{i}",
                                      (820 - w) // 2, 0), 3)]
        coord[i] = name

    input_glyphs = list(coord.values()) + [glyph_for(f, " ")]

    fea = ""
    for seed in range(1, SEEDS + 1):
        seed_cells = [cell_hidden[(seed, i)] for i in range(W * H)] + \
            [cell_revealed[(seed, i)] for i in range(W * H)]
        fea += f"@cells{seed} = [" + " ".join(seed_cells) + "];\n"
    fea += "@input = [" + " ".join(input_glyphs) + "];\n"
    for seed in range(1, SEEDS + 1):
        fea += (f"@verdictAny{seed} = [{verdict[(seed, 'plain')]} "
                f"{verdict[(seed, 'boom')]} {verdict[(seed, 'win')]}];\n")
        for i in range(W * H):
            fea += (f"lookup Reveal{seed}_{i} {{\n"
                    f"  sub {cell_hidden[(seed, i)]} "
                    f"by {cell_revealed[(seed, i)]};\n"
                    f"}} Reveal{seed}_{i};\n")
        fea += (f"lookup ToBoom{seed} {{\n"
                f"  sub {verdict[(seed, 'plain')]} "
                f"by {verdict[(seed, 'boom')]};\n}} ToBoom{seed};\n")
        fea += (f"lookup ToWin{seed} {{\n"
                f"  sub {verdict[(seed, 'plain')]} "
                f"by {verdict[(seed, 'win')]};\n}} ToWin{seed};\n")
    fea += "feature calt {\n"
    # seed digit expands to frame + cells + verdict
    fea += "  lookup Coord {\n"
    for i in range(W * H):
        lo, hi = "abcde"[i % W], "ABCDE"[i % W]
        d = str(i // W + 1)
        fea += (f"    sub {glyph_for(f, lo)} {glyph_for(f, d)} "
                f"by {coord[i]};\n")
        fea += (f"    sub {glyph_for(f, hi)} {glyph_for(f, d)} "
                f"by {coord[i]};\n")
    fea += "  } Coord;\n"
    fea += "  lookup Spawn {\n"
    for seed in range(1, SEEDS + 1):
        seq = [seed_frame[seed]] + [cell_hidden[(seed, i)]
                                    for i in range(W * H)]
        seq.append(verdict[(seed, "plain")])
        fea += (f"    sub {glyph_for(f, str(seed))} by "
                + " ".join(seq) + ";\n")
    fea += "  } Spawn;\n"

    # cell updates: hidden cell looks ahead past remaining cells,
    # the plain verdict, and earlier digs, to the triggering dig
    triggers = {}
    for seed in range(1, SEEDS + 1):
        for start in range(W * H):
            for i in flood(seed, start):
                triggers.setdefault((seed, i), set()).add(start)
    for seed in range(1, SEEDS + 1):
        for extra in range(MAX_EXTRA + 1):
          for chunk in range(5):
            fea += f"  lookup Dig{seed}_{extra}_{chunk} {{\n"
            for i in range(chunk * 5, chunk * 5 + 5):
                if (seed, i) not in triggers:
                    continue
                mid = " ".join([f"@cells{seed}"] * (W * H - 1 - i)
                               + [f"@verdictAny{seed}"]
                               + ["@input"] * extra)
                for start in sorted(triggers[(seed, i)]):
                    fea += (f"    sub {cell_hidden[(seed, i)]}' "
                            f"lookup Reveal{seed}_{i} {mid} {coord[start]};\n")
            fea += f"  }} Dig{seed}_{extra}_{chunk};\n"
    # boom: verdict looks ahead to a mine dig; the mine cell itself
    # is revealed by a dedicated rule (flood never includes mines)
    for seed in range(1, SEEDS + 1):
        for extra in range(MAX_EXTRA + 1):
            fea += f"  lookup Boom{seed}_{extra} {{\n"
            for mine in sorted(LAYOUTS[seed - 1]):
                fea += (f"    sub {verdict[(seed, 'plain')]}' "
                        f"lookup ToBoom{seed} "
                        + " ".join(["@input"] * extra + [coord[mine]])
                        + ";\n")
                mid = " ".join([f"@cells{seed}"] * (W * H - 1 - mine)
                               + [f"@verdictAny{seed}"]
                               + ["@input"] * extra)
                fea += (f"    sub {cell_hidden[(seed, mine)]}' "
                        f"lookup Reveal{seed}_{mine} {mid} {coord[mine]};\n")
            fea += f"  }} Boom{seed}_{extra};\n"
    # win: exact all-safe-revealed sequence before the verdict
    fea += "  lookup Win {\n"
    for seed in range(1, SEEDS + 1):
        seq = " ".join(
            cell_hidden[(seed, i)] if i in LAYOUTS[seed - 1]
            else cell_revealed[(seed, i)] for i in range(W * H))
        fea += (f"    sub {seq} {verdict[(seed, 'plain')]}' "
                f"lookup ToWin{seed};\n")
    fea += "  } Win;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, kit.layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "layouts:", [sorted(x) for x in LAYOUTS],
          "glyphs:", len(f.getGlyphOrder()))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Minesweeper")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Minesweeper.ttf"))
    ap.add_argument("--family", default="SmartOT Minesweeper")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
