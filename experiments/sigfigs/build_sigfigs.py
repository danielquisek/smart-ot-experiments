#!/usr/bin/env python3
"""SmartOT SigFigs: only 3 significant figures stay ink.

Digits beyond the 3rd significant figure go pale, leading zeros go
pale (0.0042: the zeros before the 4), and trailing zeros after a
decimal separator go pale (1.2300, 1.20). Text layer untouched:
calt substitutions only.

How (staged lookups, each a separate named lookup in order):
1. .cont twins for non-first digits of a run, .frac for the first
   fraction digit after . or ,
2. leading zeros -> .lead (pale), propagating across the separator
3. first non-zero digit -> .s1, then .s2, .s3, then .pale beyond,
   counting across the separator
4. fraction zeros followed (after any zero run) by a non-zero digit
   are protected as .keep (they are significant, e.g. 1.203)
5. remaining .s2/.s3 fraction zeros are trailing zeros -> .pale

Honest limits: comma and point are both read as decimal separators,
so version numbers/dates with dots (1.20.3) and English thousands
commas (1,200) are treated as decimals; a lone "0" stays ink while
"00" goes pale; trailing-zero detection looks back at most 12
fraction digits from the separator (beyond that the digit is already
pale as >3 sig figs, except after very long leading-zero runs);
the separator itself always stays ink.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import composite, glyph_for, load, rename, set_colr

HERE = os.path.dirname(os.path.abspath(__file__))
PALE = (0xA8, 0xB4, 0xC8, 0xFF)
STATES = ("cont", "frac", "lead", "s1", "s2", "s3", "pale", "keep")
MAX_FRAC_LOOKBACK = 12


def build_sigfigs(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    seps = [glyph_for(f, c) for c in ".,"]

    layers = {}
    twins = {}
    for d in range(10):
        adv = f["hmtx"][digits[d]][0]
        for suffix in STATES:
            name = f"{digits[d]}.{suffix}"
            composite(f, name, [(digits[d], 0, 0)], adv)
            twins[(d, suffix)] = name
            if suffix in ("lead", "pale"):
                layers[name] = [(digits[d], 0)]

    def cls(name, glyphs):
        return f"@{name} = [{' '.join(glyphs)}];\n"

    plain = digits
    cont = [twins[(d, "cont")] for d in range(10)]
    frac = [twins[(d, "frac")] for d in range(10)]
    lead = [twins[(d, "lead")] for d in range(10)]
    fea = cls("plain", plain) + cls("cont", cont) + cls("frac", frac)
    fea += cls("plainCont", plain + cont)
    fea += cls("contFrac", cont + frac)
    fea += cls("lead", lead)
    for s in ("s1", "s2", "s3", "pale"):
        fea += cls(s, [twins[(d, s)] for d in range(10)])
    fea += cls("plainNZ", digits[1:])
    fea += cls("contNZ", [twins[(d, "cont")] for d in range(1, 10)])
    fea += cls("fracNZ", [twins[(d, "frac")] for d in range(1, 10)])
    fea += cls("zeroS", [twins[(0, s)] for s in ("s1", "s2", "s3")])
    zero_states = [digits[0]] + [twins[(0, s)] for s in STATES]
    fea += cls("zeroStates", zero_states)
    fea += cls("nonzeroStates",
               digits[1:] + [twins[(d, s)] for d in range(1, 10)
                             for s in STATES])
    fea += cls("digitStates",
               digits + [twins[(d, s)] for d in range(10) for s in STATES])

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
    fea += simple_lookup("toLead",
                         [(digits[d], twins[(d, "lead")]) for d in range(10)]
                         + [(twins[(d, s)], twins[(d, "lead")])
                            for d in range(10) for s in ("cont", "frac")])
    for target in ("s1", "s2", "s3", "pale"):
        sources = ("cont", "frac") if target != "s1" else \
            ("cont", "frac")
        pairs = [(digits[d], twins[(d, target)]) for d in range(10)]
        pairs += [(twins[(d, s)], twins[(d, target)])
                  for d in range(10) for s in sources]
        if target == "pale":  # trailing-zero stage repaints s-state zeros
            pairs += [(twins[(d, s)], twins[(d, "pale")])
                      for d in range(10) for s in ("s1", "s2", "s3")]
        fea += simple_lookup(f"to_{target}", pairs)
    fea += simple_lookup("toKeep",
                         [(twins[(0, s)], twins[(0, "keep")])
                          for s in ("s1", "s2", "s3")])

    zero = digits[0]
    fea += "feature calt {\n"
    fea += ("  lookup ContMark {\n"
            "    sub @plainCont @plain' lookup toCont;\n"
            "  } ContMark;\n")
    fea += "  lookup FracMark {\n"
    for sep in seps:
        fea += f"    sub @plainCont {sep} @plain' lookup toFrac;\n"
    # only the first fraction digit is .frac; the rest stay .cont so
    # lead/sig-count propagation can walk through them
    fea += "  } FracMark;\n"
    # leading zeros: plain zero with more number after it, then propagate
    fea += "  lookup LeadMark {\n"
    fea += f"    sub {zero}' lookup toLead @cont;\n"
    for sep in seps:
        fea += f"    sub {zero}' lookup toLead {sep} @frac;\n"
    fea += f"    sub @lead {twins[(0, 'cont')]}' lookup toLead;\n"
    for sep in seps:
        fea += f"    sub @lead {sep} {twins[(0, 'frac')]}' lookup toLead;\n"
    fea += "  } LeadMark;\n"
    # first significant digit
    fea += "  lookup S1Mark {\n"
    fea += "    sub @plainNZ' lookup to_s1;\n"
    fea += "    sub @lead @contNZ' lookup to_s1;\n"
    for sep in seps:
        fea += f"    sub @lead {sep} @fracNZ' lookup to_s1;\n"
    fea += "  } S1Mark;\n"
    # count s2, s3, then pale beyond; crosses the separator
    fea += "  lookup SigCount {\n"
    for back, target in (("s1", "s2"), ("s2", "s3"),
                         ("s3", "pale"), ("pale", "pale")):
        fea += f"    sub @{back} @contFrac' lookup to_{target};\n"
        for sep in seps:
            fea += f"    sub @{back} {sep} @frac' lookup to_{target};\n"
    fea += "  } SigCount;\n"
    # protect significant fraction zeros: zero run followed by non-zero
    fea += "  lookup ProtectZero {\n"
    for sep in seps:
        for k in range(MAX_FRAC_LOOKBACK + 1):
            back = " ".join([sep] + ["@digitStates"] * k)
            for m in range(MAX_FRAC_LOOKBACK + 1):
                look = " ".join(["@zeroStates"] * m + ["@nonzeroStates"])
                fea += f"    sub {back} @zeroS' lookup toKeep {look};\n"
    fea += "  } ProtectZero;\n"
    # unprotected s-state fraction zeros are trailing zeros -> pale
    fea += "  lookup TrailingZero {\n"
    for sep in seps:
        for k in range(MAX_FRAC_LOOKBACK + 1):
            back = " ".join([sep] + ["@digitStates"] * k)
            fea += f"    sub {back} @zeroS' lookup to_pale;\n"
    fea += "  } TrailingZero;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [PALE])
    rename(f, family)
    f.save(out_path)
    return out_path


def names(path, text):
    return [g[0] for g in shape(path, text)[1]]




LINES = [
    "12345  0.0042  1.2300",
    "1.20  1000  0042  42",
    "3.14159  0.10  12.0",
    "1,2300  0,0042",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT SigFigs")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-SigFigs.ttf"))
    ap.add_argument("--family", default="SmartOT SigFigs")
    args = ap.parse_args()
    print(build_sigfigs(args.base, args.out, args.family))
