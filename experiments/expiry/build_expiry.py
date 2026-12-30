#!/usr/bin/env python3
"""SmartOT Expiry: expiry dates colour by distance from a baked-in
reference date — the build date, 30 December 2026. Past dates red,
dates within the next 30 days (30.12.2026-29.1.2027) amber, later
dates green. Czech D.M.YYYY (leading zeros optional) and ISO
YYYY-MM-DD (zero-padded), by calt + COLR. Text untouched.

A font cannot know today, so "today" is frozen into the pattern table:
rebuild with a new REFERENCE to move it. Instead of enumerating every
date 2025-2028 as its own rule (about 4,800 rules with format variants),
the comparison decomposes by year/month/day classes — only the two
boundary months (December 2026, January 2027) need day-level splits,
every other month is uniformly past or future. That gives exact
day-level colouring across 2025-2028 from a few hundred pattern rules,
including real month lengths: 31.2.2027 and 29.2.2027 are not dates
and stay ink, 29.2.2028 (leap year) colours.

Limits of the table: years outside 2025-2028 stay ink however past or
future they are; the date must stand alone (glued to a letter or digit,
as in 2026-12-30T10:00 or do30.12.2026, it stays ink; punctuation and
spaces around it are fine); Czech dates with spaces (30. 12. 2026) and
unpadded ISO dates (2027-1-5) do not colour."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, set_colr, rename,
                              letters_of, fea_class)

RED = (0xD9, 0x2B, 0x2B, 0xFF)      # past
AMBER = (0xB4, 0x5F, 0x06, 0xFF)    # within 30 days (dark enough to read)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)    # later
PALETTE = [RED, AMBER, GREEN]
SUFFIX = ["red", "amber", "green"]  # palette index by colour
REFERENCE = (2026, 12, 30)          # build date; amber runs 30 days on

MONTHS_31 = {1, 3, 5, 7, 8, 10, 12}
MONTHS_30 = {4, 6, 9, 11}
FEB = {2}

# (colour index, year, month set, first day, last day). Derived from
# REFERENCE = 30.12.2026, amber through 29.1.2027: every month before
# December 2026 is past, every month after January 2027 is later, and
# the two boundary months split by day. February gets 29 days only in
# 2028, the one leap year in range.
CASES = [
    (0, 2025, MONTHS_31, 1, 31), (0, 2025, MONTHS_30, 1, 30),
    (0, 2025, FEB, 1, 28),
    (0, 2026, MONTHS_31 - {12}, 1, 31), (0, 2026, MONTHS_30, 1, 30),
    (0, 2026, FEB, 1, 28), (0, 2026, {12}, 1, 29),
    (1, 2026, {12}, 30, 31), (1, 2027, {1}, 1, 29),
    (2, 2027, {1}, 30, 31), (2, 2027, MONTHS_31 - {1}, 1, 31),
    (2, 2027, MONTHS_30, 1, 30), (2, 2027, FEB, 1, 28),
    (2, 2028, MONTHS_31, 1, 31), (2, 2028, MONTHS_30, 1, 30),
    (2, 2028, FEB, 1, 29),
]


def build_expiry(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    period, hyphen = glyph_for(f, "."), glyph_for(f, "-")
    layers = {}
    for g in digits + [period, hyphen]:
        adv = f["hmtx"][g][0]
        for i, suffix in enumerate(SUFFIX):
            composite(f, f"{g}.{suffix}", [(g, 0, 0)], adv)
            layers[f"{g}.{suffix}"] = [(g, i)]

    def cls(values):
        """fea token for a set of digit values: glyph or [class]."""
        glyphs = [digits[v] for v in sorted(values)]
        return glyphs[0] if len(glyphs) == 1 else "[" + " ".join(glyphs) + "]"

    def day_patterns(lo, hi, iso):
        """Token sequences for days lo..hi. Czech: 5, 05 and 15 forms;
        ISO: zero-padded only. A one-digit pattern cannot half-match a
        two-digit day, because the next token must be the separator."""
        pats = []
        singles = [d for d in range(lo, hi + 1) if d < 10]
        if singles:
            if iso:
                pats.append([digits[0], cls(singles)])
            else:
                pats.append([cls(singles)])
                pats.append([digits[0], cls(singles)])
        for tens in (1, 2, 3):
            ones = [d - 10 * tens for d in range(lo, hi + 1)
                    if d // 10 == tens]
            if ones:
                pats.append([digits[tens], cls(ones)])
        return pats

    def month_patterns(months, iso):
        pats = []
        singles = [m for m in months if m < 10]
        if singles:
            if iso:
                pats.append([digits[0], cls(singles)])
            else:
                pats.append([cls(singles)])
                pats.append([digits[0], cls(singles)])
        tens = [m - 10 for m in months if m >= 10]
        if tens:
            pats.append([digits[1], cls(tens)])
        return pats

    rules = []  # (colour index, token sequence)
    for colour, year, months, lo, hi in CASES:
        year_toks = [digits[int(c)] for c in str(year)]
        for day in day_patterns(lo, hi, iso=False):
            for month in month_patterns(months, iso=False):
                rules.append((colour, day + [period] + month
                              + [period] + year_toks))
        for day in day_patterns(lo, hi, iso=True):
            for month in month_patterns(months, iso=True):
                rules.append((colour, year_toks + [hyphen] + month
                              + [hyphen] + day))

    fea = fea_class("letters", letters_of(f))
    fea += fea_class("digits", digits)
    # a date glued to a letter/digit (or continuing a dotted/hyphenated
    # token on the left) is not a standalone date; punctuation on the
    # right — sentence full stop, comma, closing bracket — is fine
    fea += f"@guardBefore = [@letters @digits {period} {hyphen}];\n"
    fea += "@guardAfter = [@letters @digits];\n"
    for suffix in SUFFIX:
        fea += f"lookup to{suffix.capitalize()} {{\n" + "".join(
            f"  sub {g} by {g}.{suffix};\n"
            for g in digits + [period, hyphen]) + f"}} to{suffix.capitalize()};\n"
    fea += "lookup expiry {\n"
    for _, seq in rules:
        # ignore rules anchor on the marked first glyph of the date
        plain = seq[0] + "' " + " ".join(seq[1:])
        fea += f"  ignore sub @guardBefore {plain};\n"
        fea += f"  ignore sub {plain} @guardAfter;\n"
    for colour, seq in rules:
        lookup = "to" + SUFFIX[colour].capitalize()
        fea += "  sub " + " ".join(
            f"{tok}' lookup {lookup}" for tok in seq) + ";\n"
    fea += "} expiry;\n"
    fea += "feature calt {\n  lookup expiry;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, len(rules), "date patterns, reference",
          ".".join(str(x) for x in reversed(REFERENCE)))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Expiry")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Expiry.ttf"))
    ap.add_argument("--family", default="SmartOT Expiry")
    args = ap.parse_args()
    print(build_expiry(args.base, args.out, args.family))
