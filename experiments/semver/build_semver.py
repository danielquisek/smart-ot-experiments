#!/usr/bin/env python3
"""SmartOT SemVer: semantic versions coloured by segment (calt + COLR).

X.Y.Z with 1-2 digit segments: major red, minor blue, patch green.
A leading v/V goes grey. A prerelease tag -alpha / -beta / -rc
(case-insensitive, optional .N, N or -identifier after it) goes orange,
hyphen included. Build metadata after + (alphanumerics, dots, hyphens)
goes grey, plus included. Text layer untouched.

How: run-internal alphanumerics are pre-marked .cont (also after a
./-/+ that follows an alphanumeric), so only a run-initial digit can
start a version and segment digits after dots are .cont. The v and the
major digit are tagged by lookahead over the whole X.Y.Z shape plus a
suffix check (boundary / - / + / sentence dot accept; a fourth dotted
segment or a trailing letter guards to a dead variant; end-of-string
accept last). One left-to-right calt lookup then propagates the segment
state through glyph variants.

Limits: segments over 2 digits are not recognised at all (2026.12.30
and 1.234.3 stay ink), nor are four-segment numbers (1.2.3.4, an IP
address, stays ink). Only alpha/beta/rc prerelease words colour; other
tags (-dev, -preview, -snapshot) leave the core coloured and the tag
ink. A version glued to a word (x1.2.3) or after a dot with no space
(end.1.2.3) does not start. Build metadata runs to the next boundary,
so 1.2.3+build,other greys only up to the comma, as it should.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename, fea_class

MAJOR = (0xD9, 0x2B, 0x2B, 0xFF)   # red
MINOR = (0x00, 0x57, 0xB8, 0xFF)   # blue
PATCH = (0x0E, 0x7A, 0x3D, 0xFF)   # green
PRE = (0xE0, 0x6A, 0x00, 0xFF)     # orange
GREY = (0x6B, 0x72, 0x80, 0xFF)    # v prefix + build metadata
PALETTE = [MAJOR, MINOR, PATCH, PRE, GREY]
DIGITS = "0123456789"
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BOUNDARY = " ,;:!?)]}\"'/([{<>=*&%$#@~`^|\\"
PRERELEASE = ("alpha", "beta", "rc")


def build_semver(base_path, out_path, family):
    f = load(base_path)
    glyph = {c: glyph_for(f, c) for c in DIGITS + LETTERS}
    digits = [glyph[c] for c in DIGITS]
    letters = [glyph[c] for c in LETTERS]
    alnum = digits + letters
    period, hyphen, plus = (glyph_for(f, c) for c in ".-+")

    # ---- variants -------------------------------------------------------
    layers = {}

    def variant(g, suffix, colour_idx=None):
        name = f"{g}.{suffix}"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        if colour_idx is not None:
            layers[name] = [(g, colour_idx)]
        return name

    for g in alnum:
        variant(g, "cont")
        variant(g, "dead")
    for g in digits:
        variant(g, "maj", 0)
        variant(g, "min", 1)
        variant(g, "pat", 2)
        variant(g, "preD", 3)
        variant(g, "bld", 4)
    for g in letters:
        variant(g, "pre", 3)
        variant(g, "bld", 4)
    for c in "vV":
        variant(glyph[c], "vgrey", 4)
    variant(period, "dot1")
    variant(period, "dot2")
    variant(period, "preDot", 3)
    variant(period, "bldDot", 4)
    variant(hyphen, "preHyph", 3)
    variant(hyphen, "bldHyph", 4)
    variant(hyphen, "deadHyph")
    variant(plus, "bldPlus", 4)

    # ---- classes --------------------------------------------------------
    fea = fea_class("D", digits)
    fea += fea_class("Dc", [f"{g}.cont" for g in digits])
    fea += fea_class("L", letters)
    fea += fea_class("Lc", [f"{g}.cont" for g in letters])
    fea += fea_class("Ac", [f"{g}.cont" for g in alnum])
    fea += fea_class("alnumAny", alnum + [f"{g}.cont" for g in alnum])
    no_v = [g for c, g in glyph.items() if c not in "vV"]
    fea += fea_class("alnumNoV", no_v + [f"{g}.cont" for g in alnum])
    bnd = [glyph_for(f, c) for c in BOUNDARY]
    fea += fea_class("BND", [g for g in bnd if g])
    for suf in ("maj", "min", "pat", "pre", "preD", "bld"):
        src = digits if suf in ("maj", "min", "pat", "preD") else (
            letters if suf == "pre" else alnum)
        fea += fea_class("prev" + suf, [f"{g}.{suf}" for g in src])

    # ---- simple substitution lookups ------------------------------------
    def simple_lookup(name, pairs):
        out = f"lookup {name} {{\n"
        out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
        return out + f"}} {name};\n"

    fea += simple_lookup("toCont", [(g, f"{g}.cont") for g in alnum])
    fea += simple_lookup("toDead", [(g, f"{g}.dead") for g in alnum])
    fea += simple_lookup("toVGrey", [(glyph[c], f"{glyph[c]}.vgrey")
                                     for c in "vV"])
    for suf in ("maj", "min", "pat", "pre", "preD", "bld"):
        src = digits if suf in ("maj", "min", "pat", "preD") else (
            letters if suf == "pre" else alnum)
        pairs = []
        for g in src:
            pairs.append((g, f"{g}.{suf}"))
            pairs.append((f"{g}.cont", f"{g}.{suf}"))
        fea += simple_lookup("to" + suf[0].upper() + suf[1:], pairs)
    fea += simple_lookup("toDot1", [(period, f"{period}.dot1")])
    fea += simple_lookup("toDot2", [(period, f"{period}.dot2")])
    fea += simple_lookup("toPreDot", [(period, f"{period}.preDot")])
    fea += simple_lookup("toBldDot", [(period, f"{period}.bldDot")])
    fea += simple_lookup("toPreHyph", [(hyphen, f"{hyphen}.preHyph")])
    fea += simple_lookup("toBldHyph", [(hyphen, f"{hyphen}.bldHyph")])
    fea += simple_lookup("toDeadHyph", [(hyphen, f"{hyphen}.deadHyph")])
    fea += simple_lookup("toBldPlus", [(plus, f"{plus}.bldPlus")])

    # ---- marking: .cont for run-internal alphanumerics ------------------
    # Letters after any alphanumeric; digits after any alphanumeric except
    # a plain (word-initial) v/V, so v1.2.3 can start. Then alphanumerics
    # after ./-/+ that itself follows an alphanumeric (segment digits,
    # prerelease/build starts), which also stops 2.3.4 inside 1.2.3.4
    # from starting a version of its own.
    fea += ("lookup markLetters { sub @alnumAny @L' lookup toCont; } "
            "markLetters;\n")
    fea += ("lookup markDigits { sub @alnumNoV @D' lookup toCont; } "
            "markDigits;\n")
    fea += (f"lookup markAfterPunct {{\n"
            f"  sub @alnumAny {period} @D' lookup toCont;\n"
            f"  sub @alnumAny {period} @L' lookup toCont;\n"
            f"  sub @alnumAny {hyphen} @D' lookup toCont;\n"
            f"  sub @alnumAny {hyphen} @L' lookup toCont;\n"
            f"  sub @alnumAny {plus} @D' lookup toCont;\n"
            f"  sub @alnumAny {plus} @L' lookup toCont;\n"
            f"}} markAfterPunct;\n")

    # ---- version shape tagging ------------------------------------------
    # Shape tokens after the major's first digit (plain @D). Segment
    # digits after dots are .cont. Suffix order: accepts, guards, then
    # the no-lookahead end-of-string accept last.
    shapes = []
    for maj_len in (1, 2):
        for min_len in (1, 2):
            for pat_len in (1, 2):
                toks = ["@Dc"] * (maj_len - 1) + [period] + \
                       ["@Dc"] * min_len + [period] + ["@Dc"] * pat_len
                shapes.append((pat_len, " ".join(toks)))
    accept_suffixes = ["@BND", hyphen, plus,
                       f"{period} @BND", f"{period} @Lc"]
    guard_suffixes = [(1, f"{period} @Dc"), (2, f"{period} @Dc"),
                      (1, "@Lc"), (2, "@Lc"), (2, "@Dc")]

    def shape_rules(anchor, accept_lookup, guard_lookup):
        """Rules anchored at `anchor` (marked with ') followed by shape."""
        rules = []
        for _pat_len, shape in shapes:
            for suf in accept_suffixes:
                rules.append(f"  sub {anchor}' lookup {accept_lookup} "
                             f"{shape} {suf};\n")
        for pat_len, suf in guard_suffixes:
            for p_len, shape in shapes:
                if p_len == pat_len:
                    rules.append(f"  sub {anchor}' lookup {guard_lookup} "
                                 f"{shape} {suf};\n")
        # sentence dot then end of string, then plain end of string
        for _pat_len, shape in shapes:
            rules.append(f"  sub {anchor}' lookup {accept_lookup} "
                         f"{shape} {period};\n")
        for _pat_len, shape in shapes:
            rules.append(f"  sub {anchor}' lookup {accept_lookup} "
                         f"{shape};\n")
        return rules

    # v prefix first: its lookahead still needs the plain major digit.
    v_rules = []
    for c in "vV":
        for _pat_len, shape in shapes:
            for suf in accept_suffixes:
                v_rules.append(f"  sub {glyph[c]}' lookup toVGrey @D "
                               f"{shape} {suf};\n")
        for pat_len, suf in guard_suffixes:
            for p_len, shape in shapes:
                if p_len == pat_len:
                    v_rules.append(f"  sub {glyph[c]}' lookup toDead @D "
                                   f"{shape} {suf};\n")
        for _pat_len, shape in shapes:
            v_rules.append(f"  sub {glyph[c]}' lookup toVGrey @D "
                           f"{shape} {period};\n")
        for _pat_len, shape in shapes:
            v_rules.append(f"  sub {glyph[c]}' lookup toVGrey @D "
                           f"{shape};\n")
    fea += "lookup tagV {\n" + "".join(v_rules) + "} tagV;\n"
    fea += ("lookup tagMajor {\n" +
            "".join(shape_rules("@D", "toMaj", "toDead")) +
            "} tagMajor;\n")

    # ---- propagation ------------------------------------------------------
    def word_tokens(word):
        """Prerelease word as .cont letter classes, case-insensitive."""
        toks = []
        for ch in word:
            lo, hi = glyph[ch], glyph[ch.upper()]
            toks.append(f"[{lo}.cont {hi}.cont]")
        return " ".join(toks)

    rules = []
    # prerelease hyphen: word + suffix accepts, letter guard, end accept
    for word in PRERELEASE:
        wt = word_tokens(word)
        for suf in ("@BND", plus, "@Dc", f"{period} @Dc",
                    f"{period} @BND", f"{period} @Lc", f"{hyphen} @Ac"):
            rules.append(f"  sub @prevpat {hyphen}' lookup toPreHyph "
                         f"{wt} {suf};\n")
    for word in PRERELEASE:
        wt = word_tokens(word)
        rules.append(f"  sub @prevpat {hyphen}' lookup toDeadHyph "
                     f"{wt} @Lc;\n")
    for word in PRERELEASE:
        wt = word_tokens(word)
        rules.append(f"  sub @prevpat {hyphen}' lookup toPreHyph "
                     f"{wt} {period};\n")
        rules.append(f"  sub @prevpat {hyphen}' lookup toPreHyph {wt};\n")
    # build plus from patch / prerelease states
    for prev in ("prevpat", "prevpre", "prevpreD"):
        rules.append(f"  sub @{prev} {plus}' lookup toBldPlus @Ac;\n")
    # segment dots and digits
    rules.append(f"  sub @prevmaj {period}' lookup toDot1 @Dc;\n")
    rules.append(f"  sub @prevmin {period}' lookup toDot2 @Dc;\n")
    rules.append(f"  sub {period}.dot1 @Dc' lookup toMin;\n")
    rules.append(f"  sub {period}.dot2 @Dc' lookup toPat;\n")
    rules.append("  sub @prevmaj @Dc' lookup toMaj;\n")
    rules.append("  sub @prevmin @Dc' lookup toMin;\n")
    rules.append("  sub @prevpat @Dc' lookup toPat;\n")
    # prerelease body
    rules.append(f"  sub {hyphen}.preHyph @Lc' lookup toPre;\n")
    rules.append(f"  sub {hyphen}.preHyph @Dc' lookup toPreD;\n")
    rules.append("  sub @prevpre @Lc' lookup toPre;\n")
    rules.append("  sub @prevpre @Dc' lookup toPreD;\n")
    rules.append(f"  sub @prevpre {period}' lookup toPreDot @Dc;\n")
    rules.append(f"  sub @prevpreD {hyphen}' lookup toPreHyph @Ac;\n")
    rules.append(f"  sub @prevpre {hyphen}' lookup toPreHyph @Ac;\n")
    rules.append(f"  sub {period}.preDot @Dc' lookup toPreD;\n")
    rules.append("  sub @prevpreD @Dc' lookup toPreD;\n")
    # build body
    rules.append(f"  sub {plus}.bldPlus @Ac' lookup toBld;\n")
    rules.append("  sub @prevbld @Ac' lookup toBld;\n")
    rules.append(f"  sub @prevbld {period}' lookup toBldDot @Ac;\n")
    rules.append(f"  sub @prevbld {hyphen}' lookup toBldHyph @Ac;\n")
    rules.append(f"  sub {period}.bldDot @Ac' lookup toBld;\n")
    rules.append(f"  sub {hyphen}.bldHyph @Ac' lookup toBld;\n")
    fea += "lookup propagate {\n" + "".join(rules) + "} propagate;\n"

    fea += ("feature calt {\n"
            "  lookup markLetters;\n"
            "  lookup markDigits;\n"
            "  lookup markAfterPunct;\n"
            "  lookup tagV;\n"
            "  lookup tagMajor;\n"
            "  lookup propagate;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "v1.4.2   2.0.0-rc.1+build.5",
    "0.9.3-alpha   10.20.30-beta.2",
    "not: 1.2.3.4   2026.12.30   1.2",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT SemVer")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-SemVer.ttf"))
    ap.add_argument("--family", default="SmartOT SemVer")
    args = ap.parse_args()
    print(build_semver(args.base, args.out, args.family))
