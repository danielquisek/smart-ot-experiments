#!/usr/bin/env python3
"""SmartOT Data: amounts, currency and units colour with sign (calt + COLR).

Negative numbers render red, sign and digits together, and a following
currency/unit (Kč, CZK, EUR, USD, €, $, £, ks, kg, km, cm, mm, ml) or %
colours with the amount; a currency symbol before the amount (-$50,
€ 25) works too. Positive percentages render green with a tiny bar
under the %, as do positive amounts before a unit/currency. Amount
colouring walks backwards from the unit/% (repeated lookups), so
grouped/decimal amounts colour fully: "12,5 %", "1 000,50 Kč",
"12 500 000 Kč", and red propagates through thousands spaces
("-1 000 Kč"). A non-breaking space works as amount separator
("400\\u00a0Kč"). Ranges keep an ink hyphen (3-5 ks colours the digits
and unit, not the hyphen); a correct en-dash range colours the dash
too (3–5 ks green, -3–5 ks red). Only a free-standing minus before a
digit counts as a sign, so compounds (e-mail) stay ink. Text layer
untouched.

Limits: pattern table, not parsing -- only the listed units/currencies
colour, the backward walk caps amount length at about 16 glyphs, and a
minus after a letter or digit is always treated as a hyphen, never a
sign.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (RED, GREEN, load, glyph_for, composite,
                             rect_glyph, set_colr, rename, letters_of,
                             fea_class)

I_RED, I_GREEN = 0, 1


def build_data(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    digits = [glyph_for(f, c) for c in "0123456789"]
    hyphen = glyph_for(f, "-")
    uminus = glyph_for(f, "−")  # proper minus sign
    endash = glyph_for(f, "–")
    percent = glyph_for(f, "%")
    comma = glyph_for(f, ",")
    period = glyph_for(f, ".")
    space = glyph_for(f, " ")
    nbsp = glyph_for(f, "\u00a0")
    letters = letters_of(f)
    layers = {}

    def twin(g, suffix, colour):
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.{suffix}", [(g, 0, 0)], adv)
        layers[f"{g}.{suffix}"] = [(g, colour)]

    # red twins for minus + digits + separators (negative numbers)
    neg_sources = [g for g in [hyphen, uminus, endash] + digits + [comma, period] if g]
    for g in neg_sources:
        twin(g, "neg", I_RED)
    # green twins for digits/separators (positive amounts)
    for g in digits + [comma, period, endash]:
        if g:
            twin(g, "pos", I_GREEN)
    if percent:
        adv, lsb = f["hmtx"][percent]
        bar = "percent.bar"
        rect_glyph(f, bar, lsb, -int(0.09 * upm), adv - lsb,
                   -int(0.09 * upm) + max(20, int(0.035 * upm)), adv)
        composite(f, "percent.data", [(percent, 0, 0), (bar, 0, 0)], adv)
        layers["percent.data"] = [(percent, I_GREEN), (bar, I_GREEN)]
        composite(f, "percent.neg", [(percent, 0, 0), (bar, 0, 0)], adv)
        layers["percent.neg"] = [(percent, I_RED), (bar, I_RED)]
    # protected dash (ranges 3-5 / 3–5, compounds) renders normally
    for g in (hyphen, uminus, endash):
        if g:
            composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    # currency + unit glyphs get green/red twins so the unit colours
    # with its amount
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
        twin(g, "pos", I_GREEN)
        twin(g, "neg", I_RED)

    fea = ""
    fea += fea_class("letters", letters)
    fea += fea_class("digits", digits)
    fea += fea_class("sep", [g for g in (space, nbsp) if g])
    negg = [f"{g}.neg" for g in neg_sources + unit_glyphs]
    posg = ([f"{g}.pos" for g in digits + unit_glyphs]
            + [f"{comma}.pos", f"{period}.pos", f"{endash}.pos"])
    fea += fea_class("negg", negg)
    fea += fea_class("posg", posg)
    fea += fea_class("digitPos", [f"{g}.pos" for g in digits])
    fea += fea_class("negNum", [f"{g}.neg" for g in digits + [comma, period]])
    symbol_glyphs = [g for g in (glyph_for(f, c) for c in "€$£") if g]
    fea += fea_class("symbolPos", [f"{g}.pos" for g in symbol_glyphs])
    fea += fea_class("symbolNeg", [f"{g}.neg" for g in symbol_glyphs])

    # nested lookups first; chained lookups are defined further down in
    # application order (HarfBuzz applies a feature's lookups in
    # LookupList index order = definition order)
    fea += "lookup toNeg {\n" + "".join(
        f"  sub {g} by {g}.neg;\n" for g in neg_sources) \
        + f"  sub {endash}.safe by {endash}.neg;\n" + "} toNeg;\n"
    fea += "lookup toPos {\n" + "".join(
        f"  sub {g} by {g}.pos;\n" for g in digits + [comma, period, endash]) \
        + f"  sub {endash}.safe by {endash}.pos;\n" + "} toPos;\n"
    fea += "lookup toPosUnit {\n" + "".join(
        f"  sub {g} by {g}.pos;\n" for g in unit_glyphs) + "} toPosUnit;\n"
    fea += "lookup toNegUnit {\n" + "".join(
        f"  sub {g} by {g}.neg;\n" for g in unit_glyphs) + "} toNegUnit;\n"
    if percent:
        fea += f"lookup pctBar {{ sub {percent} by percent.data; }} pctBar;\n"
        fea += f"lookup pctNeg {{ sub {percent} by percent.neg; }} pctNeg;\n"
    fea += ("lookup keepSpace {\n"
            f"  sub {space} by {space};\n"
            + (f"  sub {nbsp} by {nbsp};\n" if nbsp else "")
            + "} keepSpace;\n")
    # protect hyphens/dashes after a digit/letter (3-5 range, e-mail), so
    # only a free-standing minus before a digit counts as a negative sign
    protect_fea = "lookup protectMinus {\n"
    for g in (hyphen, uminus, endash):
        if g:
            protect_fea += f"  sub @digits {g}' by {g}.safe;\n"
            protect_fea += f"  sub @letters {g}' by {g}.safe;\n"
    protect_fea += "} protectMinus;\n"

    data_rules = []
    minus_cls = " ".join(g for g in [hyphen, uminus, endash] if g)
    # negative sign (unprotected hyphen/en dash) + digit or currency symbol
    data_rules.append(
        f"  sub [{minus_cls}]' lookup toNeg @digits' lookup toNeg;\n")
    symbol_seqs = [s for s in unit_seqs if len(s) == 1
                   and s[0] in symbol_glyphs]
    for seq in symbol_seqs:
        data_rules.append(
            f"  sub [{minus_cls}]' lookup toNeg {seq[0]}' "
            f"lookup toNegUnit @digits' lookup toNeg;\n")
        data_rules.append(
            f"  sub [{minus_cls}]' lookup toNeg {seq[0]}' "
            f"lookup toNegUnit @sep @digits;\n")
    # red propagation through digits/separators/thousands spaces/ranges
    data_rules.append("  sub @negg @digits' lookup toNeg;\n")
    data_rules.append(f"  sub @negg {comma}' lookup toNeg @digits;\n")
    data_rules.append(f"  sub @negg {period}' lookup toNeg @digits;\n")
    data_rules.append("  sub @negNum @sep @digits' lookup toNeg;\n")
    data_rules.append("  sub @symbolNeg @sep @digits' lookup toNeg;\n")
    data_rules.append(f"  sub @negg {endash}.safe' lookup toNeg @digits;\n")
    # negative percent / units (space, NBSP or glued)
    if percent:
        data_rules.append(f"  sub @negg @sep {percent}' lookup pctNeg;\n")
        data_rules.append(f"  sub @negg {percent}' lookup pctNeg;\n")
    for glyphs in unit_seqs:
        marked = " ".join(f"{g}' lookup toNegUnit" for g in glyphs)
        data_rules.append(f"  sub @negg @sep {marked};\n")
        data_rules.append(f"  sub @negg {marked};\n")
    # positive percent: colour digit before % (backward walk does the rest)
    if percent:
        data_rules.append(
            f"  sub @digits' lookup toPos @sep' lookup keepSpace "
            f"{percent}' lookup pctBar;\n")
        data_rules.append(
            f"  sub @digits' lookup toPos {percent}' lookup pctBar;\n")
    # positive units after an amount: colour last digit + unit (two rules:
    # marked glyphs must form one contiguous run in a chained rule)
    for glyphs in unit_seqs:
        marked = " ".join(f"{g}' lookup toPosUnit" for g in glyphs)
        plain = " ".join(glyphs)
        data_rules.append(f"  sub @digits' lookup toPos @sep {plain};\n")
        data_rules.append(f"  sub @digitPos @sep {marked};\n")
        data_rules.append(f"  sub @digits @sep {marked};\n")
        data_rules.append(f"  sub @digits' lookup toPos {plain};\n")
        data_rules.append(f"  sub @digitPos {marked};\n")
        data_rules.append(f"  sub @digits {marked};\n")
    # currency symbol before an amount: $400, € 25
    for seq in symbol_seqs:
        data_rules.append(
            f"  sub {seq[0]}' lookup toPosUnit @digits' lookup toPos;\n")
        data_rules.append(
            f"  sub {seq[0]}' lookup toPosUnit @sep @digits;\n")
        data_rules.append(
            f"  sub {seq[0]} @sep @digits' lookup toPos;\n")
    # green forward propagation (currency-first amounts, decimals)
    data_rules.append("  sub @posg @digits' lookup toPos;\n")
    data_rules.append(f"  sub @posg {comma}' lookup toPos @digits;\n")
    data_rules.append(f"  sub @posg {period}' lookup toPos @digits;\n")
    data_rules.append("  sub @digitPos @sep @digits' lookup toPos;\n")
    data_rules.append("  sub @symbolPos @sep @digits' lookup toPos;\n")
    # backward walk: colour the rest of a positive amount, one glyph per
    # pass, leftwards from the coloured digit/unit. Range dashes: the
    # hyphen stays ink, a correct en dash turns green.
    back_rules = (
        "  sub @digits' lookup toPos @posg;\n"
        f"  sub {comma}' lookup toPos @posg;\n"
        f"  sub {period}' lookup toPos @posg;\n"
        "  sub @digits' lookup toPos @sep @posg;\n"
        f"  sub @digits' lookup toPos {hyphen}.safe @posg;\n"
        f"  sub @digits' lookup toPos {endash}.safe @posg;\n"
        f"  sub @posg {endash}.safe' lookup toPos @posg;\n"
    )
    n_back = 16
    fea += protect_fea
    fea += "lookup dataCheck {\n" + "".join(data_rules) + "} dataCheck;\n"
    for i in range(n_back):
        fea += f"lookup posBack{i} {{\n{back_rules}}} posBack{i};\n"
    fea += ("feature calt {\n"
            "  lookup protectMinus;\n"
            "  lookup dataCheck;\n"
            + "".join(f"  lookup posBack{i};\n" for i in range(n_back))
            + "} calt;\n")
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
