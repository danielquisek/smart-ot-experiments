#!/usr/bin/env python3
"""SmartOT Brainfuck: a tiny Brainfuck interpreter inside the font.

Type a program and a space: "++++.>++. " prints 42, each output
digit appearing in purple above its '.' command. The tape has
2 cells holding digits 0-9 (wrapping), the pointer starts on the
left cell, and the commands are + - > < . (no loops, no input:
[ ] , are not part of the subset and act as separators). The text
layer is untouched; calt only.

Mechanism (a genuine finite-state interpreter, not a program
table): the machine state -- pointer, both cells, and a has-run
flag, 2 x 10 x 10 x 2 = 400 states -- rides on the glyph of the
last executed command as a variant (plus.bf<state> etc., 2000
composites; '.' variants carry their output digit above, COLR
purple, composite as mono fallback). Staging: Protect swaps a
command preceded by a command for a .prot twin and one glued to a
letter/digit for a .blocked twin (so "3+4" and "a++." stay plain).
Validation then runs right-to-left: ValSeed marks a command
followed by a boundary, ValProp passes mark each command whose
right neighbour is marked, so only a complete program ending at a
boundary is marked .v0 (first command) / .v1 (rest) -- a program
with a stray letter in it never annotates. Execution runs
left-to-right: ExecSeed executes the .v0 command from the initial
state, ExecProp passes apply one transition per pass, each pass
holding one contextual rule per state whose nested lookup maps
the next command to its post-state variant. The has-run flag
keeps a program of only dots (an ellipsis!) silent: '.' prints
only after a + - > < has run. The builder asserts every
transition against an independent tape simulation.

Honest limits: 2 cells, values wrap 9+1=0 and 0-1=9, the pointer
clamps at both ends instead of running off the tape, no loops or
input, programs cap at 32 commands (longer ones stay plain), a
following space/punctuation is needed to fire, and a leading '.'
before any other command prints nothing. Size cost: 2000 state
variants and ~31 x 400 transition rules, yet the class-based
chaining contexts compress well. Size: 323 KB TTF / 88 KB WOFF2
(base 336 KB).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             set_colr, rename)

CMDS = "+-<>."
CAP = 32                # max program length in commands
SMALL = 0.5             # output digit scale
ANN_Y = 780             # output digit baseline (UPM 1000)
BOUNDARY = " !?;:)]}%\"\u201d\u2019'/\\|#@$*_~^=&"
PALETTE = [(0x6D, 0x28, 0xD9, 0xFF)]   # 0 = output digit purple


def trans(state, cmd):
    """State = has_run*200 + ptr*100 + cell0*10 + cell1."""
    has, rest = divmod(state, 200)
    ptr, rest = divmod(rest, 100)
    cells = [rest // 10, rest % 10]
    if cmd == "+":
        cells[ptr] = (cells[ptr] + 1) % 10
    elif cmd == "-":
        cells[ptr] = (cells[ptr] - 1) % 10
    elif cmd == ">":
        ptr = min(1, ptr + 1)
    elif cmd == "<":
        ptr = max(0, ptr - 1)
    if cmd != ".":
        has = 1
    return has * 200 + ptr * 100 + cells[0] * 10 + cells[1]


def simulate(program):
    """Independent tape simulation -> output string (has-run rule)."""
    tape, ptr, has, out = [0, 0], 0, False, []
    for cmd in program:
        if cmd == "+":
            tape[ptr] = (tape[ptr] + 1) % 10
        elif cmd == "-":
            tape[ptr] = (tape[ptr] - 1) % 10
        elif cmd == ">":
            ptr = min(1, ptr + 1)
        elif cmd == "<":
            ptr = max(0, ptr - 1)
        elif cmd == "." and has:
            out.append(str(tape[ptr]))
        if cmd != ".":
            has = True
    return "".join(out)


def assert_transitions():
    # every state x command, decoded and re-simulated from scratch
    for state in range(400):
        has, rest = divmod(state, 200)
        ptr, rest = divmod(rest, 100)
        tape = [rest // 10, rest % 10]
        for cmd in CMDS:
            t, p, h = tape[:], ptr, bool(has)
            if cmd == "+":
                t[p] = (t[p] + 1) % 10
            elif cmd == "-":
                t[p] = (t[p] - 1) % 10
            elif cmd == ">":
                p = min(1, p + 1)
            elif cmd == "<":
                p = max(0, p - 1)
            if cmd != ".":
                h = True
            want = h * 200 + p * 100 + t[0] * 10 + t[1]
            assert trans(state, cmd) == want, (state, cmd)
    assert simulate("++++.>++.") == "42"
    assert simulate("++>+++.<.") == "32"


def build_font(base_path, out_path, family):
    assert_transitions()
    f = load(base_path)
    G = {c: glyph_for(f, c) for c in CMDS}
    for c in CMDS:
        g = G[c]
        for suf in ("prot", "blocked", "v0", "v1"):
            composite(f, f"{g}.{suf}", [(g, 0, 0)], f["hmtx"][g][0])
    # output digit layer glyphs, centred over the '.' advance
    dot_adv = f["hmtx"][G["."]][0]
    digit_layer = {}
    for d in range(10):
        dg = glyph_for(f, str(d))
        small = dg + ".small"
        pen = TTGlyphPen(f.getGlyphSet())
        f.getGlyphSet()[dg].draw(TransformPen(pen, (SMALL, 0, 0, SMALL, 0, 0)))
        add_glyph(f, small, pen.glyph(), int(f["hmtx"][dg][0] * SMALL))
        x = (dot_adv - int(f["hmtx"][dg][0] * SMALL)) // 2
        lname = f"{small}.at{x}_{ANN_Y}"
        composite(f, lname, [(small, x, ANN_Y)], 0)
        digit_layer[d] = lname
    # 2000 state variants; '.' prints its cell digit once has-run
    layers = {}
    for c in CMDS:
        g = G[c]
        for state in range(400):
            name = f"{g}.bf{state}"
            comps = [(g, 0, 0)]
            if c == "." and state >= 200:
                ptr, rest = divmod(state - 200, 100)
                digit = (rest // 10) if ptr == 0 else (rest % 10)
                comps.append((digit_layer[digit], 0, 0))
                layers[name] = [(g, 0xFFFF), (digit_layer[digit], 0)]
            composite(f, name, comps, f["hmtx"][g][0])
    # --- feature file ---
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    cmds = [G[c] for c in CMDS]
    fea = "@cmd = [" + " ".join(cmds) + "];\n"
    fea += "@cmdProt = [" + " ".join(g + ".prot" for g in cmds) + "];\n"
    fea += "@blocked = [" + " ".join(g + ".blocked" for g in cmds) + "];\n"
    fea += "@cmdV1 = [" + " ".join(g + ".v1" for g in cmds) + "];\n"
    fea += "@valid = [" + " ".join([g + ".v0" for g in cmds]
                                    + [g + ".v1" for g in cmds]) + "];\n"
    fea += "@glue = [" + " ".join(letters + digits) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    fea += "@boundary = [" + " ".join(b for b in boundary if b) + "];\n"
    for state in range(400):
        fea += (f"@st{state} = ["
                + " ".join(f"{G[c]}.bf{state}" for c in CMDS) + "];\n")
    for state in range(400):
        fea += f"lookup Exec{state} {{\n"
        for c in CMDS:
            fea += f"  sub {G[c]}.v1 by {G[c]}.bf{trans(state, c)};\n"
        fea += f"}} Exec{state};\n"
    fea += ("lookup ToV0 {\n"
            + "".join(f"  sub {G[c]} by {G[c]}.v0;\n" for c in CMDS)
            + "} ToV0;\n")
    fea += ("lookup ToV1 {\n"
            + "".join(f"  sub {G[c]}.prot by {G[c]}.v1;\n" for c in CMDS)
            + "} ToV1;\n")
    fea += "feature calt {\n  lookup Protect {\n"
    for c in CMDS:
        g = G[c]
        fea += f"    sub @cmd {g}' by {g}.prot;\n"
        fea += f"    sub @cmdProt {g}' by {g}.prot;\n"
        fea += f"    sub @glue {g}' by {g}.blocked;\n"
        fea += f"    sub @blocked {g}' by {g}.blocked;\n"
    fea += "  } Protect;\n"
    fea += ("  lookup ValSeed {\n"
            "    sub @cmd' lookup ToV0 @boundary;\n"
            "    sub @cmdProt' lookup ToV1 @boundary;\n"
            "  } ValSeed;\n")
    for i in range(CAP - 1):
        fea += (f"  lookup ValProp{i} {{\n"
                "    sub @cmd' lookup ToV0 @valid;\n"
                "    sub @cmdProt' lookup ToV1 @valid;\n"
                f"  }} ValProp{i};\n")
    fea += "  lookup ExecSeed {\n"
    for c in CMDS:
        fea += f"    sub {G[c]}.v0' by {G[c]}.bf{trans(0, c)};\n"
    fea += "  } ExecSeed;\n"
    for i in range(CAP - 1):
        fea += f"  lookup ExecProp{i} {{\n"
        for state in range(400):
            fea += f"    sub @st{state} @cmdV1' lookup Exec{state};\n"
        fea += f"  }} ExecProp{i};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "states: 400, cap:", CAP)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Brainfuck")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Brainfuck.ttf"))
    ap.add_argument("--family", default="SmartOT Brainfuck")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family))
