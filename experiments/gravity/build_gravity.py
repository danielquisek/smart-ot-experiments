#!/usr/bin/env python3
"""SmartOT Gravity: letters fall as a word goes on.

Each successive letter of a word sits lower than the one before,
accelerating like a dropped object, and tips over slightly as it
falls. Stage 0 is the plain letter on the baseline; stages 1-7 drop
by 12*stage + 3.5*stage^2 units (16, 38, 67, 104, 148, 199, 256)
with a shear of 0.010*stage (about 4 degrees at stage 7), then the
fall caps: letters past the eighth stay at stage 7. A space, digit,
apostrophe, hyphen or any other non-letter resets the fall, so every
word starts back on the baseline and tumbles down again. Sentence
punctuation glued to a fallen word falls with it at the word's final
stage ("eventually." lands low, full stop included).

Mechanism: calt only, text layer untouched. ASCII + Czech letters
(82) and . , ! ? ; : each get seven stage twins (.g1-.g7) with the
drop and shear baked into decomposed outlines; one contextual
lookup propagates the stage rightwards through the contiguous
letter run (the plain glyph is stage 0, so a letter after a plain
letter becomes .g1, after .g1 becomes .g2, and so on).

Honest limits: only ASCII + Czech letters fall, so a word with ä or
ß restarts its fall after that letter; apostrophes and hyphens
reset, so "don't" and "well-known" tumble in two pieces; digits
never fall and reset the word after them; the drop caps at stage 7,
so very long words level out at the bottom instead of falling
forever; closing quotes and brackets after a fallen word stay on
the baseline. Size cost: 278 KB TTF / 92 KB WOFF2, +616 twin glyphs
(net smaller than the 336 KB base: feature tables are rebuilt).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import add_glyph, glyph_for, load, rename

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
PUNCT = '.,!?;:'
STAGES = 8  # 0 = plain glyph, 1..7 = twins


def drop(stage):
    """Accelerating fall, units below the baseline (UPM 1000)."""
    return round(12 * stage + 3.5 * stage * stage)


def shear(stage):
    """Tumble: x += shear*y, tipping further as the letter falls."""
    return 0.010 * stage


def build_gravity(base_path, out_path, family):
    f = load(base_path)
    glyphset = f.getGlyphSet()
    twins = {}  # (char, stage) -> twin name, stage 1..7
    for ch in LETTERS + PUNCT:
        g = glyph_for(f, ch)
        if not g:
            continue
        adv = f["hmtx"][g][0]
        for stage in range(1, STAGES):
            pen = TTGlyphPen(glyphset)
            glyphset[g].draw(TransformPen(
                pen, (1, 0, shear(stage), 1, 0, -drop(stage))))
            name = f"{g}.g{stage}"
            glyph = pen.glyph()
            glyph.recalcBounds(f["glyf"])
            add_glyph(f, name, glyph, adv, lsb=glyph.xMin)
            twins[(ch, stage)] = name

    def cls(name, glyphs):
        glyphs = list(dict.fromkeys(g for g in glyphs if g))
        return f"@{name} = [{' '.join(glyphs)}];\n"

    plain_letters = [glyph_for(f, c) for c in LETTERS]
    plain_punct = [glyph_for(f, c) for c in PUNCT]
    fea = cls("plainL", plain_letters)
    fea += cls("plainP", plain_punct)
    for stage in range(1, STAGES):
        # letter twins drive the next letter; letter+punct twins
        # drive glued punctuation at the same stage
        fea += cls(f"stage{stage}L",
                   [twins[(c, stage)] for c in LETTERS if (c, stage) in twins])
        fea += cls(f"stage{stage}",
                   [twins[(c, stage)] for c in LETTERS + PUNCT
                    if (c, stage) in twins])
    for stage in range(1, STAGES):
        fea += f"lookup toG{stage} {{\n"
        for ch in LETTERS + PUNCT:
            if (ch, stage) in twins:
                fea += f"  sub {glyph_for(f, ch)} by {twins[(ch, stage)]};\n"
        fea += f"}} toG{stage};\n"
    fea += "lookup Gravity {\n"
    fea += "  sub @plainL @plainL' lookup toG1;\n"
    for stage in range(1, STAGES - 1):
        fea += (f"  sub @stage{stage}L @plainL' "
                f"lookup toG{stage + 1};\n")
    fea += f"  sub @stage{STAGES - 1}L @plainL' lookup toG{STAGES - 1};\n"
    for stage in range(1, STAGES):
        fea += f"  sub @stage{stage} @plainP' lookup toG{stage};\n"
    fea += "} Gravity;\n"
    fea += "feature calt {\n  lookup Gravity;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Gravity")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Gravity.ttf"))
    ap.add_argument("--family", default="SmartOT Gravity")
    args = ap.parse_args()
    print(build_gravity(args.base, args.out, args.family))
