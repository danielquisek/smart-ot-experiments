#!/usr/bin/env python3
"""SmartOT CSVChart: label,number pairs grow a bar chart (calt + COLR).

Type CSV-ish pairs -- "Jan,10 Feb,40 Mar,25 Apr,70" -- and each pair
becomes a column: the label turns blue, the digits take the bar colour,
and a column rises above the number. Scaling is fixed and absolute:
the pale track behind every column is the full 0-100 scale, and the
filled column height is the value bucketed DOWN to the nearest ten
(25 and 29 both draw the 20 column; 99 draws 90, only 100 fills the
track). Colour follows the same ten-bucket on a blue -> green ->
amber -> red ramp, so equal heights always share a colour. A value
of 0-9 draws a small stub so the pair still registers. Text layer
untouched: copy/paste keeps "Jan,10".

Trigger: a label of letters (Latin incl. Czech diacritics, up to 12
letters coloured), a comma with NO space after it, an integer 0-100,
then a boundary: space, semicolon, closing bracket, ! ? : / - , or
". " / ", " (full stop or comma plus space, so a decimal like
"Jan,2.5" never triggers, and in a glued row "Jan,10,Feb,25 "
only the last pair draws). The
bar appears once that boundary is typed, so end a line of pairs with
a space or a full stop plus space.

Limits: integers 0-100 only -- 101+ and negatives draw nothing (the
scale is not rescaled or capped), no decimals, no space after the
comma, labels are letters only (a digit touching the comma kills
the pair -- "Q1,50" draws nothing -- while a hyphen just shortens
the coloured label: "New-York,50" colours York and still draws).
Any prose of the shape word,number triggers too.
Columns rise well above the cap height: use a generous line-height
(about 1.8) or columns will crowd the line above.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, rect_glyph, set_colr, rename

# bucket colours for 0,10,...,100
RAMP = [
    (0xB8, 0xC4, 0xD6, 0xFF), (0x00, 0x57, 0xB8, 0xFF),
    (0x00, 0x7A, 0xC8, 0xFF), (0x00, 0x9E, 0xA8, 0xFF),
    (0x0E, 0xA8, 0x6E, 0xFF), (0x3D, 0xB8, 0x3D, 0xFF),
    (0x8F, 0xC0, 0x1E, 0xFF), (0xE8, 0xA8, 0x00, 0xFF),
    (0xE8, 0x6E, 0x00, 0xFF), (0xE0, 0x4A, 0x00, 0xFF),
    (0xD9, 0x2B, 0x2B, 0xFF),
]
TRACK = (0xE3, 0xE8, 0xF2, 0xFF)
AXIS = (0x8A, 0x94, 0xA6, 0xFF)
LABEL = (0x00, 0x57, 0xB8, 0xFF)
COMMA = (0x8A, 0x94, 0xA6, 0xFF)
PALETTE = RAMP + [TRACK, AXIS, LABEL, COMMA]
TRACK_IDX, AXIS_IDX, LABEL_IDX, COMMA_IDX = 11, 12, 13, 14

LABEL_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "áčďéěíňóřšťúůýžäöüàâçèêëîïôùûÿñøåæœ"
               "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒ")
BAR_Y0 = 815            # column base, above the digits (cap height ~730)
TRACK_H = 620           # full 0-100 track height; top at 1435
STUB_H = 26             # column height for the 0 bucket


def bucket_of(value):
    return (value // 10) * 10


def fix_lsbs(f, original_order):
    """New glyphs (twins, COLR layers far from the origin) need
    hmtx lsb = xMin, or some renderers misplace the layers."""
    glyf = f["glyf"]
    for name in f.getGlyphOrder():
        if name in original_order:
            continue
        g = glyf[name]
        g.recalcBounds(glyf)
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def build_csvchart(base_path, out_path, family):
    f = load(base_path)
    original_order = set(f.getGlyphOrder())
    digits = [glyph_for(f, str(d)) for d in range(10)]
    comma = glyph_for(f, ",")
    period = glyph_for(f, ".")
    adv = lambda g: f["hmtx"][g][0]
    layers = {}

    # label twins (blue) for every label letter
    label_glyphs, label_twins = [], []
    for ch in dict.fromkeys(LABEL_CHARS):
        g = glyph_for(f, ch)
        if not g or g in label_glyphs:
            continue
        twin = f"{g}.csvlabel"
        composite(f, twin, [(g, 0, 0)], adv(g))
        layers[twin] = [(g, LABEL_IDX)]
        label_glyphs.append(g)
        label_twins.append(twin)

    # digit twins per bucket colour
    digit_twin = {}
    for d in range(10):
        for bucket in range(0, 101, 10):
            name = f"{digits[d]}.csv{bucket}"
            composite(f, name, [(digits[d], 0, 0)], adv(digits[d]))
            layers[name] = [(digits[d], bucket // 10)]
            digit_twin[(d, bucket)] = name

    # comma twins carry the column: one per typed form (widths differ)
    forms = [str(v) for v in range(10)] \
        + [f"{v:02d}" for v in range(100)] + ["100"]
    comma_twin = {}
    for form in forms:
        value = int(form)
        bucket = bucket_of(value)
        num_w = sum(adv(digits[int(c)]) for c in form)
        bw = min(num_w - 72, 340)
        x0 = adv(comma) + (num_w - bw) // 2
        x1 = x0 + bw
        h = STUB_H + round(bucket / 100 * (TRACK_H - STUB_H))
        tag = f"csv{form}"
        axis = rect_glyph(f, f"bar.axis.{tag}", x0 - 18, BAR_Y0 - 15,
                          x1 + 18, BAR_Y0, 0)
        track = rect_glyph(f, f"bar.track.{tag}", x0, BAR_Y0,
                           x1, BAR_Y0 + TRACK_H, 0)
        bar = rect_glyph(f, f"bar.col.{tag}", x0, BAR_Y0, x1, BAR_Y0 + h, 0)
        name = f"{comma}.{tag}"
        composite(f, name, [(comma, 0, 0)], adv(comma))
        layers[name] = [(comma, COMMA_IDX), (axis, AXIS_IDX),
                        (track, TRACK_IDX), (bar, bucket // 10)]
        comma_twin[form] = name

    boundary = [glyph_for(f, c) for c in " \u00a0;)]}!?:/-–"]
    boundary = [b for b in boundary if b]
    # boundary variants as lookahead sequences; ". " and ", " included,
    # bare "." / "," excluded so decimals and glued rows cannot trigger
    bnd_variants = ["@csvBnd", f"{period} @csvBnd", f"{comma} @csvBnd"]

    fea = "@csvLabel = [" + " ".join(label_glyphs) + "];\n"
    fea += "@csvLabelT = [" + " ".join(label_twins) + "];\n"
    fea += "@csvD = [" + " ".join(digits) + "];\n"
    fea += "@csvBnd = [" + " ".join(boundary) + "];\n"

    # stage 1: colour label letters (lookahead: rest of label, comma,
    # value shape, boundary); lengths 1..12
    value_shapes = ["@csvD", "@csvD @csvD",
                    f"{digits[1]} {digits[0]} {digits[0]}"]
    fea += "lookup csvLabel {\n"
    for length in range(1, 13):
        rest = " ".join(["@csvLabel"] * (length - 1))
        for shape in value_shapes:
            for bnd in bnd_variants:
                look = " ".join(x for x in [rest, comma, shape, bnd] if x)
                fea += f"  sub @csvLabel' {look} by @csvLabelT;\n"
    fea += "} csvLabel;\n"

    # stage 2: comma -> column twin, per exact typed form
    fea += "lookup csvComma {\n"
    for form in forms:
        seq = " ".join(digits[int(c)] for c in form)
        for bnd in bnd_variants:
            fea += (f"  sub @csvLabelT {comma}' {seq} {bnd} "
                    f"by {comma_twin[form]};\n")
    fea += "} csvComma;\n"

    # stage 3: digits take the bucket colour, chained off the comma twin
    fea += "lookup csvDigits {\n"
    for form in forms:
        bucket = bucket_of(int(form))
        chain = [comma_twin[form]]
        for c in form:
            d = int(c)
            fea += (f"  sub {' '.join(chain)} {digits[d]}' "
                    f"by {digit_twin[(d, bucket)]};\n")
            chain.append(digit_twin[(d, bucket)])
    fea += "} csvDigits;\n"

    fea += ("feature calt {\n  lookup csvLabel;\n  lookup csvComma;\n"
            "  lookup csvDigits;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_lsbs(f, original_order)
    rename(f, family)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, BAR_Y0 + TRACK_H + 45)
    f.save(out_path)
    print(out_path, len(forms), "value forms,", len(label_glyphs), "label letters")
    return out_path


LINES = [
    "Jan,10 Feb,40 Mar,25 Apr,70 May,100 Jun,5 ",
    "Praha,85 Brno,60 Ostrava,45 Plzeň,30 ",
    "a,0 b,20 c,50 d,90 e,100; f,101 g,2.5 ",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT CSVChart")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-CSVChart.ttf"))
    ap.add_argument("--family", default="SmartOT CSVChart")
    args = ap.parse_args()
    print(build_csvchart(args.base, args.out, args.family))
