#!/usr/bin/env python3
"""SmartOT Medical: lab values colour by range (calt + COLR).

Number + unit colours green in range, red out of range, for a fixed
panel: glucose 3.9-5.5 mmol/l, cholesterol <5.0 mmol/l, haemoglobin
120-160 g/l, CRP <10 mg/l. Text layer untouched.

How: digit-pattern rules classify the value at its first digit, using
lookahead over the rest of the number and the unit; the verdict then
propagates through the remaining digits, separator, space and unit via
glyph variants (.in/.out, .ins/.outs, .inu/.outu). Glucose and
cholesterol share the unit mmol/l, so those two need their label in
front of the value (glucose: Glukóza/glukóza, Glucose/glucose,
Glukose/glukose, Glucosa/glucosa; cholesterol: Cholesterol/
cholesterol, Cholesterin/cholesterin, Colesterol/colesterol,
Cholestérol/cholestérol; optionally with a colon) to tell them apart;
g/l and mg/l are unambiguous in this panel, so haemoglobin (including
Hämoglobin) and CRP colour from the unit alone, whatever the label.
An unlabelled mmol/l value stays ink rather than guessing.

Limits: classification reads at most two decimal places (5,51 mmol/l
glucose colours out); ranges are fixed, no
age/sex/fasting adjustment; labels other than the listed spellings and
values without a unit are not coloured; a g/l or mg/l value for some
other analyte would be judged by the haemoglobin/CRP range.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (RED, GREEN, load, glyph_for, composite,
                              set_colr, rename, fea_class)

# number patterns: list of tokens; a token is a string of allowed digits
# or "," for the decimal separator (comma or period)
SEP = ","
D = "0123456789"


def build_medical(base_path, out_path, family):
    f = load(base_path)
    digit_glyph = {c: glyph_for(f, c) for c in D}
    digits = [digit_glyph[c] for c in D]
    comma, period = glyph_for(f, ","), glyph_for(f, ".")
    space = glyph_for(f, " ")
    unit_chars = "molgL/"
    unit_glyphs = [glyph_for(f, c) for c in unit_chars]

    layers = {}
    for g in digits + [comma, period]:
        adv = f["hmtx"][g][0]
        for suf, col in (("in", 0), ("out", 1)):
            composite(f, f"{g}.{suf}", [(g, 0, 0)], adv)
            layers[f"{g}.{suf}"] = [(g, col)]
    sadv = f["hmtx"][space][0]
    for suf in ("ins", "outs"):
        composite(f, f"{space}.{suf}", [(space, 0, 0)], sadv)
    for g in unit_glyphs:
        adv = f["hmtx"][g][0]
        for suf, col in (("inu", 0), ("outu", 1)):
            composite(f, f"{g}.{suf}", [(g, 0, 0)], adv)
            layers[f"{g}.{suf}"] = [(g, col)]

    fea = fea_class("inG", [f"{g}.in" for g in digits + [comma, period]])
    fea += fea_class("outG", [f"{g}.out" for g in digits + [comma, period]])
    fea += fea_class("inuG", [f"{g}.inu" for g in unit_glyphs])
    fea += fea_class("outuG", [f"{g}.outu" for g in unit_glyphs])
    num_glyphs = digits + [comma, period]
    fea += fea_class("numG", num_glyphs)
    fea += fea_class("unitG", unit_glyphs)

    def simple(name, pairs):
        return (f"lookup {name} {{\n"
                + "".join(f"  sub {a} by {b};\n" for a, b in pairs)
                + f"}} {name};\n")

    fea += simple("toIn", [(g, f"{g}.in") for g in num_glyphs])
    fea += simple("toOut", [(g, f"{g}.out") for g in num_glyphs])
    fea += simple("toIns", [(space, f"{space}.ins")])
    fea += simple("toOuts", [(space, f"{space}.outs")])
    fea += simple("toInu", [(g, f"{g}.inu") for g in unit_glyphs])
    fea += simple("toOutu", [(g, f"{g}.outu") for g in unit_glyphs])

    rules = []
    # propagation first: a digit after a classified digit inherits the
    # verdict, so it is never re-classified as a new value
    for verdict, cls in (("In", "inG"), ("Out", "outG")):
        rules.append(f"  sub @{cls} @numG' lookup to{verdict};\n")
        rules.append(f"  sub @{cls} {space}' lookup to{verdict}s;\n")
        rules.append(f"  sub @{cls} @unitG' lookup to{verdict}u;\n")
        rules.append(f"  sub {space}.{verdict.lower()}s @unitG' "
                     f"lookup to{verdict}u;\n")
        rules.append(f"  sub @{verdict.lower()}uG @unitG' "
                     f"lookup to{verdict}u;\n")

    def token_fea(token):
        if token == SEP:
            return f"[{comma} {period}]"
        gs = [digit_glyph[c] for c in token]
        return gs[0] if len(gs) == 1 else "[" + " ".join(gs) + "]"

    def unit_fea(unit):
        return " ".join(glyph_for(f, c) for c in unit)

    def classify(labels, unit, in_patterns, out_patterns):
        """labels: list of label strings, or [None] for unit-triggered."""
        out = []
        for verdict, patterns in (("In", in_patterns),
                                  ("Out", out_patterns)):
            for pattern in patterns:
                first = token_fea(pattern[0])
                rest = " ".join(token_fea(t) for t in pattern[1:])
                for label in labels:
                    if label is None:
                        backs = [""]
                    else:
                        lab = " ".join(glyph_for(f, c) for c in label)
                        backs = [f"{lab} {space} ",
                                 f"{lab} {glyph_for(f, ':')} {space} "]
                    for back in backs:
                        for gap in (f"{space} ", ""):
                            mid = (rest + " ") if rest else ""
                            out.append(
                                f"  sub {back}{first}' lookup to{verdict} "
                                f"{mid}{gap}{unit_fea(unit)};\n")
        return out

    # glucose 3.9-5.5 mmol/l (label required, unit shared)
    rules += classify(
        ["Glukóza", "glukóza", "Glucose", "glucose",
         "Glukose", "glukose", "Glucosa", "glucosa"], "mmol/l",
        in_patterns=[["4"], ["5"], ["3", SEP, "9"], ["4", SEP, D],
                     ["5", SEP, "012345"], ["3", SEP, "9", D],
                     ["4", SEP, D, D], ["5", SEP, "01234", D],
                     ["5", SEP, "5", "0"]],
        out_patterns=[["012"], ["3"], ["6789"], ["012", SEP, D],
                      ["3", SEP, "012345678"], ["5", SEP, "6789"],
                      ["5", SEP, "5", "123456789"],
                      ["6789", SEP, D], ["123456789", D],
                      ["123456789", D, SEP, D], ["123456789", D, D]])
    # cholesterol <5.0 mmol/l (label required, unit shared)
    rules += classify(
        ["Cholesterol", "cholesterol", "Cholesterin", "cholesterin",
         "Colesterol", "colesterol", "Cholestérol", "cholestérol"],
        "mmol/l",
        in_patterns=[["01234"], ["01234", SEP, D], ["01234", SEP, D, D]],
        out_patterns=[["56789"], ["56789", SEP, D], ["123456789", D],
                      ["123456789", D, SEP, D], ["123456789", D, D]])
    # haemoglobin 120-160 g/l (unit-triggered, so Hämoglobin /
    # Hemoglobin / any label colours the same; no label list needed)
    rules += classify(
        [None], "g/l",
        in_patterns=[["1", "2345", D], ["1", "6", "0"],
                     ["1", "2345", D, SEP, D], ["1", "6", "0", SEP, D]],
        out_patterns=[[D], [D, SEP, D], ["123456789", D],
                      ["123456789", D, SEP, D], ["1", "01", D],
                      ["1", "6", "123456789"], ["1", "789", D],
                      ["23456789", D, D], ["123456789", D, D, D]])
    # CRP <10 mg/l (unit-triggered)
    rules += classify(
        [None], "mg/l",
        in_patterns=[[D], [D, SEP, D], [D, SEP, D, D]],
        out_patterns=[["123456789", D], ["123456789", D, SEP, D],
                      ["123456789", D, D]])

    fea += "lookup medical {\n" + "".join(rules) + "} medical;\n"
    fea += "feature calt {\n  lookup medical;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREEN, RED])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "Glukóza 4,8 mmol/l, glukóza 7,2 mmol/l",
    "Glukose 4,8 mmol/l, glucosa 7,2 mmol/l",
    "Cholesterol 4,6 mmol/l, cholesterol 6,1 mmol/l",
    "Cholesterin 4,6 mmol/l, colesterol 6,1 mmol/l",
    "Cholestérol 4,6 mmol/l, cholestérol 6,1 mmol/l",
    "Hämoglobin 145 g/l, Hämoglobin 98 g/l",
    "CRP 6 mg/l, CRP 48 mg/l",
    "Bez popisku: 145 g/l, 4,8 mmol/l",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Medical")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Medical.ttf"))
    ap.add_argument("--family", default="SmartOT Medical")
    args = ap.parse_args()
    print(build_medical(args.base, args.out, args.family))
