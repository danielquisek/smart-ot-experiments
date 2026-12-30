#!/usr/bin/env python3
"""SmartOT WhisperShout: lowercase whispers, ALL-CAPS shouts.

Pure lowercase words render wght 300 (light), ALL-CAPS words (3+
capitals) wght 900 (black), mixed-case words stay regular. Text
layer untouched: calt substitutions only.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so letter glyphs are duplicated instanced from Inter
variable (base/Inter-Variable.ttf, OFL, from google/fonts) at wght
300 (lowercase) and wght 900 (capitals) / opsz 14, outlines scaled
UPM 2048 -> 1000 into the base font as .w300 / .w900 twins (the
Noto Markdown trick). Staging: (1) seed .mix twins (regular-outline
composites) where a lowercase and a capital touch; (2) propagate
.mix through the whole letter run -- rightwards in one pass,
leftwards one step per lookup application, so the lookup is applied
24 times (mixed words longer than ~24 letters left of the case
change can leak); (3) remaining plain lowercase -> .w300; (4) 3+
capital runs -> .w900 via first/middle/last positional rules.

Honest limits: single capitals and 2-capital words (I, OK) stay
regular; digits and apostrophes break words ("abc123" whispers
only the letters, "don't" whispers both parts); a capitalised word
at a sentence start is mixed case and stays regular, so sentence
starts do not whisper. Size cost: 241 KB TTF / 84 KB WOFF2, +250 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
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


def build_whisper_shout(base_path, out_path, family):
    f = load(base_path)
    light = add_axis_twins(f, base_path, "w300", wght=300, chars=LOWER)
    black = add_axis_twins(f, base_path, "w900", wght=900, chars=UPPER)
    mix = {}
    for ch in LETTERS:
        gname = glyph_for(f, ch)
        if gname:
            name = f"{gname}.mix"
            composite(f, name, [(gname, 0, 0)], f["hmtx"][gname][0])
            mix[ch] = name
    lower, upper = plain(f, LOWER), plain(f, UPPER)
    mix_glyphs = [mix[c] for c in LETTERS if c in mix]
    fea = cls("lower", lower) + cls("upper", upper)
    fea += cls("letters", lower + upper) + cls("mix", mix_glyphs)
    fea += cls("lowerOrMix", lower + mix_glyphs)
    fea += cls("upperOrMix", upper + mix_glyphs)
    fea += cls("upperOrBlack", upper + [black[c] for c in UPPER
                                        if c in black])
    fea += simple_lookup("toMix", [(glyph_for(f, c), mix[c]) for c in mix])
    fea += simple_lookup("toLight", [(glyph_for(f, c), light[c])
                                     for c in light])
    fea += simple_lookup("toBlack", [(glyph_for(f, c), black[c])
                                     for c in black])
    # contextual lookups referenced in order in calt; leftward .mix
    # spread is one letter per pass, so PropagateMix is defined under
    # 24 distinct names (feaLib deduplicates repeated references to
    # one lookup in a feature, which would collapse the passes)
    fea += ("lookup SeedMix {\n"
            "  sub @upper' lookup toMix @lower;\n"
            "  sub @lower' lookup toMix @upper;\n"
            "  sub @lowerOrMix @upper' lookup toMix;\n"
            "  sub @upperOrMix @lower' lookup toMix;\n"
            "} SeedMix;\n")
    for i in range(24):
        fea += (f"lookup PropagateMix{i} {{\n"
                "  sub @mix @letters' lookup toMix;\n"
                "  sub @letters' lookup toMix @mix;\n"
                f"}} PropagateMix{i};\n")
    fea += ("lookup Whisper {\n"
            "  sub @lower' lookup toLight;\n"
            "} Whisper;\n")
    fea += ("lookup Shout {\n"
            "  sub @upper' lookup toBlack @upper @upper;\n"
            "  sub @upperOrBlack @upper' lookup toBlack @upper;\n"
            "  sub @upperOrBlack @upperOrBlack @upper' lookup toBlack;\n"
            "} Shout;\n")
    fea += "feature calt {\n"
    fea += "  lookup SeedMix;\n"
    fea += "".join(f"  lookup PropagateMix{i};\n" for i in range(24))
    fea += "  lookup Whisper;\n  lookup Shout;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "ticho prosím, klid a mír",
    "POZOR! Tady se KŘIČÍ nahlas",
    "MixedCase stays regular, OK ne",
    "a I an ABC ab Abc aBC",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT WhisperShout")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-WhisperShout.ttf"))
    ap.add_argument("--family", default="SmartOT WhisperShout")
    args = ap.parse_args()
    print(build_whisper_shout(args.base, args.out, args.family))
