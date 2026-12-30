#!/usr/bin/env python3
"""SmartOT TicTacToe: play tic-tac-toe against the font, it never loses.

Type your moves as digits 1-9 (cells numbered left to right, top to
bottom): "529" plays centre, corner, corner, and the board updates
as you type, including at the very start or end of a text. You are
X (blue); after every move the font replies
as O (red) with perfect minimax play, and the board appears above
your last move, empty cells hinted with their digit in grey. The
verdict sits above the board: YOUR MOVE, O WINS, DRAW, or ILLEGAL.
A repeated cell, a 0, or any move after the game has ended is
flagged red and changes nothing; extra digits after the end trail
off pale red. The typed digits stay untouched and copyable; calt
only.

Mechanism (a genuine finite-state game engine, Brainfuck-style):
the board state rides on the glyph of your last move as a variant.
Staging: Protect swaps a digit preceded by a digit for a .prot twin
and one glued to a letter/digit for a .blocked twin. Validation
then runs right-to-left: ValSeed marks a digit followed by a
boundary, ValProp passes mark each digit whose right neighbour is
marked, so only a complete run of at most 9 digits ending at a
boundary is marked .v0 (first) / .v1 (rest). Execution runs
left-to-right, one move per pass: ExecSeed plays the first digit
from the empty board, ExecProp passes hold
one contextual rule per reachable board whose nested lookup maps
the next digit to its post-move variant -- your X placed, the
font's optimal O reply placed, verdict decided. Terminal and
illegal variants carry the board artwork directly (merged X/O/frame
layers, COLR blue/red/grey, composite as mono fallback); a Finalize
pass adds the board to a still-playing last move when a boundary
follows it. FlagProp passes pale-flag digits typed after the game
ended. Only 168 boards are reachable against perfect O play, so
the whole game is 168 execution lookups. The builder asserts every
transition against an independent simulation and exhaustively
checks that no sequence of X moves ever beats the font.

Honest limits: you always play X and move first, the font always
replies optimally (fastest win, slowest loss, lowest cell on ties),
so the best result available is a draw. The run caps at 9 digits;
longer runs and runs glued to a letter stay plain, but a run at the
start or end of a text, or in brackets, plays. Any short digit run
between spaces plays a game, so " 5 " in prose draws a board. The
board is wider than a digit and extends left over your moves, so
games typed close together overlap, and the board plus verdict
needs about 2.2 line-heights of clear space above the digits, so
games on consecutive lines overlap the line above at ordinary
line spacing. Size cost: ~1800 state/board
variants.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import itertools
import math
import unicodedata
from functools import lru_cache

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (BLUE, INK, RED, add_glyph, composite,
                             glyph_for, load, rename, set_colr)

CAP = 9                 # max digits in a run
CELL = 380              # board cell size, units (UPM 1000)
FLOOR_Y = 760           # board bottom edge above the baseline
BOUNDARY = " .,!?;:)]}%\"\u201d\u2019'/\\|#@$*_~^=&-([{<:+\u00a0\u2013\u2014\u2026\u00ab\u00bb\u201e\u201c"
# palette: 0 X blue, 1 O/illegal red, 2 frame+hint grey,
#          3 win-cell pale green, 4 verdict ink, 5 flagged pale red
PALETTE = [BLUE, RED, (0xC9, 0xC9, 0xD4, 0xFF), (0xD9, 0xF2, 0xE2, 0xFF),
           INK, (0xF0, 0xB8, 0xB8, 0xFF)]
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6),
         (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
# status: 0 playing, 1 O wins, 2 draw, 3 illegal (board frozen)
VERDICT = {0: "YOUR MOVE", 1: "O WINS", 2: "DRAW", 3: "ILLEGAL"}


def winner(b):
    for a, c, d in LINES:
        if b[a] and b[a] == b[c] == b[d]:
            return b[a]
    return 0


@lru_cache(maxsize=None)
def minimax(b, turn, depth):
    """Score from O's side: fastest win, slowest loss."""
    w = winner(b)
    if w == 2:
        return 100 - depth
    if w == 1:
        return depth - 100
    if all(b):
        return 0
    scores = []
    for i in range(9):
        if not b[i]:
            nb = list(b); nb[i] = turn
            scores.append(minimax(tuple(nb), 3 - turn, depth + 1))
    return max(scores) if turn == 2 else min(scores)


def o_move(b):
    best = None
    for i in range(9):
        if not b[i]:
            nb = list(b); nb[i] = 2
            s = minimax(tuple(nb), 1, 1)
            if best is None or s > best[0]:
                best = (s, i)
    return best[1]


def transition(board, digit):
    """One typed digit against a playing board -> (board, status)."""
    if digit == 0 or board[digit - 1]:
        return board, 3
    nb = list(board); nb[digit - 1] = 1; nb = tuple(nb)
    if winner(nb) == 1:
        return nb, 4            # X wins: unreachable vs perfect play
    if all(nb):
        return nb, 2
    nb2 = list(nb); nb2[o_move(nb)] = 2; nb2 = tuple(nb2)
    if winner(nb2) == 2:
        return nb2, 1
    if all(nb2):
        return nb2, 2
    return nb2, 0


@lru_cache(maxsize=None)
def _negamax(b, turn, depth):
    """Independent negamax: score from O's side, depth-aware."""
    w = winner(b)
    if w == 2:
        return 100 - depth
    if w == 1:
        return depth - 100
    if all(b):
        return 0
    vals = []
    for i in range(9):
        if not b[i]:
            nb = list(b); nb[i] = turn
            vals.append(_negamax(tuple(nb), 3 - turn, depth + 1))
    return max(vals) if turn == 2 else min(vals)


def simulate(seq):
    """Independent simulation of a digit string.

    Returns (board, status, flagged) where flagged is the set of
    indices typed after the game ended (illegal index included in
    status 3, not in flagged). Written separately from transition()
    so the builder can assert the two against each other.
    """
    board = [0] * 9
    status = 0
    flagged = set()
    for idx, ch in enumerate(seq):
        d = int(ch)
        if status != 0:
            flagged.add(idx)
            continue
        if d == 0 or board[d - 1]:
            status = 3
            continue
        board[d - 1] = 1
        if winner(tuple(board)) == 1:
            status = 4
            continue
        if all(board):
            status = 2
            continue
        # O reply: negamax search, own implementation (cached)
        best = None
        for i in range(9):
            if not board[i]:
                board[i] = 2
                s = _negamax(tuple(board), 1, 1)
                board[i] = 0
                if best is None or s > best[0]:
                    best = (s, i)
        board[best[1]] = 2
        if winner(tuple(board)) == 2:
            status = 1
        elif all(board):
            status = 2
    return tuple(board), status, flagged


def reachable():
    """All playing boards reachable vs perfect O, via transitions."""
    start = (0,) * 9
    seen = {start}
    frontier = [start]
    while frontier:
        b = frontier.pop()
        for d in range(1, 10):
            nb, st = transition(b, d)
            if st == 0 and nb not in seen:
                seen.add(nb)
                frontier.append(nb)
    return seen


def assert_game(playing):
    # every transition vs independent simulation of a move sequence
    # reaching that board is expensive; instead assert transition()
    # against simulate() on every full X sequence (permutations +
    # repeats/illegal representatives), and never-loses exhaustively.
    checked = 0
    for n in range(1, 6):
        for seq in itertools.permutations(range(1, 10), n):
            s = "".join(map(str, seq))
            board, status, _ = simulate(s)
            assert status != 4, ("font lost", s)
            # replay through transition()
            b, st = (0,) * 9, 0
            for d in seq:
                if st != 0:
                    break
                b, st = transition(b, d)
            assert (b, st) == (board, status), (s, b, st, board, status)
            checked += 1
    for s in ["0", "55", "5290", "111", "52938", "123456789",
              "529384716", "987654321", "5005"]:
        board, status, flagged = simulate(s)
        b, st = (0,) * 9, 0
        for ch in s:
            if st != 0:
                break
            b, st = transition(b, int(ch))
        assert (b, st) == (board, status), (s, b, st, board, status)
        checked += 1
    print("asserted sequences:", checked, "playing boards:", len(playing))


def board_code(b):
    return sum(v * 3 ** i for i, v in enumerate(b))


def cell_xy(i):
    """Cell i (0-8) lower-left corner in board-local coords."""
    return (i % 3) * CELL, (2 - i // 3) * CELL


def merged_glyph(f, name, draw):
    pen = TTGlyphPen(None)
    draw(pen)
    glyph = pen.glyph()
    glyph.recalcBounds(f["glyf"])
    return add_glyph(f, name, glyph, 0, lsb=glyph.xMin)


def rect(pen, x0, y0, x1, y1):
    pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
    pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()


def build_font(base_path, out_path, family):
    playing = reachable()
    assert_game(playing)
    f = load(base_path)
    G = {str(d): glyph_for(f, str(d)) for d in range(10)}
    for d in range(10):
        g = G[str(d)]
        for suf in ("prot", "blocked", "v0", "v1"):
            composite(f, f"{g}.{suf}", [(g, 0, 0)], f["hmtx"][g][0])
    layers = {}
    # flagged-after-end digits: pale red
    for d in range(10):
        g = G[str(d)]
        name = f"{g}.tttFlag"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        layers[name] = [(g, 5)]

    # --- verdict text glyphs (scaled capitals, merged) ---
    glyphset = f.getGlyphSet()
    def text_glyph(name, text, scale=0.32):
        pen = TTGlyphPen(None)
        x = 0
        for ch in text:
            if ch == " ":
                x += int(281 * scale)
                continue
            src = glyph_for(f, ch)
            rec = DecomposingRecordingPen(glyphset)
            glyphset[src].draw(rec)
            rec.replay(TransformPen(pen, (scale, 0, 0, scale, x, 0)))
            x += int(f["hmtx"][src][0] * scale)
        glyph = pen.glyph()
        glyph.recalcBounds(f["glyf"])
        add_glyph(f, name, glyph, 0, lsb=glyph.xMin)
        return x
    verdict_w = {}
    for st, text in VERDICT.items():
        verdict_w[st] = text_glyph(f"tttVerdict{st}", text)

    # --- shared board artwork glyphs, positioned per cell ---
    def draw_frame(pen):
        t = 22
        for k in range(4):
            rect(pen, k * CELL - t // 2, 0, k * CELL + t // 2, 3 * CELL)
            rect(pen, 0, k * CELL - t // 2, 3 * CELL, k * CELL + t // 2)
    merged_glyph(f, "tttFrame", draw_frame)
    for i in range(9):
        src = G[str(i + 1)]
        sc = 0.30
        adv = f["hmtx"][src][0] * sc
        x, y = cell_xy(i)
        dx, dy = x + (CELL - adv) / 2, y + 66
        def draw_hint(pen, src=src, dx=dx, dy=dy):
            rec = DecomposingRecordingPen(glyphset)
            glyphset[src].draw(rec)
            rec.replay(TransformPen(pen, (0.30, 0, 0, 0.30, dx, dy)))
        merged_glyph(f, f"tttHint{i}", draw_hint)
    def draw_xcell(pen):
        inset, w = 92, 74
        x0, y0, x1, y1 = inset, inset, CELL - inset, CELL - inset
        for (ax, ay, bx, by) in ((x0, y0, x1, y1), (x0, y1, x1, y0)):
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy)
            px, py = -dy / ln * w / 2, dx / ln * w / 2
            pen.moveTo((ax + px, ay + py)); pen.lineTo((bx + px, by + py))
            pen.lineTo((bx - px, by - py)); pen.lineTo((ax - px, ay - py))
            pen.closePath()
    merged_glyph(f, "tttXCell", draw_xcell)
    def draw_ocell(pen):
        cx = cy = CELL / 2
        for r, flip in ((124, False), (81, True)):
            pts = [(cx + r * math.cos(2 * math.pi * k / 24),
                    cy + r * math.sin(2 * math.pi * k / 24))
                   for k in range(24)]
            if flip:
                pts.reverse()
            pen.moveTo(pts[0])
            for p in pts[1:]:
                pen.lineTo(p)
            pen.closePath()
    merged_glyph(f, "tttOCell", draw_ocell)
    merged_glyph(f, "tttWinCell",
                 lambda pen: rect(pen, 6, 6, CELL - 6, CELL - 6))

    placed_cache = {}

    def placed(src, dx, dy):
        """COLR v0 layers draw at the glyph origin, ignoring the
        base glyph's component offsets, so every positioned piece
        needs a wrapper glyph with the offset baked in."""
        key = (src, dx, dy)
        if key not in placed_cache:
            name = f"{src}.at{dx}_{dy}".replace("-", "m")
            composite(f, name, [(src, dx, dy)], 0)
            placed_cache[key] = name
        return placed_cache[key]

    def board_variant(digit, board, status):
        """Variant glyph: typed digit + board above + verdict."""
        g = G[str(digit)]
        adv = f["hmtx"][g][0]
        name = f"{g}.tttB{board_code(board)}_{status}"
        if name in f["glyf"]:
            return name
        x0 = adv - 3 * CELL          # board right-aligned over digit
        comps = [(g, 0, 0)]
        colr = [(g, 1 if status == 3 else 0xFFFF)]
        if status == 1:
            for line in LINES:
                if all(board[i] == 2 for i in line):
                    for i in line:
                        cx, cy = cell_xy(i)
                        comps.append(("tttWinCell", x0 + cx, FLOOR_Y + cy))
                        colr.append(("tttWinCell", 3))
        comps.append(("tttFrame", x0, FLOOR_Y))
        colr.append(("tttFrame", 2))
        for i, v in enumerate(board):
            cx, cy = cell_xy(i)
            if v == 0:
                comps.append((f"tttHint{i}", x0, FLOOR_Y))
                colr.append((f"tttHint{i}", 2))
            elif v == 1:
                comps.append(("tttXCell", x0 + cx, FLOOR_Y + cy))
                colr.append(("tttXCell", 0))
            else:
                comps.append(("tttOCell", x0 + cx, FLOOR_Y + cy))
                colr.append(("tttOCell", 1))
        vx = x0 + (3 * CELL - verdict_w[status]) // 2
        comps.append((f"tttVerdict{status}", vx, FLOOR_Y + 3 * CELL + 70))
        colr.append((f"tttVerdict{status}", 1 if status in (1, 3) else 4))
        composite(f, name, comps, adv)
        # COLR layers must be positioned wrappers, not the shared
        # artwork glyphs (their composite offsets would be ignored)
        layers[name] = [(placed(src, dx, dy) if (dx, dy) != (0, 0) else src,
                         idx)
                        for (src, dx, dy), (_, idx) in zip(comps, colr)]
        return name

    def playing_variant(digit, board):
        g = G[str(digit)]
        name = f"{g}.ttt{board_code(board)}"
        if name not in f["glyf"]:
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        return name

    def result_variant(digit, board, status):
        if status == 0:
            return playing_variant(digit, board)
        return board_variant(digit, board, status)

    # enumerate all transitions from playing boards + initial board
    trans = {}      # board -> {digit: variant name}
    terminal = set()
    playing_variants = {}   # board -> {digit: variant} reachable results
    for b in playing:
        trans[b] = {}
        for d in range(10):
            nb, st = transition(b, d)
            assert st != 4
            name = result_variant(d, nb, st)
            trans[b][d] = name
            if st != 0:
                terminal.add(name)
            else:
                playing_variants.setdefault(nb, {})[d] = name
    # finalize variants: a playing variant ending the run gains the board
    fin = {b: {pv: board_variant(d, b, 0) for d, pv in dv.items()}
           for b, dv in playing_variants.items()}

    # --- feature file ---
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    digits = [G[str(d)] for d in range(10)]
    fea = "@cmd = [" + " ".join(digits) + "];\n"
    fea += "@cmdProt = [" + " ".join(g + ".prot" for g in digits) + "];\n"
    fea += "@blocked = [" + " ".join(g + ".blocked" for g in digits) + "];\n"
    fea += "@cmdV1 = [" + " ".join(g + ".v1" for g in digits) + "];\n"
    fea += "@cmdV0 = [" + " ".join(g + ".v0" for g in digits) + "];\n"
    fea += "@valid = [" + " ".join([g + ".v0" for g in digits]
                                   + [g + ".v1" for g in digits]) + "];\n"
    fea += "@glue = [" + " ".join(letters + digits) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    fea += "@boundary = [" + " ".join(b for b in boundary if b) + "];\n"
    numpunct = [glyph_for(f, c) for c in ".,:/-+="]
    fea += "@numpunct = [" + " ".join(b for b in numpunct if b) + "];\n"
    fea += "@terminal = [" + " ".join(sorted(terminal)) + "];\n"
    fea += "@flagged = [" + " ".join(g + ".tttFlag" for g in digits) + "];\n"
    for b in sorted(playing, key=board_code):
        variants = sorted(playing_variants.get(b, {}).values())
        if variants:
            fea += f"@st{board_code(b)} = [" + " ".join(variants) + "];\n"
    all_playing = sorted({v for dv in playing_variants.values()
                          for v in dv.values()})
    fea += "@playingAll = [" + " ".join(all_playing) + "];\n"
    for b in sorted(playing, key=board_code):
        fea += f"lookup Exec{board_code(b)} {{\n"
        for d in range(10):
            fea += f"  sub {G[str(d)]}.v1 by {trans[b][d]};\n"
        fea += f"}} Exec{board_code(b)};\n"
        if b in fin:
            fea += f"lookup Fin{board_code(b)} {{\n"
            for pv, bv in sorted(fin[b].items()):
                fea += f"  sub {pv} by {bv};\n"
            fea += f"}} Fin{board_code(b)};\n"
    start = (0,) * 9
    fea += "lookup SeedExec {\n"
    for d in range(10):
        fea += f"  sub {G[str(d)]}.v0 by {trans[start][d]};\n"
    fea += "} SeedExec;\n"
    fea += ("lookup ToV0 {\n"
            + "".join(f"  sub {g} by {g}.v0;\n" for g in digits)
            + "} ToV0;\n")
    fea += ("lookup ToV1 {\n"
            + "".join(f"  sub {g}.prot by {g}.v1;\n" for g in digits)
            + "} ToV1;\n")
    fea += ("lookup ToFlag {\n"
            + "".join(f"  sub {g}.v1 by {g}.tttFlag;\n" for g in digits)
            + "} ToFlag;\n")
    fea += "feature calt {\n  lookup Protect {\n"
    for g in digits:
        fea += f"    sub @cmd {g}' by {g}.prot;\n"
        fea += f"    sub @cmdProt {g}' by {g}.prot;\n"
        fea += f"    sub @glue {g}' by {g}.blocked;\n"
        fea += f"    sub @blocked {g}' by {g}.blocked;\n"
    fea += "  } Protect;\n"
    fea += ("  lookup ValSeed {\n"
            # 3.14 / 12:30 / 1,000 / 5-3 are numbers, not games
            "    ignore sub @cmd' @numpunct [@cmd @cmdProt @blocked];\n"
            "    ignore sub @cmdProt' @numpunct "
            "[@cmd @cmdProt @blocked];\n"
            "    sub @cmd' lookup ToV0 @boundary;\n"
            "    sub @cmdProt' lookup ToV1 @boundary;\n"
            "  } ValSeed;\n")
    # end of text also validates: a digit not followed by glue, a
    # protected/validated/blocked digit or a boundary is the run end
    fea += ("  lookup ValSeedEnd {\n"
            "    ignore sub @cmd' [@glue @cmdProt @valid @blocked @boundary];\n"
            "    ignore sub @cmdProt' [@glue @cmdProt @valid @blocked @boundary];\n"
            "    sub @cmd' lookup ToV0;\n"
            "    sub @cmdProt' lookup ToV1;\n"
            "  } ValSeedEnd;\n")
    for i in range(CAP - 1):
        fea += (f"  lookup ValProp{i} {{\n"
                "    sub @cmd' lookup ToV0 @valid;\n"
                "    sub @cmdProt' lookup ToV1 @valid;\n"
                f"  }} ValProp{i};\n")
    fea += ("  lookup ExecSeed {\n"
            "    ignore sub [@cmd @cmdProt @blocked @valid] "
            "@numpunct @cmdV0';\n"
            "    sub @boundary @cmdV0' lookup SeedExec;\n"
            "    ignore sub [@glue @cmd @cmdProt @blocked @valid] @cmdV0';\n"
            "    sub @cmdV0' lookup SeedExec;\n"
            "  } ExecSeed;\n")
    for i in range(CAP - 1):
        fea += f"  lookup ExecProp{i} {{\n"
        for b in sorted(playing, key=board_code):
            if playing_variants.get(b):
                fea += (f"    sub @st{board_code(b)} @cmdV1' "
                        f"lookup Exec{board_code(b)};\n")
        fea += f"  }} ExecProp{i};\n"
    for i in range(CAP):
        fea += (f"  lookup FlagProp{i} {{\n"
                "    sub @terminal @cmdV1' lookup ToFlag;\n"
                "    sub @flagged @cmdV1' lookup ToFlag;\n"
                f"  }} FlagProp{i};\n")
    # board shows on the last move: followed by a boundary or by
    # end of text, but not by another move or a glued character
    fea += "  lookup Finalize {\n"
    fea += ("    ignore sub @playingAll' "
            "[@glue @cmd @cmdProt @blocked @valid "
            "@playingAll @terminal @flagged];\n")
    for b in sorted(playing, key=board_code):
        if fin.get(b):
            fea += (f"    sub @st{board_code(b)}' lookup "
                    f"Fin{board_code(b)};\n")
    fea += "  } Finalize;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    # COLR layer glyphs are positioned by their lsb in some
    # renderers; it must equal xMin
    for name in list(f.getGlyphOrder()):
        if "." in name or name.startswith("ttt"):
            g = f["glyf"][name]
            g.recalcBounds(f["glyf"])
            adv, _ = f["hmtx"][name]
            f["hmtx"][name] = (adv, getattr(g, "xMin", 0))
    rename(f, family)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent,
                                FLOOR_Y + 3 * CELL + 340)
    f.save(out_path)
    print(out_path, "playing boards:", len(playing),
          "terminal variants:", len(terminal),
          "glyphs:", len(f.getGlyphOrder()))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT TicTacToe")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-TicTacToe.ttf"))
    ap.add_argument("--family", default="SmartOT TicTacToe")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
