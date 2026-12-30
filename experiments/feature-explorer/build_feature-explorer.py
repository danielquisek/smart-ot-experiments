#!/usr/bin/env python3
"""SmartOT FeatureExplorer: type an OpenType feature tag, then a
sample, and the sample demonstrates the feature (calt + COLR).

    liga office waffle | frac 12/34 | smcp Hello World |
    onum 1234567890 | tnum 111 888 | ss01 1496

The tag turns blue, the scoped sample that follows it is underlined
green and swapped for pre-baked glyphs showing what the feature
would do. A "|" (or the 16-glyph scope cap) ends the sample, so
several demos can share a line. The text layer never changes: this
is a font pretending to be a feature tester, with calt rules doing
the pretending. The real features are not switched on.

How each demo is baked:
- liga: f-sequences merge into single ligature glyphs drawn in the
  font (f + dotless i / l / f, tightened), the swallowed letters
  becoming zero-width blanks. ffi/ffl win over ff/fi/fl.
- frac: digits before the slash become real numerator glyphs
  (.numr), the slash becomes the fraction slash, digits after it
  become denominator glyphs (.dnom). Up to 3 numerator digits.
- smcp: lowercase letters become scaled-down capitals (0.72x),
  Czech diacritics included; real capitals stay full height.
- onum: digits are re-proportioned old-style: 0 1 2 at x-height,
  6 8 tall, 3 4 5 7 9 descending. Simulated by scaling/shifting
  the lining figures, so the shapes are Inter's lining shapes.
- tnum: digits (and . ,) become the base font's real tabular
  figures (.tf), all one advance wide.
- ss01: 1 4 6 9 become the base font's real ss01 alternates;
  other digits stay lining but keep the green scope underline.

Scope rules: tags are lower-case only, must stand as a whole word
(not preceded by a word character), and need exactly one space then
a non-space sample. The sample is printable ASCII plus Czech
letters, spaces included, capped at 16 glyphs; "|" or any other
glyph ends it. A tag inside another feature's scope is just sample
text. Without a tag, "office 1/2 Hello 123" stays completely plain.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import Glyph

from smartot_helpers import (INK, BLUE, GREEN, load, glyph_for, add_glyph,
                             composite, rect_glyph, set_colr, rename,
                             fea_class)

FEATURES = ["liga", "frac", "smcp", "onum", "tnum", "ss01"]
CAP = 16
CZECH = "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
DIGITS = "0123456789"
DIGIT_NAMES = ["zero", "one", "two", "three", "four",
               "five", "six", "seven", "eight", "nine"]
PALETTE = [INK, BLUE, GREEN]
I_INK, I_BLUE, I_GREEN = 0, 1, 2
# old-style simulation per digit: (scale, dy)
ONUM = {"0": (0.75, 0), "1": (0.75, 0), "2": (0.75, 0),
        "6": (0.92, 0), "8": (0.92, 0),
        "3": (0.88, -120), "4": (0.88, -120), "5": (0.88, -120),
        "7": (0.88, -120), "9": (0.88, -120)}


def build_feature_explorer(base_path, out_path, family):
    f = load(base_path)
    layers = {}

    def scaled(gname, sx, sy, dy, suffix):
        name = f"{gname}.{suffix}"
        if name in f["glyf"]:
            return name
        pen = TTGlyphPen(f.getGlyphSet())
        f.getGlyphSet()[gname].draw(
            TransformPen(pen, (sx, 0, 0, sy, 0, dy)))
        glyph = pen.glyph()
        add_glyph(f, name, glyph, int(f["hmtx"][gname][0] * sx))
        glyph.recalcBounds(f["glyf"])
        # COLR layer glyphs position by lsb; it must equal xMin
        f["hmtx"][name] = (int(f["hmtx"][gname][0] * sx), glyph.xMin)
        return name

    underlines = {}

    def underline(adv):
        if adv not in underlines:
            name = f"fxunder.{adv}"
            rect_glyph(f, name, 8, -95, max(16, adv - 8), -68, 0)
            underlines[adv] = name
        return underlines[adv]

    def scoped_twin(name, src):
        """Twin showing src glyph, green scope underline beneath."""
        if name in f["glyf"]:
            return name
        adv = f["hmtx"][src][0]
        under = underline(adv)
        composite(f, name, [(src, 0, 0), (under, 0, 0)], adv)
        layers[name] = [(src, I_INK), (under, I_GREEN)]
        return name

    def transformed(feature, ch):
        """The pre-baked glyph demonstrating `feature` for `ch`."""
        g = glyph_for(f, ch)
        if feature == "smcp" and ch.islower():
            upper = glyph_for(f, ch.upper())
            if upper:
                return scaled(upper, 0.72, 0.72, 0, "smcp")
        elif feature == "onum" and ch in ONUM:
            s, dy = ONUM[ch]
            return scaled(g, s, s, dy, "onum")
        elif feature == "tnum" and ch in DIGITS:
            return DIGIT_NAMES[int(ch)] + ".tf"
        elif feature == "tnum" and ch in ".,":
            return ("period" if ch == "." else "comma") + ".tf"
        elif feature == "ss01" and ch in "1469":
            return DIGIT_NAMES[int(ch)] + ".ss01"
        return g

    target_chars = (string.ascii_letters + DIGITS + ".,:/'()-"
                    + CZECH + " ")
    target = [glyph_for(f, c) for c in target_chars]
    assert all(target), "target charset must exist in base font"
    space = glyph_for(f, " ")
    non_space_idx = [i for i, c in enumerate(target_chars) if c != " "]

    # numbered scoped twins per feature (propagation counts the scope)
    for feature in FEATURES:
        for ch, g in zip(target_chars, target):
            src = transformed(feature, ch)
            for n in range(1, CAP + 1):
                scoped_twin(f"{g}.fx{feature}{n}", src)

    # tag twins (blue) and the marker space that starts each scope
    for feature in FEATURES:
        for ch in feature:
            g = glyph_for(f, ch)
            name = f"{g}.fxtag{feature}"
            if name not in f["glyf"]:
                composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
                layers[name] = [(g, I_BLUE)]
        composite(f, f"{space}.fx{feature}start", [(space, 0, 0)],
                  f["hmtx"][space][0])

    # ligature glyphs: f merged with dotless i / l / f, tightened
    ligatures = {}
    f_glyph = glyph_for(f, "f")
    for seq, parts in [("fi", [(f_glyph, 0), ("dotlessi", 215)]),
                       ("fl", [(f_glyph, 0), (glyph_for(f, "l"), 220)]),
                       ("ff", [(f_glyph, 0), (f_glyph, 235)]),
                       ("ffi", [(f_glyph, 0), (f_glyph, 235),
                                ("dotlessi", 450)]),
                       ("ffl", [(f_glyph, 0), (f_glyph, 235),
                                (glyph_for(f, "l"), 455)])]:
        adv = parts[-1][1] + f["hmtx"][parts[-1][0]][0] - 25
        name = "_".join(seq) + ".fxlig"
        # parts baked into one outline: COLR layer composites with
        # x offsets lose them in some rasterisers (see Anatomy)
        from fontTools.pens.recordingPen import DecomposingRecordingPen
        pen = TTGlyphPen(None)
        for g, dx in parts:
            rec = DecomposingRecordingPen(f.getGlyphSet())
            f.getGlyphSet()[g].draw(rec)
            rec.replay(TransformPen(pen, (1, 0, 0, 1, dx, 0)))
        lig = pen.glyph()
        add_glyph(f, name, lig, adv)
        lig.recalcBounds(f["glyf"])
        f["hmtx"][name] = (adv, lig.xMin)
        ligatures[seq] = scoped_twin(f"{name}.scoped", name)
    blank = add_glyph(f, "blank.fx", Glyph(), 0)

    # fraction glyphs: numerator / fraction slash / denominator twins
    numr = {d: scoped_twin(f"{DIGIT_NAMES[int(d)]}.numr.fx",
                           DIGIT_NAMES[int(d)] + ".numr") for d in DIGITS}
    dnom = {d: scoped_twin(f"{DIGIT_NAMES[int(d)]}.dnom.fx",
                           DIGIT_NAMES[int(d)] + ".dnom") for d in DIGITS}
    fraction = scoped_twin("fraction.fx", "fraction")

    # ---- feature file ----
    fea = ""
    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + DIGITS + "_" + CZECH]
    fea += fea_class("wordChars", [g for g in word_chars if g])
    fea += fea_class("target", target)
    fea += fea_class("targetNS", [target[i] for i in non_space_idx])
    for feature in FEATURES:
        for n in range(1, CAP + 1):
            fea += fea_class(f"fx{feature}{n}",
                             [f"{g}.fx{feature}{n}" for g in target])
        fea += fea_class(f"fx{feature}1ns",
                         [f"{target[i]}.fx{feature}1"
                          for i in non_space_idx])

    # classes for the nested-tag guard below
    fea += fea_class("fxTagAny",
                     [f"{glyph_for(f, ch)}.fxtag{feature}"
                      for feature in FEATURES for ch in feature])
    fea += fea_class("fxScopeChar",
                     target + [f"{space}.fx{feature}start"
                               for feature in FEATURES])
    fea += "feature calt {\n"
    # 1. mark tags: whole word, exactly one space, then a sample;
    #    letters swap left to right (backtrack = swapped twins).
    #    A tag inside another tag's 16-glyph sample is just sample
    #    text: ignore a tag whose preceding glyphs, back to an
    #    already-marked tag, are all sample characters (a "|" or any
    #    other scope-ending glyph, or the cap, breaks the guard, so
    #    the next demo on the line still fires).
    fea += "  lookup Tags {\n"
    for feature in FEATURES:
        glyphs = [glyph_for(f, ch) for ch in feature]
        ctx = " ".join([glyphs[0] + "'"] + glyphs[1:])
        for dist in range(1, CAP + 1):
            fea += (f"    ignore sub @fxTagAny "
                    + "@fxScopeChar " * dist
                    + f"{ctx} {space} @targetNS;\n")
    for feature in FEATURES:
        glyphs = [glyph_for(f, ch) for ch in feature]
        ctx = " ".join([glyphs[0] + "'"] + glyphs[1:])
        fea += f"    ignore sub @wordChars {ctx} {space} @targetNS;\n"
        for i, g in enumerate(glyphs):
            ctx = " ".join([f"{p}.fxtag{feature}" for p in glyphs[:i]]
                           + [g + "'"] + glyphs[i + 1:])
            fea += (f"    sub {ctx} {space} @targetNS "
                    f"by {g}.fxtag{feature};\n")
        last = f"{glyphs[-1]}.fxtag{feature}"
        fea += (f"    sub {last} {space}' @targetNS "
                f"by {space}.fx{feature}start;\n")
    fea += "  } Tags;\n"
    # 2. propagation: numbered twins count the scope, capping it
    for feature in FEATURES:
        fea += (f"  lookup prop{feature}0 {{ sub {space}.fx{feature}start "
                f"@targetNS' by @fx{feature}1ns; }} prop{feature}0;\n")
        for n in range(1, CAP):
            fea += (f"  lookup prop{feature}{n} {{ sub @fx{feature}{n} "
                    f"@target' by @fx{feature}{n + 1}; }} "
                    f"prop{feature}{n};\n")
    # 3. liga merges: longest sequences first, swallowed letters blank
    fea += "  lookup LigaMerge {\n"
    f_twin = lambda n: f"{f_glyph}.fxliga{n}"
    for seq in ("ffi", "ffl", "ff", "fi", "fl"):
        twins = [f"{glyph_for(f, ch)}.fxliga" for ch in seq]
        for n in range(1, CAP - len(seq) + 2):
            ctx = " ".join([twins[0] + str(n) + "'"]
                           + [t + str(n + i)
                              for i, t in enumerate(twins[1:], 1)])
            fea += f"    sub {ctx} by {ligatures[seq]};\n"
            for i in range(1, len(seq)):
                before = " ".join([ligatures[seq]]
                                  + [blank] * (i - 1))
                fea += (f"    sub {before} {twins[i]}{n + i}' "
                        f"by {blank};\n")
    fea += "  } LigaMerge;\n"
    # 4. frac conversion: numerator digits, slash, denominator digits
    slash = glyph_for(f, "/")
    digit_twin = lambda d, n: f"{glyph_for(f, d)}.fxfrac{n}"
    # numerator conversion only for a whole run of 1-3 digits: the
    # glyph before the run must be a non-digit scoped glyph (start
    # space, letter, punctuation twin...), so 1234/5 stays lining
    # instead of converting its last three digits.
    for n in range(1, CAP + 1):
        fea += fea_class(f"fxFracDigit{n}",
                         [digit_twin(x, n) for x in DIGITS])
    non_digit = [f"{g}.fxfrac{n}" for g, ch in zip(target, target_chars)
                 if ch not in DIGITS for n in range(1, CAP + 1)]
    non_digit += [f"{space}.fxfracstart"] + list(numr.values()) \
        + list(dnom.values()) + [fraction]
    fea += fea_class("fracNonDigit", non_digit)
    fea += "  lookup FracNumr {\n"
    for length in (3, 2, 1):
        for pos in range(length):
            for d in DIGITS:
                for start in range(1, CAP - length + 1):
                    n = start + pos
                    back = "@fracNonDigit " + "".join(
                        f"@fxFracDigit{start + j} " for j in range(pos))
                    mid = "".join(
                        f"@fxFracDigit{start + j} "
                        for j in range(pos + 1, length))
                    ctx = (f"{back}{digit_twin(d, n)}' {mid}"
                           f"{slash}.fxfrac{start + length}")
                    fea += f"    sub {ctx} by {numr[d]};\n"
    fea += "  } FracNumr;\n"
    fea += "  lookup FracSlash {\n"
    numr_class = "[" + " ".join(numr.values()) + "]"
    for n in range(2, CAP + 1):
        digits_after = "[" + " ".join(digit_twin(x, n) for x in DIGITS) + "]"
        fea += (f"    sub {numr_class} {slash}.fxfrac{n - 1}' "
                f"{digits_after} by {fraction};\n")
    fea += "  } FracSlash;\n"
    fea += "  lookup FracDnom {\n"
    dnom_class = "[" + " ".join(dnom.values()) + "]"
    for d in DIGITS:
        for n in range(1, CAP + 1):
            fea += (f"    sub {fraction} {digit_twin(d, n)}' "
                    f"by {dnom[d]};\n")
            fea += (f"    sub {dnom_class} {digit_twin(d, n)}' "
                    f"by {dnom[d]};\n")
    fea += "  } FracDnom;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "liga office waffle | frac 12/34 | smcp Hello World | "
    "onum 1234567890 | tnum 111 888 | ss01 1496 ",
    "office 1/2 Hello 123 stays plain ",
]
VIDEO_LINES = ["liga office | frac 12/34 ", "smcp Hello | ss01 1496 "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT FeatureExplorer")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-FeatureExplorer.ttf"))
    ap.add_argument("--family", default="SmartOT FeatureExplorer")
    args = ap.parse_args()
    print(build_feature_explorer(args.base, args.out, args.family))
