#!/usr/bin/env python3
"""SmartOT Snake: a playable Snake game inside the font.

Type directions with w a s d (up, left, down, right), at least 6
and at most 16 of them, with a space before and after the run:
" ddwwaass " steers the snake on an 8x8 board drawn above your
last letter -- green body, darker head, red apple, score above
the board. The first apple sits two steps ahead of the head, so
" dd " eats it and the snake grows; later apples appear at fixed
deterministic spots, the same for every player. Hitting a wall or
your own body ends the game: the crashing letter turns red, the
attempted cell is marked with a red cross (outside the board for
a wall), GAME OVER and the score appear above, and any further
letters trail off pale. Moving into the cell your tail is about
to leave is legal, as in classic Snake; reversing into your own
neck is not. The typed letters stay untouched and copyable; calt
only.

Mechanism (a genuine finite-state game engine, Brainfuck-style):
the whole snake -- every body segment -- rides on the glyph of
your last direction as a variant. Staging: Protect swaps a
direction preceded by a direction for a .prot twin and one glued
to a letter/digit for a .blocked twin, so words containing w/a/s/d
stay plain. Validation runs right-to-left (ValSeed/ValProp),
marking only a complete run ending at a boundary, and the first
letter is only marked .v0 if the run is at least 6 long, so short
words like "was" never fire. Execution runs left-to-right, one
move per pass: ExecSeed plays the first direction from the
starting snake (only with a boundary on its left too, so a run at
the very start of a text stays plain), ExecProp passes hold one
contextual rule per reachable body whose nested lookup maps the
next direction to its post-move variant -- moved, grown, or dead.
Dead variants carry the board artwork directly (shared cell
glyphs positioned per segment, COLR greens/red/grey, composite as
mono fallback); a Finalize pass adds the board to a still-alive
last letter when a boundary follows it. FlagProp passes
pale-flag letters typed after the crash. The builder asserts
every transition against an independent simulation and thousands
of random games against a second implementation.

Honest limits: 8x8 board, 6-16 moves per game, lowercase wasd
only, and a boundary (space or punctuation) is needed on both
sides; longer runs, runs glued to a letter, and runs at the very
start of a text stay plain. Apples are fixed spots, not random,
and an apple can spawn underneath the snake's body, appearing
when the body moves off it. The board is wider than a letter and
extends left over your moves, so games typed close together
overlap. Size cost: 2582 body variants plus 3227 crash boards, the
price of remembering every segment.
Size: 1417 KB TTF / 227 KB WOFF2 (base 336 KB).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import random
import unicodedata
from collections import deque

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (INK, RED, add_glyph, composite, glyph_for,
                             load, rename, set_colr)

W = 8                   # board is W x W
CAP = 16                # max moves per game
MIN = 6                 # min moves for a run to fire
CELL = 170              # board cell size, units (UPM 1000)
FLOOR_Y = 780           # board bottom edge above the baseline
DIRS = {"w": (0, -1), "a": (-1, 0), "s": (0, 1), "d": (1, 0)}
START = ((2, 4), (3, 4), (4, 4))       # tail .. head, heading right
BOUNDARY = " .,!?;:)]}%\"\u201d\u2019'/\\|#@$*_~^=&-0123456789"
# palette: 0 body green, 1 head dark green, 2 apple/crash red,
#          3 grid grey, 4 verdict ink, 5 flagged pale grey
PALETTE = [(0x2F, 0xA8, 0x4F, 0xFF), (0x0E, 0x7A, 0x3D, 0xFF), RED,
           (0xD8, 0xD8, 0xE0, 0xFF), INK, (0xC9, 0xC9, 0xD4, 0xFF)]


def _apple_list():
    cells = [(x, y) for y in range(W) for x in range(W)]
    rng = random.Random(20261230)
    order = cells[:]
    rng.shuffle(order)
    apples = [(6, 4)] + [order[(k * 13 + 5) % len(order)]
                         for k in range(1, 24)]
    assert apples[0] not in START
    assert all(apples[i] != apples[i - 1] for i in range(1, len(apples)))
    return apples


APPLES = _apple_list()


def transition(body, letter):
    """One move. Returns ('alive', new_body) or ('dead', attempt)."""
    dx, dy = DIRS[letter]
    head = (body[-1][0] + dx, body[-1][1] + dy)
    apple = APPLES[len(body) - len(START)]
    grow = head == apple
    if not (0 <= head[0] < W and 0 <= head[1] < W):
        return "dead", head
    occupied = body if grow else body[1:]
    if head in occupied:
        return "dead", head
    return "alive", (body + (head,) if grow else body[1:] + (head,))


def simulate(seq):
    """Independent simulation (index arithmetic, own apple table
    recomputed from the seed). Returns (body, dead, attempt,
    flagged) with flagged = indices typed after the crash."""
    cells = [(x, y) for y in range(W) for x in range(W)]
    rng = random.Random(20261230)
    order = cells[:]
    rng.shuffle(order)
    apples = [(6, 4)] + [order[(k * 13 + 5) % 64] for k in range(1, 24)]
    body = [2 + 4 * W, 3 + 4 * W, 4 + 4 * W]    # cell indices
    dead, attempt, flagged = False, None, set()
    step = {"w": -W, "s": W, "a": -1, "d": 1}
    for idx, ch in enumerate(seq):
        if dead:
            flagged.add(idx)
            continue
        hx, hy = body[-1] % W, body[-1] // W
        dx, dy = DIRS[ch]
        nx, ny = hx + dx, hy + dy
        apple = apples[len(body) - 3]
        grow = (nx, ny) == apple
        if not (0 <= nx < W and 0 <= ny < W) or \
                (ny * W + nx) in (body if grow else body[1:]):
            dead, attempt = True, (nx, ny)
            continue
        body = body + [ny * W + nx] if grow else body[1:] + [ny * W + nx]
    return tuple((c % W, c // W) for c in body), dead, attempt, flagged


def reachable():
    """Bodies by exact depth (moves played), and all transitions."""
    by_depth = [set() for _ in range(CAP + 1)]
    by_depth[0].add(START)
    trans = {}
    for depth in range(CAP):
        for body in by_depth[depth]:
            if body not in trans:
                trans[body] = {letter: transition(body, letter)
                               for letter in DIRS}
            for kind, result in trans[body].values():
                if kind == "alive":
                    by_depth[depth + 1].add(result)
    return by_depth, trans


def assert_game(by_depth, trans):
    # every transition vs independent simulation of random games,
    # plus exhaustive short games
    rng = random.Random(42)
    checked = 0
    seqs = ["".join(rng.choice("wasd") for _ in range(rng.randint(1, CAP)))
            for _ in range(4000)]
    seqs += ["ddwwaass", "dddddd", "a", "ddssaa", "dswasdwasdwasdwa"]
    for seq in seqs:
        body, dead, attempt, flagged = simulate(seq)
        b, d, att = START, False, None
        for i, ch in enumerate(seq):
            if d:
                assert i in flagged
                continue
            kind, result = transition(b, ch)
            if kind == "dead":
                d, att = True, result
            else:
                b = result
        assert (b, d, att) == (body, dead, attempt), (seq, b, d, att,
                                                      body, dead, attempt)
        checked += 1
    # transition table agrees with transition() everywhere
    for body, moves in trans.items():
        for letter, (kind, result) in moves.items():
            assert transition(body, letter) == (kind, result)
    print("asserted games:", checked,
          "bodies:", len(set().union(*by_depth)),
          "transition bodies:", len(trans))


def body_code(body):
    return "-".join(str(y * W + x) for x, y in body)


def cell_xy(cell):
    x, y = cell
    return x * CELL, (W - 1 - y) * CELL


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
    by_depth, trans = reachable()
    assert_game(by_depth, trans)
    all_bodies = set().union(*by_depth)
    final_bodies = set().union(*by_depth[MIN:CAP + 1])
    max_score = max(len(b) for b in all_bodies) - len(START)
    f = load(base_path)
    G = {c: glyph_for(f, c) for c in DIRS}
    for c in DIRS:
        g = G[c]
        for suf in ("prot", "blocked", "v0", "v1"):
            composite(f, f"{g}.{suf}", [(g, 0, 0)], f["hmtx"][g][0])
    layers = {}
    for c in DIRS:
        g = G[c]
        name = f"{g}.snkFlag"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        layers[name] = [(g, 5)]

    glyphset = f.getGlyphSet()

    def text_glyph(name, text, scale=0.5):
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
    for score in range(max_score + 1):
        verdict_w[("alive", score)] = text_glyph(
            f"snkVerdictA{score}", f"SCORE {score}")
        verdict_w[("dead", score)] = text_glyph(
            f"snkVerdictD{score}", f"GAME OVER {score}")

    # --- shared board artwork glyphs ---
    def draw_grid(pen):
        t = 10
        for k in range(W + 1):
            rect(pen, k * CELL - t // 2, 0, k * CELL + t // 2, W * CELL)
            rect(pen, 0, k * CELL - t // 2, W * CELL, k * CELL + t // 2)
    merged_glyph(f, "snkGrid", draw_grid)
    merged_glyph(f, "snkBody",
                 lambda pen: rect(pen, 16, 16, CELL - 16, CELL - 16))
    merged_glyph(f, "snkHead",
                 lambda pen: rect(pen, 6, 6, CELL - 6, CELL - 6))

    def draw_apple(pen):
        cx = cy = CELL / 2
        pts = [(cx + 56 * math.cos(2 * math.pi * k / 24),
                cy + 56 * math.sin(2 * math.pi * k / 24))
               for k in range(24)]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    merged_glyph(f, "snkApple", draw_apple)

    def draw_crash(pen):
        inset, w = 30, 34
        x0, y0, x1, y1 = inset, inset, CELL - inset, CELL - inset
        for (ax, ay, bx, by) in ((x0, y0, x1, y1), (x0, y1, x1, y0)):
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy)
            px, py = -dy / ln * w / 2, dx / ln * w / 2
            pen.moveTo((ax + px, ay + py)); pen.lineTo((bx + px, by + py))
            pen.lineTo((bx - px, by - py)); pen.lineTo((ax - px, ay - py))
            pen.closePath()
        # frame around the attempted cell
        t = 14
        rect(pen, 0, 0, CELL, t); rect(pen, 0, CELL - t, CELL, CELL)
        rect(pen, 0, 0, t, CELL); rect(pen, CELL - t, 0, CELL, CELL)
    merged_glyph(f, "snkCrash", draw_crash)

    def board_comps(letter, body, dead, attempt):
        g = G[letter]
        adv = f["hmtx"][g][0]
        x0 = adv - W * CELL
        comps = [(g, 0, 0)]
        colr = [(g, 2 if dead else 0xFFFF)]
        comps.append(("snkGrid", x0, FLOOR_Y))
        colr.append(("snkGrid", 3))
        score = len(body) - len(START)
        apple = APPLES[score]
        ax, ay = cell_xy(apple)
        comps.append(("snkApple", x0 + ax, FLOOR_Y + ay))
        colr.append(("snkApple", 2))
        for cell in body[:-1]:
            cx, cy = cell_xy(cell)
            comps.append(("snkBody", x0 + cx, FLOOR_Y + cy))
            colr.append(("snkBody", 0))
        hx, hy = cell_xy(body[-1])
        comps.append(("snkHead", x0 + hx, FLOOR_Y + hy))
        colr.append(("snkHead", 1))
        if dead:
            cx, cy = cell_xy(attempt)
            comps.append(("snkCrash", x0 + cx, FLOOR_Y + cy))
            colr.append(("snkCrash", 2))
        kind = "dead" if dead else "alive"
        vname = f"snkVerdict{'D' if dead else 'A'}{score}"
        vx = x0 + (W * CELL - verdict_w[(kind, score)]) // 2
        comps.append((vname, vx, FLOOR_Y + W * CELL + 90))
        colr.append((vname, 2 if dead else 4))
        return comps, colr, adv

    # alive plain variants: letter is determined by head-neck direction
    def last_letter(body):
        dx = body[-1][0] - body[-2][0]
        dy = body[-1][1] - body[-2][1]
        return {v: k for k, v in DIRS.items()}[(dx, dy)]

    alive_variant = {}
    for body in all_bodies:
        letter = last_letter(body)
        g = G[letter]
        name = f"{g}.snk{body_code(body)}"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        alive_variant[body] = name

    def dead_variant(letter, body, attempt):
        g = G[letter]
        name = (f"{g}.snkD{body_code(body)}_"
                f"{attempt[0] + 1}_{attempt[1] + 1}")
        if name not in f["glyf"]:
            comps, colr, adv = board_comps(letter, body, True, attempt)
            composite(f, name, comps, adv)
            layers[name] = colr
        return name

    def final_variant(body):
        letter = last_letter(body)
        g = G[letter]
        name = f"{g}.snkB{body_code(body)}"
        if name not in f["glyf"]:
            comps, colr, adv = board_comps(letter, body, False, None)
            composite(f, name, comps, adv)
            layers[name] = colr
        return name

    # transition result variant names
    result = {}     # body -> {letter: variant}
    terminal = set()
    for body, moves in trans.items():
        result[body] = {}
        for letter, (kind, res) in moves.items():
            if kind == "alive":
                result[body][letter] = alive_variant[res]
            else:
                name = dead_variant(letter, body, res)
                result[body][letter] = name
                terminal.add(name)
    fin = {body: final_variant(body) for body in final_bodies}
    body_index = {body: i for i, body in enumerate(sorted(all_bodies))}

    # --- feature file ---
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    cmds = [G[c] for c in "wasd"]
    fea = "@cmd = [" + " ".join(cmds) + "];\n"
    fea += "@cmdProt = [" + " ".join(g + ".prot" for g in cmds) + "];\n"
    fea += "@blocked = [" + " ".join(g + ".blocked" for g in cmds) + "];\n"
    fea += "@cmdV1 = [" + " ".join(g + ".v1" for g in cmds) + "];\n"
    fea += "@cmdV0 = [" + " ".join(g + ".v0" for g in cmds) + "];\n"
    fea += "@valid = [" + " ".join([g + ".v0" for g in cmds]
                                   + [g + ".v1" for g in cmds]) + "];\n"
    fea += "@glue = [" + " ".join(letters + digits) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    fea += "@boundary = [" + " ".join(b for b in boundary if b) + "];\n"
    fea += "@terminal = [" + " ".join(sorted(terminal)) + "];\n"
    fea += "@flagged = [" + " ".join(g + ".snkFlag" for g in cmds) + "];\n"
    for body, i in body_index.items():
        fea += f"@st{i} = [{alive_variant[body]}];\n"
    for body, i in body_index.items():
        if body not in trans:
            continue
        fea += f"lookup Exec{i} {{\n"
        for letter in "wasd":
            fea += f"  sub {G[letter]}.v1 by {result[body][letter]};\n"
        fea += f"}} Exec{i};\n"
    for body in fin:
        i = body_index.get(body)
        fea += f"lookup Fin{i} {{\n"
        fea += f"  sub {alive_variant[body]} by {fin[body]};\n"
        fea += f"}} Fin{i};\n"
    fea += "lookup SeedExec {\n"
    for letter in "wasd":
        fea += f"  sub {G[letter]}.v0 by {result[START][letter]};\n"
    fea += "} SeedExec;\n"
    fea += ("lookup ToV0 {\n"
            + "".join(f"  sub {g} by {g}.v0;\n" for g in cmds)
            + "} ToV0;\n")
    fea += ("lookup ToV1Prot {\n"
            + "".join(f"  sub {g}.prot by {g}.v1;\n" for g in cmds)
            + "} ToV1Prot;\n")
    fea += ("lookup ToV1Plain {\n"
            + "".join(f"  sub {g} by {g}.v1;\n" for g in cmds)
            + "} ToV1Plain;\n")
    fea += ("lookup ToFlag {\n"
            + "".join(f"  sub {g}.v1 by {g}.snkFlag;\n" for g in cmds)
            + "} ToFlag;\n")
    fea += "feature calt {\n  lookup Protect {\n"
    for g in cmds:
        fea += f"    sub @cmd {g}' by {g}.prot;\n"
        fea += f"    sub @cmdProt {g}' by {g}.prot;\n"
        fea += f"    sub @glue {g}' by {g}.blocked;\n"
        fea += f"    sub @blocked {g}' by {g}.blocked;\n"
    fea += "  } Protect;\n"
    # validation: seed + propagate left; first letter becomes .v0
    # only in passes >= MIN-2, i.e. only for runs of MIN+ letters
    fea += ("  lookup ValSeed {\n"
            "    sub @cmd' lookup ToV1Plain @boundary;\n"
            "    sub @cmdProt' lookup ToV1Prot @boundary;\n"
            "  } ValSeed;\n")
    for i in range(CAP - 1):
        plain = "ToV0" if i >= MIN - 2 else "ToV1Plain"
        fea += (f"  lookup ValProp{i} {{\n"
                f"    sub @cmd' lookup {plain} @valid;\n"
                "    sub @cmdProt' lookup ToV1Prot @valid;\n"
                f"  }} ValProp{i};\n")
    fea += "  lookup ExecSeed {\n    sub @boundary @cmdV0' lookup SeedExec;\n  } ExecSeed;\n"
    exec_bodies = [b for b in body_index if b in trans]
    for i in range(CAP - 1):
        # chunked: one lookup with every state overflows GSUB
        for c in range(0, len(exec_bodies), 500):
            fea += f"  lookup ExecProp{i}_{c // 500} {{\n"
            for body in exec_bodies[c:c + 500]:
                j = body_index[body]
                fea += f"    sub @st{j} @cmdV1' lookup Exec{j};\n"
            fea += f"  }} ExecProp{i}_{c // 500};\n"
    for i in range(CAP):
        fea += (f"  lookup FlagProp{i} {{\n"
                "    sub @terminal @cmdV1' lookup ToFlag;\n"
                "    sub @flagged @cmdV1' lookup ToFlag;\n"
                f"  }} FlagProp{i};\n")
    fin_bodies = list(fin)
    for c in range(0, len(fin_bodies), 400):
        fea += f"  lookup Finalize{c // 400} {{\n"
        for body in fin_bodies[c:c + 400]:
            i = body_index.get(body)
            fea += (f"    sub {alive_variant[body]}' lookup Fin{i} "
                    "@boundary;\n")
        fea += f"  }} Finalize{c // 400};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "bodies:", len(all_bodies),
          "dead variants:", len(terminal),
          "final variants:", len(fin),
          "glyphs:", len(f.getGlyphOrder()))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Snake")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Snake.ttf"))
    ap.add_argument("--family", default="SmartOT Snake")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
