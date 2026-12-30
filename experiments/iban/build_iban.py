#!/usr/bin/env python3
"""SmartOT IBAN: IBAN / Czech account guard (calt + COLR).

In a long alphanumeric sequence (8+ chars) typed without spaces, every
4th character gets a wider advance, so the sequence groups visually in
fours. An IBAN-shaped start (2 letters + 2 check digits) colours those
first four blue; a letter anywhere else in the sequence (or a digit in
the country-code position) flags red, e.g. a stray O among digits. A
Czech account number (6+ digits / exactly 4 digits) groups the same way
and colours the bank code after the slash blue. Text layer untouched.

How: run-internal characters are pre-marked .cont so only a run-initial
character can start a sequence; then one left-to-right calt lookup
propagates position-in-group (1-4) and zone (blue head / body / red /
bank code) through glyph variants. The 4th character of a group is only
widened when more sequence follows (no trailing gap).

Limits: sequences under 8 chars (accounts under 6 digits) are left
alone; lowercase IBANs do not start a sequence; an already-spaced IBAN
keeps its spaces, colours the first group blue and leaves the rest ink; non-Czech IBANs
with letters in the body (GB29 NWBK ...) flag those letters red;
account prefixes with a hyphen (19-2000145399/0800) are not recognised
as one account, though the long digit run still groups.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (RED, BLUE, load, glyph_for, composite,
                              set_colr, rename, fea_class)

DIGITS = "0123456789"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER = "abcdefghijklmnopqrstuvwxyz"
CZECH = "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
GAP = 200  # extra advance after every 4th character


def build_iban(base_path, out_path, family):
    f = load(base_path)
    chars = DIGITS + UPPER + LOWER + CZECH
    glyph = {c: glyph_for(f, c) for c in chars}
    alnum = [glyph[c] for c in chars]
    digits = [glyph[c] for c in DIGITS]
    upper = [glyph[c] for c in UPPER]
    letters = [glyph[c] for c in UPPER + LOWER + CZECH]

    # variants per character kind
    variants = {}   # glyph -> [suffixes]
    for c in DIGITS:
        variants[glyph[c]] = ["b1", "b2", "b3", "b4", "b4e",
                              "g1", "g2", "g3", "g4", "g4e",
                              "r2", "k1", "k2", "k3", "k4"]
    for c in UPPER:
        variants[glyph[c]] = ["b1", "b2", "r1", "r2", "r3", "r4", "r4e"]
    for c in LOWER + CZECH:
        variants[glyph[c]] = ["r1", "r2", "r3", "r4", "r4e"]

    layers = {}
    for g in alnum:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.cont", [(g, 0, 0)], adv)
        for suf in variants[g]:
            wide = suf in ("b4", "g4", "r4")
            composite(f, f"{g}.{suf}", [(g, 0, 0)], adv + (GAP if wide else 0))
            if suf.startswith(("b", "k")):
                layers[f"{g}.{suf}"] = [(g, 0)]      # blue
            elif suf.startswith("r"):
                layers[f"{g}.{suf}"] = [(g, 1)]      # red
            # g* body digits: no COLR, follows text colour
    slash = glyph_for(f, "/")
    sadv = f["hmtx"][slash][0]
    composite(f, "slash.acct", [(slash, 0, 0)], sadv)
    composite(f, "slash.plain", [(slash, 0, 0)], sadv)
    layers["slash.acct"] = [(slash, 0)]

    # classes
    fea = fea_class("alnum", alnum)
    fea += fea_class("alnumAny", alnum + [f"{g}.cont" for g in alnum])
    fea += fea_class("D", digits)
    fea += fea_class("Dc", [f"{g}.cont" for g in digits])
    fea += fea_class("U", upper)
    fea += fea_class("Uc", [f"{g}.cont" for g in upper])
    fea += fea_class("Lc", [f"{g}.cont" for g in letters])
    fea += fea_class("Acont", [f"{g}.cont" for g in alnum])
    suffixes = sorted({s for v in variants.values() for s in v})
    for suf in suffixes:
        fea += fea_class("prev" + suf.upper(),
                         [f"{g}.{suf}" for g in alnum if suf in variants[g]])
    non_digit = [glyph_for(f, c) for c in " .,!?:;)\"'"]
    fea += fea_class("nonDigit", [g for g in non_digit if g])
    # previous glyphs that can precede an account slash: grouped body /
    # red variants of digits and letters (not blue head, not bank code)
    prev_acct = [f"{g}.{s}" for g in alnum for s in variants[g]
                 if s[0] in "gr"]
    fea += fea_class("prevAcct", prev_acct)

    # simple lookups
    fea += "lookup toCont {\n" + "".join(
        f"  sub {g} by {g}.cont;\n" for g in alnum) + "} toCont;\n"
    for suf in suffixes:
        name = "to" + suf.upper()
        fea += f"lookup {name} {{\n"
        for g in alnum:
            if suf in variants[g]:
                fea += f"  sub {g} by {g}.{suf};\n"
                fea += f"  sub {g}.cont by {g}.{suf};\n"
        fea += f"}} {name};\n"
    fea += (f"lookup toSlashAcct {{ sub {slash} by slash.acct; }} toSlashAcct;\n"
            f"lookup toSlashPlain {{ sub {slash} by slash.plain; }} toSlashPlain;\n")

    rules = []
    # continuation: previous variant encodes position + zone
    for suf in suffixes:
        if suf.startswith("k"):
            continue
        pos = int(suf[1]) % 4 + 1
        if suf == "b1":        # country code: letter ok, digit red
            targets = (("Lc", "B2"), ("Dc", "R2"))
        elif suf == "b2":      # check digits: digit blue, letter red
            targets = (("Dc", "B3"), ("Lc", "R3"))
        elif suf == "b3":
            targets = (("Dc", "B4"), ("Lc", "R4"))
        else:                  # body: digit ink, letter red
            targets = (("Dc", f"G{pos}"), ("Lc", f"R{pos}"))
        for cls, target in targets:
            if pos == 4:       # widen only if more sequence follows
                rules.append(f"  sub @prev{suf.upper()} @{cls}' "
                             f"lookup to{target} @Acont;\n")
                rules.append(f"  sub @prev{suf.upper()} @{cls}' "
                             f"lookup to{target}E;\n")
            else:
                rules.append(f"  sub @prev{suf.upper()} @{cls}' "
                             f"lookup to{target};\n")
    # bank code after an account slash: exactly 4 digits
    rules.append(f"  sub @prevAcct {slash}' lookup toSlashPlain "
                 "@D @Dc @Dc @Dc @Dc;\n")          # 5+ digits: not a bank code
    rules.append(f"  sub @prevAcct {slash}' lookup toSlashAcct "
                 "@D @Dc @Dc @Dc @nonDigit;\n")
    rules.append(f"  sub @prevAcct {slash}' lookup toSlashAcct "
                 "@D @Dc @Dc @Dc;\n")               # end of string
    rules.append("  sub slash.acct @D' lookup toK1;\n")
    rules.append("  sub @prevK1 @Dc' lookup toK2;\n")
    rules.append("  sub @prevK2 @Dc' lookup toK3;\n")
    rules.append("  sub @prevK3 @Dc' lookup toK4;\n")
    # sequence starts (run-initial glyph only; internal chars are .cont)
    rules.append("  sub @U' lookup toB1 @Uc @Dc @Dc "
                 "@Acont @Acont @Acont @Acont;\n")          # IBAN LLDD....
    space = glyph_for(f, " ")
    rules.append(f"  sub @U' lookup toB1 @Uc @Dc @Dc {space} @D;\n")
    rules.append("  sub @D' lookup toG1 " + " ".join(["@Acont"] * 7) + ";\n")
    rules.append("  sub @U' lookup toR1 " + " ".join(["@Acont"] * 7) + ";\n")
    for extra in (5, 6):  # account: 6 or 7 digits / 4 digits
        rules.append("  sub @D' lookup toG1 " + " ".join(["@Dc"] * extra)
                     + f" {slash} @D @Dc @Dc @Dc;\n")

    fea += ("lookup markCont { sub @alnumAny @alnum' lookup toCont; } "
            "markCont;\n")
    fea += "lookup iban {\n" + "".join(rules) + "} iban;\n"
    fea += ("feature calt {\n"
            "  lookup markCont;\n"
            "  lookup iban;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE, RED])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "CZ6508000000192000145399",
    "123456789/0800",
    "12345678O90123456789",
    "Účet 123456/0800, kód 12345",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT IBAN")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-IBAN.ttf"))
    ap.add_argument("--family", default="SmartOT IBAN")
    args = ap.parse_args()
    print(build_iban(args.base, args.out, args.family))
