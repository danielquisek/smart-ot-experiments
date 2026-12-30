#!/usr/bin/env python3
"""SmartOT HashIdenticon: type a username, get its identicon.

Type a lowercase username-like token (``a-z 0-9 . _ -``) and a
5x5 mirrored identicon grid in a colour of its own appears above
the end of the word, GitHub-avatar style. It is deterministic:
``daniel`` always draws the same grid, while ``daniek`` -- one
letter different -- draws a different one. Each token in a line
gets its own grid; punctuation or a space ends a token, and an
uppercase letter breaks one (``Daniel`` identicons only ``aniel``).

Technique (state accumulation): the font runs an 8-bit FNV-1a hash
as a finite-state machine in calt. Continuation characters are
pre-marked, the first character of a token is stamped with a state
glyph carrying the running hash (seed 0xc5, the low byte of the
FNV offset basis; per character ``h = ((h XOR code) * 0x93) mod
256``, the low byte of the FNV prime), and each following character
inherits the state through one contextual rule per state whose
nested lookup maps every continuation character to its next-state
twin. The final character -- recognised by having no continuation
after it -- is swapped for a variant whose COLR layers are the
letter in ink plus a pre-built identicon pattern glyph for that
hash state: 5x5 cells, mirrored left-right like a classic
identicon, coloured from a 16-hue palette by the state's high
nibble. The 15 independent cells are expanded from the 8-bit state
with a splitmix-style bit mixer at build time, so neighbouring
hash values do not draw neighbouring grids. Monochrome renderers
see just the plain word; the grid is colour-layer only.

Honest limits: the hash is only 8 bits, so there are exactly 256
possible identicons and collisions are common -- two different
usernames sharing a grid proves nothing, this is a mechanism demo,
not an identity check. Tokens are ``[a-z0-9._-]+`` only; uppercase,
Czech diacritics and everything else break the token. The grid is
anchored above the final character and extends left over the word,
so a one- or two-character token's grid overhangs the text before
it, and tight line-height may clip it in some renderers. Size
cost: a state twin and a final twin for every character x state
(39 x 256 x 2 glyphs), the largest glyph count of the experiments.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import colorsys
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (INK, composite, glyph_for, load, rect_glyph,
                             rename, set_colr)

HERE = os.path.dirname(os.path.abspath(__file__))
CHARSET = "abcdefghijklmnopqrstuvwxyz0123456789._-"
SEED = 0xC5
PRIME = 0x93  # low byte of the FNV-1a 32-bit prime 0x01000193
STATES = 256

# identicon geometry (font units, UPM 1000): 5x5 grid above the
# final glyph, extending left over the word
CELL = 112
STEP = 124
GRID_X = -STEP * 4 - 20   # left edge of column 0, rel. to glyph origin
GRID_Y = 790              # bottom edge of row 0 (above cap height 728)


def step_hash(state, ch):
    return ((state ^ ord(ch)) * PRIME) & 0xFF


def hash_token(token):
    state = SEED
    for ch in token:
        state = step_hash(state, ch)
    return state


def pattern_cells(state):
    """15 independent cells (3 cols x 5 rows) expanded from the state
    with a splitmix32-style mixer; mirrored to 5 cols when drawn."""
    def mix(n):
        x = n & 0xFFFFFFFF
        x = ((x ^ (x >> 16)) * 0x21F0AAAD) & 0xFFFFFFFF
        x = ((x ^ (x >> 15)) * 0x735A2D97) & 0xFFFFFFFF
        return x ^ (x >> 15)

    # one mixed bit per cell, so filled cells scatter over the tile
    # instead of clustering in whichever rows the raw bits land in
    cells = [mix(state + 0x9E3779B9 * (i + 1)) >> 31 == 1
             for i in range(15)]
    # keep grids identicon-like: not near-empty, not near-full
    spare = [mix(state + 0x85EBCA6B * (i + 1)) >> 31 == 1
             for i in range(15)]
    i = 0
    while sum(cells) < 7 and i < 15:
        if spare[i]:
            cells[i] = True
        i += 1
    i = 0
    while sum(cells) > 11 and i < 15:
        if not spare[i]:
            cells[i] = False
        i += 1
    return cells


# one-character sensitivity of the sample pair, checked at build time
assert hash_token("daniel") != hash_token("daniek")
assert pattern_cells(hash_token("daniel")) != \
    pattern_cells(hash_token("daniek"))


def palette():
    hues = []
    for i in range(16):
        r, g, b = colorsys.hls_to_rgb(i / 16, 0.42, 0.72)
        hues.append((round(r * 255), round(g * 255), round(b * 255), 0xFF))
    # index 0 = letter ink, 1..16 = grid hues, 17 = pale tile behind grid
    return [INK] + hues + [(0xEE, 0xEE, 0xF2, 0xFF)]


def build_hash_identicon(base_path, out_path, family):
    f = load(base_path)
    plain = {c: glyph_for(f, c) for c in CHARSET}
    assert all(plain.values())
    adv = {c: f["hmtx"][plain[c]][0] for c in CHARSET}

    # a pale tile behind the grid, one pattern glyph per hash state.
    # Cells are baked into the pattern outline at final position:
    # COLR v0 layers are drawn at the glyph origin, so a composite
    # pattern glyph positioning a shared cell via component offsets
    # renders misplaced in COLR renderers (browsers, HarfBuzz raster).
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from smartot_helpers import add_glyph
    tile_w = 5 * STEP - (STEP - CELL)
    bg = rect_glyph(f, "ident.bg", GRID_X - 14, GRID_Y - 14,
                    GRID_X + tile_w + 14, GRID_Y + tile_w + 14, 0)
    patterns = {}
    for state in range(STATES):
        cells = pattern_cells(state)
        pen = TTGlyphPen(None)
        for row in range(5):
            for col in range(3):
                if cells[row * 3 + col]:
                    for mcol in {col, 4 - col}:  # mirror left-right
                        x0 = GRID_X + mcol * STEP
                        y0 = GRID_Y + row * STEP
                        pen.moveTo((x0, y0)); pen.lineTo((x0 + CELL, y0))
                        pen.lineTo((x0 + CELL, y0 + CELL))
                        pen.lineTo((x0, y0 + CELL)); pen.closePath()
        glyph = pen.glyph()
        name = add_glyph(f, f"ident.pat{state}", glyph, 0)
        glyph.recalcBounds(f["glyf"])
        f["hmtx"][name] = (0, glyph.xMin)  # COLR layers position by lsb
        patterns[state] = name

    # bulk-create the ~20k state/final twins: extend the glyph order
    # once (the shared composite() helper rebuilds it per glyph)
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    names = []
    for c in CHARSET:
        g = plain[c]
        names.append(f"{g}.cont")
        for state in range(STATES):
            names.append(f"{g}.s{state}")
            names.append(f"{g}.fin{state}")
    order = f.getGlyphOrder()
    order.extend(names)
    f.setGlyphOrder(order)

    def twin(name, base, advance):
        glyph = Glyph()
        glyph.numberOfContours = -1
        comp = GlyphComponent()
        comp.glyphName = base
        comp.x, comp.y = 0, 0
        comp.flags = 0x04
        glyph.components = [comp]
        f["glyf"][name] = glyph
        f["hmtx"][name] = (advance, 0)

    layers = {}
    for c in CHARSET:
        g = plain[c]
        twin(f"{g}.cont", g, adv[c])
        for state in range(STATES):
            twin(f"{g}.s{state}", g, adv[c])
            fin = f"{g}.fin{state}"
            twin(fin, g, adv[c])
            layers[fin] = [(g, 0), (bg, 17),
                           (patterns[state], 1 + (state >> 4))]

    def cls(name, glyphs):
        return f"@{name} = [{' '.join(glyphs)}];\n"

    fea = cls("idTok", [plain[c] for c in CHARSET])
    fea += cls("idCont", [f"{plain[c]}.cont" for c in CHARSET])
    fea += cls("idAny", [plain[c] for c in CHARSET] +
               [f"{plain[c]}.cont" for c in CHARSET])
    for state in range(STATES):
        fea += cls(f"idS{state}", [f"{plain[c]}.s{state}" for c in CHARSET])

    # nested single-substitution lookups, class-to-class (same order
    # as CHARSET) so the feature file stays small
    fea += cls("idStartGlyphs",
               [f"{plain[c]}.s{step_hash(SEED, c)}" for c in CHARSET])
    for state in range(STATES):
        fea += cls(f"idNextGlyphs{state}",
                   [f"{plain[c]}.s{step_hash(state, c)}" for c in CHARSET])
        fea += cls(f"idNextFinGlyphs{state}",
                   [f"{plain[c]}.fin{step_hash(state, c)}"
                    for c in CHARSET])
        fea += cls(f"idFinGlyphs{state}",
                   [f"{plain[c]}.fin{state}" for c in CHARSET])
    fea += "lookup idToCont { sub @idTok by @idCont; } idToCont;\n"
    fea += "lookup idStart { sub @idTok by @idStartGlyphs; } idStart;\n"
    for state in range(STATES):
        fea += (f"lookup idNext{state} "
                f"{{ sub @idCont by @idNextGlyphs{state}; }} "
                f"idNext{state};\n")
        fea += (f"lookup idNextFin{state} "
                f"{{ sub @idCont by @idNextFinGlyphs{state}; }} "
                f"idNextFin{state};\n")
        fea += (f"lookup idFin{state} "
                f"{{ sub @idS{state} by @idFinGlyphs{state}; }} "
                f"idFin{state};\n")

    fea += "feature calt {\n"
    # mark continuation characters (preceded by a token character)
    fea += ("  lookup idMark {\n"
            "    sub @idAny @idTok' lookup idToCont;\n"
            "  } idMark;\n")
    # first character of a token starts the hash
    fea += ("  lookup idBegin {\n"
            "    sub @idTok' lookup idStart;\n"
            "  } idBegin;\n")
    # a one-character token is already final: its start glyph draws
    # the grid unless a continuation character follows it
    fea += "  lookup idFinalSingle {\n"
    for state in range(STATES):
        fea += f"    ignore sub @idS{state}' @idCont;\n"
        fea += f"    sub @idS{state}' lookup idFin{state};\n"
    fea += "  } idFinalSingle;\n"
    # propagate: one rule per state, nested lookup does the per-char
    # work. A continuation character followed by another continuation
    # becomes the next state glyph; the last one (no continuation
    # after it) becomes the final glyph that draws the grid. The
    # non-final rules come first so they win where both could match.
    fea += "  lookup idProp {\n"
    for state in range(STATES):
        fea += (f"    sub @idS{state} @idCont' "
                f"lookup idNext{state} @idCont;\n")
    for state in range(STATES):
        fea += (f"    sub @idS{state} @idCont' "
                f"lookup idNextFin{state};\n")
    fea += "  } idProp;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, palette())
    print(f"hash-identicon: {len(CHARSET)} chars x {STATES} states, "
          f"{len(f.getGlyphOrder())} glyphs total")
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "daniel",
    "daniek",
    "alice bob",
]


def make_proof(font_path, proof_path):
    """Static frame: shape with HarfBuzz, draw the word in ink and
    overlay each final glyph's COLR pattern cells in palette colour.
    (PIL alone renders COLR fonts monochrome.)"""
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFont

    f = TTFont(font_path)
    order = f.getGlyphOrder()
    colr = {glyph: [(layer.name, layer.colorID) for layer in layers_]
            for glyph, layers_ in f["COLR"].ColorLayers.items()}
    pal = f["CPAL"].palettes[0]
    data = open(font_path, "rb").read()
    face = hb.Face(data)
    hb_font = hb.Font(face)

    img = Image.new("RGB", (1280, 480), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 34), "SmartOT HashIdenticon — same name, same grid; "
              "one letter changes it", font=title, fill=(110, 110, 110))
    size = 88
    scale = size / 1000
    font = ImageFont.truetype(font_path, size)
    for line, baseline in zip(LINES, (195, 330, 465)):
        draw.text((48, baseline), line, font=font,
                  fill=(27, 27, 47), anchor="ls")
        buf = hb.Buffer()
        buf.add_str(line)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf)
        x = 48
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = order[info.codepoint]
            if name in colr:
                for layer_glyph, pal_idx in colr[name]:
                    if not layer_glyph.startswith("ident.pat"):
                        continue
                    c = pal[pal_idx]
                    colour = (c.red, c.green, c.blue)
                    tile_w = 5 * STEP - (STEP - CELL)
                    tx = x + (pos.x_offset + GRID_X - 14) * scale
                    ty = baseline - (GRID_Y + tile_w + 14) * scale
                    draw.rectangle(
                        [tx, ty, tx + (tile_w + 28) * scale,
                         ty + (tile_w + 28) * scale],
                        fill=(238, 238, 242))
                    # pattern cells are baked into the outline; redraw
                    # them from the state in the glyph name
                    state = int(layer_glyph.removeprefix("ident.pat"))
                    for row in range(5):
                        for col in range(3):
                            if not pattern_cells(state)[row * 3 + col]:
                                continue
                            for mcol in {col, 4 - col}:
                                cx = x + (pos.x_offset + GRID_X
                                          + mcol * STEP) * scale
                                cy = baseline - (GRID_Y + row * STEP
                                                 + CELL) * scale
                                draw.rectangle(
                                    [cx, cy, cx + CELL * scale,
                                     cy + CELL * scale], fill=colour)
            x += pos.x_advance * scale
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT HashIdenticon")
    ap.add_argument("--base", default=os.path.join(
        _here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=os.path.join(
        _here, "SmartOT-HashIdenticon.ttf"))
    ap.add_argument("--family", default="SmartOT HashIdenticon")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print(build_hash_identicon(args.base, args.out, args.family))
    if args.proof:
        print(make_proof(args.out, os.path.join(_here, "proof.png")))
