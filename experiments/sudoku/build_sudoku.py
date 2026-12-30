#!/usr/bin/env python3
"""SmartOT Sudoku: duplicate digits in a typed row flag red (calt + COLR).

Type a 9-digit row preceded by a space (rows separated by spaces),
e.g. " 530070000 600195000 ", and each digit sits in a grid cell --
thicker borders every three cells, as in a Sudoku box. Givens are ink,
0 (empty) is pale, and any digit 1-9 that appears more than once in
the row turns red on a pink cell. The text underneath is untouched.

Limits: rows only. A font cannot see across lines, so columns and
3x3 boxes are not checked -- a column duplicate stays ink. The row
must be exactly 9 digits with a space (or , ; / |) before and after
it; longer or shorter digit runs do nothing, and a row at the very
start of a text needs a leading space. Repeated 0s are empty cells,
never flagged. Nothing checks that a puzzle is solvable or valid.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

FRAME = (0x8A, 0x97, 0xAD, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)
PALE = (0xC3, 0xC9, 0xD6, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
CELL = 640                # uniform cell advance (digits centred in it)
Y0, Y1 = -150, 870        # cell bottom / top


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def rects_glyph(f, name, rects):
    pen = TTGlyphPen(None)
    for x0, y0, x1, y1 in rects:
        pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
        pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)

def fix_lsbs(f):
    """COLR layer glyphs are positioned by their lsb; it must equal xMin
    or renderers (FreeType) shift the layer left by xMin."""
    for name in list(f.getGlyphOrder()):
        if "." not in name:
            continue
        g = f["glyf"][name]
        g.recalcBounds(f["glyf"])
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def build_sudoku(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    digits = [glyph_for(f, str(d)) for d in range(10)]

    # cell twins per digit and position (border weight depends on pos)
    cell, red = {}, {}
    for d in range(10):
        g = digits[d]
        dx = (CELL - f["hmtx"][g][0]) // 2
        baked = composite(f, f"{g}.sudokuC", [(g, dx, 0)], 0)
        for pos in range(9):
            lw = 38 if pos % 3 == 0 else 14
            rw = 38 if pos == 8 else 14
            frame = rects_glyph(f, f"sudoku.frame{pos}", [
                (0, Y0, lw, Y1), (CELL - rw, Y0, CELL, Y1),
                (0, Y1 - 14, CELL, Y1), (0, Y0, CELL, Y0 + 14)]) \
                if d == 0 else f"sudoku.frame{pos}"
            name = f"{g}.cell{pos}"
            composite(f, name, [(frame, 0, 0), (baked, 0, 0)], CELL)
            layers[name] = [(frame, 0), (baked, 2 if d == 0 else 1)]
            cell[(d, pos)] = name
            if d:
                fill = rects_glyph(f, f"sudoku.fill{pos}", [(0, Y0, CELL, Y1)]) \
                    if d == 1 else f"sudoku.fill{pos}"
                rname = f"{g}.dup{pos}"
                composite(f, rname, [(fill, 0, 0), (frame, 0, 0), (baked, 0, 0)], CELL)
                layers[rname] = [(fill, 4), (frame, 3), (baked, 3)]
                red[(d, pos)] = rname

    boundary = " ".join(g for g in (glyph_for(f, c) for c in " ,;/|") if g)
    all_cells = " ".join(sorted(set(cell.values()) | set(red.values())))
    run_class = " ".join(digits + sorted(set(cell.values())))
    fea = f"@bound = [{boundary}];\n@run = [{run_class}];\n@cells = [{all_cells}];\n"
    for d in range(1, 10):
        same = " ".join([cell[(d, p)] for p in range(9)]
                        + [red[(d, p)] for p in range(9)])
        fea += f"@same{d} = [{same}];\n"

    # stage 1: exactly-9 digit run between boundaries -> cells.
    # Context counts anchor the position; @run covers digits already
    # substituted earlier in the same lookup pass.
    fea += "feature calt {\n  lookup SudokuCells {\n"
    for pos in range(9):
        for d in range(10):
            left = " ".join(["@bound"] + ["@run"] * pos)
            right = " ".join(["@run"] * (8 - pos) + ["@bound"])
            fea += f"    sub {left} {digits[d]}' {right} by {cell[(d, pos)]};\n"
    fea += "  } SudokuCells;\n"
    # stage 2: duplicate digit pairs within the row -> red.
    # One rule per (digit, position pair, which end is marked); the
    # boundary anchors plus exact cell counts pin both positions.
    fea += "  lookup SudokuDup {\n"
    for d in range(1, 10):
        for i in range(9):
            for j in range(i + 1, 9):
                before = " ".join(["@bound"] + ["@cells"] * i)
                between = " ".join(["@cells"] * (j - i - 1))
                after = " ".join(["@cells"] * (8 - j) + ["@bound"])
                mid = f" {between}" if between else ""
                fea += (f"    sub {before} {cell[(d, i)]}'{mid} @same{d} {after}"
                        f" by {red[(d, i)]};\n")
                fea += (f"    sub {before} @same{d}{mid} {cell[(d, j)]}' {after}"
                        f" by {red[(d, j)]};\n")
    fea += "  } SudokuDup;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [FRAME, INK, PALE, RED, PINK])
    fix_component_flags(f)
    fix_lsbs(f)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [" 530070000 600195000 ", " 112233445 123456789 ",
           " 908070605 500050000 "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Sudoku")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Sudoku.ttf"))
    ap.add_argument("--family", default="SmartOT Sudoku")
    args = ap.parse_args()
    print(build_sudoku(args.base, args.out, args.family))
