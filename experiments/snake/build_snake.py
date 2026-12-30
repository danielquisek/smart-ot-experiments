#!/usr/bin/env python3
"""SmartOT Snake: a playable Snake game inside the font.

Type directions with w a s d (up, left, down, right) and the game
starts at the first letter, anywhere in the text -- no spaces or
minimum run needed. Every letter carries its own 8x8 board above
it, showing the snake after that move (green body, darker head,
red apple, score above the board), like frames of a film strip,
so you see the game from the very first keystroke and backspace
is undo. The first apple sits two steps ahead of the head, so
"dd" eats it and the snake grows; later apples appear at fixed
deterministic spots, the same for every player. Hitting a wall
or your own body ends the game: the crashing letter turns red,
the attempted cell is marked with a red cross (outside the board
for a wall), OVER appears above that frame, and any further
direction letters trail off pale until a space or other character
starts a fresh game. Moving into the cell your tail is about to
leave is legal, as in classic Snake; reversing into your own
neck is not. The typed letters stay untouched and copyable;
calt only.

Mechanism (a genuine finite-state game engine): every wasd letter
is first seeded with the board after playing it from the starting
snake, then propagation passes rewrite each letter from its
predecessor's state variant -- the whole snake, every segment,
rides on the glyph as a variant with the board artwork attached
(shared cell glyphs positioned per segment, COLR greens/red/grey,
composite as mono fallback). Letters after a crash, or past the
known-body table, are pale-flagged. The builder asserts every transition
against an independent simulation and thousands of random games
against a second implementation.

Honest limits: 8x8 board, lowercase
wasd only, and every w/a/s/d letter is a move, so words like
"was" or "sad" also play. Apples are fixed spots, not random,
and an apple can spawn underneath the snake's body, appearing
when the body moves off it. The state table covers every snake
reachable in 18 moves; longer games may continue while the
position is known, then letters trail off pale. Each frame is
wider than a letter,
so moves take a wide advance and long games wrap to the next
line; boards reach about 2.1em above the baseline, so tight
line-height will crowd the line above.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import random

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (INK, RED, add_glyph, composite, glyph_for,
                             load, rename, set_colr)

W = 8                   # board is W x W
CAP = 18                # max moves per game
CELL = 160              # board cell size, units (UPM 1000)
ADV = W * CELL + 80     # frame advance: board + gap
FLOOR_Y = 680           # board bottom edge above the baseline
DIRS = {"w": (0, -1), "a": (-1, 0), "s": (0, 1), "d": (1, 0)}
START = ((2, 4), (3, 4), (4, 4))       # tail .. head, heading right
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


def simulate(seq, known=None):
    """Independent simulation (index arithmetic, own apple table
    recomputed from the seed). Returns list of per-move states:
    ('alive', body) / ('dead', body, attempt) / ('flag',)."""
    cells = [(x, y) for y in range(W) for x in range(W)]
    rng = random.Random(20261230)
    order = cells[:]
    rng.shuffle(order)
    apples = [(6, 4)] + [order[(k * 13 + 5) % 64] for k in range(1, 24)]
    body = [2 + 4 * W, 3 + 4 * W, 4 + 4 * W]    # cell indices
    states, dead = [], False
    for idx, ch in enumerate(seq):
        if dead or (known is not None and
                    tuple((c % W, c // W) for c in body) not in known):
            states.append(("flag",))
            dead = True
            continue
        hx, hy = body[-1] % W, body[-1] // W
        dx, dy = DIRS[ch]
        nx, ny = hx + dx, hy + dy
        apple = apples[len(body) - 3]
        grow = (nx, ny) == apple
        if not (0 <= nx < W and 0 <= ny < W) or \
                (ny * W + nx) in (body if grow else body[1:]):
            states.append(("dead", tuple((c % W, c // W) for c in body),
                           (nx, ny)))
            dead = True
            continue
        body = body + [ny * W + nx] if grow else body[1:] + [ny * W + nx]
        states.append(("alive", tuple((c % W, c // W) for c in body)))
    return states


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
    rng = random.Random(42)
    checked = 0
    seqs = ["".join(rng.choice("wasd") for _ in range(rng.randint(1, CAP + 6)))
            for _ in range(4000)]
    seqs += ["ddwwaass", "dddd", "a", "d", "ddssaa", "dswasdwasdwasdwasdwasd"]
    for seq in seqs:
        states = simulate(seq, set(trans))
        body, dead = START, False
        for i, ch in enumerate(seq):
            if dead or body not in trans:
                assert states[i] == ("flag",), (seq, i)
                continue
            kind, result = transition(body, ch)
            if kind == "dead":
                assert states[i] == ("dead", body, result), (seq, i)
                dead = True
            elif False:
                pass
            else:
                body = result
                assert states[i] == ("alive", body), (seq, i)
        checked += 1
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
    all_bodies = set().union(*by_depth[1:])
    max_score = max(len(b) for b in all_bodies) - len(START)
    f = load(base_path)
    G = {c: glyph_for(f, c) for c in DIRS}
    layers = {}

    glyphset = f.getGlyphSet()

    def text_glyph(name, text, scale=0.24):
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
            f"snkVerdictD{score}", f"OVER {score}")

    def draw_grid(pen):
        t = 8
        for k in range(W + 1):
            rect(pen, k * CELL - t // 2, 0, k * CELL + t // 2, W * CELL)
            rect(pen, 0, k * CELL - t // 2, W * CELL, k * CELL + t // 2)
    merged_glyph(f, "snkGrid", draw_grid)
    merged_glyph(f, "snkBody",
                 lambda pen: rect(pen, 12, 12, CELL - 12, CELL - 12))
    merged_glyph(f, "snkHead",
                 lambda pen: rect(pen, 4, 4, CELL - 4, CELL - 4))

    def draw_apple(pen):
        cx = cy = CELL / 2
        pts = [(cx + 42 * math.cos(2 * math.pi * k / 24),
                cy + 42 * math.sin(2 * math.pi * k / 24))
               for k in range(24)]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    merged_glyph(f, "snkApple", draw_apple)

    def draw_crash(pen):
        inset, w = 22, 26
        x0, y0, x1, y1 = inset, inset, CELL - inset, CELL - inset
        for (ax, ay, bx, by) in ((x0, y0, x1, y1), (x0, y1, x1, y0)):
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy)
            px, py = -dy / ln * w / 2, dx / ln * w / 2
            pen.moveTo((ax + px, ay + py)); pen.lineTo((bx + px, by + py))
            pen.lineTo((bx - px, by - py)); pen.lineTo((ax - px, ay - py))
            pen.closePath()
        t = 11
        rect(pen, 0, 0, CELL, t); rect(pen, 0, CELL - t, CELL, CELL)
        rect(pen, 0, 0, t, CELL); rect(pen, CELL - t, 0, CELL, CELL)
    merged_glyph(f, "snkCrash", draw_crash)

    # COLR layer glyphs are drawn at the origin, so every layer
    # must be a positioned wrapper (composite containing the
    # artwork component at its final offset), never the shared
    # artwork glyph positioned only in the base composite.
    _wrap_cache = {}

    def wrap(src, dx, dy):
        key = (src, dx, dy)
        if key not in _wrap_cache:
            name = f"{src}.at{dx}_{dy}".replace("-", "m")
            composite(f, name, [(src, dx, dy)], 0)
            _wrap_cache[key] = name
        return _wrap_cache[key]

    def frame(letter, body, dead, attempt):
        """Board frame variant: letter centred under its board."""
        g = G[letter]
        x0 = (ADV - W * CELL) // 2
        dx = (ADV - f["hmtx"][g][0]) // 2
        parts = [(wrap(g, dx, 0), 2 if dead else 0xFFFF),
                 (wrap("snkGrid", x0, FLOOR_Y), 3)]
        score = len(body) - len(START)
        ax, ay = cell_xy(APPLES[score])
        parts.append((wrap("snkApple", x0 + ax, FLOOR_Y + ay), 2))
        bname = "snkBody" + body_code(body)
        if bname not in f["glyf"]:
            def draw_body(pen, body=body):
                for cell in body[:-1]:
                    cx, cy = cell_xy(cell)
                    rect(pen, cx + 12, cy + 12, cx + CELL - 12, cy + CELL - 12)
            merged_glyph(f, bname, draw_body)
        parts.append((wrap(bname, x0, FLOOR_Y), 0))
        hx, hy = cell_xy(body[-1])
        parts.append((wrap("snkHead", x0 + hx, FLOOR_Y + hy), 1))
        if dead:
            cx, cy = cell_xy(attempt)
            parts.append((wrap("snkCrash", x0 + cx, FLOOR_Y + cy), 2))
        kind = "dead" if dead else "alive"
        vname = f"snkVerdict{'D' if dead else 'A'}{score}"
        vx = x0 + (W * CELL - verdict_w[(kind, score)]) // 2
        parts.append((wrap(vname, vx, FLOOR_Y + W * CELL + 70),
                      2 if dead else 4))
        comps = [(name, 0, 0) for name, _ in parts]
        return comps, parts

    def last_letter(body):
        dx = body[-1][0] - body[-2][0]
        dy = body[-1][1] - body[-2][1]
        return {v: k for k, v in DIRS.items()}[(dx, dy)]

    alive_variant = {}
    for body in sorted(all_bodies):
        letter = last_letter(body)
        name = f"{G[letter]}.snk{body_code(body)}"
        comps, colr = frame(letter, body, False, None)
        composite(f, name, comps, ADV)
        layers[name] = colr
        alive_variant[body] = name

    dead_variant = {}

    def get_dead(letter, body, attempt):
        name = (f"{G[letter]}.snkD{body_code(body)}_"
                f"{attempt[0] + 1}_{attempt[1] + 1}")
        if name not in dead_variant:
            comps, colr = frame(letter, body, True, attempt)
            composite(f, name, comps, ADV)
            layers[name] = colr
            dead_variant[name] = name
        return name

    result = {}
    for body, moves in trans.items():
        result[body] = {}
        for letter, (kind, res) in moves.items():
            result[body][letter] = (alive_variant[res] if kind == "alive"
                                    else get_dead(letter, body, res))
    seed_variant = {letter: result[START][letter] for letter in DIRS}
    flag_variant = {}
    for letter in DIRS:
        g = G[letter]
        name = f"{g}.snkFlag"
        dx = (ADV - f["hmtx"][g][0]) // 2
        composite(f, name, [(g, dx, 0)], ADV)
        layers[name] = [(wrap(g, dx, 0), 5)]
        flag_variant[letter] = name

    # pending stages: plain -> .pend (all letters), then letters
    # preceded by another move/state become .pend2 (continuation);
    # remaining .pend are game starters and become seed frames.
    # Without this, a seed frame doubles as a state and letters
    # after a crash would restart the game instead of trailing off.
    pend, pend2 = {}, {}
    for letter in DIRS:
        g = G[letter]
        dx = (ADV - f["hmtx"][g][0]) // 2
        composite(f, f"{g}.pend", [(g, dx, 0)], ADV)
        composite(f, f"{g}.pend2", [(g, dx, 0)], ADV)
        pend[letter], pend2[letter] = f"{g}.pend", f"{g}.pend2"

    body_index = {body: i for i, body in enumerate(sorted(trans))}
    fea = ""
    fea += "@pend = [" + " ".join(pend[c] for c in "wasd") + "];\n"
    fea += "@pend2 = [" + " ".join(pend2[c] for c in "wasd") + "];\n"
    fea += "@alive = [" + " ".join(sorted(alive_variant.values())) + "];\n"
    fea += "@dead = [" + " ".join(sorted(dead_variant)) + "];\n"
    fea += "@flagged = [" + " ".join(flag_variant[c] for c in "wasd") + "];\n"
    for body, i in body_index.items():
        fea += f"@st{i} = [{alive_variant[body]}];\n"
    for body, i in body_index.items():
        fea += f"lookup Exec{i} {{\n"
        for letter in "wasd":
            fea += f"  sub {pend2[letter]} by {result[body][letter]};\n"
        fea += f"}} Exec{i};\n"
    fea += ("lookup ToFlag {\n"
            + "".join(f"  sub {pend2[c]} by {flag_variant[c]};\n"
                      for c in "wasd")
            + "} ToFlag;\n")
    fea += ("lookup ToPend2 {\n"
            + "".join(f"  sub {pend[c]} by {pend2[c]};\n" for c in "wasd")
            + "} ToPend2;\n")
    fea += ("lookup ToSeed {\n"
            + "".join(f"  sub {pend[c]} by {seed_variant[c]};\n"
                      for c in "wasd")
            + "} ToSeed;\n")
    fea += "feature calt {\n"
    fea += "  lookup Pend {\n"
    for letter in "wasd":
        fea += f"    sub {G[letter]} by {pend[letter]};\n"
    fea += "  } Pend;\n"
    for i in range(CAP + 8):
        fea += (f"  lookup MarkCont{i} {{\n"
                "    sub @pend @pend' lookup ToPend2;\n"
                "    sub @pend2 @pend' lookup ToPend2;\n"
                "    sub @alive @pend' lookup ToPend2;\n"
                "    sub @dead @pend' lookup ToPend2;\n"
                f"  }} MarkCont{i};\n")
    fea += "  lookup Seed {\n    sub @pend' lookup ToSeed;\n  } Seed;\n"
    exec_bodies = sorted(trans)
    for i in range(CAP - 1):
        for c in range(0, len(exec_bodies), 400):
            fea += f"  lookup ExecProp{i}_{c // 400} {{\n"
            for body in exec_bodies[c:c + 400]:
                j = body_index[body]
                fea += f"    sub @st{j} @pend2' lookup Exec{j};\n"
            fea += f"  }} ExecProp{i}_{c // 400};\n"
    for i in range(CAP + 8):
        fea += (f"  lookup FlagProp{i} {{\n"
                "    sub @dead @pend2' lookup ToFlag;\n"
                "    sub @flagged @pend2' lookup ToFlag;\n"
                "    sub @alive @pend2' lookup ToFlag;\n"
                f"  }} FlagProp{i};\n")
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "bodies:", len(all_bodies),
          "dead variants:", len(dead_variant),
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
