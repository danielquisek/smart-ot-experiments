#!/usr/bin/env python3
"""SmartOT Checksum: real Luhn validation for any card number, in-font.

Type a 13-19 digit card number and its final (check) digit turns green
if the Luhn checksum passes, red if it fails -- for any number, not a
list of test cards. Grouped forms with single spaces are recognised in
the usual layouts (4-4-4-4, Amex 4-6-5, Diners 4-6-4, 4-4-4-1 for 13
digits, 4-4-4-4-1/2/3 for 17-19). Text layer untouched.

How: Luhn is a finite-state computation, so the font runs it as one.
Continuation digits (preceded by a letter/digit, or by a space that
follows a digit) are pre-marked .cont, so only a standalone number's
first digit is plain. A start pattern then matches the exact length
(13-19 digits, grouped or not) with boundary guards -- a longer digit
string, a glued letter, or an extra space-separated group blocks it --
and stamps the first digit with a state glyph carrying the running
Luhn sum mod 10 and whether the next digit is doubled. That state
propagates digit to digit (across group spaces, which carry it too);
the final digit, recognised by having no continuation after it, turns
green exactly when the completed sum is 0 mod 10, red otherwise.
Knowing the length at the start is what fixes the doubling parity,
which is why the start patterns are exact-length.

Limits, plainly: the number must stand alone -- not glued to letters
or digits, and not preceded/followed by a digit plus a space, so
separate two numbers with a newline or punctuation, not a single
space. Only the groupings above; hyphens, double spaces and other
groupings get no colour. Lengths outside 13-19 get no colour. This is
Luhn only: it says nothing about whether a card exists, and there is
no IBAN mod-97 check (that state -- remainder mod 97 combined with
the head digits and length -- does not fit in a reasonable font; the
separate IBAN experiment groups IBANs visually but does not validate
them either). The old scoped demo's five test numbers all still
validate, now as ordinary cases of the general rule; its IBAN colour
is gone.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename

GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)

# recognised space groupings per length (unspaced always works too)
GROUPINGS = {
    13: [(4, 4, 4, 1)],
    14: [(4, 6, 4)],
    15: [(4, 6, 5)],
    16: [(4, 4, 4, 4)],
    17: [(4, 4, 4, 4, 1)],
    18: [(4, 4, 4, 4, 2)],
    19: [(4, 4, 4, 4, 3)],
}

LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ")


def doubled(d):
    return d * 2 - 9 if d * 2 > 9 else d * 2


def luhn_ok(s):
    total = 0
    for i, ch in enumerate(reversed([c for c in s if c.isdigit()])):
        d = int(ch)
        total += doubled(d) if i % 2 == 1 else d
    return total % 10 == 0


# published test numbers (valid) and one-digit alterations (invalid)
for _n in ("4242424242424242", "378282246310005", "5555555555554444",
           "6011111111111117", "4222222222222"):
    assert luhn_ok(_n), _n
    assert not luhn_ok(_n[:-1] + str((int(_n[-1]) + 1) % 10)), _n


def build_checksum(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    letters = [glyph_for(f, c) for c in LETTERS]
    space = glyph_for(f, " ")
    layers = {}
    for d in range(10):
        g = digits[d]
        composite(f, f"{g}.cont", [(g, 0, 0)], f["hmtx"][g][0])
        for suffix, idx in (("green", 0), ("red", 1)):
            composite(f, f"{g}.{suffix}", [(g, 0, 0)], f["hmtx"][g][0])
            layers[f"{g}.{suffix}"] = [(g, idx)]
        # state glyphs: running sum mod 10, next-digit-doubled flag
        for total in range(10):
            for nxt in (0, 1):
                composite(f, f"{g}.s{total}n{nxt}", [(g, 0, 0)],
                          f["hmtx"][g][0])
    for g in letters:
        composite(f, f"{g}.cont", [(g, 0, 0)], f["hmtx"][g][0])
    composite(f, f"{space}.ad", [(space, 0, 0)], f["hmtx"][space][0])
    for total in range(10):
        for nxt in (0, 1):
            composite(f, f"{space}.s{total}n{nxt}", [(space, 0, 0)],
                      f["hmtx"][space][0])

    def cls(name, glyphs):
        return f"@{name} = [{' '.join(glyphs)}];\n"

    fea = cls("csD", digits)
    fea += cls("csDc", [f"{g}.cont" for g in digits])
    fea += cls("csAcont", [f"{g}.cont" for g in digits + letters])
    fea += cls("csAlnum", digits + letters)
    fea += cls("csAlnumAny", digits + letters +
               [f"{g}.cont" for g in digits + letters])
    for total in range(10):
        for nxt in (0, 1):
            fea += cls(f"csS{total}n{nxt}",
                       [f"{digits[d]}.s{total}n{nxt}" for d in range(10)] +
                       [f"{space}.s{total}n{nxt}"])

    # nested single-substitution lookups
    fea += "lookup csToCont {\n" + "".join(
        f"  sub {g} by {g}.cont;\n" for g in digits + letters) + "} csToCont;\n"
    fea += (f"lookup csToSpaceAD {{ sub {space} by {space}.ad; "
            "} csToSpaceAD;\n")
    for total in range(10):
        for nxt in (0, 1):
            fea += f"lookup csToS{total}n{nxt} {{\n"
            for d in range(10):
                fea += (f"  sub {digits[d]}.cont by "
                        f"{digits[d]}.s{total}n{nxt};\n")
            fea += f"  sub {space}.ad by {space}.s{total}n{nxt};\n"
            fea += f"}} csToS{total}n{nxt};\n"
    for suffix in ("green", "red"):
        fea += f"lookup csTo{suffix.capitalize()} {{\n" + "".join(
            f"  sub {digits[d]}.cont by {digits[d]}.{suffix};\n"
            for d in range(10)) + f"}} csTo{suffix.capitalize()};\n"
    # start state per length: first digit is doubled iff length is even,
    # the second digit iff length is odd
    for length in range(13, 20):
        fea += f"lookup csStart{length} {{\n"
        for d in range(10):
            total = (doubled(d) if length % 2 == 0 else d) % 10
            nxt = 1 if length % 2 == 1 else 0
            fea += f"  sub {digits[d]} by {digits[d]}.s{total}n{nxt};\n"
        fea += f"}} csStart{length};\n"

    fea += "feature calt {\n"
    # a space after a digit may be a group separator (or glue to the
    # next token); mark it before continuation marking
    fea += ("  lookup csMarkSpace {\n"
            f"    sub @csD {space}' lookup csToSpaceAD;\n"
            "  } csMarkSpace;\n")
    fea += ("  lookup csMarkCont {\n"
            "    sub @csAlnumAny @csAlnum' lookup csToCont;\n"
            f"    sub {space}.ad @csD' lookup csToCont;\n"
            "  } csMarkCont;\n")

    # exact-length start patterns, longest first, boundary-guarded:
    # no glued continuation and no extra space-separated group after
    nrules = 0
    fea += "  lookup csStart {\n"
    for length in range(19, 12, -1):
        for grouping in GROUPINGS[length] + [(length,)]:
            toks = []
            for gi, size in enumerate(grouping):
                if gi:
                    toks.append(f"{space}.ad")
                for i in range(size):
                    toks.append("@csD'" if not toks else "@csDc")
            pat = " ".join(toks)
            fea += f"    ignore sub {pat} @csAcont;\n"
            fea += f"    ignore sub {pat} {space}.ad @csAcont;\n"
            marked = pat.replace("@csD'", f"@csD' lookup csStart{length}", 1)
            fea += f"    sub {marked};\n"
            nrules += 3
    fea += "  } csStart;\n"

    # propagate the running sum; the final digit (no continuation
    # after it) is coloured by whether the completed sum is 0 mod 10
    fea += "  lookup csProp {\n"
    for total in range(10):
        for nxt in (0, 1):
            prev = f"@csS{total}n{nxt}"
            fea += f"    sub {prev} {space}.ad' lookup csToS{total}n{nxt};\n"
            for d in range(10):
                new = (total + (doubled(d) if nxt else d)) % 10
                to = f"lookup csToS{new}n{1 - nxt}"
                fea += f"    sub {prev} {digits[d]}.cont' {to} @csDc;\n"
                fea += (f"    sub {prev} {digits[d]}.cont' {to} "
                        f"{space}.ad @csDc;\n")
                nrules += 2
            for d in range(10):
                new = (total + (doubled(d) if nxt else d)) % 10
                verdict = "csToGreen" if new == 0 else "csToRed"
                fea += (f"    sub {prev} {digits[d]}.cont' "
                        f"lookup {verdict};\n")
                nrules += 1
    fea += "  } csProp;\n"
    fea += "} calt;\n"
    print("checksum rules", nrules)
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREEN, RED])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "4242 4242 4242 4242",
    "4242 4242 4242 4241",
    "3782 822463 10005",
    "4222222222222",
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
