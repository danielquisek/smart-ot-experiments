#!/usr/bin/env python3
"""SmartOT ConnectFour: drop discs against the font.

Type a column digit 1-7 and your red disc drops into that
column on a 7x6 board above the digit; the font immediately
replies with a yellow disc of its own. Keep typing column
digits, back to back: "444" plays centre three times. First to
connect four in a row wins -- YOU WIN! or FONT WINS above the
board, winning discs ringed. The font takes a winning move when
it has one, blocks yours, and otherwise plays towards the
centre without handing you an immediate win. A full column
simply shows the board again. Backspace is undo. The typed
digits stay untouched and copyable; calt only.

Mechanism: every digit carries a state variant with the whole
board attached (positioned COLR layers: grid, merged red and
yellow disc glyphs). Propagation passes rewrite each digit from
its predecessor's board state, applying your drop and the
font's reply as a table lookup over every reachable board.
The builder asserts the reply policy against an independent
simulation over thousands of random games.

Honest limits: the state table covers every board reachable
within seven of your moves; longer games may continue while
the board is known, then digits trail off pale, as they do
after a win, until a space or other character starts a fresh
game. The font plays decently, not
perfectly. Each frame is wider than a digit, so moves take a
wide advance and long games wrap.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import random
from functools import lru_cache

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (FrameKit, INK, RED, circle_pen, composite,
                             glyph_for, load, rect_pen, rename, set_colr)

W, H = 7, 6
CAP = 7                 # player moves per game
CELL = 210
ADV = W * CELL + 110
FLOOR_Y = 660
X0 = 55
# palette: 0 red disc, 1 yellow disc, 2 grid, 3 ink, 4 win ring,
#          5 pale flag
PALETTE = [RED, (0xF2, 0xC2, 0x00, 0xFF), (0xC9, 0xD4, 0xE2, 0xFF),
           INK, (0x0E, 0x7A, 0x3D, 0xFF), (0xC9, 0xC9, 0xD4, 0xFF)]

MASKS = []
for _r in range(H):
    for _c in range(W):
        for _dc, _dr in ((1, 0), (0, 1), (1, 1), (1, -1)):
            _cells = [(_c + _dc * k, _r + _dr * k) for k in range(4)]
            if all(0 <= x < W and 0 <= y < H for x, y in _cells):
                MASKS.append(sum(1 << (y * W + x) for x, y in _cells))


def win(bits):
    return any(bits & m == m for m in MASKS)


def win_cells(bits):
    for m in MASKS:
        if bits & m == m:
            return [i for i in range(W * H) if m >> i & 1]
    return []


def height(occ, c):
    h = 0
    while h < H and occ >> (h * W + c) & 1:
        h += 1
    return h


@lru_cache(None)
def font_move(p1, p2):
    occ = p1 | p2
    legal = [c for c in range(W) if height(occ, c) < H]
    for c in legal:                     # take the win
        if win(p2 | (1 << (height(occ, c) * W + c))):
            return c
    for c in legal:                     # block yours
        if win(p1 | (1 << (height(occ, c) * W + c))):
            return c
    best = None
    for c in legal:
        bit = 1 << (height(occ, c) * W + c)
        nocc = occ | bit
        gives = any(height(nocc, x) < H
                    and win(p1 | (1 << (height(nocc, x) * W + x)))
                    for x in range(W))
        # build threats: lines with 3 font discs + playable empty
        threat = 0
        for m in MASKS:
            if bin((p2 | bit) & m).count("1") == 3 and not p1 & m:
                threat += 1
        score = (0 if gives else 100) + threat * 6 - abs(c - 3) * 3
        if best is None or score > best[0]:
            best = (score, c)
    return best[1]


def transition(board, col):
    """Player drops in col (0-based). Returns (kind, board) with
    kind in alive / player-win / font-win / draw / full."""
    p1, p2 = board
    occ = p1 | p2
    h = height(occ, col)
    if h >= H:
        return "full", board
    p1 |= 1 << (h * W + col)
    if win(p1):
        return "player-win", (p1, p2)
    if bin(p1 | p2).count("1") == W * H:
        return "draw", (p1, p2)
    fc = font_move(p1, p2)
    p2 |= 1 << (height(p1 | p2, fc) * W + fc)
    if win(p2):
        return "font-win", (p1, p2)
    return "alive", (p1, p2)


def simulate(cols, known=None):
    """Independent simulation on a tuple board."""
    board = [0] * (W * H)
    states = []
    over = False
    for idx, col in enumerate(cols):
        p1 = sum(1 << j for j, v in enumerate(board) if v == 1)
        p2 = sum(1 << j for j, v in enumerate(board) if v == 2)
        if over or (known is not None and (p1, p2) not in known):
            states.append(("flag", tuple(board)))
            over = True
            continue
        # player drop
        row = next((r for r in range(H) if board[r * W + col] == 0), None)
        if row is None:
            states.append(("full", tuple(board)))
            continue
        board[row * W + col] = 1
        def has_won(p):
            for r in range(H):
                for c in range(W):
                    if board[r * W + c] != p:
                        continue
                    for dc, dr in ((1, 0), (0, 1), (1, 1), (1, -1)):
                        if all(0 <= c + dc * k < W and 0 <= r + dr * k < H
                               and board[(r + dr * k) * W + c + dc * k] == p
                               for k in range(4)):
                            return True
            return False
        if has_won(1):
            states.append(("player-win", tuple(board)))
            over = True
            continue
        # font reply via bitboard policy (shared policy, own board)
        p1 = sum(1 << i for i, v in enumerate(board) if v == 1)
        p2 = sum(1 << i for i, v in enumerate(board) if v == 2)
        fc = font_move(p1, p2)
        frow = next(r for r in range(H) if board[r * W + fc] == 0)
        board[frow * W + fc] = 2
        if has_won(2):
            states.append(("font-win", tuple(board)))
            over = True
        else:
            states.append(("alive", tuple(board)))
    return states


def reachable():
    levels = [{(0, 0)}]
    trans = {}
    terminal = set()
    for depth in range(CAP):
        nxt = set()
        for board in levels[-1]:
            trans[board] = {}
            for col in range(W):
                kind, result = transition(board, col)
                trans[board][col] = (kind, result)
                if kind == "alive":
                    nxt.add(result)
                elif kind != "full":
                    terminal.add((kind, result))
        levels.append(nxt)
    return levels, trans, terminal


def assert_game(levels, trans):
    rng = random.Random(8)
    n = 0
    for _ in range(3000):
        cols = [rng.randrange(W) for _ in range(rng.randint(1, CAP + 3))]
        states = simulate(cols, set(trans))
        board, over = (0, 0), False
        for i, col in enumerate(cols):
            kind_sim, board_sim = states[i]
            if over or board not in trans:
                assert kind_sim == "flag", (cols, i)
                continue
            kind, board = transition(board, col)
            assert kind == kind_sim, (cols, i, kind, kind_sim)
            p1 = sum(1 << j for j, v in enumerate(board_sim) if v == 1)
            p2 = sum(1 << j for j, v in enumerate(board_sim) if v == 2)
            assert board == (p1, p2), (cols, i)
            if kind in ("player-win", "font-win", "draw"):
                over = True
        n += 1
    print("asserted games:", n,
          "boards:", sum(len(x) for x in levels),
          "transition boards:", len(trans))


def build_font(base_path, out_path, family):
    levels, trans, terminal = reachable()
    assert_game(levels, trans)
    f = load(base_path)
    kit = FrameKit(f)

    def draw_grid(pen):
        t = 7
        for k in range(W + 1):
            rect_pen(pen, X0 + k * CELL - t // 2, FLOOR_Y,
                     X0 + k * CELL + t // 2, FLOOR_Y + H * CELL)
            rect_pen(pen, X0, FLOOR_Y + k * CELL - t // 2,
                     X0 + W * CELL, FLOOR_Y + k * CELL + t // 2)
    kit.merged("c4Grid", draw_grid)
    label_w = {d: kit.text(f"c4Lab{d}", d, scale=0.26) for d in "1234567"}
    verdicts = {}
    for kind, text in (("player-win", "YOU WIN!"),
                       ("font-win", "FONT WINS"),
                       ("draw", "DRAW")):
        verdicts[kind] = (f"c4Verdict{kind}",
                          kit.text(f"c4Verdict{kind}", text, scale=0.40))
    kit.merged("c4Disc", lambda pen: circle_pen(pen, 0, 0, 56))

    def disc_merged(name, bits):
        def draw(pen):
            for i in range(W * H):
                if bits >> i & 1:
                    circle_pen(pen, X0 + (i % W) * CELL + CELL // 2,
                               FLOOR_Y + (i // W) * CELL + CELL // 2, 58)
        kit.merged(name, draw)
        return name

    def board_variant(board, kind="alive"):
        p1, p2 = board
        name = f"c4B{p1}_{p2}" + ("" if kind == "alive" else f"_{kind}")
        if name in f["glyf"]:
            return name
        # grid + column labels merged into one layer (COLR v0
        # 65535 total-layer ceiling)
        if "c4GridLabels" not in f["glyf"]:
            comps = [("c4Grid", 0, 0)]
            for i, d in enumerate("1234567"):
                comps.append((f"c4Lab{d}",
                              X0 + i * CELL + (CELL - label_w[d]) // 2,
                              FLOOR_Y + H * CELL + 30))
            composite(f, "c4GridLabels", comps, 0)
        parts = [("c4GridLabels", 2)]
        # baseline disc merged into the red layer
        red_name = f"c4Red{p1}"
        if red_name not in f["glyf"]:
            def draw_red(pen, p1=p1):
                circle_pen(pen, ADV // 2, 62, 56)
                for i in range(W * H):
                    if p1 >> i & 1:
                        circle_pen(pen, X0 + (i % W) * CELL + CELL // 2,
                                   FLOOR_Y + (i // W) * CELL + CELL // 2, 58)
            kit.merged(red_name, draw_red)
        parts.append((red_name, 0))
        if p2:
            parts.append((disc_merged(f"c4Yel{p2}", p2), 1))
        if kind in ("player-win", "font-win"):
            cells = win_cells(p1 if kind == "player-win" else p2)
            ring = f"c4Ring{p1}_{p2}"
            def draw_rings(pen, cells=cells):
                for i in cells:
                    cx = X0 + (i % W) * CELL + CELL // 2
                    cy = FLOOR_Y + (i // W) * CELL + CELL // 2
                    circle_pen(pen, cx, cy, 70)
                    circle_pen(pen, cx, cy, 58, reverse=True)
            kit.merged(ring, draw_rings)
            parts.append((ring, 4))
        if kind in verdicts:
            vname, vw = verdicts[kind]
            parts.append((kit.wrap(vname, (ADV - vw) // 2,
                                   FLOOR_Y + H * CELL + 120),
                          4 if kind == "player-win" else 0))
        return kit.variant(name, parts, ADV)

    result = {}
    for board, moves in trans.items():
        result[board] = {}
        for col, (kind, res) in moves.items():
            result[board][col] = board_variant(
                res, "alive" if kind in ("alive", "full") else kind)
    seed_variant = {col: result[(0, 0)][col] for col in range(W)}
    alive_boards = set().union(*levels[1:])
    terminal_variants = {board_variant(b, k) for k, b in terminal}

    pend, pend2, flag = {}, {}, {}
    for col in range(W):
        g = glyph_for(f, str(col + 1))
        dx = (ADV - f["hmtx"][g][0]) // 2
        composite(f, f"{g}.pend", [(g, dx, 0)], ADV)
        composite(f, f"{g}.pend2", [(g, dx, 0)], ADV)
        pend[col], pend2[col] = f"{g}.pend", f"{g}.pend2"
        name = f"{g}.c4Flag"
        wrap = kit.wrap(g, dx, 0)
        composite(f, name, [(wrap, 0, 0)], ADV)
        kit.layers[name] = [(wrap, 5)]
        flag[col] = name

    boards = sorted(trans)
    board_index = {b: i for i, b in enumerate(boards)}
    fea = ""
    fea += "@pend = [" + " ".join(pend[c] for c in range(W)) + "];\n"
    fea += "@pend2 = [" + " ".join(pend2[c] for c in range(W)) + "];\n"
    fea += "@flagged = [" + " ".join(flag[c] for c in range(W)) + "];\n"
    # alive/terminal classes chunked: one huge class overflows
    # the contextual format-2 InputClassDef
    alive_names = sorted(board_variant(b) for b in alive_boards)
    term_names = sorted(terminal_variants)
    alive_chunks = [alive_names[i:i + 500]
                    for i in range(0, len(alive_names), 500)]
    term_chunks = [term_names[i:i + 500]
                   for i in range(0, len(term_names), 500)]
    for k, chunk in enumerate(alive_chunks):
        fea += f"@alive{k} = [" + " ".join(chunk) + "];\n"
    for k, chunk in enumerate(term_chunks):
        fea += f"@terminal{k} = [" + " ".join(chunk) + "];\n"
    for board, i in board_index.items():
        fea += f"@st{i} = [{board_variant(board)}];\n"
    for board, i in board_index.items():
        fea += f"lookup Exec{i} {{\n"
        for col in range(W):
            fea += f"  sub {pend2[col]} by {result[board][col]};\n"
        fea += f"}} Exec{i};\n"
    fea += ("lookup ToPend2 {\n"
            + "".join(f"  sub {pend[c]} by {pend2[c]};\n" for c in range(W))
            + "} ToPend2;\n")
    fea += ("lookup ToSeed {\n"
            + "".join(f"  sub {pend[c]} by {seed_variant[c]};\n"
                      for c in range(W))
            + "} ToSeed;\n")
    fea += ("lookup ToFlag {\n"
            + "".join(f"  sub {pend2[c]} by {flag[c]};\n" for c in range(W))
            + "} ToFlag;\n")
    fea += "feature calt {\n"
    fea += "  lookup Pend {\n"
    for col in range(W):
        fea += f"    sub {glyph_for(f, str(col + 1))} by {pend[col]};\n"
    fea += "  } Pend;\n"
    for i in range(CAP + 4):
        fea += (f"  lookup MarkCont{i} {{\n"
                "    sub @pend @pend' lookup ToPend2;\n"
                "    sub @pend2 @pend' lookup ToPend2;\n"
                "    sub @flagged @pend' lookup ToPend2;\n"
                f"  }} MarkCont{i};\n")
        for k in range(len(alive_chunks)):
            fea += (f"  lookup MarkAlive{i}_{k} {{\n"
                    f"    sub @alive{k} @pend' lookup ToPend2;\n"
                    f"  }} MarkAlive{i}_{k};\n")
        for k in range(len(term_chunks)):
            fea += (f"  lookup MarkTerm{i}_{k} {{\n"
                    f"    sub @terminal{k} @pend' lookup ToPend2;\n"
                    f"  }} MarkTerm{i}_{k};\n")
    fea += "  lookup Seed {\n    sub @pend' lookup ToSeed;\n  } Seed;\n"
    for i in range(CAP - 1):
        for c0 in range(0, len(boards), 25):
            fea += f"  lookup ExecProp{i}_{c0 // 25} {{\n"
            for board in boards[c0:c0 + 25]:
                j = board_index[board]
                fea += f"    sub @st{j} @pend2' lookup Exec{j};\n"
            fea += f"  }} ExecProp{i}_{c0 // 25};\n"
    for i in range(CAP + 4):
        fea += (f"  lookup FlagProp{i} {{\n"
                "    sub @flagged @pend2' lookup ToFlag;\n"
                f"  }} FlagProp{i};\n")
        for k in range(len(term_chunks)):
            fea += (f"  lookup FlagTerm{i}_{k} {{\n"
                    f"    sub @terminal{k} @pend2' lookup ToFlag;\n"
                    f"  }} FlagTerm{i}_{k};\n")
        for k in range(len(alive_chunks)):
            fea += (f"  lookup FlagAlive{i}_{k} {{\n"
                    f"    sub @alive{k} @pend2' lookup ToFlag;\n"
                    f"  }} FlagAlive{i}_{k};\n")
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, kit.layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "boards:", len(alive_boards),
          "terminal:", len(terminal_variants),
          "glyphs:", len(f.getGlyphOrder()))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT ConnectFour")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-ConnectFour.ttf"))
    ap.add_argument("--family", default="SmartOT ConnectFour")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
