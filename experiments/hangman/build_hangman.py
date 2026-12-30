#!/usr/bin/env python3
"""SmartOT Hangman: a playable Hangman game inside the font
(calt + COLR). Text untouched.

Type a seed digit 1-9 (it picks one of nine built-in secret
words, 5-7 letters), then your guessed letters:

  "9etaoin"

and above the run the font draws the gallows and the word: blanks
for letters not yet found, revealed letters where you have guessed
right, and one more part of the figure (head, body, arms, legs)
for each wrong guess. Six wrong guesses lose: the figure is
complete, the word is revealed in red with LOSE above it. Reveal
the whole word first and it turns green with WIN. Guesses may be
lowercase or uppercase, and guessing the same letter twice does
not count twice. The board appears as soon as the seed is typed
and updates as you edit the guesses; guesses are a-z only, so an
accented letter glued to the run hides the board.

Mechanism (a genuine finite-state game engine, Snake-style): the
seed digit grows a zero-width marker glyph carrying the game state
-- which word, which positions are revealed, how many wrong -- as
its identity. Each guess letter is rewritten by a per-state nested
lookup into a "done" twin plus the next state's marker (multiple
substitution), in up to 12 passes so every guess is processed
whatever the shaper's within-lookup chaining. A repeat-detection
stage first marks any letter that already occurred earlier in the
run (context rules looking back up to 11 guesses); repeats pass
the state through unchanged. Win and lose states absorb further
guesses. A final pass turns the last marker, at end of text or
when a boundary follows it, into the board artwork for that
state: gallows,
figure parts, blanks and revealed letters as shared placed glyphs
with COLR colours. 825 reachable states, each with its own
transition lookup -- that table is the price of remembering the
game.

Limits: nine built-in words only (the seed chooses; the list is in
this builder, so no peeking if you want a fair game), six wrong
guesses lose, and a game glued to a letter or digit stays plain
(a boundary or the start/end of the text is fine). Twelve
guesses are guaranteed by the pass count, which is more than a game can use (at most five distinct
right letters plus five wrong before the verdict); in shapers
that chain within a lookup, browsers included, longer runs keep
playing, but a letter repeated after more than 11 other guesses
counts again. The board extends left over your guesses and rises well
above the cap height: use a generous line-height (about 2.35), and
with only a guess or two typed the board can overlap the text
before the game.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             rect_glyph, frame_glyph, set_colr, rename)

WORDS = {1: "apple", 2: "banana", 3: "coffee", 4: "letter",
         5: "pepper", 6: "puppy", 7: "sunny", 8: "berry",
         9: "balloon"}
CAP = 12                    # max guesses per game
MAX_WRONG = 6               # head, body, arm, arm, leg, leg

SLATE = (0x5B, 0x6B, 0x82, 0xFF)     # blanks
RED = (0xD9, 0x2B, 0x2B, 0xFF)       # figure, lose verdict
INK = (0x1B, 0x1B, 0x2F, 0xFF)       # gallows, revealed letters
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)     # win verdict
FRAME = (0xC3, 0xCC, 0xDA, 0xFF)     # board border
PALE = (0xEE, 0xF2, 0xF7, 0xFF)      # board background
PALETTE = [SLATE, RED, INK, GREEN, FRAME, PALE]

BOARD_Y = 820               # board bottom above the baseline
BOARD_H = 1400
SLOT = 360                  # word slot width
WORD_X = 760                # word zone starts here (board-local)


def board_w(word_len):
    return WORD_X + word_len * SLOT + 30


# ---------------------------------------------------------------- state
# State = (seed, mask, wrong); mask is a tuple of bools per position,
# or None for the (merged) lose state. Win = mask all True.
def initial_state(seed):
    return (seed, (False,) * len(WORDS[seed]), 0)


def status(state):
    seed, mask, wrong = state
    if mask is None:
        return "lose"
    if all(mask):
        return "win"
    return "play"


def transition(state, letter):
    seed, mask, wrong = state
    if status(state) != "play":
        return state                    # terminal states absorb
    word = WORDS[seed]
    if letter in word:
        return (seed,
                tuple(m or word[i] == letter
                      for i, m in enumerate(mask)),
                wrong)
    wrong += 1
    if wrong >= MAX_WRONG:
        return (seed, None, MAX_WRONG)
    return (seed, mask, wrong)


def all_states():
    seen, order = set(), []
    queue = [initial_state(s) for s in sorted(WORDS)]
    while queue:
        state = queue.pop(0)
        if state in seen:
            continue
        seen.add(state)
        order.append(state)
        for letter in "abcdefghijklmnopqrstuvwxyz":
            nxt = transition(state, letter)
            if nxt not in seen:
                queue.append(nxt)
    return order


def state_code(state):
    seed, mask, wrong = state
    bits = "x" * len(WORDS[seed]) if mask is None else \
        "".join("1" if m else "0" for m in mask)
    return f"s{seed}m{bits}w{wrong}"


# ---------------------------------------------------------------- artwork
def _poly(pen, pts):
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def _line(pen, p1, p2, width):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    n = math.hypot(dx, dy)
    px, py = -dy / n * width / 2, dx / n * width / 2
    _poly(pen, [(round(p1[0] + px), round(p1[1] + py)),
                (round(p2[0] + px), round(p2[1] + py)),
                (round(p2[0] - px), round(p2[1] - py)),
                (round(p1[0] - px), round(p1[1] - py))])


def _rect(pen, x0, y0, x1, y1):
    _poly(pen, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def structure_glyph(f):
    """Gallows frame, board-local coordinates."""
    pen = TTGlyphPen(None)
    _rect(pen, 40, 110, 700, 156)       # base
    _rect(pen, 130, 110, 180, 1210)     # post
    _rect(pen, 130, 1162, 562, 1210)    # beam
    _line(pen, (180, 952), (402, 1162), 40)   # brace
    _rect(pen, 506, 1028, 534, 1162)    # rope
    return add_glyph(f, "hmGallows", pen.glyph(), 0)


def part_glyphs(f):
    """Figure parts in wrong-guess order, board-local."""
    parts = []
    pen = TTGlyphPen(None)              # 1 head: ring
    for r, rev in ((118, False), (78, True)):
        pts = [(520 + round(r * math.sin(2 * math.pi * i / 40)),
                922 + round(r * math.cos(2 * math.pi * i / 40)))
               for i in range(40)]
        _poly(pen, pts[::-1] if rev else pts)
    parts.append(add_glyph(f, "hmPart1", pen.glyph(), 0))
    pen = TTGlyphPen(None)              # 2 body
    _rect(pen, 500, 482, 540, 818)
    parts.append(add_glyph(f, "hmPart2", pen.glyph(), 0))
    for i, (p1, p2) in enumerate([      # 3-4 arms, 5-6 legs
            ((520, 758), (378, 594)), ((520, 758), (662, 594)),
            ((520, 502), (392, 258)), ((520, 502), (648, 258))], 3):
        pen = TTGlyphPen(None)
        _line(pen, p1, p2, 42)
        parts.append(add_glyph(f, f"hmPart{i}", pen.glyph(), 0))
    return parts


def scaled_letter(f, ch, scale, suffix):
    """Uppercase letter outline scaled, origin at its left bearing."""
    glyphset = f.getGlyphSet()
    g = glyph_for(f, ch)
    rec = DecomposingRecordingPen(glyphset)
    glyphset[g].draw(rec)
    pen = TTGlyphPen(None)
    rec.replay(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    name = f"hmLetter{ch}{suffix}"
    add_glyph(f, name, pen.glyph(), 0)
    return name, f["hmtx"][g][0] * scale


def fix_lsbs(f, original_order):
    glyf = f["glyf"]
    for name in f.getGlyphOrder():
        if name in original_order:
            continue
        g = glyf[name]
        g.recalcBounds(glyf)
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def build_hangman(base_path, out_path, family):
    f = load(base_path)
    original_order = set(f.getGlyphOrder())
    adv = lambda g: f["hmtx"][g][0]
    states = all_states()
    state_index = {s: i for i, s in enumerate(states)}

    # ---- shared artwork (board-local), then placed copies cached
    gallows = structure_glyph(f)
    parts = part_glyphs(f)
    blank = rect_glyph(f, "hmBlank", -122, 0, 122, 32, 0)
    letters = {}                        # ch -> (glyph, scaled adv)
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        letters[ch] = scaled_letter(f, ch, 0.42, "")
    verdict_letters = {}
    for ch in "WINLOSE":
        verdict_letters[ch] = scaled_letter(f, ch, 0.48, "V")
    frames, bgs = {}, {}
    for wl in sorted({len(w) for w in WORDS.values()}):
        frames[wl] = frame_glyph(f, f"hmFrame{wl}", 0, 0,
                                 board_w(wl), BOARD_H, 8, 0)
        bgs[wl] = rect_glyph(f, f"hmBg{wl}", 0, 0,
                             board_w(wl), BOARD_H, 0)

    placed_cache = {}

    def placed(src, dx, dy):
        key = (src, dx, dy)
        if key not in placed_cache:
            name = f"{src}.at{dx}_{dy}".replace("-", "m")
            placed_cache[key] = composite(f, name, [(src, dx, dy)], 0)
        return placed_cache[key]

    # ---- markers and boards, one per state
    layers = {}
    marker = {}
    board = {}
    for state in states:
        seed, mask, wrong = state
        word = WORDS[seed]
        wl = len(word)
        x0 = -60 - board_w(wl)          # board right edge left of marker
        code = state_code(state)
        pen = TTGlyphPen(None)          # empty state marker
        marker[state] = add_glyph(f, f"hmM{code}", pen.glyph(), 0)

        st = status(state)
        comps = [(placed(bgs[wl], x0, BOARD_Y), 5),
                 (placed(frames[wl], x0, BOARD_Y), 4),
                 (placed(gallows, x0, BOARD_Y), 2)]
        for i in range(wrong):
            comps.append((placed(parts[i], x0, BOARD_Y), 1))
        letter_colour = 3 if st == "win" else 1 if st == "lose" else 2
        for i, ch in enumerate(word):
            cx = x0 + WORD_X + i * SLOT + SLOT // 2
            comps.append((placed(blank, cx, BOARD_Y + 268), 0))
            if st == "lose" or mask[i]:
                lg, ladv = letters[ch.upper()]
                comps.append((placed(lg, round(cx - ladv / 2),
                                     BOARD_Y + 348), letter_colour))
        if st in ("win", "lose"):
            text = "WIN" if st == "win" else "LOSE"
            widths = [verdict_letters[c][1] for c in text]
            total = sum(widths) + 34 * (len(text) - 1)
            vx = x0 + WORD_X + (wl * SLOT - total) / 2
            for c, w in zip(text, widths):
                comps.append((placed(verdict_letters[c][0], round(vx),
                                     BOARD_Y + 1010),
                              3 if st == "win" else 1))
                vx += w + 34
        name = f"hmB{code}"
        composite(f, name, [(g, 0, 0) for g, _ in comps], 0)
        layers[name] = comps
        board[state] = name

    # ---- guess letter twins
    guess_chars = [chr(c) for c in range(ord("a"), ord("z") + 1)] + \
                  [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    for ch in guess_chars:
        g = glyph_for(f, ch)
        composite(f, f"{g}.hmDone", [(g, 0, 0)], adv(g))
        composite(f, f"{g}.hmRep", [(g, 0, 0)], adv(g))

    # ---- feature file
    boundary = [glyph_for(f, c)
                for c in " \u00a0.,!?;:)]}\"-–/”’([{\u201c\u2018"]
    boundary = [b for b in boundary if b]
    plain = [glyph_for(f, c) for c in guess_chars]
    rep = [g + ".hmRep" for g in plain]
    fea = "@hmBnd = [" + " ".join(boundary) + "];\n"
    alnum = [glyph_for(f, c) for c in
             "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
             "0123456789áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽäöüßàâçèêëîïôùûÿñøåæœãÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ"]
    fea += "@hmAlnum = [" + " ".join(alnum) + "];\n"
    fea += "@hmMarkers = [" + " ".join(marker[st] for st in states) + "];\n"
    fea += "@hmDone = [" + " ".join(g + ".hmDone" for g in plain) + "];\n"
    fea += "@hmGuessAny = [" + " ".join(plain + rep) + "];\n"
    fea += "@hmSeed = [" + " ".join(glyph_for(f, str(s))
                                    for s in sorted(WORDS)) + "];\n"
    fea += "@hmAfter = [@hmGuessAny @hmBnd];\n"
    for c in "abcdefghijklmnopqrstuvwxyz":
        lo, up = glyph_for(f, c), glyph_for(f, c.upper())
        fea += f"@hmIs{c} = [{lo} {up} {lo}.hmRep {up}.hmRep];\n"
        fea += f"@hmCase{c} = [{lo} {up}];\n"
        fea += (f"lookup ToRep{c} {{\n"
                f"  sub {lo} by {lo}.hmRep;\n"
                f"  sub {up} by {up}.hmRep;\n}} ToRep{c};\n")
    fea += "lookup SeedSub {\n" + "".join(
        f"  sub {glyph_for(f, str(s))} by {glyph_for(f, str(s))} "
        f"{marker[initial_state(s)]};\n" for s in sorted(WORDS)) \
        + "} SeedSub;\n"
    for state in states:
        i = state_index[state]
        fea += f"lookup Trans{i} {{\n"
        for ch in guess_chars:
            g = glyph_for(f, ch)
            nxt = marker[transition(state, ch.lower())]
            fea += f"  sub {g} by {g}.hmDone {nxt};\n"
        for ch in guess_chars:
            g = glyph_for(f, ch)
            fea += f"  sub {g}.hmRep by {g}.hmRep {marker[state]};\n"
        fea += f"}} Trans{i};\n"

    fea += "feature calt {\n"
    # repeat detection: a letter already seen earlier in the run
    for d in range(1, CAP):
        fea += f"  lookup Rep{d} {{\n"
        for c in "abcdefghijklmnopqrstuvwxyz":
            between = " ".join(["@hmGuessAny"] * (d - 1))
            ctx = f"@hmIs{c} {between} " if between else f"@hmIs{c} "
            fea += f"    sub {ctx}@hmCase{c}' lookup ToRep{c};\n"
        fea += f"  }} Rep{d};\n"
    digits = [glyph_for(f, str(d)) for d in range(10)]
    fea += "@hmDigit = [" + " ".join(digits) + "];\n"
    dec = [glyph_for(f, c) for c in ".,"]
    fea += "@hmDec = [" + " ".join(dec) + "];\n"
    fea += ("  lookup Seed {\n"
            # 3.9etaoin is a number, not two games
            "    ignore sub @hmSeed' @hmDec [@hmDigit @hmGuessAny];\n"
            "    ignore sub @hmDigit @hmDec @hmSeed' @hmAfter;\n"
            "    ignore sub @hmDigit @hmDec @hmSeed';\n"
            "    sub @hmBnd @hmSeed' lookup SeedSub @hmAfter;\n"
            # start of text, and seed alone at end of text
            "    ignore sub @hmAlnum @hmSeed' @hmAfter;\n"
            "    sub @hmSeed' lookup SeedSub @hmAfter;\n"
            "    ignore sub @hmAlnum @hmSeed';\n"
            "    ignore sub @hmSeed' @hmAlnum;\n"
            "    sub @hmSeed' lookup SeedSub;\n"
            "  } Seed;\n")
    # execution passes, chunked: one lookup with every state
    # overflows GSUB
    for p in range(CAP):
        for c in range(0, len(states), 400):
            fea += f"  lookup Pass{p}_{c // 400} {{\n"
            for state in states[c:c + 400]:
                fea += (f"    sub {marker[state]} @hmGuessAny' "
                        f"lookup Trans{state_index[state]};\n")
            fea += f"  }} Pass{p}_{c // 400};\n"
    for c in range(0, len(states), 400):
        fea += f"  lookup Finalize{c // 400} {{\n"
        for state in states[c:c + 400]:
            fea += f"    sub {marker[state]}' @hmBnd by {board[state]};\n"
        # board also at end of text: marker not followed by a guess,
        # a boundary (handled above) or a glued letter/digit
        fea += ("    ignore sub @hmMarkers' "
                "[@hmGuessAny @hmDone @hmBnd @hmAlnum];\n")
        for state in states[c:c + 400]:
            fea += f"    sub {marker[state]}' by {board[state]};\n"
        fea += f"  }} Finalize{c // 400};\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_component_flags(f)
    fix_lsbs(f, original_order)
    rename(f, family)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent,
                                BOARD_Y + BOARD_H + 40)
    f.save(out_path)
    print(out_path, len(states), "states,",
          len(f.getGlyphOrder()), "glyphs")
    return out_path


LINES = [
    " 9etaoin ",
    " 5etaoin ",
    " 1aple ",
    " 2cdefgh ",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Hangman")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Hangman.ttf"))
    ap.add_argument("--family", default="SmartOT Hangman")
    args = ap.parse_args()
    print(build_hangman(args.base, args.out, args.family))
