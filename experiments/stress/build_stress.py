#!/usr/bin/env python3
"""SmartOT Stress: English word stress, dictionary-matched by calt.

~40 common words; the stressed syllable's letters turn blue once a word
boundary follows the word. Capitalised variants included. Text untouched.

Limits: fixed dictionary (no general stress rules, no inflections --
"records"/"photographs" do not match), noun stress for record/present
(the verbs reCORD/preSENT are not distinguished; a font cannot parse),
and the colour appears only after a following space/punctuation is typed.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

BLUE = (0x00, 0x57, 0xB8, 0xFF)

# word: (start index, length) of the stressed syllable's letters
WORDS = {
    "record": (0, 2), "present": (0, 3), "photograph": (0, 3),
    "photography": (3, 3), "banana": (2, 2), "computer": (3, 2),
    "important": (2, 3), "family": (0, 2), "holiday": (0, 2),
    "understand": (5, 5), "develop": (2, 2), "decide": (2, 4),
    "begin": (2, 3), "hotel": (2, 3), "police": (2, 4),
    "guitar": (3, 3), "machine": (2, 5), "about": (1, 4),
    "again": (1, 4), "because": (2, 5), "today": (2, 3),
    "tomorrow": (2, 3), "yesterday": (0, 3), "beautiful": (0, 4),
    "interesting": (0, 2), "comfortable": (0, 3), "vegetable": (0, 4),
    "chocolate": (0, 3), "camera": (0, 3), "history": (0, 3),
    "library": (0, 2), "business": (0, 4), "different": (0, 2),
    "general": (0, 2), "several": (0, 2), "natural": (0, 2),
    "capital": (0, 2), "animal": (0, 1), "hospital": (0, 3),
    "national": (0, 2),
}


def build_stress(base_path, out_path, family):
    f = load(base_path)
    letters = [glyph_for(f, c) for c in
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    layers = {}
    for g in letters:
        composite(f, f"{g}.blue", [(g, 0, 0)], f["hmtx"][g][0])
        layers[f"{g}.blue"] = [(g, 0)]
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, "\u00a0")) if g]
    boundary = spaces + [g for g in (glyph_for(f, c) for c in
                         ".,!?;:)]}\"-–/”’") if g]
    opening = spaces + [g for g in (glyph_for(f, c) for c in
                        "([{„“‚‘\"") if g]

    fea = f"@bnd = [{' '.join(boundary)}];\n@open = [{' '.join(opening)}];\n"
    fea += "lookup ToBlue {\n"
    fea += "".join(f"  sub {g} by {g}.blue;\n" for g in letters)
    fea += "} ToBlue;\n"
    # one contextual rule per word form; stressed letters marked for ToBlue.
    # Lower case needs a preceding boundary (so "unimportant" stays black);
    # capitalised forms may start a sentence, so no backtrack needed.
    fea += "lookup StressColour {\n"
    for word, (start, length) in WORDS.items():
        for form in (word, word.capitalize()):
            seq = []
            for i, ch in enumerate(form):
                g = glyph_for(f, ch)
                seq.append(f"{g}' lookup ToBlue"
                           if start <= i < start + length else g)
            pre = "@open " if form == word else ""
            fea += f"  sub {pre}{' '.join(seq)} @bnd;\n"
    fea += "} StressColour;\n"
    fea += ("feature calt {\n  lookup StressColour;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = ["Photograph, photography, banana.",
         "Computer, important, understand.",
         "Record, Hotel, Police, Guitar.",
         "Comfortable vegetable chocolate.",
         "Family holiday, beautiful camera."]




def glyph_for_letter(ch):
    return ch  # ASCII letters: glyph name == character in this base font


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Stress")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Stress.ttf"))
    ap.add_argument("--family", default="SmartOT Stress")
    args = ap.parse_args()
    print(build_stress(args.base, args.out, args.family))
