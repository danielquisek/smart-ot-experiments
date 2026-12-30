#!/usr/bin/env python3
"""SmartOT Barcode: any EAN-13 renders its real barcode above the digits.

Type a space (or bracket/colon) then any 13 digits followed by a space
or punctuation -- e.g. "EAN 5901234123457 " -- and the correct EAN-13
bars appear centred above the number: left/centre/right guards (the
guard bars run longer), the first digit choosing the L/G parity pattern
of the left six digits, R patterns for the right six, standard quiet
zones on a white background. The check digit itself turns green when
the EAN-13 check sum is right and red when it is wrong -- for ANY
13-digit number, not a lookup table. The digits become tabular so the
module grid lines up; the text layer is untouched.

How (the grand part): calt lookups in stages. (1) A start rule marks
the first digit of an exactly-13-digit run with a "state" twin carrying
the running weighted sum mod 10 and the next weight; (2) a propagation
lookup walks the state along the digits, each digit replaced by a twin
encoding the new sum -- contextual substitution applied left to right
is a finite-state machine, so the check sum really is computed by the
font; (3) the last digit is coloured by its final sum; (4) bar rules
(1200, class-based contexts: first digit + position + digit) swap each
digit for a twin carrying its 7-module bar slice at the exact module
offset, the first twin also carrying the white background.

Limits, plainly: the number needs a boundary character BEFORE it as
well as after (space, bracket, colon...) -- at the very start of a text,
or glued to a letter, nothing happens; that is also what stops a
14-digit run from matching a 13-digit window inside it. Only EAN-13
(no UPC-A/EAN-8, no ISBN hyphens, no spaces inside the number). Bars
are drawn 64 units per module, about 7.2 em wide and 1 em tall: set
the digits large (roughly 48 pt and up) for a scanner/phone to read
them, and note the tall ascent grows line spacing. A red check digit
still gets bars for the digits as typed -- a scanner will reject it,
which is the point.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, set_colr, rename

INK = (0x1B, 0x1B, 0x2F, 0xFF)
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)

ADV = 620            # tabular digit advance in barcode context
MODULE = 64          # bar module width, font units
QUIET_L, QUIET_R = 11, 7
BAR_Y, BAR_TOP = 850, 1800
GUARD_Y = 730        # guard bars reach lower

L = ["0001101", "0011001", "0010011", "0111101", "0100011",
     "0110001", "0101111", "0111011", "0110111", "0001011"]
G = ["0100111", "0110011", "0011011", "0100001", "0011101",
     "0111001", "0000101", "0010001", "0001001", "0010111"]
R = ["1110010", "1100110", "1101100", "1000010", "1011100",
     "1001110", "1010000", "1000100", "1001000", "1110100"]
PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
          "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean_bits(code):
    """Full 95-module bit string for a 13-digit EAN (no quiet zones)."""
    d = [int(c) for c in code]
    bits = "101"
    for i in range(6):
        bits += (L if PARITY[d[0]][i] == "L" else G)[d[1 + i]]
    bits += "01010"
    for i in range(6):
        bits += R[d[7 + i]]
    return bits + "101"


def check_ok(code):
    d = [int(c) for c in code]
    return sum(v * (1 if i % 2 == 0 else 3) for i, v in enumerate(d)) % 10 == 0


assert len(ean_bits("5901234123457")) == 95
assert check_ok("5901234123457") and check_ok("4006381333931")
assert not check_ok("5901234123458")


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004



def round_coords(f):
    """Baked offsets/scales can be fractional; glyf wants integers."""
    for g in f["glyf"].glyphs.values():
        if getattr(g, "coordinates", None) is not None:
            for i, (x, y) in enumerate(g.coordinates):
                g.coordinates[i] = (int(round(x)), int(round(y)))
        for c in getattr(g, "components", []):
            c.x, c.y = int(round(c.x)), int(round(c.y))
    for name, (adv, lsb) in list(f["hmtx"].metrics.items()):
        g = f["glyf"][name]
        g.recalcBounds(f["glyf"])
        # FreeType shifts a glyph by lsb - xMin; baked-offset layer
        # glyphs must therefore carry lsb == xMin to land where drawn.
        f["hmtx"].metrics[name] = (int(round(adv)), int(g.xMin))

def bars_glyph(f, name, slices, token_left):
    """slices: [(module_index_incl_quiet, bitstring, is_guard)] drawn
    relative to this digit's origin; token_left = x of module 0
    relative to the token start, caller subtracts the digit offset."""
    pen = TTGlyphPen(None)
    for start_mod, bits, guard in slices:
        y0 = GUARD_Y if guard else BAR_Y
        run = None
        for i in range(len(bits) + 1):
            on = i < len(bits) and bits[i] == "1"
            if on and run is None:
                run = i
            elif not on and run is not None:
                x0 = token_left + (start_mod + run) * MODULE
                x1 = token_left + (start_mod + i) * MODULE
                pen.moveTo((x0, y0)); pen.lineTo((x1, y0))
                pen.lineTo((x1, BAR_TOP)); pen.lineTo((x0, BAR_TOP))
                pen.closePath()
                run = None
    return add_glyph(f, name, pen.glyph(), 0)


def build_barcode(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    total_w = 13 * ADV
    code_w = (QUIET_L + 95 + QUIET_R) * MODULE
    left = (total_w - code_w) / 2          # x of quiet-zone start in token
    layers = {}

    # centred tabular digit layer glyphs
    centred = []
    for d in range(10):
        dx = (ADV - f["hmtx"][digits[d]][0]) // 2
        centred.append(composite(f, f"{digits[d]}.centred",
                                 [(digits[d], dx, 0)], ADV))

    # state twins: digit + running sum mod 10 + next weight (1 or 3)
    def state(d, s, w):
        return f"{digits[d]}.st{s}w{w}"
    for d in range(10):
        for s in range(10):
            for w in (1, 3):
                composite(f, state(d, s, w), [(centred[d], 0, 0)], ADV)
    # coloured check-digit twins
    coloured = {}
    for d in range(10):
        for colour, idx in (("green", 2), ("red", 3)):
            name = f"{digits[d]}.{colour}"
            composite(f, name, [(centred[d], 0, 0)], ADV)
            layers[name] = [(centred[d], idx)]
            coloured[(d, colour)] = name

    bg = rect_glyph(f, "ean.bg", left, GUARD_Y - 30,
                    left + code_w, BAR_TOP + 30, 0)

    # bar twins per position. Module index includes the left quiet zone:
    # guardL 11-13, left digits 14-55, centre 56-60, right 61-102,
    # guardR 103-105.
    twins = {}   # (pos, key) -> glyph name; key varies by position
    def make_twin(pos, key, digit, colour_idx, slices, with_bg=False):
        # slices are in token module coordinates; shift to digit origin
        shift = -(pos - 1) * ADV
        bars = bars_glyph(f, f"ean.bars{pos}_{key}", slices, left + shift)
        name = f"{digits[digit]}.ean{pos}_{key}"
        composite(f, name, [(centred[digit], 0, 0), (bars, 0, 0)], ADV)
        lay = ([(bg, 1)] if with_bg else []) + [(bars, 0),
                                               (centred[digit], colour_idx)]
        layers[name] = lay
        twins[(pos, key)] = name
        return name

    for d1 in range(10):   # pos 1: left guard + background
        make_twin(1, d1, d1, 0, [(QUIET_L, "101", True)], with_bg=True)
    for pos in range(2, 8):   # left six: L or G pattern
        for pattern, table in (("L", L), ("G", G)):
            for d in range(10):
                make_twin(pos, f"{pattern}{d}", d, 0,
                          [(QUIET_L + 3 + (pos - 2) * 7, table[d], False)])
    for pos in range(8, 13):  # right six except last: R pattern
        for d in range(10):
            slices = [(QUIET_L + 3 + 42 + 5 + (pos - 8) * 7, R[d], False)]
            if pos == 8:      # centre guard rides on digit 8
                slices.append((QUIET_L + 3 + 42, "01010", True))
            make_twin(pos, d, d, 0, slices)
    for colour, idx in (("green", 2), ("red", 3)):   # pos 13 + right guard
        for d in range(10):
            make_twin(13, f"{colour}{d}", d, idx,
                      [(QUIET_L + 3 + 42 + 5 + 35, R[d], False),
                       (QUIET_L + 92, "101", True)])

    # ---- feature file ----
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, " ")) if g]
    opening = spaces + [glyph_for(f, c) for c in "([{„“‚‘\"«:;"
                        if glyph_for(f, c)]
    boundary = spaces + [glyph_for(f, c) for c in ".,!?;:)]}\"/”’"
                         if glyph_for(f, c)]
    fea = f"@open = [{' '.join(opening)}];\n@bnd = [{' '.join(boundary)}];\n"
    fea += f"@plain = [{' '.join(digits)}];\n"
    # value classes: every glyph that can stand for digit d mid-shaping
    value = {d: [digits[d]] for d in range(10)}
    for d in range(10):
        value[d] += [state(d, s, w) for s in range(10) for w in (1, 3)]
        value[d] += [coloured[(d, "green")], coloured[(d, "red")]]
        value[d].append(twins[(1, d)])
        for pos in range(2, 8):
            value[d] += [twins[(pos, f"L{d}")], twins[(pos, f"G{d}")]]
        for pos in range(8, 13):
            value[d].append(twins[(pos, d)])
        value[d] += [twins[(13, f"green{d}")], twins[(13, f"red{d}")]]
    for d in range(10):
        fea += f"@val{d} = [{' '.join(value[d])}];\n"
        fea += (f"@tgt{d} = [{' '.join(state(d, s, w) for s in range(10) for w in (1, 3))}];\n")
    fea += f"@any = [{' '.join(g for d in range(10) for g in value[d])}];\n"
    for s in range(10):
        for w in (1, 3):
            fea += (f"@state{s}w{w} = "
                    f"[{' '.join(state(d, s, w) for d in range(10))}];\n")

    # stage 1: first digit of an exactly-13 run starts the sum
    fea += "lookup EanStart {\n"
    for d in range(10):
        fea += (f"  sub @open {digits[d]}' " + "@plain " * 12 +
                f"@bnd by {state(d, d % 10, 3)};\n")
    fea += "} EanStart;\n"
    # stage 2: propagate the weighted sum left to right
    fea += "lookup EanPropagate {\n"
    for s in range(10):
        for w in (1, 3):
            for d in range(10):
                fea += (f"  sub @state{s}w{w} {digits[d]}' "
                        f"by {state(d, (s + w * d) % 10, 4 - w)};\n")
    fea += "} EanPropagate;\n"
    # stage 3: colour the check digit (13th: next weight would be 3)
    fea += "lookup EanCheck {\n"
    for d in range(10):
        for s in range(10):
            colour = "green" if s == 0 else "red"
            fea += f"  sub {state(d, s, 3)}' @bnd by {coloured[(d, colour)]};\n"
    fea += "} EanCheck;\n"
    # stage 4: bar slices, one lookup per first digit (parity source)
    lookups = ["EanStart", "EanPropagate", "EanCheck"]
    nrules = 0
    for d1 in range(10):
        lname = f"EanBars{d1}"
        lookups.append(lname)
        fea += f"lookup {lname} {{\n"
        for pos in range(1, 14):
            pre = " ".join([f"@val{d1}"] + ["@any"] * (pos - 2)) if pos > 1 else ""
            post = " ".join(["@any"] * (13 - pos))
            for d in range(10):
                if pos == 1:
                    if d != d1:
                        continue
                    target, twin = f"@tgt{d}'", twins[(1, d)]
                    fea += f"  sub @open {target} {post} @bnd by {twin};\n"
                    nrules += 1
                elif pos < 8:
                    pattern = PARITY[d1][pos - 2]
                    fea += (f"  sub @open {pre} @tgt{d}' {post} @bnd "
                            f"by {twins[(pos, f'{pattern}{d}')]};\n")
                    nrules += 1
                elif pos < 13:
                    fea += (f"  sub @open {pre} @tgt{d}' {post} @bnd "
                            f"by {twins[(pos, d)]};\n")
                    nrules += 1
                else:
                    for colour in ("green", "red"):
                        fea += (f"  sub @open {pre} {coloured[(d, colour)]}' "
                                f"@bnd by {twins[(13, f'{colour}{d}')]};\n")
                        nrules += 1
        fea += f"}} {lname};\n"
    print("barcode bar rules", nrules)
    fea += ("feature calt {\n" + "".join(f"  lookup {n};\n" for n in lookups)
            + "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [INK, WHITE, GREEN, RED])
    fix_component_flags(f)
    round_coords(f)
    rename(f, family)
    f["hhea"].ascent = max(f["hhea"].ascent, BAR_TOP + 90)
    f["OS/2"].sTypoAscender = max(f["OS/2"].sTypoAscender, BAR_TOP + 90)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, BAR_TOP + 90)
    f.save(out_path)
    return out_path


LINES = ["EAN 5901234123457 ",
         "EAN 5901234123458 ",
         "EAN 4006381333931 ",
         "EAN 8594001234561 "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Barcode")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Barcode.ttf"))
    ap.add_argument("--family", default="SmartOT Barcode")
    args = ap.parse_args()
    print(build_barcode(args.base, args.out, args.family))
