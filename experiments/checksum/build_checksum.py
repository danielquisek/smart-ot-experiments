#!/usr/bin/env python3
"""SmartOT Checksum -- SCOPED DEMO, read the limits.

Known test numbers validate themselves as you type:
  cards  4242 4242 4242 4242 / 3782 822463 10005 (Amex) /
         5555 5555 5555 4444 / 6011 1111 1111 1117
         -> last (check) digit green; any other last digit red.
  IBAN   CZ65 0800 0000 1920 0014 5399
         -> head CZ65 green; altered check digits (CZ00 ...) red.
Unspaced forms work too. Colour appears when the final digit is typed.
Text layer untouched.

Why scoped: a font cannot compute. Luhn needs a weighted digit sum
mod 10 over 15-16 digits and IBAN needs mod-97 over ~24 characters;
OpenType contextual substitution is a finite pattern table with no
arithmetic, so a general validator would need a rule per possible
number. This font is therefore an explicit pattern table for the five
published test numbers above (validity asserted at build time below),
plus one generalisable extension of the table: any single-digit typo
anywhere in a listed card (spaced form) turns its check digit red, and
any single-digit typo in the listed IBAN body turns its head red --
i.e. the table covers each listed number and its one-digit neighbours
(~900 patterns), which is exactly the "did I mistype one digit?" case.

Limits, plainly: any other card/IBAN -- including a perfectly valid
real one -- gets NO colour at all (absence of green does not mean
invalid). Two or more altered digits, different grouping (4242-4242),
lowercase cz65, and other countries' IBANs are not recognised. Do not
use this to validate real payments; it is a demonstration that the
pattern-table approach works for a known set, and where it stops.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename

GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)

CARDS = ["4242 4242 4242 4242", "3782 822463 10005",
         "5555 5555 5555 4444", "6011 1111 1111 1117"]
IBAN = "CZ65 0800 0000 1920 0014 5399"


def luhn_ok(s):
    total = 0
    for i, ch in enumerate(reversed([c for c in s if c.isdigit()])):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return total % 10 == 0


def iban_ok(s):
    s = s.replace(" ", "")
    rearr = s[4:] + s[:4]
    num = "".join(str(int(c, 36)) if c.isalpha() else c for c in rearr)
    return int(num) % 97 == 1


assert all(luhn_ok(c) for c in CARDS)
assert iban_ok(IBAN)
assert not luhn_ok(CARDS[0][:-1] + "3")
assert not iban_ok("CZ00" + IBAN[4:])


def build_checksum(base_path, out_path, family):
    f = load(base_path)
    glyph = {c: glyph_for(f, c) for c in "0123456789CZ "}
    layers = {}
    for c in "0123456789CZ":
        g = glyph[c]
        for suffix, idx in (("green", 0), ("red", 1)):
            composite(f, f"{g}.{suffix}", [(g, 0, 0)], f["hmtx"][g][0])
            layers[f"{g}.{suffix}"] = [(g, idx)]

    fea = ("lookup toGreen {\n" + "".join(
               f"  sub {glyph[c]} by {glyph[c]}.green;\n"
               for c in "0123456789CZ") + "} toGreen;\n"
           "lookup toRed {\n" + "".join(
               f"  sub {glyph[c]} by {glyph[c]}.red;\n"
               for c in "0123456789CZ") + "} toRed;\n"
           "@csD = [" + " ".join(glyph[str(d)] for d in range(10)) + "];\n"
           "@csGuard = [" + " ".join(sorted(
               {glyph_for(f, c) for c in
                "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                if glyph_for(f, c)})) + "];\n")

    def rule(text, mark_positions, lookup):
        parts, plain = [], []
        for i, ch in enumerate(text):
            parts.append(f"{glyph[ch]}' lookup {lookup}"
                         if i in mark_positions else glyph[ch])
            plain.append(f"{glyph[ch]}'" if i in mark_positions else glyph[ch])
        pat = " ".join(plain)
        return (f"  ignore sub @csGuard {pat};\n"
                f"  ignore sub {pat} @csGuard;\n"
                "  sub " + " ".join(parts) + ";\n")

    valid, invalid = [], []
    for card in CARDS:
        for form in (card, card.replace(" ", "")):
            last = len(form) - 1
            valid.append(rule(form, {last}, "toGreen"))
            # any wrong check digit: prefix exact, last digit any digit
            # (the valid one is already green by then, so it cannot match)
            parts = [glyph[ch] for ch in form[:-1]]
            pat = " ".join(parts) + " @csD'"
            invalid.append(f"  ignore sub @csGuard {pat};\n"
                           f"  ignore sub {pat} @csGuard;\n"
                           "  sub " + " ".join(parts) +
                           " @csD' lookup toRed;\n")
        # one-digit typos anywhere else in the spaced form -> check red
        for i, ch in enumerate(card):
            if not ch.isdigit() or i == len(card) - 1:
                continue
            for d in "0123456789":
                if d != ch:
                    typo = card[:i] + d + card[i + 1:]
                    invalid.append(rule(typo, {len(card) - 1}, "toRed"))
    for form in (IBAN, IBAN.replace(" ", "")):
        head = {0, 1, 2, 3}
        valid.append(rule(form, head, "toGreen"))
        # any altered check digits with the exact body -> head red
        parts = [f"{glyph['C']}' lookup toRed",
                 f"{glyph['Z']}' lookup toRed",
                 "@csD' lookup toRed", "@csD' lookup toRed"]
        parts += [glyph[ch] for ch in form[4:]]
        pat = " ".join(x.split(" lookup")[0] for x in parts)
        invalid.append(f"  ignore sub @csGuard {pat};\n"
                       f"  ignore sub {pat} @csGuard;\n"
                       "  sub " + " ".join(parts) + ";\n")
    # one-digit typos in the spaced IBAN body -> head red
    for i, ch in enumerate(IBAN):
        if not ch.isdigit() or i < 4:
            continue
        for d in "0123456789":
            if d != ch:
                typo = IBAN[:i] + d + IBAN[i + 1:]
                invalid.append(rule(typo, {0, 1, 2, 3}, "toRed"))

    print("checksum rules", len(valid), "valid +", len(invalid), "invalid")
    fea += ("feature calt {\n  lookup csValid {\n" + "".join(valid) +
            "  } csValid;\n  lookup csInvalid {\n" + "".join(invalid) +
            "  } csInvalid;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREEN, RED])
    rename(f, family)
    f.save(out_path)
    return out_path






LINES = [
    "4242 4242 4242 4242    4242 4242 4242 4243",
    "3782 822463 10005    3782 822463 10006",
    "5555 5555 5555 4444    6011 1111 1111 1117",
    "6011 1111 1111 1118    5555 5555 5555 4445",
    "CZ65 0800 0000 1920 0014 5399",
    "CZ00 0800 0000 1920 0014 5399",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Checksum")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Checksum.ttf"))
    ap.add_argument("--family", default="SmartOT Checksum")
    args = ap.parse_args()
    print(build_checksum(args.base, args.out, args.family))
