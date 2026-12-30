#!/usr/bin/env python3
"""SmartOT Mastermind: crack the colour code inside the font.

Type a seed digit 1-6 and an empty code row appears above it.
Then type guesses as four colour letters -- R G B Y O P (red,
green, blue, yellow, orange, pink), back to back with no spaces:
"3RGBY" shows the row filling above every letter and, on the
fourth, the scoring pegs at the right of the row: a black peg
for every colour in the right place, a white peg for every
colour that is in the code but in the wrong place. Keep guessing
four letters at a time; crack it and WIN appears above the row,
further colour letters trail off pale, and a new seed digit
starts a new game. Backspace is undo. The typed text stays
untouched and copyable; calt only.

Mechanism: the seed digit and every guess letter carry a state
variant with the row artwork attached (positioned COLR layers:
slot rings, colour dots, peg patterns). Propagation passes
rewrite each letter from its predecessor's state -- seed plus
the guess so far -- so peg scoring is a genuine table lookup
over every secret and every guess, asserted in the builder
against an independent scorer over all combinations.

Honest limits: six built-in secret codes (one per seed digit),
four pegs, six colours, repeats allowed. Guesses must be typed
back to back without spaces; colour letters without a seed
digit before them stay plain (and render lowercase). Each frame is wider than a
letter, so rows take a wide advance and long games wrap.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import itertools
import math
import random
from collections import Counter

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (INK, RED, add_glyph, composite, glyph_for,
                             load, rename, set_colr)

COLOURS = "RGBYOP"
SECRETS = ["GYRP", "BOPY", "RRGB", "YOPB", "PGRY", "OBGR"]
ADV = 1250
FLOOR_Y = 700
SLOT_X = [70 + i * 260 for i in range(4)]
PASSES = 24
# palette: 0 R, 1 G, 2 B, 3 Y, 4 O, 5 P, 6 ring grey, 7 black peg,
#          8 white peg, 9 ink, 10 pale flag
PALETTE = [RED, (0x2F, 0xA8, 0x4F, 0xFF), (0x00, 0x57, 0xB8, 0xFF),
           (0xF2, 0xC2, 0x00, 0xFF), (0xF0, 0x7D, 0x18, 0xFF),
           (0xE8, 0x5A, 0x9C, 0xFF), (0xC9, 0xC9, 0xD4, 0xFF),
           (0x1B, 0x1B, 0x2F, 0xFF), (0xFF, 0xFF, 0xFF, 0xFF),
           INK, (0xC9, 0xC9, 0xD4, 0xFF)]


def score(secret, guess):
    black = sum(a == b for a, b in zip(secret, guess))
    rest_s = Counter(a for a, b in zip(secret, guess) if a != b)
    rest_g = Counter(b for a, b in zip(secret, guess) if a != b)
    white = sum((rest_s & rest_g).values())
    return black, white


def simulate(seed, guesses):
    """Independent scorer (different formulation) for assertions."""
    secret = SECRETS[seed - 1]
    out = []
    for guess in guesses:
        black = sum(1 for i in range(4) if secret[i] == guess[i])
        total = sum(min(secret.count(c), guess.count(c)) for c in COLOURS)
        out.append((black, total - black))
    return out


def assert_game():
    n = 0
    for seed in range(1, 7):
        for guess in itertools.product(COLOURS, repeat=4):
            guess = "".join(guess)
            assert score(SECRETS[seed - 1], guess) == \
                simulate(seed, [guess])[0], (seed, guess)
            n += 1
    print("asserted scores:", n)


def rect(pen, x0, y0, x1, y1):
    pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
    pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()


def circle(pen, cx, cy, r):
    pts = [(cx + r * math.cos(2 * math.pi * k / 24),
            cy + r * math.sin(2 * math.pi * k / 24)) for k in range(24)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def merged_glyph(f, name, draw):
    pen = TTGlyphPen(None)
    draw(pen)
    glyph = pen.glyph()
    glyph.recalcBounds(f["glyf"])
    return add_glyph(f, name, glyph, 0, lsb=glyph.xMin)


def build_font(base_path, out_path, family):
    assert_game()
    f = load(base_path)
    layers = {}
    glyphset = f.getGlyphSet()

    def text_glyph(name, text, scale=0.30):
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

    win_w = text_glyph("mmWin", "WIN!")
    code_w = text_glyph("mmCode", "CODE ?")

    # artwork, all baked at frame coordinates (COLR layers are
    # drawn at the origin; offsets must live in the layer glyph)
    def draw_rings(pen):
        for x in SLOT_X:
            # ring: outer circle + inner counter (reversed)
            circle(pen, x + 120, FLOOR_Y + 120, 120)
            pts = [(x + 120 + 100 * math.cos(-2 * math.pi * k / 24),
                    FLOOR_Y + 120 + 100 * math.sin(-2 * math.pi * k / 24))
                   for k in range(24)]
            pen.moveTo(pts[0])
            for p in pts[1:]:
                pen.lineTo(p)
            pen.closePath()
        for i in range(4):      # peg holes, 2x2 at right
            cx, cy = 1080 + (i % 2) * 100, FLOOR_Y + 52 + (i // 2) * 86
            circle(pen, cx, cy, 46)
            pts = [(cx + 34 * math.cos(-2 * math.pi * k / 20),
                    cy + 34 * math.sin(-2 * math.pi * k / 20))
                   for k in range(20)]
            pen.moveTo(pts[0])
            for p in pts[1:]:
                pen.lineTo(p)
            pen.closePath()
    merged_glyph(f, "mmRings", draw_rings)
    dot = {}
    for i, x in enumerate(SLOT_X):
        name = f"mmDot{i}"
        merged_glyph(f, name,
                     lambda pen, x=x: circle(pen, x + 120, FLOOR_Y + 120, 104))
        dot[i] = name
    peg_pos = [(1080 + (i % 2) * 100, FLOOR_Y + 52 + (i // 2) * 86)
               for i in range(4)]
    black_pegs, white_pegs = {}, {}
    for b in range(5):
        name = f"mmPegB{b}"
        merged_glyph(f, name, lambda pen, b=b: [
            circle(pen, peg_pos[i][0], peg_pos[i][1], 40)
            for i in range(b)])
        black_pegs[b] = name
    for w in range(5):
        for b in range(5 - w):
            name = f"mmPegW{b}_{w}"
            merged_glyph(f, name, lambda pen, b=b, w=w: [
                circle(pen, peg_pos[b + i][0], peg_pos[b + i][1], 40)
                for i in range(w)])
            white_pegs[(b, w)] = name

    _wrap = {}

    def wrap(src, dx, dy):
        key = (src, dx, dy)
        if key not in _wrap:
            name = f"{src}.at{dx}_{dy}".replace("-", "m")
            composite(f, name, [(src, dx, dy)], 0)
            _wrap[key] = name
        return _wrap[key]

    def letter_part(ch, colour_idx):
        g = glyph_for(f, ch)
        dx = (ADV - f["hmtx"][g][0]) // 2
        return (wrap(g, dx, 0), colour_idx)

    def make_variant(name, parts):
        composite(f, name, [(n, 0, 0) for n, _ in parts], ADV)
        layers[name] = parts
        return name

    seed_variant = {}
    for seed in range(1, 7):
        parts = [letter_part(str(seed), 9), ("mmRings", 6),
                 (wrap("mmCode", (ADV - code_w) // 2, FLOOR_Y + 330), 9)]
        seed_variant[seed] = make_variant(f"mmSeed{seed}", parts)

    # state variants: (seed, partial-or-complete guess)
    state_variant = {}
    for seed in range(1, 7):
        secret = SECRETS[seed - 1]
        for length in (1, 2, 3, 4):
            for guess in itertools.product(COLOURS, repeat=length):
                guess = "".join(guess)
                # letter+rings merged into one layer (COLR v0
                # 65535 total-layer ceiling)
                lr = f"mmLetterRings{guess[-1]}"
                if lr not in f["glyf"]:
                    g = glyph_for(f, guess[-1])
                    dx = (ADV - f["hmtx"][g][0]) // 2
                    composite(f, lr, [(g, dx, 0), ("mmRings", 0, 0)], 0)
                parts = [(lr, COLOURS.index(guess[-1]))]
                for i, c in enumerate(guess):
                    parts.append((dot[i], COLOURS.index(c)))
                if length == 4:
                    black, white = score(secret, guess)
                    if black:
                        parts.append((black_pegs[black], 7))
                    if white:
                        parts.append((white_pegs[(black, white)], 8))
                    if black == 4:
                        parts.append((wrap("mmWin", (ADV - win_w) // 2,
                                           FLOOR_Y + 330), 1))
                state_variant[(seed, guess)] = make_variant(
                    f"mmS{seed}_{guess}", parts)

    pend, pend2, flag = {}, {}, {}
    for c in COLOURS:
        g = glyph_for(f, c)
        dx = (ADV - f["hmtx"][g][0]) // 2
        composite(f, f"{g}.pend", [(g, dx, 0)], ADV)
        composite(f, f"{g}.pend2", [(g, dx, 0)], ADV)
        pend[c], pend2[c] = f"{g}.pend", f"{g}.pend2"
        name = f"{g}.mmFlag"
        composite(f, name, [(wrap(g, dx, 0), 0, 0)], ADV)
        layers[name] = [(wrap(g, dx, 0), 10)]
        flag[c] = name

    def next_state(seed, guess, letter):
        """Variant after typing letter following state (seed, guess);
        guess '' means just seeded, length 4 means guess complete."""
        if len(guess) == 4:
            if score(SECRETS[seed - 1], guess)[0] == 4:
                return flag[letter]
            return state_variant[(seed, letter)]
        return state_variant[(seed, guess + letter)]

    fea = ""
    fea += "@pend = [" + " ".join(pend[c] for c in COLOURS) + "];\n"
    fea += "@pend2 = [" + " ".join(pend2[c] for c in COLOURS) + "];\n"
    fea += "@flagged = [" + " ".join(flag[c] for c in COLOURS) + "];\n"
    fea += "@seed = [" + " ".join(seed_variant[s] for s in range(1, 7)) + "];\n"
    partial = [(seed, guess) for (seed, guess) in state_variant
               if len(guess) < 4]
    complete = {}
    for seed in range(1, 7):
        names = [state_variant[(seed, "".join(g))]
                 for g in itertools.product(COLOURS, repeat=4)
                 if "".join(g) != SECRETS[seed - 1]]
        complete[seed] = names
        fea += f"@complete{seed} = [" + " ".join(names) + "];\n"
        fea += (f"@win{seed} = ["
                f"{state_variant[(seed, SECRETS[seed - 1])]}];\n")
    fea += "@state = [" + " ".join(
        [seed_variant[s] for s in range(1, 7)]
        + list(state_variant.values())) + "];\n"
    # nested transition lookups
    for seed in range(1, 7):
        fea += f"lookup FromSeed{seed} {{\n"
        for c in COLOURS:
            fea += f"  sub {pend2[c]} by {state_variant[(seed, c)]};\n"
        fea += f"}} FromSeed{seed};\n"
        fea += f"lookup FromComplete{seed} {{\n"
        for c in COLOURS:
            fea += f"  sub {pend2[c]} by {next_state(seed, 'XXXX', c)};\n"
        fea += f"}} FromComplete{seed};\n"
    for idx, (seed, guess) in enumerate(partial):
        fea += f"lookup Exec{idx} {{\n"
        for c in COLOURS:
            fea += f"  sub {pend2[c]} by {next_state(seed, guess, c)};\n"
        fea += f"}} Exec{idx};\n"
    fea += ("lookup ToPend2 {\n"
            + "".join(f"  sub {pend[c]} by {pend2[c]};\n" for c in COLOURS)
            + "} ToPend2;\n")
    fea += ("lookup ToFlag {\n"
            + "".join(f"  sub {pend2[c]} by {flag[c]};\n" for c in COLOURS)
            + "} ToFlag;\n")
    # unpend restores lowercase: colour letters typed without a
    # seed are ordinary text again (uppercase input also lowercases,
    # a stated limit)
    fea += ("lookup Unpend {\n"
            + "".join(f"  sub {pend[c]} by {glyph_for(f, c.lower())};\n"
                      for c in COLOURS)
            + "} Unpend;\n")
    fea += "feature calt {\n"
    fea += "  lookup Seed {\n"
    for seed in range(1, 7):
        fea += f"    sub {glyph_for(f, str(seed))} by {seed_variant[seed]};\n"
    fea += "  } Seed;\n"
    fea += "  lookup Pend {\n"
    for c in COLOURS:
        fea += f"    sub {glyph_for(f, c)} by {pend[c]};\n"
        fea += f"    sub {glyph_for(f, c.lower())} by {pend[c]};\n"
    fea += "  } Pend;\n"
    for i in range(PASSES):
        fea += (f"  lookup MarkCont{i} {{\n"
                "    sub @state @pend' lookup ToPend2;\n"
                "    sub @pend2 @pend' lookup ToPend2;\n"
                "    sub @flagged @pend' lookup ToPend2;\n"
                f"  }} MarkCont{i};\n")
    fea += "  lookup UnpendAll {\n    sub @pend' lookup Unpend;\n  } UnpendAll;\n"
    for i in range(PASSES):
        for c0 in range(0, len(partial), 400):
            fea += f"  lookup ExecProp{i}_{c0 // 400} {{\n"
            for idx, (seed, guess) in enumerate(partial[c0:c0 + 400],
                                                start=c0):
                fea += (f"    sub {state_variant[(seed, guess)]} "
                        f"@pend2' lookup Exec{idx};\n")
            fea += f"  }} ExecProp{i}_{c0 // 400};\n"
        fea += f"  lookup ExecSeed{i} {{\n"
        for seed in range(1, 7):
            fea += (f"    sub {seed_variant[seed]} @pend2' "
                    f"lookup FromSeed{seed};\n")
            fea += (f"    sub @complete{seed} @pend2' "
                    f"lookup FromComplete{seed};\n")
            fea += f"    sub @win{seed} @pend2' lookup ToFlag;\n"
        fea += "    sub @flagged @pend2' lookup ToFlag;\n"
        fea += f"  }} ExecSeed{i};\n"
    fea += "  lookup FlagRest {\n    sub @pend2' lookup ToFlag;\n  } FlagRest;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "states:", len(state_variant),
          "glyphs:", len(f.getGlyphOrder()))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Mastermind")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Mastermind.ttf"))
    ap.add_argument("--family", default="SmartOT Mastermind")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
