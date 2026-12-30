#!/usr/bin/env python3
"""SmartOT QuoteSlant: quoted text slants like italic.

"...", „...“ / „...”, “...”, French «...» (an optional space just
inside each guillemet is allowed, as French typesetting sets
« bonjour ») and German single ‚...‘ spans (1-32 chars, non-space
at both edges) render with shear-transformed twins; the quote
marks dim pale. Text layer untouched: calt substitutions only.

Technique (variable axes): calt cannot change variation coordinates
per glyph -- and this Inter variable font has no ital axis anyway
(only opsz/wght) -- so glyphs are duplicated instanced from Inter
variable (base/Inter-Variable.ttf, OFL, from google/fonts) at
wght 400 / opsz 14 and sheared (x += 0.18*y, about 10 degrees, an
oblique approximation of italic), outlines scaled UPM 2048 -> 1000
into the base font as .slant twins (the Noto Markdown trick). Span
matching is chunked contextual rules, one per span length 32..1 per
quote pair (longest first), so the 32-char cap is exact: a longer
quotation simply does not trigger.

Honest limits: shear is not a true italic (letterforms do not
change, just lean); advances are unchanged, so slanted glyphs lean
into the following glyph's space; straight quotes pair with the
nearest following straight quote, so inch marks (5" x 3") can pair
up and slant the middle; straight single quotes / apostrophes do
not trigger (only the German ‚...‘ pair does, and English ‘...’
does not); a narrow no-break space inside « » does not count as
the optional inner space, only a plain space does; characters
outside the twin set (Latin letters incl. Czech diacritics,
digits, basic punctuation) break a span.
Size cost: 271 KB TTF / 87 KB WOFF2 (net smaller than base: feature tables are rebuilt) (base 336 KB).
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
PUNCT = '.,;:!?()[]{}-–—/&%@#*+=<>|~^_$€£\'’‘‚“”„«»`"'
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


CAP = 32
PAIRS = [('"', '"'), ("„", "“"), ("„", "”"), ("“", "”"),
         ("«", "»"),    # French guillemets
         ("‚", "‘")]    # German single quotes


def build_quote_slant(base_path, out_path, family):
    f = load(base_path)
    twins = add_axis_twins(f, base_path, "slant", wght=400, shear=0.18)
    layers = {}
    quote_chars = list(dict.fromkeys("".join("".join(p) for p in PAIRS)))
    for ch in quote_chars:
        dim_twin(f, ch, layers)
    edge = plain(f, "".join(c for c in CHARSET if c not in ' "„“”«»‚‘'))
    content = edge + plain(f, " ")
    fea = cls("edge", edge) + cls("content", content)
    fea += simple_lookup("toSlant", [(glyph_for(f, c), twins[c])
                                     for c in twins])
    fea += simple_lookup("toDim", [(glyph_for(f, c),
                                    glyph_for(f, c) + ".dim")
                                   for c in quote_chars])
    fea += "feature calt {\n"
    # chunked by span length, longest first (cap 32), all quote pairs
    fea += "  lookup QuoteSpan {\n"
    space = f"{glyph_for(f, ' ')}' lookup toSlant"
    for n in range(CAP, 0, -1):
        for open_ch, close_ch in PAIRS:
            content = span_content(n, "toSlant")
            variants = [content]
            if open_ch == "«":
                # French style sets a space inside the guillemets:
                # « bonjour », «bonjour » and « bonjour» all slant
                variants += [[space] + content, content + [space],
                             [space] + content + [space]]
            for variant in variants:
                fea += (f"    sub {glyph_for(f, open_ch)}' lookup toDim "
                        + " ".join(variant)
                        + f" {glyph_for(f, close_ch)}' lookup toDim;\n")
    fea += "  } QuoteSpan;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [PALE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "Řekl „ahoj světe“ a šel dál.",
    'She said "hello there" twice.',
    "„Velmi důležité,“ řekl tiše.",
    "No quotes, no slant at all.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT QuoteSlant")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-QuoteSlant.ttf"))
    ap.add_argument("--family", default="SmartOT QuoteSlant")
    args = ap.parse_args()
    print(build_quote_slant(args.base, args.out, args.family))
