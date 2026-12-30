#!/usr/bin/env python3
"""SmartOT HeadingOptical: "# " lines become optical-size headings.

Text after a "# " trigger (up to 40 chars) renders with opsz 32 +
wght 700 twins scaled 1.15x; the # dims pale. Text layer untouched:
delete the # and it is plain text again, copy keeps the markdown.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so glyphs are duplicated instanced from Inter variable
(base/Inter-Variable.ttf, OFL, from google/fonts) at wght 700 /
opsz 32 (the display optical size: tighter spacing, finer detail),
outlines scaled UPM 2048 -> 1000 and a further 1.15x into the base
font as .head twins (the Noto Markdown trick). Matching is chunked
contextual rules, one per heading length 40..1 (longest first), so
the 40-char propagation cap is exact.

Honest limits: a font cannot see line starts, so "# " triggers
anywhere -- "issue # 5 fixed" styles "5 fixed" as a heading; only
the single-# form works ("## " does not); a heading longer than 40
chars, or body text in the same shaping run after a short heading,
is styled for the first 40 chars after "# " and then stops; line
height does not grow with the 1.15x glyphs, so tight leading can
clip; characters outside the twin set (Latin letters incl. Czech
diacritics, digits, basic punctuation) end the heading early.
Size cost: 247 KB TTF / 85 KB WOFF2, +179 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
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


CAP = 40


def build_heading_optical(base_path, out_path, family):
    f = load(base_path)
    twins = add_axis_twins(f, base_path, "head", wght=700, opsz=32,
                           scale=1.15)
    layers = {}
    dim_twin(f, "#", layers)
    edge = plain(f, "".join(c for c in CHARSET if c not in "# "))
    content = edge + plain(f, " ")
    fea = cls("edge", edge) + cls("content", content)
    fea += simple_lookup("toHead", [(glyph_for(f, c), twins[c])
                                    for c in twins])
    fea += simple_lookup("toDim", [(glyph_for(f, "#"),
                                    glyph_for(f, "#") + ".dim")])
    fea += "feature calt {\n"
    # chunked by heading length, longest first (propagation cap 40);
    # no closing marker, so the longest available length wins
    fea += "  lookup Heading {\n"
    hash_g, space = glyph_for(f, "#"), glyph_for(f, " ")
    # only the single-# form: a # directly after another # cannot trigger
    fea += f"    ignore sub {hash_g} {hash_g}' {space};\n"
    for n in range(CAP, 0, -1):
        body = [f"@edge' lookup toHead"] + \
            [f"@content' lookup toHead"] * (n - 1)
        fea += (f"    sub {hash_g}' lookup toDim {space}' lookup toHead "
                + " ".join(body) + ";\n")
    fea += "  } Heading;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [PALE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "# Chapter heading",
    "Ordinary text under the heading.",
    "# Second heading 123",
    "Price # 5 is not a heading (approx)",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT HeadingOptical")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-HeadingOptical.ttf"))
    ap.add_argument("--family", default="SmartOT HeadingOptical")
    args = ap.parse_args()
    print(build_heading_optical(args.base, args.out, args.family))
