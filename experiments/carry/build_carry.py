#!/usr/bin/env python3
"""Carry: real bounded column-wise decimal addition using reverse GSUB.

No whole operands, sums, or strings of results are enumerated. The glyph at
each right-hand column stores that digit's output and outgoing carry bit;
the next column to its left reads that bit in one reverse-chaining lookup.
"""
import argparse
from pathlib import Path
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (add_glyph, composite, glyph_for, load, rename,
                             set_colr, GREEN, BLUE, fea_class,
                             addOpenTypeFeaturesFromString)

MAX_WIDTH = 5


def state(b, result, carry, lead=False):
    return f"carry.b{b}.r{result}.c{carry}.l{int(lead and carry)}"


def build_carry(base_path, out_path, family="SmartOT Carry"):
    f = load(base_path)
    digits = [glyph_for(f, str(i)) for i in range(10)]
    original = f["glyf"]
    glyphset = f.getGlyphSet()
    a, d, opening, closing, plus = [glyph_for(f, x) for x in "ad[]+"]
    layers = {}
    records = {}
    for g in digits:
        rec = DecomposingRecordingPen(glyphset)
        glyphset[g].draw(rec)
        records[g] = rec

    def scaled(name, g, scale, center, y, adv):
        pen = TTGlyphPen(None)
        x = center - f["hmtx"][g][0] * scale / 2
        records[g].replay(TransformPen(pen, (scale, 0, 0, scale, x, y)))
        glyph = pen.glyph()
        glyph.recalcBounds(original)
        return add_glyph(f, name, glyph, adv, glyph.xMin)

    for width in range(1, MAX_WIDTH + 1):
        composite(f, f"carry.open{width}", [(opening, 0, 0)],
                  f["hmtx"][opening][0])

    states = {0: set(), 1: set()}
    # A complete one-digit transition table. All state glyphs retain the
    # original B digit at its original advance and foreground ink.
    for b, g in enumerate(digits):
        adv = f["hmtx"][g][0]
        carry_mark = scaled(f"carry.mark{b}", digits[1], .23, adv - 62, 760, adv)
        overflow = scaled(f"carry.overflow{b}", digits[1], .58,
                          -165, -490, adv)
        for result, rg in enumerate(digits):
            annotation = scaled(f"carry.answer{b}.{result}", rg, .58,
                                adv / 2, -490, adv)
            for carry in (0, 1):
                for lead in ((False, True) if carry else (False,)):
                    name = state(b, result, carry, lead)
                    components = [(g, 0, 0), (annotation, 0, 0)]
                    color_layers = [(g, 0xFFFF), (annotation, 0)]
                    if carry:
                        components.append((carry_mark, 0, 0))
                        color_layers.append((carry_mark, 1))
                    if lead:
                        components.append((overflow, 0, 0))
                        color_layers.append((overflow, 0))
                    composite(f, name, components, adv)
                    twin = f["glyf"][name]
                    twin.recalcBounds(original)
                    f["hmtx"][name] = (adv, twin.xMin)
                    states[carry].add(name)
                    layers[name] = color_layers

    # Restrict activation to stand-alone, explicitly delimited expressions.
    # Digits and word/combining characters adjacent to either delimiter
    # are not a boundary; punctuation and whitespace are.
    word = sorted({g for cp, g in f.getBestCmap().items()
                   if unicodedata.category(chr(cp))[0] in "LMN"
                   or unicodedata.category(chr(cp)) == "Pc"})
    fea = "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
    fea += fea_class("DIGITS", digits) + fea_class("Word", word)
    for carry in (0, 1):
        fea += fea_class(f"Carry{carry}", sorted(states[carry]))
    fea += fea_class("Solved", sorted(states[0] | states[1]))
    fea += "feature calt {\n  lookup Gate {\n"
    fea += f"    ignore sub @Word {a} {d} {d} {opening}';\n"
    for width in range(1, MAX_WIDTH + 1):
        field = " ".join(["@DIGITS"] * width)
        fea += (f"    ignore sub {a} {d} {d} {opening}' {field} "
                f"{plus} {field} {closing} @Word;\n")
        fea += (f"    sub {a} {d} {d} {opening}' {field} "
                f"{plus} {field} {closing} by carry.open{width};\n")
    fea += "  } Gate;\n  lookup Compute {\n"
    # Single reverse lookup scans right to left. At the units digit the
    # closing delimiter supplies implicit carry zero. At each higher column
    # the immediately following solved B digit supplies its outgoing bit.
    for width in range(1, MAX_WIDTH + 1):
        for column in range(width):
            suffix = width - 1 - column
            for aval, ag in enumerate(digits):
                before = [f"carry.open{width}"]
                before += ["@DIGITS"] * column + [ag] + ["@DIGITS"] * suffix
                before += [plus] + ["@DIGITS"] * column
                for incoming in ((0, 1) if suffix else (0,)):
                    after = ([f"@Carry{incoming}"] + ["@Solved"] * (suffix - 1)
                             if suffix else []) + [closing]
                    outputs = []
                    for bval in range(10):
                        sum_digit = aval + bval + incoming
                        outputs.append(state(bval, sum_digit % 10, sum_digit // 10,
                                             lead=(column == 0)))
                    fea += ("    rsub " + " ".join(before + ["@DIGITS'"] + after)
                            + " by [" + " ".join(outputs) + "];\n")
    fea += "  } Compute;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea, tables={"GSUB"})
    set_colr(f, layers, [GREEN, BLUE])
    # Reserve the answer row in default line metrics, rather than draw into
    # the next line. Original glyph outlines and advances are not changed.
    f["hhea"].descent = min(f["hhea"].descent, -520)
    f["OS/2"].sTypoDescender = min(f["OS/2"].sTypoDescender, -520)
    f["OS/2"].usWinDescent = max(f["OS/2"].usWinDescent, 520)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", default=ROOT / "base/SmartOT-Base.ttf")
    p.add_argument("--out", default=HERE / "SmartOT-Carry.ttf")
    p.add_argument("--family", default="SmartOT Carry")
    args = p.parse_args()
    print(build_carry(args.base, args.out, args.family))
