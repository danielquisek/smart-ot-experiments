#!/usr/bin/env python3
"""SmartOT MagnitudeWeight: numbers get bolder as they get bigger.

Under 1000 regular, thousands (4-6 digits) wght 600, millions and up
(7+ digits) wght 800. Space-grouped numbers (12 500 000) are
recognised approximately by group shape. Text layer untouched.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so digit glyphs are duplicated instanced from Inter
variable (base/Inter-Variable.ttf, OFL, from google/fonts) at wght
600 and wght 800 / opsz 14, outlines scaled UPM 2048 -> 1000 into
the base font as .w600 / .w800 twins (the Noto Markdown trick).
Staging follows Magnitude: continuation digits are marked .cont,
fraction digits after . or , are marked .frac and stay regular, the
first digit is classified by lookahead digit count / grouped shape
(longest first), then the weight propagates through .cont digits,
including across a space into a following group of 3+ digits.

Honest limits: a lone "42 850" is read as one grouped thousands
number (that is what Czech grouping looks like); but a list where
another number follows ("42 850 12500") classifies each number on its
own, and independent bold numbers never infect their neighbours.
Decimals bold only the integer
part; comma is a decimal separator, not a thousands separator; 13+
digit numbers stay wght 800. Size cost: 223 KB TTF / 79 KB WOFF2, +40 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import add_glyph, composite, glyph_for, load, rename, set_colr

HERE = os.path.dirname(os.path.abspath(__file__))
PALE = (0xBE, 0xBE, 0xC9, 0xFF)
LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýžàâäèêëìîïòôöùûüÿñçßæøå'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ'
LETTERS = LOWER + UPPER
DIGITS = "0123456789"
PUNCT = '.,;:!?()[]{}-–—/&%@#*+=<>|~^_$€£\'’‘“”„«»`"'
CHARSET = LETTERS + DIGITS + PUNCT + " "


def _vf_path(base_path):
    """Inter variable font: next to the base font, else in ../../base/."""
    for cand in (os.path.join(os.path.dirname(os.path.abspath(base_path)),
                              "Inter-Variable.ttf"),
                 os.path.join(HERE, "..", "..", "base", "Inter-Variable.ttf")):
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError(
        "Inter-Variable.ttf not found next to the base font or in base/. "
        "Download Inter[opsz,wght].ttf from google/fonts (ofl/inter, OFL) "
        "and save it as base/Inter-Variable.ttf.")


def add_axis_twins(f, base_path, suffix, wght, opsz=14, chars=CHARSET,
                   scale=1.0, shear=0.0, mono_adv=None):
    """Duplicate glyphs instanced from Inter variable at (wght, opsz).

    calt cannot change variation coordinates per glyph, so the needed
    glyph set is instanced with fontTools varLib.instancer (after
    subsetting the VF to `chars` for speed), outlines are decomposed,
    scaled from the VF UPM to the base UPM 1000 (plus optional extra
    `scale` / `shear` x += shear*y / uniform `mono_adv` advance with
    centred outlines) and added to the base font as .<suffix> twins.
    Returns {char: twin glyph name} for chars present in both fonts.
    """
    from fontTools import subset
    from fontTools.misc.transform import Transform
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    chars = "".join(dict.fromkeys(chars))
    vf = TTFont(_vf_path(base_path))
    opts = subset.Options()
    opts.layout_features = []
    ss = subset.Subsetter(opts)
    ss.populate(text=chars)
    ss.subset(vf)
    inst = instantiateVariableFont(vf, {"wght": wght, "opsz": opsz},
                                   inplace=False)
    glyphset = inst.getGlyphSet()
    inst_cmap = inst.getBestCmap()
    s = 1000.0 / inst["head"].unitsPerEm * scale
    twins = {}
    for ch in chars:
        gname = glyph_for(f, ch)
        src = inst_cmap.get(ord(ch))
        if not gname or not src:
            continue
        adv_inst, lsb_inst = inst["hmtx"][src]
        adv = mono_adv if mono_adv else round(adv_inst * s)
        dx = (mono_adv - adv_inst * s) / 2.0 if mono_adv else 0.0
        rec = DecomposingRecordingPen(glyphset)
        glyphset[src].draw(rec)
        pen = TTGlyphPen(None)
        rec.replay(TransformPen(pen, Transform(s, 0, shear * s, s, dx, 0)))
        name = f"{gname}.{suffix}"
        add_glyph(f, name, pen.glyph(), adv, lsb=round(lsb_inst * s + dx))
        twins[ch] = name
    return twins


def dim_twin(f, ch, layers):
    """Pale COLR twin of a marker glyph; palette index 0 must be PALE."""
    gname = glyph_for(f, ch)
    name = f"{gname}.dim"
    composite(f, name, [(gname, 0, 0)], f["hmtx"][gname][0])
    layers[name] = [(gname, 0)]
    return name


def cls(name, glyphs):
    glyphs = list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n"


def plain(f, chars):
    return [glyph_for(f, ch) for ch in dict.fromkeys(chars)
            if glyph_for(f, ch)]


def simple_lookup(name, pairs):
    out = f"lookup {name} {{\n"
    out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
    return out + f"}} {name};\n"


def span_content(n, twin_lookup):
    """Marked content glyphs for a span of n chars (non-space at edges)."""
    if n == 1:
        return [f"@edge' lookup {twin_lookup}"]
    return ([f"@edge' lookup {twin_lookup}"]
            + [f"@content' lookup {twin_lookup}"] * (n - 2)
            + [f"@edge' lookup {twin_lookup}"])


def build_magnitude_weight(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    space = glyph_for(f, " ")
    seps = [glyph_for(f, c) for c in ".,"]
    w600 = add_axis_twins(f, base_path, "w600", wght=600, chars=DIGITS)
    w800 = add_axis_twins(f, base_path, "w800", wght=800, chars=DIGITS)
    # grouped-number state twins: same outlines, distinct glyphs, so weight
    # propagates across spaces only inside a classified grouped number,
    # never from an independent bold number into the next list item
    gw600 = add_axis_twins(f, base_path, "gw600", wght=600, chars=DIGITS)
    gw800 = add_axis_twins(f, base_path, "gw800", wght=800, chars=DIGITS)
    tiers = [("w600", w600), ("w800", w800), ("gw600", gw600), ("gw800", gw800)]
    twins = {}
    for d in range(10):
        adv = f["hmtx"][digits[d]][0]
        for suffix in ("cont", "frac"):
            name = f"{digits[d]}.{suffix}"
            composite(f, name, [(digits[d], 0, 0)], adv)
            twins[(d, suffix)] = name
    cont = [twins[(d, "cont")] for d in range(10)]
    frac = [twins[(d, "frac")] for d in range(10)]
    fea = cls("plain", digits) + cls("cont", cont) + cls("frac", frac)
    fea += cls("plainCont", digits + cont)
    for suffix, tw in tiers:
        fea += cls(suffix, [tw[str(d)] for d in range(10)])
    fea += simple_lookup("toCont", [(digits[d], twins[(d, "cont")])
                                    for d in range(10)])
    fea += simple_lookup("toFrac",
                         [(digits[d], twins[(d, "frac")]) for d in range(10)]
                         + [(twins[(d, "cont")], twins[(d, "frac")])
                            for d in range(10)])
    for suffix, tw in tiers:
        fea += simple_lookup(
            f"to_{suffix}",
            [(digits[d], tw[str(d)]) for d in range(10)]
            + [(twins[(d, "cont")], tw[str(d)]) for d in range(10)])
    fea += "feature calt {\n"
    # stage 1a: mark continuation digits of each run
    fea += ("  lookup ContMark {\n"
            "    sub @plainCont @plain' lookup toCont;\n"
            "  } ContMark;\n")
    # stage 1b: fraction digits after . or , stay regular
    fea += "  lookup FracMark {\n"
    for sep in seps:
        fea += f"    sub @plainCont {sep} @plain' lookup toFrac;\n"
    fea += "    sub @frac @cont' lookup toFrac;\n  } FracMark;\n"
    # stage 2: classify the first digit of each run. Grouped shapes first
    # (head 1-3 digits + exact 3-digit groups), longest tier first in its
    # own lookup so ignore rules for a shorter tier cannot block a longer
    # match. A grouped candidate is ignored when another number follows
    # (a list like "42 850 12500" is not one grouped number), when a group
    # runs long ("12 5000"), or when it starts right after another number
    # (it is a group of that number, not a head). Then plain run length.
    for suffix, extra in (("gw800", 3), ("gw800", 2), ("gw600", 1)):
        fea += f"  lookup Classify{suffix}{extra} {{\n"
        pats = []
        for first_group in (3, 2, 1):
            pat = [f"@plain' lookup to_{suffix}"]
            pat += ["@cont"] * (first_group - 1)
            for _ in range(extra):
                pat += [space, "@plain", "@cont", "@cont"]
            pats.append(pat)
        for pat in pats:
            plain_pat = [tok.split(" lookup")[0] for tok in pat]
            fea += "    ignore sub " + " ".join(plain_pat) + f" {space} @plain;\n"
            fea += "    ignore sub " + " ".join(plain_pat) + " @cont;\n"
            for pre in ("@plainCont", "@gw600", "@gw800"):
                fea += (f"    ignore sub {pre} {space} "
                        + " ".join(plain_pat) + ";\n")
        for pat in pats:
            fea += "    sub " + " ".join(pat) + ";\n"
        fea += f"  }} Classify{suffix}{extra};\n"
    fea += "  lookup Classify {\n"
    for r in range(11, 2, -1):  # r = digits after the first
        suffix = "w800" if r >= 6 else "w600"
        pat = [f"@plain' lookup to_{suffix}"] + ["@cont"] * r
        fea += "    sub " + " ".join(pat) + ";\n"
    fea += "  } Classify;\n"
    # stage 3: propagate the weight through .cont digits / groups
    fea += "  lookup Propagate {\n"
    for suffix, _tw in tiers:
        fea += f"    sub @{suffix} @cont' lookup to_{suffix};\n"
    for suffix in ("gw600", "gw800"):
        fea += (f"    sub @{suffix} {space} @plain' lookup to_{suffix} "
                f"@cont @cont;\n")
    fea += "  } Propagate;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "42  850  12500  340000",
    "12500000  3400000000",
    "12 500 000 Kč  a  3 400 000",
    "Rozpočet 12500000 Kč, sleva 250",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT MagnitudeWeight")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-MagnitudeWeight.ttf"))
    ap.add_argument("--family", default="SmartOT MagnitudeWeight")
    args = ap.parse_args()
    print(build_magnitude_weight(args.base, args.out, args.family))
