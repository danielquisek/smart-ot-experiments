#!/usr/bin/env python3
"""SmartOT Wind: a sentence leans further as the wind picks up.

Text starts upright. Each following word leans a step further right
(shear 0.03 per level, about 1.7 degrees, up to 0.21 / 12 degrees at
level 7, with a little extra advance so leaning letters do not
collide), a comma gusts: the word after it jumps two levels instead
of one. A full stop (or ! / ?) calms everything back to upright, so
"A breeze, then gusts bend the trees. Calm again, briefly."
bends over, resets, and only stirs a little.

Mechanism: calt only, text layer untouched. encoded Latin, Greek and Cyrillic letters,
digits, space and . , ! ? ; : ' ’ - (102 characters) each get eight
level twins (.w0-.w7) with the shear baked into decomposed outlines.
One contextual lookup propagates the level rightwards through glyph
identity: letters inherit the level of the glyph before them, a
space after a word raises it by one, a comma raises it by two, and
sentence-ending punctuation hands level 0 to whatever follows. The
plain glyph is level 0, at the start of a run or after an
unsupported glyph; .w0 makes calm explicit after a full stop.

Honest limits: only the 102 listed characters lean, so any other
glyph (ä, ß, emoji, opening/closing double quotes and brackets)
resets the wind to calm (the ’ apostrophe leans), as does a line
break in most layout engines; the lean caps at
level 7, so a long sentence stays fully bent instead of toppling;
the first word of a run is always upright; a decimal point calms
the wind and a decimal comma gusts it, because the font cannot tell
them from sentence punctuation.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import add_glyph, glyph_for, load, rename

from smartot_repertoire import cased_letters

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
DIGITS = '0123456789'
PUNCT = ".,!?;:'’-"
CHARSET = LETTERS + DIGITS + ' ' + PUNCT
LEVELS = 8  # 0 = upright, 7 = full gust


def shear(level):
    """Lean: x += shear*y, tipping right as the wind rises."""
    return 0.030 * level


def build_wind(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f)
    CHARSET = LETTERS + DIGITS + " " + PUNCT
    glyphset = f.getGlyphSet()
    twins = {}  # (char, level) -> twin name
    for ch in CHARSET:
        g = glyph_for(f, ch)
        if not g:
            continue
        adv = f["hmtx"][g][0]
        for level in range(LEVELS):
            pen = TTGlyphPen(glyphset)
            glyphset[g].draw(TransformPen(
                pen, (1, 0, shear(level), 1, 0, 0)))
            name = f"{g}.w{level}"
            glyph = pen.glyph()
            glyph.recalcBounds(f["glyf"])
            add_glyph(f, name, glyph, adv + 5 * level,
                      lsb=getattr(glyph, "xMin", 0))
            twins[(ch, level)] = name

    def cls(name, glyphs):
        glyphs = list(dict.fromkeys(g for g in glyphs if g))
        return f"@{name} = [{' '.join(glyphs)}];\n"

    def twin(ch, level):
        return twins.get((ch, level))

    plain = {c: glyph_for(f, c) for c in CHARSET if glyph_for(f, c)}
    nonspace = [c for c in CHARSET if c != ' ']
    fea = cls("plain", plain.values())
    fea += cls("plainNS", [plain[c] for c in nonspace if c in plain])
    fea += cls("plainSpace", [plain[' ']])
    for level in range(LEVELS):
        fea += cls(f"L{level}", [twin(c, level) for c in CHARSET])
        fea += cls(f"L{level}NS", [twin(c, level) for c in nonspace])
        fea += cls(f"comma{level}", [twin(',', level)])
        fea += cls(f"stop{level}", [twin(c, level) for c in '.!?'])
        fea += cls(f"space{level}", [twin(' ', level)])
    fea += cls("plainStop", [plain[c] for c in '.!?' if c in plain])
    fea += cls("plainComma", [plain[',']])
    for level in range(LEVELS):
        fea += f"lookup toW{level} {{\n"
        for ch in CHARSET:
            if twin(ch, level):
                fea += f"  sub {plain[ch]} by {twin(ch, level)};\n"
        fea += f"}} toW{level};\n"

    fea += "lookup Wind {\n"
    # 1. sentence end calms: whatever follows is upright (level 0)
    fea += "  sub @plainStop @plain' lookup toW0;\n"
    for level in range(LEVELS):
        fea += f"  sub @stop{level} @plain' lookup toW0;\n"
    # 2. a comma gusts: what follows jumps two levels
    fea += "  sub @plainComma @plain' lookup toW2;\n"
    for level in range(LEVELS):
        fea += (f"  sub @comma{level} @plain' "
                f"lookup toW{min(level + 2, LEVELS - 1)};\n")
    # 3. a space after a word raises the wind by one level
    fea += "  sub @plainNS @plainSpace' lookup toW1;\n"
    for level in range(LEVELS):
        fea += (f"  sub @L{level}NS @plainSpace' "
                f"lookup toW{min(level + 1, LEVELS - 1)};\n")
    # 4. everything else inherits the level before it
    fea += "  sub @plain @plainNS' lookup toW0;\n"
    for level in range(LEVELS):
        fea += f"  sub @L{level} @plainNS' lookup toW{level};\n"
    # 5. extra spaces keep the current level
    fea += "  sub @plainSpace @plainSpace' lookup toW0;\n"
    for level in range(LEVELS):
        fea += f"  sub @space{level} @plainSpace' lookup toW{level};\n"
    fea += "} Wind;\n"
    fea += "feature calt {\n  lookup Wind;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins))
    return out_path


SAMPLE = "A breeze, then gusts bend the trees. Calm again, briefly."


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Wind")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Wind.ttf"))
    ap.add_argument("--family", default="SmartOT Wind")
    args = ap.parse_args()
    print(build_wind(args.base, args.out, args.family))
