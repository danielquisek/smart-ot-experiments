#!/usr/bin/env python3
"""SmartOT Data: amounts, currency and units colour with sign (calt + COLR).

Negative numbers render red, sign and digits together, and a following
currency/unit (K\u010d, CZK, EUR, USD, \u20ac, $, \u00a3, ks, kg, km,
cm, mm, ml) or % colours with the amount; a currency symbol before the
amount (-$50) works too. Positive percentages render green with a tiny
bar under the %, as do positive amounts before a unit/currency. Ranges
and compounds (3-5, e-mail) keep an ink hyphen: only a free-standing
minus before a digit counts as a sign. Text layer untouched.

Limits: pattern table, not parsing -- percent amounts colour up to
three digits (plus a decimal comma form), unit amounts up to four
digits (plus decimal-comma forms); longer numbers colour only
partially. Only the listed units/currencies colour, and a minus after
a letter or digit is always treated as a hyphen, never a sign.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (RED, GREEN, load, glyph_for, composite,
                             rect_glyph, set_colr, rename, letters_of,
                             fea_class)


def build_data(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    digits = [glyph_for(f, c) for c in "0123456789"]
    minus = glyph_for(f, "-")
    uminus = glyph_for(f, "\u2212")  # proper minus sign
    endash = glyph_for(f, "–")
    percent = glyph_for(f, "%")
    comma = glyph_for(f, ",")
    period = glyph_for(f, ".")
    space = glyph_for(f, " ")
    letters = letters_of(f)

    layers = {}
    # red twins for minus + digits + separators (negative numbers)
    neg_sources = [g for g in [minus, uminus, endash] + digits + [comma, period] if g]
    for g in neg_sources:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.neg", [(g, 0, 0)], adv)
        layers[f"{g}.neg"] = [(g, 0)]
    # green twins for digits before % (positive share), % gets a tiny bar under it
    for g in digits:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.pos", [(g, 0, 0)], adv)
        layers[f"{g}.pos"] = [(g, 1)]
    if percent:
        adv, lsb = f["hmtx"][percent]
        bar = "percent.bar"
        rect_glyph(f, bar, lsb, -int(0.09 * upm), adv - lsb, -int(0.09 * upm) + max(20, int(0.035 * upm)), adv)
        composite(f, "percent.data", [(percent, 0, 0), (bar, 0, 0)], adv)
        layers["percent.data"] = [(percent, 1), (bar, 1)]
        composite(f, "percent.neg", [(percent, 0, 0), (bar, 0, 0)], adv)
        layers["percent.neg"] = [(percent, 0), (bar, 0)]
    # protected dash (ranges 3-5 / 3–5, compounds) renders normally
    for g in (minus, uminus, endash):
        if g:
            composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    # currency + unit glyphs get green/red twins (Kč, €, $, £, CZK, EUR,
    # USD, ks, kg, km) so the unit colours with its amount
    unit_seqs = []
    unit_glyphs = []
    for seq in ["Kč", "CZK", "EUR", "USD", "€", "$", "£",
                "ks", "kg", "km", "cm", "mm", "ml"]:
        glyphs = [glyph_for(f, c) for c in seq]
        if all(glyphs):
            unit_seqs.append(glyphs)
            for g in glyphs:
                if g not in unit_glyphs:
                    unit_glyphs.append(g)
    for g in unit_glyphs:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.pos", [(g, 0, 0)], adv)
        layers[f"{g}.pos"] = [(g, 1)]
        composite(f, f"{g}.neg", [(g, 0, 0)], adv)
        layers[f"{g}.neg"] = [(g, 0)]

    fea = fea_class("digits", digits)
    fea += fea_class("letters", letters)
    fea += "lookup toNeg {\n" + "".join(f"  sub {g} by {g}.neg;\n" for g in neg_sources) + "} toNeg;\n"
    fea += "lookup toPos {\n" + "".join(f"  sub {g} by {g}.pos;\n" for g in digits) + "} toPos;\n"
    fea += "lookup toPosUnit {\n" + "".join(f"  sub {g} by {g}.pos;\n" for g in unit_glyphs) + "} toPosUnit;\n"
    fea += "lookup toNegUnit {\n" + "".join(f"  sub {g} by {g}.neg;\n" for g in unit_glyphs) + "} toNegUnit;\n"
    if percent:
        fea += f"lookup pctBar {{ sub {percent} by percent.data; }} pctBar;\n"
        fea += f"lookup pctNeg {{ sub {percent} by percent.neg; }} pctNeg;\n"
        fea += f"lookup keepSpace {{ sub {space} by {space}; }} keepSpace;\n"
    minus_cls = " ".join(g for g in [minus, uminus, endash] if g)
    fea += "feature calt {\n"
    # protect hyphens after a digit/letter first (3-5 range, e-mail), so only
    # a free-standing minus before a digit counts as a negative sign
    fea += "lookup protectHyphen {\n"
    for g in (minus, uminus, endash):
        if g:
            fea += f"  sub @digits {g}' by {g}.safe;\n"
            fea += f"  sub @letters {g}' by {g}.safe;\n"
    fea += "} protectHyphen;\n  lookup protectHyphen;\n"
    # negative: minus (not preceded by digit/letter, so 3-5 ranges stay black) + digit,
    # then propagate red through following digits/separators
    fea += f"  sub [{minus_cls}]' lookup toNeg @digits;\n"
    neg_glyphs = [f"{g}.neg" for g in neg_sources + unit_glyphs]
    fea += fea_class("negg", neg_glyphs)
    fea += fea_class("posg", [f"{g}.pos" for g in digits + unit_glyphs])
    # minus before a currency symbol: -$400 / -€400
    for seq in unit_seqs:
        if len(seq) == 1 and seq[0] in [glyph_for(f, c) for c in "€$£"]:
            fea += (f"  sub [{minus_cls}]' lookup toNeg {seq[0]}' "
                    f"lookup toNegUnit @digits;\n")
    fea += "  sub @negg @digits' lookup toNeg;\n"
    if comma:
        fea += f"  sub @negg {comma}' lookup toNeg @digits;\n"
    if period:
        fea += f"  sub @negg {period}' lookup toNeg @digits;\n"
    # percent: digit(s) before % green, % barred. Czech style allows a space
    # before % (12,5 % = twelve point five percent), so handle both.
    if percent:
        fea += f"  sub @negg space {percent}' lookup pctNeg;\n"
        fea += f"  sub @negg {percent}' lookup pctNeg;\n"
        fea += f"  sub @digits' lookup toPos space' lookup keepSpace {percent}' lookup pctBar;\n"
        fea += f"  sub @digits' lookup toPos {percent}' lookup pctBar;\n"
        fea += f"  sub @digits' lookup toPos @digits space {percent};\n"
        fea += f"  sub @digits' lookup toPos @digits {percent};\n"
        fea += f"  sub @digits' lookup toPos @digits @digits space {percent};\n"
        fea += f"  sub @digits' lookup toPos @digits @digits {percent};\n"
        if comma:
            fea += f"  sub @digits' lookup toPos {comma} @digits space {percent};\n"
            fea += f"  sub @digits' lookup toPos {comma} @digits {percent};\n"
    # currency/units after an amount: 400 Kč, -400 Kč, 25 €, 3 kg
    for seq in unit_seqs:
        marked_pos = " ".join(f"{g}' lookup toPosUnit" for g in seq)
        marked_neg = " ".join(f"{g}' lookup toNegUnit" for g in seq)
        plain = " ".join(seq)
        fea += f"  sub @negg space {marked_neg};\n"
        fea += f"  sub @negg {marked_neg};\n"
        # colour the amount digits green (walk back from the unit)
        for dist in range(4):
            mid = " ".join(["@digits"] * dist)
            fea += f"  sub @digits' lookup toPos {mid} space {plain};\n".replace("  ", " ")
            fea += f"  sub @digits' lookup toPos {mid} {plain};\n".replace("  ", " ")
        if comma:
            fea += f"  sub @digits' lookup toPos {comma} @digits space {plain};\n"
            fea += f"  sub @digits' lookup toPos @digits {comma} @digits space {plain};\n"
        # colour the unit itself when it follows a plain or green amount
        fea += f"  sub @digits space {marked_pos};\n"
        fea += f"  sub @digits {marked_pos};\n"
        fea += f"  sub @posg space {marked_pos};\n"
    # currency symbol before an amount: $400, €25 (green, propagates)
    for seq in unit_seqs:
        if len(seq) == 1 and seq[0] in [glyph_for(f, c) for c in "€$£"]:
            fea += f"  sub {seq[0]}' lookup toPosUnit @digits;\n"
    fea += "  sub @posg @digits' lookup toPos;\n"
    if comma:
        fea += f"  sub @posg {comma}' lookup toPos @digits;\n"
        # comma.pos twin for the rule above
        if f"{comma}.pos" not in layers:
            composite(f, f"{comma}.pos", [(comma, 0, 0)], f["hmtx"][comma][0])
            layers[f"{comma}.pos"] = [(comma, 1)]
            fea = fea.replace("} toPos;\n",
                              f"  sub {comma} by {comma}.pos;\n}} toPos;\n", 1)
    fea += "} calt;\n"
    # classes must be defined before use: rebuild with negg up top
    fea = fea_class("negg", neg_glyphs) + fea
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [RED, GREEN])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Data")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Data.ttf"))
    ap.add_argument("--family", default="SmartOT Data")
    args = ap.parse_args()
    print(build_data(args.base, args.out, args.family))
