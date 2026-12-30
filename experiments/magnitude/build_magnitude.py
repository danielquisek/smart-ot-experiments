#!/usr/bin/env python3
"""SmartOT Magnitude: whole numbers coloured by order of magnitude.

<1000 ink (unchanged), thousands (4-6 digits) blue, millions (7-9)
purple, billions (10-12, and longer capped) red. Every digit of the
number gets the same colour. Space-grouped numbers (12 500 000) are
recognised by explicit group-shape patterns. Text layer untouched:
calt substitutions only, copy keeps the raw digits.

How: stage 1 marks non-first digits of each run as .cont twins (and
fraction digits after . or , as .frac, left ink). Stage 2 classifies
the first digit by lookahead digit count (rules ordered longest
first, so the exact length wins) or by grouped shape. Stage 3
propagates the colour through the .cont digits, including across a
space into a following group of 3+ digits.

Honest limits: a 3+-digit number after a coloured number separated by
a space is read as a thousands group and inherits the colour
("12500 300" all blue); grouped patterns match by prefix, so
"12 5000" also colours as thousands; decimals colour only the integer
part, the fraction stays ink; comma is read as a decimal separator,
not a thousands separator; 13+ digit numbers stay red.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import composite, glyph_for, load, rename, set_colr

HERE = os.path.dirname(os.path.abspath(__file__))
BLUE = (0x00, 0x57, 0xB8, 0xFF)
PURPLE = (0x7C, 0x3A, 0xED, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
COLOURS = [("magB", BLUE), ("magP", PURPLE), ("magR", RED)]


def build_magnitude(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    space = glyph_for(f, " ")
    seps = [glyph_for(f, c) for c in ".,"]

    layers = {}
    twins = {}
    for d in range(10):
        adv = f["hmtx"][digits[d]][0]
        for suffix in ("cont", "frac"):
            name = f"{digits[d]}.{suffix}"
            composite(f, name, [(digits[d], 0, 0)], adv)
            twins[(d, suffix)] = name
        for idx, (suffix, _c) in enumerate(COLOURS):
            name = f"{digits[d]}.{suffix}"
            composite(f, name, [(digits[d], 0, 0)], adv)
            twins[(d, suffix)] = name
            layers[name] = [(digits[d], idx)]

    def cls(name, glyphs):
        return f"@{name} = [{' '.join(glyphs)}];\n"

    plain = digits
    cont = [twins[(d, "cont")] for d in range(10)]
    frac = [twins[(d, "frac")] for d in range(10)]
    fea = cls("plain", plain) + cls("cont", cont) + cls("frac", frac)
    fea += cls("plainCont", plain + cont)
    for suffix, _c in COLOURS:
        fea += cls(suffix, [twins[(d, suffix)] for d in range(10)])

    def simple_lookup(name, pairs):
        out = f"lookup {name} {{\n"
        out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
        return out + f"}} {name};\n"

    fea += simple_lookup("toCont", [(digits[d], twins[(d, "cont")])
                                    for d in range(10)])
    fea += simple_lookup("toFrac",
                         [(digits[d], twins[(d, "frac")]) for d in range(10)]
                         + [(twins[(d, "cont")], twins[(d, "frac")])
                            for d in range(10)])
    for suffix, _c in COLOURS:
        fea += simple_lookup(
            f"to_{suffix}",
            [(digits[d], twins[(d, suffix)]) for d in range(10)]
            + [(twins[(d, "cont")], twins[(d, suffix)]) for d in range(10)])

    fea += "feature calt {\n"
    # stage 1a: mark continuation digits of each run
    fea += ("  lookup ContMark {\n"
            "    sub @plainCont @plain' lookup toCont;\n"
            "  } ContMark;\n")
    # stage 1b: fraction digits after . or , stay ink
    fea += "  lookup FracMark {\n"
    for sep in seps:
        fea += f"    sub @plainCont {sep} @plain' lookup toFrac;\n"
    fea += "    sub @frac @cont' lookup toFrac;\n  } FracMark;\n"
    # stage 1c: first digit of a space-separated group becomes .cont too,
    # so grouped numbers classify/propagate as one number
    fea += ("  lookup GroupCont {\n"
            f"    sub @plainCont {space} @plain' lookup toCont;\n"
            "  } GroupCont;\n")
    # stage 2: classify the first digit. Grouped shapes first (longest
    # bucket first), then ungrouped lookahead counts longest first.
    fea += "  lookup Classify {\n"
    grouped = [("magR", 3), ("magP", 2), ("magB", 1)]  # suffix, extra groups
    for suffix, extra in grouped:
        for first_group in (3, 2, 1):
            pat = [f"@plain' lookup to_{suffix}"]
            pat += ["@cont"] * (first_group - 1)
            for _ in range(extra):
                pat += [space] + ["@cont"] * 3
            fea += "    sub " + " ".join(pat) + ";\n"
    for r in range(11, 2, -1):  # r = digits after the first
        suffix = "magR" if r >= 9 else "magP" if r >= 6 else "magB"
        pat = [f"@plain' lookup to_{suffix}"] + ["@cont"] * r
        fea += "    sub " + " ".join(pat) + ";\n"
    fea += "  } Classify;\n"
    # stage 3: propagate colour through .cont digits, incl. across a
    # space into a following group of at least 3 digits
    fea += "  lookup Propagate {\n"
    for suffix, _c in COLOURS:
        fea += f"    sub @{suffix} @cont' lookup to_{suffix};\n"
        fea += (f"    sub @{suffix} {space} @cont' lookup to_{suffix} "
                f"@cont @cont;\n")
    fea += "  } Propagate;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [c for _s, c in COLOURS])
    rename(f, family)
    f.save(out_path)
    return out_path


def names(path, text):
    return [g[0] for g in shape(path, text)[1]]




LINES = [
    "42  850  12500  340000",
    "12500000  3400000000",
    "12 500 000 Kč  a  3 400 000 000",
    "Rozpočet 12500000 Kč",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Magnitude")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Magnitude.ttf"))
    ap.add_argument("--family", default="SmartOT Magnitude")
    args = ap.parse_args()
    print(build_magnitude(args.base, args.out, args.family))
