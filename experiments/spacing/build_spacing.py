#!/usr/bin/env python3
"""SmartOT Spacing (+ Spacing2): beginner spacing grades.

Grade 1: word space advance x2.2. Grade 2: x3.2. Sentence punctuation
(. ! ?) and clause punctuation (, ;) get a wider-advance twin via calt
when followed by a space, so the pause after punctuation is bigger than
the word gap; the twin is painted blue (COLR) so beginners also see
where sentences end. A decimal point/comma between digits is untouched.
Text layer untouched: copy/paste keeps the original text and spacing
characters; only advances change."""
import os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

BLUE = (0x00, 0x57, 0xB8, 0xFF)
# grade: (space multiplier, extra advance after .!?, extra after ,;)
GRADES = {1: (2.2, 230, 115), 2: (3.2, 360, 180)}


def build_spacing(base_path, out_path, family, grade):
    f = load(base_path)
    mult, extra_sentence, extra_clause = GRADES[grade]
    space = glyph_for(f, " ")
    base_space_adv = f["hmtx"][space][0]
    new_space_adv = round(base_space_adv * mult)
    # widen word space (and no-break space) directly in hmtx
    for ch in (" ", "\u00a0"):
        g = glyph_for(f, ch)
        if g:
            f["hmtx"][g] = (new_space_adv, f["hmtx"][g][1])
    layers = {}
    fea = ""
    lookahead = [glyph_for(f, c) for c in (" ", "\u00a0", '"', ")", "]")]
    lookahead = " ".join(g for g in lookahead if g)
    rules = []
    for ch, extra in ((".", extra_sentence), ("!", extra_sentence),
                      ("?", extra_sentence), (",", extra_clause),
                      (";", extra_clause)):
        g = glyph_for(f, ch)
        adv = f["hmtx"][g][0]
        wide = f"{g}.wide"
        composite(f, wide, [(g, 0, 0)], adv + extra)
        layers[wide] = [(g, 0)]          # COLR: punctuation in blue
        fea += f"lookup wide_{g} {{ sub {g} by {wide}; }} wide_{g};\n"
        rules.append(f"  sub {g}' lookup wide_{g} [{lookahead}];\n")
    fea += "feature calt {\n" + "".join(rules) + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    print(out_path, "space", base_space_adv, "->", new_space_adv)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Spacing")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Spacing.ttf"))
    ap.add_argument("--family", default="SmartOT Spacing")
    args = ap.parse_args()
    print(build_spacing(args.base, args.out, args.family, 1))
