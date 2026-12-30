#!/usr/bin/env python3
"""SmartOT elements: Type a chemical formula like La2O3 or NaCl. All 118 element symbols are matched case-sensitively and chained through formulas. The atomic number appears above, and formula digits become lowered. Broad conventional group colours include lanthanides and actinides; uncertain superheavy classifications stay neutral.

Limits: All 118 modern symbols in exact case. Formula syntax is a scoped symbol/digit chain, not chemical validation: familiar words such as He or Be can match, and some uppercase acronyms can partially colour.
Text layer untouched.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_numeric_geometry import fix_annotation_lsbs
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import (load, glyph_for, add_glyph, composite,
                              set_colr, rename, fea_class)

# group -> colour
GROUPS = {
    "alkali": (0x7C, 0x3A, 0xED, 0xFF),      # violet
    "alkaline": (0x0E, 0x7A, 0x6B, 0xFF),    # teal
    "transition": (0x00, 0x57, 0xB8, 0xFF),  # blue
    "post": (0x5B, 0x6B, 0x7A, 0xFF),        # slate
    "metalloid": (0x6B, 0x7A, 0x0E, 0xFF),   # olive
    "nonmetal": (0x0E, 0x7A, 0x3D, 0xFF),    # green
    "halogen": (0xE0, 0x6A, 0x00, 0xFF),     # orange
    "noble": (0xC2, 0x18, 0x7A, 0xFF),       # magenta
    "actinide": (0x8D, 0x3B, 0x12, 0xFF),    # rust
    "lanthanide": (0x56,0x68,0xA6,0xFF),
    "uncertain": (0x68,0x68,0x68,0xFF),
}
GREY = (0x37, 0x47, 0x4F, 0xFF)  # atomic number + subscript digits
PALETTE = list(GROUPS.values()) + [GREY]
GREY_IDX = len(PALETTE) - 1
GROUP_IDX = {g: i for i, g in enumerate(GROUPS)}

# symbol -> (atomic number, group)
# All 118 symbols and atomic numbers; broad conventional categories.
ELEMENTS = {
    'H': (1, 'nonmetal'),
    'He': (2, 'noble'),
    'Li': (3, 'alkali'),
    'Be': (4, 'alkaline'),
    'B': (5, 'metalloid'),
    'C': (6, 'nonmetal'),
    'N': (7, 'nonmetal'),
    'O': (8, 'nonmetal'),
    'F': (9, 'halogen'),
    'Ne': (10, 'noble'),
    'Na': (11, 'alkali'),
    'Mg': (12, 'alkaline'),
    'Al': (13, 'post'),
    'Si': (14, 'metalloid'),
    'P': (15, 'nonmetal'),
    'S': (16, 'nonmetal'),
    'Cl': (17, 'halogen'),
    'Ar': (18, 'noble'),
    'K': (19, 'alkali'),
    'Ca': (20, 'alkaline'),
    'Sc': (21, 'transition'),
    'Ti': (22, 'transition'),
    'V': (23, 'transition'),
    'Cr': (24, 'transition'),
    'Mn': (25, 'transition'),
    'Fe': (26, 'transition'),
    'Co': (27, 'transition'),
    'Ni': (28, 'transition'),
    'Cu': (29, 'transition'),
    'Zn': (30, 'transition'),
    'Ga': (31, 'post'),
    'Ge': (32, 'metalloid'),
    'As': (33, 'metalloid'),
    'Se': (34, 'nonmetal'),
    'Br': (35, 'halogen'),
    'Kr': (36, 'noble'),
    'Rb': (37, 'alkali'),
    'Sr': (38, 'alkaline'),
    'Y': (39, 'transition'),
    'Zr': (40, 'transition'),
    'Nb': (41, 'transition'),
    'Mo': (42, 'transition'),
    'Tc': (43, 'transition'),
    'Ru': (44, 'transition'),
    'Rh': (45, 'transition'),
    'Pd': (46, 'transition'),
    'Ag': (47, 'transition'),
    'Cd': (48, 'transition'),
    'In': (49, 'post'),
    'Sn': (50, 'post'),
    'Sb': (51, 'metalloid'),
    'Te': (52, 'metalloid'),
    'I': (53, 'halogen'),
    'Xe': (54, 'noble'),
    'Cs': (55, 'alkali'),
    'Ba': (56, 'alkaline'),
    'La': (57, 'lanthanide'),
    'Ce': (58, 'lanthanide'),
    'Pr': (59, 'lanthanide'),
    'Nd': (60, 'lanthanide'),
    'Pm': (61, 'lanthanide'),
    'Sm': (62, 'lanthanide'),
    'Eu': (63, 'lanthanide'),
    'Gd': (64, 'lanthanide'),
    'Tb': (65, 'lanthanide'),
    'Dy': (66, 'lanthanide'),
    'Ho': (67, 'lanthanide'),
    'Er': (68, 'lanthanide'),
    'Tm': (69, 'lanthanide'),
    'Yb': (70, 'lanthanide'),
    'Lu': (71, 'lanthanide'),
    'Hf': (72, 'transition'),
    'Ta': (73, 'transition'),
    'W': (74, 'transition'),
    'Re': (75, 'transition'),
    'Os': (76, 'transition'),
    'Ir': (77, 'transition'),
    'Pt': (78, 'transition'),
    'Au': (79, 'transition'),
    'Hg': (80, 'transition'),
    'Tl': (81, 'post'),
    'Pb': (82, 'post'),
    'Bi': (83, 'post'),
    'Po': (84, 'post'),
    'At': (85, 'halogen'),
    'Rn': (86, 'noble'),
    'Fr': (87, 'alkali'),
    'Ra': (88, 'alkaline'),
    'Ac': (89, 'actinide'),
    'Th': (90, 'actinide'),
    'Pa': (91, 'actinide'),
    'U': (92, 'actinide'),
    'Np': (93, 'actinide'),
    'Pu': (94, 'actinide'),
    'Am': (95, 'actinide'),
    'Cm': (96, 'actinide'),
    'Bk': (97, 'actinide'),
    'Cf': (98, 'actinide'),
    'Es': (99, 'actinide'),
    'Fm': (100, 'actinide'),
    'Md': (101, 'actinide'),
    'No': (102, 'actinide'),
    'Lr': (103, 'actinide'),
    'Rf': (104, 'transition'),
    'Db': (105, 'transition'),
    'Sg': (106, 'transition'),
    'Bh': (107, 'transition'),
    'Hs': (108, 'transition'),
    'Mt': (109, 'uncertain'),
    'Ds': (110, 'uncertain'),
    'Rg': (111, 'uncertain'),
    'Cn': (112, 'uncertain'),
    'Nh': (113, 'uncertain'),
    'Fl': (114, 'uncertain'),
    'Mc': (115, 'uncertain'),
    'Lv': (116, 'uncertain'),
    'Ts': (117, 'uncertain'),
    'Og': (118, 'uncertain'),
}
DIGITS = "0123456789"
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BOUNDARY = " .,;:!?)]}\"'/([{<>=*&%$#@~`^|\\+-"


def build_elements(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    glyph = {c: glyph_for(f, c) for c in DIGITS + LETTERS}
    alnum = [glyph[c] for c in DIGITS + LETTERS]
    layers = {}

    def translated_outline(src, name, dx, dy, advance=0):
        # COLR layers must be plain outlines at absolute coordinates:
        # FreeType renders composite layer glyphs at the origin,
        # losing baked component offsets
        pen = TTGlyphPen(f.getGlyphSet())
        f.getGlyphSet()[src].draw(TransformPen(pen, (1, 0, 0, 1, dx, dy)))
        return add_glyph(f, name, pen.glyph(), advance, lsb=dx)

    def scaled_twin(gname, scale=0.40):
        name = f"{gname}.small"
        if name in f.getGlyphOrder():
            return name
        pen = TTGlyphPen(f.getGlyphSet())
        f.getGlyphSet()[gname].draw(
            TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
        add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
        return name

    # ---- variants -------------------------------------------------------
    for g in alnum:
        composite(f, f"{g}.cont", [(g, 0, 0)], f["hmtx"][g][0])
        composite(f, f"{g}.dead", [(g, 0, 0)], f["hmtx"][g][0])
    for c in DIGITS:  # subscript formula digit: lowered, grey
        g = glyph[c]
        name = f"{g}.elNum"
        composite(f, name, [(g, 0, -int(0.14 * upm))], f["hmtx"][g][0])
        layer = translated_outline(g, f"{g}.elNumLayer",
                                   0, -int(0.14 * upm))
        layers[name] = [(layer, GREY_IDX)]

    first_variant = {}   # symbol -> first-letter variant glyph
    second_variant = {}  # symbol -> second-letter variant glyph
    for sym, (number, group) in ELEMENTS.items():
        idx = GROUP_IDX[group]
        g1 = glyph[sym[0]]
        name = f"{g1}.el{sym}"
        # atomic number small above, centred over the whole symbol;
        # COLR v0 layers have no offsets, so bake each digit's
        # position into its own layer glyph
        sym_w = sum(f["hmtx"][glyph[c]][0] for c in sym)
        num = str(number)
        num_w = sum(int(f["hmtx"][glyph[c]][0] * 0.40) for c in num)
        x = (sym_w - num_w) // 2
        y = int(0.76 * upm)
        comps = [(g1, 0, 0)]
        baked = []
        for c in num:
            small = scaled_twin(glyph[c])
            comps.append((small, x, y))
            lname = f"{small}.at{sym}{x}"
            translated_outline(small, lname, x, y)
            baked.append((lname, GREY_IDX))
            x += int(f["hmtx"][glyph[c]][0] * 0.40)
        composite(f, name, comps, f["hmtx"][g1][0])
        layers[name] = [(g1, idx)] + baked
        first_variant[sym] = name
        if len(sym) == 2:
            g2 = glyph[sym[1]]
            name2 = f"{g2}.el{sym}2"
            composite(f, name2, [(g2, 0, 0)], f["hmtx"][g2][0])
            layers[name2] = [(g2, idx)]
            second_variant[sym] = name2

    # ---- classes --------------------------------------------------------
    fea = fea_class("alnum", alnum)
    fea += fea_class("alnumAny", alnum + [f"{g}.cont" for g in alnum])
    fea += fea_class("Dc", [f"{glyph[c]}.cont" for c in DIGITS])
    fea += fea_class("Dplain", [glyph[c] for c in DIGITS])
    fea += fea_class("Lc", [f"{glyph[c]}.cont"
                            for c in "abcdefghijklmnopqrstuvwxyz"])
    fea += fea_class("Uc", [f"{glyph[c]}.cont"
                            for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"])
    bnd = [glyph_for(f, c) for c in BOUNDARY]
    fea += fea_class("BND", [g for g in bnd if g])
    el_done = [first_variant[s] for s in ELEMENTS if len(s) == 1] + \
              list(second_variant.values())
    fea += fea_class("elDone", el_done)
    fea += fea_class("elNum", [f"{glyph[c]}.elNum" for c in DIGITS])

    # ---- simple substitution lookups ------------------------------------
    def simple_lookup(name, pairs):
        out = f"lookup {name} {{\n"
        out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
        return out + f"}} {name};\n"

    fea += simple_lookup("toCont", [(g, f"{g}.cont") for g in alnum])
    fea += simple_lookup("toDead", [(g, f"{g}.dead") for g in alnum])
    fea += simple_lookup("toElNum",
                         [(f"{glyph[c]}.cont", f"{glyph[c]}.elNum")
                          for c in DIGITS])
    for sym in ELEMENTS:
        pairs = [(glyph[sym[0]], first_variant[sym]),
                 (f"{glyph[sym[0]]}.cont", first_variant[sym])]
        fea += simple_lookup(f"toEl{sym}", pairs)
        if len(sym) == 2:
            fea += simple_lookup(
                f"toEl{sym}2",
                [(f"{glyph[sym[1]]}.cont", second_variant[sym])])

    fea += ("lookup markAlnum { sub @alnumAny @alnum' lookup toCont; } "
            "markAlnum;\n")

    # ---- symbol start rules ---------------------------------------------
    # Grouped by first letter, two-letter symbols before the one-letter
    # symbol with the same initial (Ca before C, Co before C). Suffix
    # order per symbol: accepts (boundary / formula digit / next
    # capital), lowercase guard, end-of-string accept last.
    by_first = {}
    for sym in ELEMENTS:
        by_first.setdefault(sym[0], []).append(sym)
    for syms in by_first.values():
        syms.sort(key=len, reverse=True)

    def start_rules(anchor_prefix, target, sym):
        """anchor_prefix: '' for word-initial, '@elDone ' etc. otherwise.
        target: glyph token carrying the ' mark."""
        rest = f"{glyph[sym[1]]}.cont " if len(sym) == 2 else ""
        rules = []
        for suf in ("@BND", "@Dc", "@Uc"):
            rules.append(f"  sub {anchor_prefix}{target}' lookup "
                         f"toEl{sym} {rest}{suf};\n")
        rules.append(f"  sub {anchor_prefix}{target}' lookup toDead "
                     f"{rest}@Lc;\n")
        rules.append(f"  sub {anchor_prefix}{target}' lookup toEl{sym} "
                     f"{rest.rstrip()};\n" if rest else
                     f"  sub {anchor_prefix}{target}' lookup toEl{sym};\n")
        return rules

    plain_rules = []
    for first, syms in by_first.items():
        for sym in syms:
            plain_rules += start_rules("", glyph[first], sym)
    fea += ("lookup tagSymbol {\n" + "".join(plain_rules) +
            "} tagSymbol;\n")

    # ---- propagation ------------------------------------------------------
    rules = []
    # second letters
    for sym in ELEMENTS:
        if len(sym) == 2:
            rules.append(f"  sub {first_variant[sym]} "
                         f"{glyph[sym[1]]}.cont' lookup toEl{sym}2;\n")
    # subscript digits after a completed symbol or another subscript
    rules.append("  sub @elDone @Dc' lookup toElNum;\n")
    rules.append("  sub @elNum @Dc' lookup toElNum;\n")
    # next symbol after a completed symbol, a subscript digit, or a
    # plain coefficient digit
    for prefix in ("@elDone ", "@elNum ", "@Dplain "):
        for first, syms in by_first.items():
            for sym in syms:
                rules += start_rules(prefix, f"{glyph[first]}.cont", sym)
    fea += "lookup propagate {\n" + "".join(rules) + "} propagate;\n"

    fea += ("feature calt {\n"
            "  lookup markAlnum;\n"
            "  lookup tagSymbol;\n"
            "  lookup propagate;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_annotation_lsbs(f)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "H2O   NaCl   C6H12O6",
    "Fe Cu Zn Au Hg Pb",
    "He Ne Ar   hello Carbon",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Elements")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Elements.ttf"))
    ap.add_argument("--family", default="SmartOT Elements")
    args = ap.parse_args()
    print(build_elements(args.base, args.out, args.family))
