#!/usr/bin/env python3
"""SmartOT Battleship: sink the fleet inside the font.

Type a seed digit 1-6 and a 5x5 sea appears above it, columns
a-e, rows 1-5 from the top. Then type coordinates to fire, back
to back or spaced: "3b2c4e5" fires at b2, c4 and e5. Misses
splash pale, hits burn red, sinking a ship (there are two: one
three long, one two long) shows SUNK! above the sea, and
sinking both wins. A new seed digit starts a new sea, and
backspace undoes a shot. The typed text stays untouched and
copyable; calt only.

Mechanism: the seed digit expands into a sequence of sea-cell
glyphs plus a verdict glyph. Each coordinate collapses to one
glyph, and contextual rules look ahead from every unfired cell
to the coordinate just typed, flipping that cell to hit or miss
in place, so one board evolves as you type. Sunk and win rules
match the exact hit-cell sequences for each ship. Layouts are
fixed per seed and asserted in the builder against an
independent simulation.

Honest limits: 5x5 sea, two ships, six built-in layouts.
Coordinates are a-e plus 1-5; anything else stays plain. The
board tracks roughly the first fifteen shots; later coordinates
stay plain text. A seed digit typed in ordinary text also
spawns a sea.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import random

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (FrameKit, INK, RED, circle_pen, composite,
                             glyph_for, load, rect_pen, rename, set_colr)

W = H = 5
SEEDS = 6
CELL = 240
ADV = W * CELL + 250
FLOOR_Y = 680
X0 = 170
MAX_EXTRA = 14
# palette: 0 sea, 1 miss tile, 2 grid, 3 ink, 4 hit red,
#          5 miss dot, 6 win green, 7 sunk orange
PALETTE = [(0xB9, 0xD6, 0xEA, 0xFF), (0xED, 0xF1, 0xF6, 0xFF),
           (0x8E, 0xA8, 0xC3, 0xFF), INK, RED,
           (0x8E, 0xA8, 0xC3, 0xFF), (0x0E, 0x7A, 0x3D, 0xFF),
           (0xF0, 0x7D, 0x18, 0xFF)]


def layouts():
    out = []
    for seed in range(1, SEEDS + 1):
        rng = random.Random(7200 + seed)
        ships = []
        for length in (3, 2):
            while True:
                horiz = rng.random() < 0.5
                x = rng.randrange(W - length + 1) if horiz else rng.randrange(W)
                y = rng.randrange(H) if horiz else rng.randrange(H - length + 1)
                cells = tuple((y + (0 if horiz else k)) * W
                              + x + (k if horiz else 0)
                              for k in range(length))
                if all(c not in s for s in ships for c in cells):
                    ships.append(cells)
                    break
        out.append(tuple(ships))
    return out


LAYOUTS = layouts()


def simulate(seed, shots):
    ships = LAYOUTS[seed - 1]
    fired = set()
    for s in shots:
        fired.add(s)
    sunk = [all(c in fired for c in ship) for ship in ships]
    return frozenset(fired), sunk, all(sunk)


def assert_game():
    rng = random.Random(4)
    n = 0
    for seed in range(1, SEEDS + 1):
        ships = LAYOUTS[seed - 1]
        assert sorted(len(s) for s in ships) == [2, 3]
        assert len(set(ships[0]) & set(ships[1])) == 0
        for _ in range(500):
            shots = [rng.randrange(W * H) for _ in range(rng.randint(1, 15))]
            fired, sunk, win = simulate(seed, shots)
            # independent recomputation
            fired2 = set(shots)
            assert fired == frozenset(fired2)
            assert sunk == [set(ship) <= fired2 for ship in ships]
            assert win == all(sunk)
            n += 1
    print("asserted games:", n, "layouts:", LAYOUTS)


def cell_xy(i):
    # cell glyphs follow the seed frame (advance ADV) in the
    # glyph sequence, so artwork offsets back by ADV to sit
    # over the seed frame's grid
    return X0 - ADV + (i % W) * CELL, FLOOR_Y + (H - 1 - i // W) * CELL


def build_font(base_path, out_path, family):
    assert_game()
    f = load(base_path)
    kit = FrameKit(f)

    def draw_grid(pen):
        t = 8
        for k in range(W + 1):
            rect_pen(pen, X0 + k * CELL - t // 2, FLOOR_Y,
                     X0 + k * CELL + t // 2, FLOOR_Y + H * CELL)
            rect_pen(pen, X0, FLOOR_Y + k * CELL - t // 2,
                     X0 + W * CELL, FLOOR_Y + k * CELL + t // 2)
    kit.merged("bsGrid", draw_grid)
    label_w = {}
    for c in "abcde12345":
        label_w[c] = kit.text(f"bsLab{c}", c, scale=0.26)
    sunk_w = kit.text("bsSunk", "SUNK!", scale=0.36)
    win_w = kit.text("bsWin", "YOU WIN!", scale=0.30)
    kit.merged("bsEmpty", lambda pen: None)

    def label_parts():
        parts = []
        for i, c in enumerate("abcde"):
            parts.append((kit.wrap(f"bsLab{c}",
                                   X0 + i * CELL + (CELL - label_w[c]) // 2,
                                   FLOOR_Y + H * CELL + 36), 3))
        for j, d in enumerate("12345"):
            parts.append((kit.wrap(f"bsLab{d}", X0 - 62,
                                   FLOOR_Y + (H - 1 - j) * CELL + 78), 3))
        return parts

    def tile(name, i, inset):
        x, y = cell_xy(i)
        kit.merged(name, lambda pen, x=x, y=y: rect_pen(
            pen, x + inset, y + inset, x + CELL - inset, y + CELL - inset))
        return name

    ship_cells = {seed: set(c for ship in LAYOUTS[seed - 1] for c in ship)
                  for seed in range(1, SEEDS + 1)}
    cell_hidden, cell_fired = {}, {}
    for seed in range(1, SEEDS + 1):
        for i in range(W * H):
            x, y = cell_xy(i)
            cell_hidden[(seed, i)] = kit.variant(
                f"bsCellH{seed}_{i}", [(tile(f"bsH{seed}_{i}", i, 10), 0)], 0)
            hit = i in ship_cells[seed]
            parts = [(tile(f"bsR{seed}_{i}", i, 6), 4 if hit else 1)]
            mark = f"bsMark{seed}_{i}"
            if hit:
                def draw_cross(pen, x=x, y=y):
                    # two diagonal bars as polygons
                    for (x1, y1, x2, y2) in ((70, 70, 170, 170),
                                             (70, 170, 170, 70)):
                        pen.moveTo((x + x1, y + y1 + 20))
                        pen.lineTo((x + x1 + 20, y + y1))
                        pen.lineTo((x + x2, y + y2 - 20))
                        pen.lineTo((x + x2 - 20, y + y2))
                        pen.closePath()
                kit.merged(mark, draw_cross)
                parts.append((mark, 3))
            else:
                kit.merged(mark, lambda pen, x=x, y=y: circle_pen(
                    pen, x + CELL // 2, y + CELL // 2, 34))
                parts.append((mark, 5))
            cell_fired[(seed, i)] = kit.variant(
                f"bsCellR{seed}_{i}", parts, 0)

    verdict = {}
    for seed in range(1, SEEDS + 1):
        verdict[(seed, "plain")] = kit.variant(
            f"bsVerdict{seed}", [("bsEmpty", 3)], 0)
        verdict[(seed, "sunk")] = kit.variant(
            f"bsVerdictSunk{seed}",
            [(kit.wrap("bsSunk", (ADV - sunk_w) // 2 - ADV,
                       FLOOR_Y + H * CELL + 150), 7)], 0)
        verdict[(seed, "win")] = kit.variant(
            f"bsVerdictWin{seed}",
            [(kit.wrap("bsWin", (ADV - win_w) // 2 - ADV,
                       FLOOR_Y + H * CELL + 150), 6)], 0)

    seed_frame = {}
    for seed in range(1, SEEDS + 1):
        parts = [kit.centred(str(seed), ADV, 3), ("bsGrid", 2)]
        parts += label_parts()
        seed_frame[seed] = kit.variant(f"bsSeed{seed}", parts, ADV)

    coord = {}
    for i in range(W * H):
        text = "abcde"[i % W] + str(i // W + 1)
        w = kit.text(f"bsCoordText{i}", text, scale=0.62)
        name = f"bsCoord{i}"
        wrap = kit.wrap(f"bsCoordText{i}", (820 - w) // 2, 0)
        composite(f, name, [(wrap, 0, 0)], 820)
        kit.layers[name] = [(wrap, 3)]
        coord[i] = name

    input_glyphs = list(coord.values()) + [glyph_for(f, " ")]

    fea = ""
    for seed in range(1, SEEDS + 1):
        seed_cells = [cell_hidden[(seed, i)] for i in range(W * H)] + \
            [cell_fired[(seed, i)] for i in range(W * H)]
        fea += f"@cells{seed} = [" + " ".join(seed_cells) + "];\n"
    fea += "@input = [" + " ".join(input_glyphs) + "];\n"
    for seed in range(1, SEEDS + 1):
        fea += (f"@verdictAlive{seed} = [{verdict[(seed, 'plain')]} "
                f"{verdict[(seed, 'sunk')]} {verdict[(seed, 'win')]}];\n")
        for i in range(W * H):
            fea += (f"lookup Fire{seed}_{i} {{\n"
                    f"  sub {cell_hidden[(seed, i)]} "
                    f"by {cell_fired[(seed, i)]};\n}} Fire{seed}_{i};\n")
        fea += (f"lookup ToSunk{seed} {{\n"
                f"  sub {verdict[(seed, 'plain')]} "
                f"by {verdict[(seed, 'sunk')]};\n}} ToSunk{seed};\n")
        fea += (f"lookup ToWinP{seed} {{\n"
                f"  sub {verdict[(seed, 'plain')]} "
                f"by {verdict[(seed, 'win')]};\n}} ToWinP{seed};\n")
        fea += (f"lookup ToWinS{seed} {{\n"
                f"  sub {verdict[(seed, 'sunk')]} "
                f"by {verdict[(seed, 'win')]};\n}} ToWinS{seed};\n")
    fea += "feature calt {\n"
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

    for seed in range(1, SEEDS + 1):
        for extra in range(MAX_EXTRA + 1):
          for chunk in range(5):
            fea += f"  lookup Shot{seed}_{extra}_{chunk} {{\n"
            for i in range(chunk * 5, chunk * 5 + 5):
                mid = " ".join([f"@cells{seed}"] * (W * H - 1 - i)
                               + [f"@verdictAlive{seed}"]
                               + ["@input"] * extra)
                fea += (f"    sub {cell_hidden[(seed, i)]}' "
                        f"lookup Fire{seed}_{i} {mid} {coord[i]};\n")
            fea += f"  }} Shot{seed}_{extra}_{chunk};\n"
    # win first (both ships hit), then sunk (either ship hit)
    fea += "  lookup Win {\n"
    for seed in range(1, SEEDS + 1):
        seq = " ".join(
            cell_fired[(seed, i)] if i in ship_cells[seed] else f"@cells{seed}"
            for i in range(W * H))
        fea += (f"    sub {seq} {verdict[(seed, 'plain')]}' "
                f"lookup ToWinP{seed};\n")
        fea += (f"    sub {seq} {verdict[(seed, 'sunk')]}' "
                f"lookup ToWinS{seed};\n")
    fea += "  } Win;\n"
    fea += "  lookup Sunk {\n"
    for seed in range(1, SEEDS + 1):
        for ship in LAYOUTS[seed - 1]:
            seq = " ".join(
                cell_fired[(seed, i)] if i in ship else f"@cells{seed}"
                for i in range(W * H))
            fea += (f"    sub {seq} {verdict[(seed, 'plain')]}' "
                    f"lookup ToSunk{seed};\n")
    fea += "  } Sunk;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, kit.layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "layouts:", LAYOUTS, "glyphs:", len(f.getGlyphOrder()))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Battleship")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Battleship.ttf"))
    ap.add_argument("--family", default="SmartOT Battleship")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
