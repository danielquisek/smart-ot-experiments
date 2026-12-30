#!/usr/bin/env python3
"""SmartOT Autogroup: ungrouped digit strings display grouped.

Digit strings of length 5-12 display grouping every 3 digits from the
right (1234567 -> 1 234 567). Group-start digits use a twin with a
thin-space gap built into its advance and outline offset, chosen by
length-pattern calt rules. Text layer untouched: copy keeps the raw
ungrouped digits. 4-digit and 13+-digit strings are left alone;
fraction digits after . or , are not grouped.

How: stage 1 marks non-first digits .cont (fraction digits .frac).
Stage 2 classifies the first digit by lookahead count (longest rule
first, so exact length wins): 5-12 digits -> .actF (active), else
.first (inactive). Stage 3 propagates .act through the run. Stage 4
classifies each active continuation digit by its exact remaining
digit count (again longest-first): remaining % 3 == 2 -> .gap twin,
otherwise .done twin.

Honest limits: grouping applies to any 5-12 digit string, including
IDs/phone numbers typed without spaces; a decimal comma/point ends
the integer part, so "1234567,89" groups only before the comma.
"""
import os

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import composite, glyph_for, load, rename

HERE = os.path.dirname(_os.path.abspath(__file__))
GAP = 160  # thin-space gap, font units (UPM 1000, space is 204)


def build_autogroup(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    seps = [glyph_for(f, c) for c in ".,"]

    twins = {}
    for d in range(10):
        adv = f["hmtx"][digits[d]][0]
        for suffix in ("cont", "frac", "first", "actF", "act", "done"):
            name = f"{digits[d]}.{suffix}"
            composite(f, name, [(digits[d], 0, 0)], adv)
            twins[(d, suffix)] = name
        # gap twin: outline shifted right, advance grows by the gap
        name = f"{digits[d]}.gap"
        composite(f, name, [(digits[d], GAP, 0)], adv + GAP)
        twins[(d, "gap")] = name

    def cls(name, glyphs):
        return f"@{name} = [{' '.join(glyphs)}];\n"

    plain = digits
    cont = [twins[(d, "cont")] for d in range(10)]
    frac = [twins[(d, "frac")] for d in range(10)]
    act = [twins[(d, "act")] for d in range(10)]
    actF = [twins[(d, "actF")] for d in range(10)]
    fea = cls("plain", plain) + cls("cont", cont) + cls("frac", frac)
    fea += cls("plainCont", plain + cont)
    fea += cls("act", act) + cls("actStates", actF + act)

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
    fea += simple_lookup("toFirst", [(digits[d], twins[(d, "first")])
                                     for d in range(10)])
    fea += simple_lookup("toActF", [(digits[d], twins[(d, "actF")])
                                    for d in range(10)])
    fea += simple_lookup("toAct", [(twins[(d, "cont")], twins[(d, "act")])
                                   for d in range(10)])
    fea += simple_lookup("toGap", [(twins[(d, "act")], twins[(d, "gap")])
                                   for d in range(10)])
    fea += simple_lookup("toDone", [(twins[(d, "act")], twins[(d, "done")])
                                    for d in range(10)])

    fea += "feature calt {\n"
    fea += ("  lookup ContMark {\n"
            "    sub @plainCont @plain' lookup toCont;\n"
            "  } ContMark;\n")
    fea += "  lookup FracMark {\n"
    for sep in seps:
        fea += f"    sub @plainCont {sep} @plain' lookup toFrac;\n"
    fea += "    sub @frac @cont' lookup toFrac;\n  } FracMark;\n"
    # classify first digit by exact run length (longest lookahead first)
    fea += "  lookup ClassifyFirst {\n"
    for r in range(12, -1, -1):  # r = digits after the first
        lookup = "toActF" if 4 <= r <= 11 else "toFirst"
        pat = [f"@plain' lookup {lookup}"] + ["@cont"] * r
        fea += "    sub " + " ".join(pat) + ";\n"
    fea += "  } ClassifyFirst;\n"
    fea += ("  lookup PropagateActive {\n"
            "    sub @actStates @cont' lookup toAct;\n"
            "  } PropagateActive;\n")
    # gap before a digit whose remaining count is 2, 5, 8 (group start)
    fea += "  lookup GapMark {\n"
    for r in range(10, -1, -1):  # r = digits after this one
        lookup = "toGap" if r % 3 == 2 else "toDone"
        pat = [f"@act' lookup {lookup}"] + ["@act"] * r
        fea += "    sub " + " ".join(pat) + ";\n"
    fea += "  } GapMark;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


def shaped(path, text):
    return shape(path, text)[1]




LINES = [
    "12345  123456  1234567",
    "12345678  123456789012",
    "Účet 1234567890, kód 1234",
    "1234567,89 Kč",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Autogroup")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Autogroup.ttf"))
    ap.add_argument("--family", default="SmartOT Autogroup")
    args = ap.parse_args()
    print(build_autogroup(args.base, args.out, args.family))
