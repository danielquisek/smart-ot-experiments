#!/usr/bin/env python3
"""SmartOT Expiry: expiry dates colour by distance from a baked-in
reference date — the build date, 30 December 2026. Past dates red,
dates within the next 30 days (30.12.2026-29.1.2027) amber, later
dates green. Czech D.M.YYYY (leading zeros optional) and ISO
YYYY-MM-DD (zero-padded), by calt + COLR. Text untouched.

A font cannot know today, so "today" is frozen into the pattern table:
rebuild with a new REFERENCE (or --reference YYYY-MM-DD) to move it.
Instead of enumerating every date 2025-2028 as its own rule, the builder
calculates the calendar-aware date buckets and groups equally classified
months and contiguous day ranges. This gives exact day-level colouring
across 2025-2028 from a few hundred pattern rules, including real month
lengths: 31.2.2027 and 29.2.2027 are not dates and stay ink,
29.2.2028 (leap year) colours.

Limits of the table: years outside 2025-2028 stay ink however past or
future they are; the date must stand alone (glued to a letter or digit,
as in 2026-12-30T10:00 or do30.12.2026, it stays ink; punctuation and
spaces around it are fine, but a dot/hyphen followed by another digit
continues the same malformed date token); Czech dates with spaces
(30. 12. 2026) and unpadded ISO dates (2027-1-5) do not colour."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from datetime import date
from calendar import monthrange
from itertools import groupby
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, set_colr, rename,
                              letters_of, fea_class)

RED = (0xD9, 0x2B, 0x2B, 0xFF)      # past
AMBER = (0xB4, 0x5F, 0x06, 0xFF)    # within 30 days (dark enough to read)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)    # later
PALETTE = [RED, AMBER, GREEN]
SUFFIX = ["red", "amber", "green"]  # palette index by colour
REFERENCE = (2026, 12, 30)          # build date; amber runs 30 days on

FIRST_YEAR, LAST_YEAR = 2025, 2028


def cases_for(reference):
    """Compact (colour, year, months, first day, last day) date buckets.

    The inclusive amber interval is reference through reference + 30 days.
    Group months with identical classification and day runs so moving the
    reference doesn't require a manually edited feature table.
    """
    def colour(day):
        delta = (day-reference).days
        return 0 if delta < 0 else 1 if delta <= 30 else 2
    grouped = {}
    for year in range(FIRST_YEAR, LAST_YEAR+1):
        for month in range(1,13):
            days = range(1, monthrange(year,month)[1]+1)
            for c, run in groupby(days, key=lambda d: colour(date(year,month,d))):
                run=list(run)
                grouped.setdefault((c,year,run[0],run[-1]),set()).add(month)
    return [(c,y,m,lo,hi) for (c,y,lo,hi),m in grouped.items()]


def build_expiry(base_path, out_path, family, reference=None):
    if reference is None:
        reference=date(*REFERENCE)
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
    for colour, year, months, lo, hi in cases_for(reference):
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
        # A terminal full stop or hyphen is still punctuation; when
        # followed directly by another digit it is a malformed extension.
        fea += f"  ignore sub {plain} [{period} {hyphen}] @digits;\n"
    for colour, seq in rules:
        lookup = "to" + SUFFIX[colour].capitalize()
        fea += "  sub " + " ".join(
            f"{tok}' lookup {lookup}" for tok in seq) + ";\n"
    fea += "} expiry;\n"
    fea += "feature calt {\n  lookup expiry;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea, tables={"GSUB"})
    for name in layers:
        g=f["glyf"][name]
        g.recalcBounds(f["glyf"])
        adv,_=f["hmtx"][name]
        f["hmtx"][name]=(adv,getattr(g,"xMin",0))
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, len(rules), "date patterns, reference", reference.isoformat())
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Expiry")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Expiry.ttf"))
    ap.add_argument("--family", default="SmartOT Expiry")
    ap.add_argument("--reference", type=date.fromisoformat, default=date(*REFERENCE),
                    help="baked reference date (YYYY-MM-DD)")
    args = ap.parse_args()
    print(build_expiry(args.base, args.out, args.family, reference=args.reference))
