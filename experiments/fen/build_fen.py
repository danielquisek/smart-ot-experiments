#!/usr/bin/env python3
"""SmartOT FEN: a chess board drawn above a FEN string (calt + COLR).

Scoped pattern table of 8 positions. Type the full start-position FEN
(rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1), the board
part of any table position, or a short code (fen:start, fen:e4,
fen:fools, fen:italian, fen:sicilian, fen:puzzle, fen:kr, fen:pawn),
followed by a space or punctuation, and an 8x8 board appears above the
text: alternating squares, pieces as K/Q/R/B/N/P letters, white pieces
white with a dark halo, black pieces dark with a white halo. The text
underneath is untouched.

Limits: a font cannot parse FEN, so only the 8 table positions render;
any other FEN does nothing. Side to move, castling, en passant and move
counters are not shown (the full start FEN is recognised as a whole
string only). Pieces are letters, not figurines. The board is tall
(about 2.2 em above the baseline), so it needs generous line spacing
and will overlap the line above at normal leading.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

# code -> board part of the FEN (rank 8 first)
POSITIONS = {
    "start":    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR",
    "e4":       "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR",
    "fools":    "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR",
    "italian":  "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R",
    "sicilian": "rnbqkb1r/pp2pppp/3p1n2/8/3NP3/2N5/PPP2PPP/R1BQKB1R",
    "puzzle":   "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR",
    "kr":       "8/5k2/8/8/8/8/5K2/4R3",
    "pawn":     "8/2P5/8/8/1k6/8/5K2/8",
}
FULL_START = POSITIONS["start"] + " w KQkq - 0 1"
LIGHT = (0xF0, 0xD9, 0xB5, 0xFF)
DARK = (0xB5, 0x88, 0x63, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
SQ = 270                 # square size; board is 8*SQ wide
Y0 = 980                 # board bottom, above the text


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


def scaled_letter(f, ch, scale):
    g = glyph_for(f, ch)
    name = f"{g}.fen{int(scale * 1000)}"
    if name not in f.getGlyphOrder():
        pen = TTGlyphPen(f.getGlyphSet())
        f.getGlyphSet()[g].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
        add_glyph(f, name, pen.glyph(), int(f["hmtx"][g][0] * scale))
    return name


def parse(board):
    rows = []
    for rank in board.split("/"):
        row = []
        for ch in rank:
            row.extend([None] * int(ch) if ch.isdigit() else [ch])
        assert len(row) == 8, board
        rows.append(row)
    assert len(rows) == 8, board
    return rows  # rows[0] is rank 8 (top)


def board_layers(f, code, board):
    """Create the COLR layer glyphs for one position; return layer list."""
    rows = parse(board)
    light, dark = [], []
    for r in range(8):            # r=0 top rank
        for c in range(8):
            x, y = c * SQ, Y0 + (7 - r) * SQ
            (light if (r + c) % 2 == 0 else dark).append((x, y, x + SQ, y + SQ))
    names = {}
    names["light"] = rects_glyph(f, f"fen.{code}.light", light)
    names["dark"] = rects_glyph(f, f"fen.{code}.dark", dark)
    t = 14                        # frame thickness
    W = 8 * SQ
    names["frame"] = rects_glyph(f, f"fen.{code}.frame", [
        (-t, Y0 - t, W + t, Y0), (-t, Y0 + W, W + t, Y0 + W + t),
        (-t, Y0, 0, Y0 + W), (W, Y0, W + t, Y0 + W)])
    # pieces: halo (bigger, opposite colour) behind the letter
    comps = {"haloW": [], "haloB": [], "white": [], "black": []}
    for r in range(8):
        for c in range(8):
            piece = rows[r][c]
            if not piece:
                continue
            white = piece.isupper()
            for key, scale in (("haloW" if white else "haloB", 0.355),
                               ("white" if white else "black", 0.305)):
                letter = scaled_letter(f, piece.upper(), scale)
                adv = f["hmtx"][glyph_for(f, piece.upper())][0] * scale
                x = int(c * SQ + (SQ - adv) / 2)
                y = Y0 + (7 - r) * SQ + int((SQ - 727 * scale) / 2)
                comps[key].append((letter, x, y))
    for key, lst in comps.items():
        names[key] = composite(f, f"fen.{code}.{key}", lst or [(names["frame"], 0, 0)], 0)
    # palette: 0 light, 1 dark, 2 ink, 3 white
    return [(names["light"], 0), (names["dark"], 1), (names["frame"], 2),
            (names["haloW"], 2), (names["haloB"], 3),
            (names["white"], 3), (names["black"], 2)]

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


def build_fen(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    twins = {}                    # (code, first glyph) -> twin name
    board_of = {}
    for code, board in POSITIONS.items():
        board_of[code] = board_layers(f, code, board)

    def twin(code, first_glyph):
        key = (code, first_glyph)
        if key not in twins:
            name = f"{first_glyph}.fen{code}"
            comps = [(first_glyph, 0, 0)] + [(g, 0, 0) for g, _ in board_of[code][1:]]
            composite(f, name, comps, f["hmtx"][first_glyph][0])
            layers[name] = [(first_glyph, 0xFFFF)] + board_of[code]
            twins[key] = name
        return twins[key]

    boundary = " ".join(g for g in (glyph_for(f, c) for c in " .,;:!?)]") if g)
    guard = " ".join(sorted({glyph_for(f, c) for c in
        "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if glyph_for(f, c)}))
    fea = "feature calt {\n"
    triggers = [(FULL_START, "start")]
    for code, board in POSITIONS.items():
        triggers.append((f"fen:{code}", code))
        triggers.append((board, code))
    for text, code in triggers:
        glyphs = [glyph_for(f, ch) for ch in text]
        rest = " ".join(glyphs[1:])
        fea += f"  ignore sub [{guard}] {glyphs[0]}' {rest} [{boundary}];\n"
    for text, code in triggers:
        glyphs = [glyph_for(f, ch) for ch in text]
        name = twin(code, glyphs[0])
        rest = " ".join(glyphs[1:])
        fea += f"  sub {glyphs[0]}' {rest} [{boundary}] by {name};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [LIGHT, DARK, INK, WHITE])
    fix_component_flags(f)
    fix_lsbs(f)
    # board top is Y0 + 8*SQ; raise ascender metrics so engines that
    # clip to the ascender do not cut the board off (cf. QR/Calendar)
    top = Y0 + 8 * SQ + 60
    f["hhea"].ascender = max(f["hhea"].ascender, top)
    f["OS/2"].sTypoAscender = max(f["OS/2"].sTypoAscender, top)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, top)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["fen:start ", "fen:fools ", "fen:puzzle ", "fen:kr ",
           FULL_START + " "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT FEN")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-FEN.ttf"))
    ap.add_argument("--family", default="SmartOT FEN")
    args = ap.parse_args()
    print(build_fen(args.base, args.out, args.family))
