#!/usr/bin/env python3
"""SmartOT Periodic: type an element symbol, a mini periodic table
appears above it with that element's cell highlighted (calt + COLR).

32 common elements (symbol, name, atomic number, group 1-18, period
1-7) are pattern-matched by calt when the symbol stands alone and a
word boundary (space/punctuation) follows; the 18x7 grid, an orange
highlight on the element's cell and an "iron - 26" label are drawn
as composites over the symbol's first letter. Occupied main-table
positions are blue-grey, the empty slots of periods 1-3 near-white.
Text is untouched: copy/paste and search still see "Fe".

Limits: only the 32 symbols in ELEMENTS, exact case (Fe, not fe or
FE); a boundary must follow, so formulae (Fe2O3, H2O) and a symbol at
the very end of a text run do not trigger; single letters that are
also words (I, C, H...) trigger too. The grid is ~1.2 em wide and
rises ~1.45 em above the baseline, so it needs generous line spacing
and will overlap neighbours in tight settings. No f-block row:
lanthanides/actinides are not in the table.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, frame_glyph, set_colr, rename

# symbol: (name, atomic number, group, period)
ELEMENTS = {
    "H": ("hydrogen", 1, 1, 1), "He": ("helium", 2, 18, 1),
    "Li": ("lithium", 3, 1, 2), "Be": ("beryllium", 4, 2, 2),
    "B": ("boron", 5, 13, 2), "C": ("carbon", 6, 14, 2),
    "N": ("nitrogen", 7, 15, 2), "O": ("oxygen", 8, 16, 2),
    "F": ("fluorine", 9, 17, 2), "Ne": ("neon", 10, 18, 2),
    "Na": ("sodium", 11, 1, 3), "Mg": ("magnesium", 12, 2, 3),
    "Al": ("aluminium", 13, 13, 3), "Si": ("silicon", 14, 14, 3),
    "P": ("phosphorus", 15, 15, 3), "S": ("sulfur", 16, 16, 3),
    "Cl": ("chlorine", 17, 17, 3), "Ar": ("argon", 18, 18, 3),
    "K": ("potassium", 19, 1, 4), "Ca": ("calcium", 20, 2, 4),
    "Fe": ("iron", 26, 8, 4), "Cu": ("copper", 29, 11, 4),
    "Zn": ("zinc", 30, 12, 4), "Br": ("bromine", 35, 17, 4),
    "Ag": ("silver", 47, 11, 5), "Sn": ("tin", 50, 14, 5),
    "I": ("iodine", 53, 17, 5),
    "W": ("tungsten", 74, 6, 6), "Pt": ("platinum", 78, 10, 6),
    "Au": ("gold", 79, 11, 6), "Hg": ("mercury", 80, 12, 6),
    "Pb": ("lead", 82, 14, 6),
}

PALE = (0xED, 0xF0, 0xF5, 0xFF)      # empty table slots
CELL = (0xA9, 0xBE, 0xDC, 0xFF)      # occupied positions
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)    # highlighted element
INK = (0x1B, 0x1B, 0x2F, 0xFF)       # label
RED = (0xD9, 0x2B, 0x2B, 0xFF)       # highlight ring

PITCH, CELL_S = 68, 58               # grid cell pitch / size
GRID_W = 17 * PITCH + CELL_S         # 1214
GRID_H = 6 * PITCH + CELL_S          # 466
GRID_Y = 800                         # grid bottom, above cap height
LABEL_SCALE, LABEL_Y = 0.23, GRID_Y + GRID_H + 56


def occupied(group, period):
    """Main-table positions that hold an element (f-block folded into
    the group-3 slot of periods 6-7, as printed tables do)."""
    if period == 1:
        return group in (1, 18)
    if period in (2, 3):
        return group in (1, 2) or group >= 13
    return True


def cells_glyph(f, name, want_occupied):
    pen = TTGlyphPen(None)
    for period in range(1, 8):
        for group in range(1, 19):
            if occupied(group, period) != want_occupied:
                continue
            x = (group - 1) * PITCH
            y = GRID_Y + (7 - period) * PITCH
            pen.moveTo((x, y)); pen.lineTo((x + CELL_S, y))
            pen.lineTo((x + CELL_S, y + CELL_S)); pen.lineTo((x, y + CELL_S))
            pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)


def scaled_twin(f, gname, scale):
    name = f"{gname}.per{int(scale * 100)}"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name


def build(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    empty = cells_glyph(f, "per.gridempty", False)
    full = cells_glyph(f, "per.gridfull", True)

    variants = {}
    # two-letter symbols first so He wins over H, etc.
    for symbol in sorted(ELEMENTS, key=lambda s: (-len(s), s)):
        name, number, group, period = ELEMENTS[symbol]
        first = glyph_for(f, symbol[0])
        word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in symbol)
        dx = (word_w - GRID_W) // 2
        # highlighted cell, baked at this symbol's grid offset
        hx = dx + (group - 1) * PITCH
        hy = GRID_Y + (7 - period) * PITCH
        pen = TTGlyphPen(None)
        pen.moveTo((hx, hy)); pen.lineTo((hx + CELL_S, hy))
        pen.lineTo((hx + CELL_S, hy + CELL_S)); pen.lineTo((hx, hy + CELL_S))
        pen.closePath()
        hot = add_glyph(f, f"per.hot{symbol}", pen.glyph(), 0, lsb=hx)
        ring = frame_glyph(f, f"per.ring{symbol}", hx - 13, hy - 13,
                           hx + CELL_S + 13, hy + CELL_S + 13, 15, 0)
        # grid layers baked at dx (COLR v0 layers have no offsets)
        baked = []
        for src, idx in ((empty, 0), (full, 1)):
            lname = f"{src}.at{symbol}"
            composite(f, lname, [(src, dx, 0)], 0)
            baked.append((lname, idx))
        # label "iron · 26" centred over the grid
        label = f"{name} · {number}"
        label_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * LABEL_SCALE)
                      for ch in label if glyph_for(f, ch))
        x = (word_w - label_w) // 2
        label_parts = []
        for ch in label:
            g = glyph_for(f, ch)
            if g is None:
                continue
            if ch != " ":
                lname = f"per.lab{symbol}.{len(label_parts)}"
                composite(f, lname, [(scaled_twin(f, g, LABEL_SCALE), x, LABEL_Y)], 0)
                label_parts.append((lname, 3))
            x += int(f["hmtx"][g][0] * LABEL_SCALE)
        twin = f"{first}.per{symbol}"
        comps = [(first, 0, 0)] + [(b[0], 0, 0) for b in baked] + [(hot, 0, 0), (ring, 0, 0)] \
            + [(p[0], 0, 0) for p in label_parts]
        composite(f, twin, comps, f["hmtx"][first][0])
        layers[twin] = [(first, 0xFFFF)] + baked + [(hot, 2), (ring, 4)] + label_parts
        variants[symbol] = twin

    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"'"]
    boundary = [b for b in boundary if b]
    bclass = " ".join(boundary)
    letters = [glyph_for(f, c) for c in
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"]
    digits = [glyph_for(f, c) for c in "0123456789"]
    lclass = " ".join(sorted({g for g in letters + digits if g}))
    fea = "feature calt {\n"
    # never trigger mid-word or after a digit (NaCl, xFe, H2O, 2Fe)
    for symbol in variants:
        rest = " ".join(glyph_for(f, ch) for ch in symbol[1:])
        fea += f"  ignore sub [{lclass}] {glyph_for(f, symbol[0])}' {rest} [{bclass}];\n"
    for symbol, twin in variants.items():
        rest = " ".join(glyph_for(f, ch) for ch in symbol[1:])
        fea += f"  sub {glyph_for(f, symbol[0])}' {rest} [{bclass}] by {twin};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [PALE, CELL, ORANGE, INK, RED])
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1600)
    f.save(out_path)
    return out_path


SAMPLES = ["H He Fe Cu Au", "Na Cl Ca Ag Pb ", "the Fe and Cu show"]
VIDEO = ["Fe Cu Au ", "H He Na "]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Periodic")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Periodic.ttf"))
    ap.add_argument("--family", default="SmartOT Periodic")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
