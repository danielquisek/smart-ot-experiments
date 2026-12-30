#!/usr/bin/env python3
"""SmartOT periodic: Type a standalone element symbol such as Fe, Xe, La or Og, followed by space or punctuation. A miniature periodic table appears above with that element's cell highlighted; all 118 symbols are supported, including the detached lanthanide and actinide rows.

Limits: All 118 current element symbols in exact case with a trailing boundary; chemical formulas and embedded word fragments do not trigger. The chart and label require generous line and horizontal spacing.
Text layer untouched.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_numeric_geometry import fix_annotation_lsbs
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, frame_glyph, set_colr, rename, word_guard

# symbol: (name, atomic number, group, period)
# Source: IUPAC periodic table, https://iupac.org/what-we-do/periodic-table-of-elements/
ELEMENTS = {
    'H': ('hydrogen', 1, 1, 1),
    'He': ('helium', 2, 18, 1),
    'Li': ('lithium', 3, 1, 2),
    'Be': ('beryllium', 4, 2, 2),
    'B': ('boron', 5, 13, 2),
    'C': ('carbon', 6, 14, 2),
    'N': ('nitrogen', 7, 15, 2),
    'O': ('oxygen', 8, 16, 2),
    'F': ('fluorine', 9, 17, 2),
    'Ne': ('neon', 10, 18, 2),
    'Na': ('sodium', 11, 1, 3),
    'Mg': ('magnesium', 12, 2, 3),
    'Al': ('aluminium', 13, 13, 3),
    'Si': ('silicon', 14, 14, 3),
    'P': ('phosphorus', 15, 15, 3),
    'S': ('sulfur', 16, 16, 3),
    'Cl': ('chlorine', 17, 17, 3),
    'Ar': ('argon', 18, 18, 3),
    'K': ('potassium', 19, 1, 4),
    'Ca': ('calcium', 20, 2, 4),
    'Sc': ('scandium', 21, 3, 4),
    'Ti': ('titanium', 22, 4, 4),
    'V': ('vanadium', 23, 5, 4),
    'Cr': ('chromium', 24, 6, 4),
    'Mn': ('manganese', 25, 7, 4),
    'Fe': ('iron', 26, 8, 4),
    'Co': ('cobalt', 27, 9, 4),
    'Ni': ('nickel', 28, 10, 4),
    'Cu': ('copper', 29, 11, 4),
    'Zn': ('zinc', 30, 12, 4),
    'Ga': ('gallium', 31, 13, 4),
    'Ge': ('germanium', 32, 14, 4),
    'As': ('arsenic', 33, 15, 4),
    'Se': ('selenium', 34, 16, 4),
    'Br': ('bromine', 35, 17, 4),
    'Kr': ('krypton', 36, 18, 4),
    'Rb': ('rubidium', 37, 1, 5),
    'Sr': ('strontium', 38, 2, 5),
    'Y': ('yttrium', 39, 3, 5),
    'Zr': ('zirconium', 40, 4, 5),
    'Nb': ('niobium', 41, 5, 5),
    'Mo': ('molybdenum', 42, 6, 5),
    'Tc': ('technetium', 43, 7, 5),
    'Ru': ('ruthenium', 44, 8, 5),
    'Rh': ('rhodium', 45, 9, 5),
    'Pd': ('palladium', 46, 10, 5),
    'Ag': ('silver', 47, 11, 5),
    'Cd': ('cadmium', 48, 12, 5),
    'In': ('indium', 49, 13, 5),
    'Sn': ('tin', 50, 14, 5),
    'Sb': ('antimony', 51, 15, 5),
    'Te': ('tellurium', 52, 16, 5),
    'I': ('iodine', 53, 17, 5),
    'Xe': ('xenon', 54, 18, 5),
    'Cs': ('caesium', 55, 1, 6),
    'Ba': ('barium', 56, 2, 6),
    'La': ('lanthanum', 57, 3, 8),
    'Ce': ('cerium', 58, 4, 8),
    'Pr': ('praseodymium', 59, 5, 8),
    'Nd': ('neodymium', 60, 6, 8),
    'Pm': ('promethium', 61, 7, 8),
    'Sm': ('samarium', 62, 8, 8),
    'Eu': ('europium', 63, 9, 8),
    'Gd': ('gadolinium', 64, 10, 8),
    'Tb': ('terbium', 65, 11, 8),
    'Dy': ('dysprosium', 66, 12, 8),
    'Ho': ('holmium', 67, 13, 8),
    'Er': ('erbium', 68, 14, 8),
    'Tm': ('thulium', 69, 15, 8),
    'Yb': ('ytterbium', 70, 16, 8),
    'Lu': ('lutetium', 71, 17, 8),
    'Hf': ('hafnium', 72, 4, 6),
    'Ta': ('tantalum', 73, 5, 6),
    'W': ('tungsten', 74, 6, 6),
    'Re': ('rhenium', 75, 7, 6),
    'Os': ('osmium', 76, 8, 6),
    'Ir': ('iridium', 77, 9, 6),
    'Pt': ('platinum', 78, 10, 6),
    'Au': ('gold', 79, 11, 6),
    'Hg': ('mercury', 80, 12, 6),
    'Tl': ('thallium', 81, 13, 6),
    'Pb': ('lead', 82, 14, 6),
    'Bi': ('bismuth', 83, 15, 6),
    'Po': ('polonium', 84, 16, 6),
    'At': ('astatine', 85, 17, 6),
    'Rn': ('radon', 86, 18, 6),
    'Fr': ('francium', 87, 1, 7),
    'Ra': ('radium', 88, 2, 7),
    'Ac': ('actinium', 89, 3, 9),
    'Th': ('thorium', 90, 4, 9),
    'Pa': ('protactinium', 91, 5, 9),
    'U': ('uranium', 92, 6, 9),
    'Np': ('neptunium', 93, 7, 9),
    'Pu': ('plutonium', 94, 8, 9),
    'Am': ('americium', 95, 9, 9),
    'Cm': ('curium', 96, 10, 9),
    'Bk': ('berkelium', 97, 11, 9),
    'Cf': ('californium', 98, 12, 9),
    'Es': ('einsteinium', 99, 13, 9),
    'Fm': ('fermium', 100, 14, 9),
    'Md': ('mendelevium', 101, 15, 9),
    'No': ('nobelium', 102, 16, 9),
    'Lr': ('lawrencium', 103, 17, 9),
    'Rf': ('rutherfordium', 104, 4, 7),
    'Db': ('dubnium', 105, 5, 7),
    'Sg': ('seaborgium', 106, 6, 7),
    'Bh': ('bohrium', 107, 7, 7),
    'Hs': ('hassium', 108, 8, 7),
    'Mt': ('meitnerium', 109, 9, 7),
    'Ds': ('darmstadtium', 110, 10, 7),
    'Rg': ('roentgenium', 111, 11, 7),
    'Cn': ('copernicium', 112, 12, 7),
    'Nh': ('nihonium', 113, 13, 7),
    'Fl': ('flerovium', 114, 14, 7),
    'Mc': ('moscovium', 115, 15, 7),
    'Lv': ('livermorium', 116, 16, 7),
    'Ts': ('tennessine', 117, 17, 7),
    'Og': ('oganesson', 118, 18, 7),
}

PALE = (0xED, 0xF0, 0xF5, 0xFF)      # empty table slots
CELL = (0xA9, 0xBE, 0xDC, 0xFF)      # occupied positions
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)    # highlighted element
INK = (0x1B, 0x1B, 0x2F, 0xFF)       # label
RED = (0xD9, 0x2B, 0x2B, 0xFF)       # highlight ring

PITCH, CELL_S = 58, 49               # grid cell pitch / size
GRID_W = 17 * PITCH + CELL_S         # 1214
GRID_H = 8 * PITCH + CELL_S          # 466
GRID_Y = 800                         # grid bottom, above cap height
LABEL_SCALE, LABEL_Y = 0.23, GRID_Y + GRID_H + 56


def occupied(group, period):
    """Main-table positions that hold an element (f-block folded into
    the group-3 slot of periods 6-7, as printed tables do)."""
    if period in (8,9):
        return 3 <= group <= 17
    if period == 1:
        return group in (1, 18)
    if period in (2, 3):
        return group in (1, 2) or group >= 13
    return True


def cells_glyph(f, name, want_occupied):
    pen = TTGlyphPen(None)
    for period in range(1, 10):
        for group in range(1, 19):
            if occupied(group, period) != want_occupied:
                continue
            x = (group - 1) * PITCH
            y = GRID_Y + (9 - period) * PITCH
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
        hy = GRID_Y + (9 - period) * PITCH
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
    lclass = " ".join(word_guard(f))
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
    fix_annotation_lsbs(f)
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
