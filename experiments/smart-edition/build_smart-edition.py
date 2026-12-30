#!/usr/bin/env python3
"""SmartOT SmartEdition: Czech typographic lint + data colouring
combined in ONE calt feature, with conflicts resolved deliberately:

  * Order: Lint runs first, Data second.
  * Hyphen range "3-5 ks": Lint wins the hyphen (red warn underline,
    should be an en dash) while Data still colours 3, 5 and ks green —
    both messages visible at once. Correct "3–5 ks" colours the en dash
    green too. (This also fixes Data's en-dash bug: a range dash after a
    digit is protected, so it no longer turns the range red/negative.)
  * Glued currency "400Kč": Lint flags the K red and the amount stays
    black — fix the spacing ("400 Kč") and it colours green.
  * Unit letters Lint protects (the s in ks, Z/K in CZK, U in EUR...)
    still colour with the amount via .safe -> .pos/.neg mappings.
  * Double space in an amount "400  Kč": pink flag on the extra space,
    amount and unit still colour.
  * Amount colouring walks backwards from the unit/% (repeated lookups),
    so grouped/decimal amounts colour fully: "12,5 %", "1 000,50 Kč",
    "12 500 000 Kč" (the old Data left leading digits black).
  * Non-breaking space works as amount separator: "400\\u00a0Kč" green,
    and of course "v\\u00a0Praze" is not flagged.

Palette: red (lint + negative), pink (flagged space), green (positive).
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import itertools
import os
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, cmap, glyph_for, composite, rect_glyph,
                              frame_glyph, set_colr, rename, letters_of,
                              fea_class)

RED = (0xD9, 0x2B, 0x2B, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
I_RED, I_PINK, I_GREEN = 0, 1, 2


def build_smart(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    cm = cmap(f)
    letters = letters_of(f)
    digits = [glyph_for(f, c) for c in "0123456789"]
    space = glyph_for(f, " ")
    nbsp = glyph_for(f, "\u00a0")
    space_adv = f["hmtx"][space][0]
    hyphen, endash = glyph_for(f, "-"), glyph_for(f, "–")
    uminus = glyph_for(f, "\u2212")
    percent, comma, period = (glyph_for(f, c) for c in "%,.")
    layers = {}

    def twin(g, suffix, colour, extra=None):
        adv = f["hmtx"][g][0]
        name = f"{g}.{suffix}"
        comps = [(g, 0, 0)] + ([(extra, 0, 0)] if extra else [])
        composite(f, name, comps, adv)
        layers[name] = [(g, colour)] + ([(extra, colour)] if extra else [])
        return name

    # ================= Lint glyphs (from build_lint) =================
    prep_chars = "vkszo uai".replace(" ", "") + "VKSZO UAI".replace(" ", "")
    prep = [g for g in (glyph_for(f, c) for c in prep_chars) if g]
    quotes = [g for g in (glyph_for(f, c) for c in "„“‚‘«\"'(") if g]
    bar_y = -int(0.09 * upm)
    bar_t = max(20, int(0.035 * upm))

    def warn_twin(g):
        if f"{g}.warn" in layers:
            return
        adv, lsb = f["hmtx"][g]
        bar = f"{g}.warnbar"
        rect_glyph(f, bar, max(0, lsb - 10), bar_y,
                   min(adv, adv - lsb + 10) if adv - lsb > lsb else adv,
                   bar_y + bar_t, adv)
        twin(g, "warn", I_RED, extra=bar)

    for g in prep:
        warn_twin(g)
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    inset = max(4, int(0.004 * upm))
    rect_glyph(f, "space.warnfill", inset, -int(0.14 * upm),
               space_adv - inset, int(0.62 * upm), space_adv)
    frame_glyph(f, "space.warnframe", inset, -int(0.14 * upm),
                space_adv - inset, int(0.62 * upm),
                max(10, int(0.014 * upm)), space_adv)
    rect_glyph(f, "space.warnbar", 0, bar_y, space_adv, bar_y + bar_t, space_adv)
    composite(f, "space.warn",
              [("space.warnframe", 0, 0), ("space.warnbar", 0, 0)], space_adv)
    layers["space.warn"] = [("space.warnfill", I_PINK),
                            ("space.warnframe", I_PINK),  # frame only as mono fallback outline
                            ("space.warnbar", I_RED)]
    punct = {}
    for ch in '"-.,;:!?\'()':
        g = glyph_for(f, ch)
        if g:
            punct[ch] = g
            warn_twin(g)
    k_glyph, ccaron = glyph_for(f, "K"), glyph_for(f, "č")
    if k_glyph:
        warn_twin(k_glyph)

    # ================= Data glyphs (from build_data) =================
    neg_sources = [g for g in [hyphen, uminus, endash] + digits + [comma, period] if g]
    for g in neg_sources:
        twin(g, "neg", I_RED)
    for g in digits:
        twin(g, "pos", I_GREEN)
    twin(comma, "pos", I_GREEN)
    twin(period, "pos", I_GREEN)
    twin(endash, "pos", I_GREEN)
    if percent:
        adv, lsb = f["hmtx"][percent]
        rect_glyph(f, "percent.bar", lsb, bar_y, adv - lsb, bar_y + bar_t, adv)
        composite(f, "percent.data", [(percent, 0, 0), ("percent.bar", 0, 0)], adv)
        layers["percent.data"] = [(percent, I_GREEN), ("percent.bar", I_GREEN)]
        composite(f, "percent.neg", [(percent, 0, 0), ("percent.bar", 0, 0)], adv)
        layers["percent.neg"] = [(percent, I_RED), ("percent.bar", I_RED)]
    # protected minus/dash (ranges, compounds) render normally
    for g in (hyphen, uminus, endash):
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    # endash.safe can still turn red inside a negative range (-3–5)
    layers[f"{endash}.neg"] = [(endash, I_RED)]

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

    # unit sequence variants: letters after the first may have been
    # Lint-protected (.safe) because they follow a letter (ks, CZK, EUR)
    def seq_variants(glyphs):
        options = [[glyphs[0]]]
        for g in glyphs[1:]:
            opts = [g]
            if g in prep:
                opts.append(f"{g}.safe")
            options.append(opts)
        return [list(v) for v in itertools.product(*options)]

    # ================= feature file =================
    fea = ""
    fea += fea_class("letters", letters)
    fea += fea_class("lettersP", letters + [f"{g}.safe" for g in prep])
    fea += fea_class("prep", prep)
    fea += fea_class("next", letters + digits + quotes)
    fea += fea_class("digits", digits)
    upper = [g for cp, g in sorted(cm.items())
             if unicodedata.category(chr(cp)) == "Lu"]
    fea += fea_class("upper", upper)
    fea += fea_class("closingPunct",
                     [punct[c] for c in ".,!?;:)" if c in punct])
    fea += fea_class("sep", [g for g in (space, "space.warn", nbsp) if g])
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

    # --- nested lookups first; chained lookups are defined further down
    # in application order (HarfBuzz applies a feature's lookups in
    # LookupList index order = definition order, not feature-list order)
    protect_fea = "lookup protect {\n" + "".join(
        f"  sub @lettersP {g}' by {g}.safe;\n" for g in prep) + "} protect;\n"
    fea += "lookup flagPrep {\n" + "".join(
        f"  sub {g} by {g}.warn;\n" for g in prep) + "} flagPrep;\n"
    fea += f"lookup flagSpace {{ sub {space} by space.warn; }} flagSpace;\n"
    fea += "lookup flagPunct {\n" + "".join(
        f"  sub {g} by {g}.warn;\n" for g in punct.values()) + "} flagPunct;\n"
    fea += f"lookup flagK {{ sub {k_glyph} by {k_glyph}.warn; }} flagK;\n"
    fea += "lookup toNeg {\n" + "".join(
        f"  sub {g} by {g}.neg;\n" for g in neg_sources) \
        + f"  sub {endash}.safe by {endash}.neg;\n" + "} toNeg;\n"
    fea += "lookup toPos {\n" + "".join(
        f"  sub {g} by {g}.pos;\n" for g in digits + [comma, period, endash]) \
        + f"  sub {endash}.safe by {endash}.pos;\n" + "} toPos;\n"
    fea += "lookup toPosUnit {\n" + "".join(
        f"  sub {g} by {g}.pos;\n" + (f"  sub {g}.safe by {g}.pos;\n"
                                       if g in prep else "")
        for g in unit_glyphs) + "} toPosUnit;\n"
    fea += "lookup toNegUnit {\n" + "".join(
        f"  sub {g} by {g}.neg;\n" + (f"  sub {g}.safe by {g}.neg;\n"
                                       if g in prep else "")
        for g in unit_glyphs) + "} toNegUnit;\n"
    fea += f"lookup pctBar {{ sub {percent} by percent.data; }} pctBar;\n"
    fea += f"lookup pctNeg {{ sub {percent} by percent.neg; }} pctNeg;\n"
    fea += ("lookup keepSpace {\n"
            f"  sub {space} by {space};\n"
            "  sub space.warn by space.warn;\n"
            + (f"  sub {nbsp} by {nbsp};\n" if nbsp else "")
            + "} keepSpace;\n")
    protect_minus_fea = ("lookup protectMinus {\n"
            f"  sub @digits {hyphen}' by {hyphen}.safe;\n"
            f"  sub @lettersP {hyphen}' by {hyphen}.safe;\n"
            f"  sub @digits {endash}' by {endash}.safe;\n"
            f"  sub @digits {uminus}' by {uminus}.safe;\n"
            f"  sub @lettersP {uminus}' by {uminus}.safe;\n"
            f"  sub @lettersP {endash}' by {endash}.safe;\n"
            "} protectMinus;\n")

    # --- Lint rules (build_lint, unchanged) ---
    lint_rules = []
    lint_rules.append("  sub @prep' lookup flagPrep space' lookup flagSpace @next;\n")
    lint_rules.append("  sub space space' lookup flagSpace;\n")
    lint_rules.append("  sub space' lookup flagSpace @closingPunct;\n")
    if "(" in punct:
        lint_rules.append(f"  sub {punct['(']} space' lookup flagSpace;\n")
    if '"' in punct:
        lint_rules.append(f"  sub {punct['\"']}' lookup flagPunct;\n")
    if hyphen:
        lint_rules.append(f"  sub space {hyphen}' lookup flagPunct space;\n")
        lint_rules.append(f"  sub @digits {hyphen}' lookup flagPunct @digits;\n")
    if period:
        lint_rules.append(
            f"  sub {period}' lookup flagPunct {period}' lookup flagPunct "
            f"{period}' lookup flagPunct;\n")
    for ch in ",;:":
        if ch in punct:
            lint_rules.append(f"  sub {punct[ch]}' lookup flagPunct @letters;\n")
    if period:
        lint_rules.append(f"  sub {period}' lookup flagPunct @upper;\n")
    if k_glyph and ccaron:
        lint_rules.append(f"  sub @digits {k_glyph}' lookup flagK {ccaron};\n")

    # --- Data rules (build_data, adapted: sep class, safe-unit variants,
    #     backward amount walk, range-dash handling) ---
    sep_seqs = [["@sep"], [space, "space.warn"]]   # normal / double space
    data_rules = []
    # negative sign (unprotected hyphen/en dash) + digit or currency symbol
    data_rules.append(
        f"  sub [{hyphen} {uminus} {endash}]' lookup toNeg @digits' lookup toNeg;\n")
    symbol_seqs = [s for s in unit_seqs if len(s) == 1
                   and s[0] in [glyph_for(f, c) for c in "€$£"]]
    for seq in symbol_seqs:
        data_rules.append(
            f"  sub [{hyphen} {uminus} {endash}]' lookup toNeg {seq[0]}' "
            f"lookup toNegUnit @digits' lookup toNeg;\n")
        data_rules.append(
            f"  sub [{hyphen} {uminus} {endash}]' lookup toNeg {seq[0]}' "
            f"lookup toNegUnit @sep @digits;\n")
    # red propagation through digits/separators/thousands spaces/ranges
    data_rules.append("  sub @negg @digits' lookup toNeg;\n")
    data_rules.append(f"  sub @negg {comma}' lookup toNeg @digits;\n")
    data_rules.append(f"  sub @negg {period}' lookup toNeg @digits;\n")
    data_rules.append("  sub @negNum @sep @digits' lookup toNeg;\n")
    data_rules.append("  sub @symbolNeg @sep @digits' lookup toNeg;\n")
    data_rules.append(f"  sub @negg {hyphen}.warn @digits' lookup toNeg;\n")
    data_rules.append(f"  sub @negg {endash}.safe' lookup toNeg @digits;\n")
    # negative percent / units
    for sep in sep_seqs:
        sep_str = " ".join(sep)
        data_rules.append(
            f"  sub @negg {sep_str} {percent}' lookup pctNeg;\n")
    data_rules.append(f"  sub @negg {percent}' lookup pctNeg;\n")
    for glyphs in unit_seqs:
        for variant in seq_variants(glyphs):
            marked = " ".join(f"{g}' lookup toNegUnit" for g in variant)
            for sep in sep_seqs:
                data_rules.append(f"  sub @negg {' '.join(sep)} {marked};\n")
            data_rules.append(f"  sub @negg {marked};\n")
    # positive percent: colour digit before % (backward walk does the rest)
    for sep in sep_seqs:
        sep_marked = " ".join(f"{t}' lookup keepSpace" for t in sep)
        data_rules.append(
            f"  sub @digits' lookup toPos {sep_marked} {percent}' lookup pctBar;\n")
    data_rules.append(
        f"  sub @digits' lookup toPos {percent}' lookup pctBar;\n")
    # positive units after an amount: colour last digit + unit (two rules:
    # marked glyphs must form one contiguous run in a chained rule)
    for glyphs in unit_seqs:
        for variant in seq_variants(glyphs):
            marked = " ".join(f"{g}' lookup toPosUnit" for g in variant)
            plain = " ".join(variant)
            for sep in sep_seqs:
                sep_str = " ".join(sep)
                data_rules.append(
                    f"  sub @digits' lookup toPos {sep_str} {plain};\n")
                # digit may already be coloured by the rule above
                data_rules.append(
                    f"  sub @digitPos {sep_str} {marked};\n")
                data_rules.append(
                    f"  sub @digits {sep_str} {marked};\n")
            data_rules.append(
                f"  sub @digits' lookup toPos {plain};\n")
            data_rules.append(
                f"  sub @digitPos {marked};\n")
            data_rules.append(
                f"  sub @digits {marked};\n")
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
    # pass, leftwards from the coloured digit/unit/%-side digit. Range
    # dashes: hyphen.warn stays red (Lint), endash.safe turns green.
    back_rules = (
        "  sub @digits' lookup toPos @posg;\n"
        f"  sub {comma}' lookup toPos @posg;\n"
        f"  sub {period}' lookup toPos @posg;\n"
        "  sub @digits' lookup toPos @sep @posg;\n"
        f"  sub @digits' lookup toPos {space} space.warn @posg;\n"
        f"  sub @digits' lookup toPos {hyphen}.warn @posg;\n"
        f"  sub @digits' lookup toPos {endash}.safe @posg;\n"
        f"  sub @posg {endash}.safe' lookup toPos @posg;\n"
    )
    n_back = 16
    # chained lookups defined in application order (see note above):
    # protect -> lint -> protectMinus -> data -> backward walk
    fea += protect_fea
    fea += "lookup lintCheck {\n" + "".join(lint_rules) + "} lintCheck;\n"
    fea += protect_minus_fea
    fea += "lookup dataCheck {\n" + "".join(data_rules) + "} dataCheck;\n"
    for i in range(n_back):
        fea += f"lookup posBack{i} {{\n{back_rules}}} posBack{i};\n"
    fea += ("feature calt {\n"
            "  lookup protect;\n"
            "  lookup lintCheck;\n"
            "  lookup protectMinus;\n"
            "  lookup dataCheck;\n"
            + "".join(f"  lookup posBack{i};\n" for i in range(n_back))
            + "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [RED, PINK, GREEN])
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "V Praze stojí byt 12 500 000 Kč, sleva -5 %.",
    "Cena 400Kč , rozsah 3-5 ks a růst 8 %.",
    "Správně: v\u00a0Praze, cena 400 Kč, rozsah 3–5 ks.",
    "Tržby -12,5 %, zisk 25 €, váha 3 kg, dluh -400 Kč.",
    "Řekl \"ahoj\", cena 25 €... Konec.Další",
]
VIDEO_LINES = ["V Praze byt 400 Kč,",
               "sleva -5 %, rozsah 3-5 ks."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT SmartEdition")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-SmartEdition.ttf"))
    ap.add_argument("--family", default="SmartOT SmartEdition")
    args = ap.parse_args()
    print(build_smart(args.base, args.out, args.family))
