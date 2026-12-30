#!/usr/bin/env python3
"""SmartOT Emphasis: *word* spans and ALL-CAPS words in extra-bold.

*...* spans (1-24 chars, non-space at both edges) and runs of 3+
capitals render with wght 800 twins; the asterisks themselves dim
pale. Text layer untouched: calt substitutions only.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so glyphs are duplicated instanced from Inter variable
(base/Inter-Variable.ttf, OFL, from google/fonts) at wght 800 /
opsz 14, outlines scaled UPM 2048 -> 1000 into the base font as
.w800 twins (the Noto Markdown trick). Span matching is chunked
contextual rules, one per span length 24..1 (longest first), so the
24-char cap is exact: a longer span simply does not trigger. The
ALL-CAPS rule is three positional rules (first / middle / last of a
3+ capital run, already-bold twins count as capitals in context).

Honest limits: **double asterisks** are not special -- the inner
pair forms the span, the outer asterisks stay regular; multiplication
"2 *3* 4" reads as emphasis (edges must be non-space, so "a * b"
does not trigger); a 3+ capital run inside a mixed word (abcDEF)
bolds too; characters outside the twin set (Latin letters incl.
Czech diacritics, digits, basic punctuation) break a span.
Size cost: 244 KB TTF / 85 KB WOFF2, +179 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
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


CAP = 24


def build_emphasis(base_path, out_path, family):
    f = load(base_path)
    twins = add_axis_twins(f, base_path, "w800", wght=800)
    layers = {}
    dim_twin(f, "*", layers)
    edge = plain(f, "".join(c for c in CHARSET if c not in "* "))
    content = edge + plain(f, " ")
    caps = plain(f, UPPER)
    caps_bold = [twins[c] for c in UPPER if c in twins]
    fea = cls("edge", edge) + cls("content", content)
    fea += cls("caps", caps) + cls("capsOrBold", caps + caps_bold)
    fea += simple_lookup("toBold", [(glyph_for(f, c), twins[c])
                                    for c in twins])
    fea += simple_lookup("toDim", [(glyph_for(f, "*"),
                                    glyph_for(f, "*") + ".dim")])
    fea += "feature calt {\n"
    # stage 1: *...* spans, chunked by length, longest first (cap 24)
    fea += "  lookup AsteriskSpan {\n"
    star = glyph_for(f, "*")
    for n in range(CAP, 0, -1):
        fea += (f"    sub {star}' lookup toDim "
                + " ".join(span_content(n, "toBold"))
                + f" {star}' lookup toDim;\n")
    fea += "  } AsteriskSpan;\n"
    # stage 2: ALL-CAPS words (3+ capital run) -> wght 800
    fea += ("  lookup CapsBold {\n"
            "    sub @caps' lookup toBold @caps @caps;\n"
            "    sub @capsOrBold @caps' lookup toBold @caps;\n"
            "    sub @capsOrBold @capsOrBold @caps' lookup toBold;\n"
            "  } CapsBold;\n")
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [PALE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "This is *really* important.",
    "NEBOJ SE, to je *velmi* důležité!",
    "plain *one* and **double** stars",
    "AB CD ABC ABCD MixedCase",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Emphasis")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Emphasis.ttf"))
    ap.add_argument("--family", default="SmartOT Emphasis")
    args = ap.parse_args()
    print(build_emphasis(args.base, args.out, args.family))
