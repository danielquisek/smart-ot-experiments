#!/usr/bin/env python3
"""SmartOT checksum: Type a standalone 13–19-digit card-shaped number, plain or in one of the usual groupings. Ordinary spaces, NBSP, narrow NBSP, hyphens and nonbreaking hyphens can separate groups. Native contextual state propagates a real Luhn checksum and colours the final digit green if the checksum passes, red otherwise.

Limits: Standalone 13–19 digits, with no glued word or extra adjacent digit group. Supported groupings: 4-4-4-4, 4-6-5, 4-6-4, 4-4-4-1, 4-4-4-4-1/2/3. Single spaces, NBSP, narrow NBSP, hyphen or nonbreaking hyphen between groups. Luhn only, not IBAN validation or evidence that a card exists.
Text layer untouched.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename, word_guard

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
    spaces = sorted({glyph_for(f,c) for c in " \u00a0\u202f-\u2011" if glyph_for(f,c)})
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
    for space in spaces:
        composite(f, f"{space}.ad", [(space, 0, 0)], f["hmtx"][space][0])
        for total in range(10):
            for nxt in (0, 1):
                composite(f, f"{space}.s{total}n{nxt}", [(space, 0, 0)], f["hmtx"][space][0])

    def cls(name, glyphs):
        return f"@{name} = [{' '.join(glyphs)}];\n"

    fea = cls("csD", digits)
    fea += cls("csSpace",spaces)+cls("csAD",[f"{g}.ad" for g in spaces])
    fea += cls("csOtherWord", sorted(set(word_guard(f)) - set(digits+letters)))
    fea += cls("csDc", [f"{g}.cont" for g in digits])
    fea += cls("csAcont", [f"{g}.cont" for g in digits + letters])
    fea += cls("csAlnum", digits + letters)
    fea += cls("csAlnumAny", digits + letters +
               [f"{g}.cont" for g in digits + letters])
    for total in range(10):
        for nxt in (0, 1):
            fea += cls(f"csS{total}n{nxt}",
                       [f"{digits[d]}.s{total}n{nxt}" for d in range(10)] +
                       [f"{space}.s{total}n{nxt}" for space in spaces])

    # nested single-substitution lookups
    fea += "lookup csToCont {\n" + "".join(
        f"  sub {g} by {g}.cont;\n" for g in digits + letters) + "} csToCont;\n"
    fea += "lookup csToSpaceAD { sub @csSpace by @csAD; } csToSpaceAD;\n"
    for total in range(10):
        for nxt in (0, 1):
            fea += f"lookup csToS{total}n{nxt} {{\n"
            for d in range(10):
                fea += (f"  sub {digits[d]}.cont by "
                        f"{digits[d]}.s{total}n{nxt};\n")
            for space in spaces:fea += f"  sub {space}.ad by {space}.s{total}n{nxt};\n"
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
            f"    sub @csD @csSpace' lookup csToSpaceAD;\n"
            "  } csMarkSpace;\n")
    fea += ("  lookup csMarkCont {\n"
            "    sub @csAlnumAny @csAlnum' lookup csToCont;\n"
            f"    sub @csAD @csD' lookup csToCont;\n"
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
                    toks.append("@csAD")
                for i in range(size):
                    toks.append("@csD'" if not toks else "@csDc")
            pat = " ".join(toks)
            fea += f"    ignore sub @csOtherWord {pat};\n"
            fea += f"    ignore sub {pat} @csOtherWord;\n"
            fea += f"    ignore sub {pat} @csAcont;\n"
            fea += f"    ignore sub {pat} @csAD @csAcont;\n"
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
            fea += f"    sub {prev} @csAD' lookup csToS{total}n{nxt};\n"
            for d in range(10):
                new = (total + (doubled(d) if nxt else d)) % 10
                to = f"lookup csToS{new}n{1 - nxt}"
                fea += f"    sub {prev} {digits[d]}.cont' {to} @csDc;\n"
                fea += (f"    sub {prev} {digits[d]}.cont' {to} "
                        f"@csAD @csDc;\n")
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
