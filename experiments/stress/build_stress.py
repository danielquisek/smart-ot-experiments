#!/usr/bin/env python3
"""SmartOT Stress: English word stress, dictionary-matched by calt.

150 common words; the stressed syllable's letters turn blue once a word
boundary follows the word. Capitalised variants included. Text untouched.

Limits: fixed dictionary (no general stress rules, no inflections --
"records"/"photographs" do not match), noun stress for record/present
(the verbs reCORD/preSENT are not distinguished; a font cannot parse),
and the colour appears only after a following space/punctuation is typed.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, word_guard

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
    # stress not on the first syllable
    "around": (1, 5), "arrive": (2, 4), "away": (1, 3),
    "balloon": (3, 4), "become": (2, 4), "before": (2, 4),
    "behind": (2, 4), "believe": (2, 5), "between": (2, 5),
    "collect": (3, 4), "compare": (3, 4), "complete": (3, 5),
    "consider": (3, 3), "contain": (3, 4), "continue": (3, 3),
    "control": (3, 4), "correct": (3, 4), "december": (2, 3),
    "delicious": (2, 2), "deliver": (2, 3), "describe": (2, 6),
    "design": (2, 4), "discover": (3, 3), "discuss": (3, 4),
    "education": (3, 2), "eleven": (1, 3), "enjoy": (2, 3),
    "enough": (1, 5), "escape": (2, 4), "event": (1, 4),
    "example": (2, 2), "excited": (2, 3), "expensive": (2, 3),
    "explain": (2, 5), "forget": (3, 3), "giraffe": (2, 5),
    "however": (3, 2), "idea": (1, 2), "imagine": (1, 3),
    "impossible": (2, 3), "include": (2, 5), "information": (5, 2),
    "instead": (2, 5), "introduce": (5, 4), "invite": (2, 4),
    "museum": (2, 2), "november": (2, 3), "october": (2, 2),
    "perhaps": (3, 4), "polite": (2, 4), "potato": (2, 2),
    "prepare": (3, 4), "protect": (3, 4), "provide": (3, 4),
    "receive": (2, 5), "relax": (2, 3), "remember": (2, 3),
    "repeat": (2, 4), "report": (2, 4), "return": (2, 4),
    "september": (3, 3), "support": (3, 4), "surprise": (3, 5),
    "together": (2, 4), "tomato": (2, 2), "tonight": (2, 5),
    "umbrella": (2, 4), "university": (3, 3), "until": (2, 3),
    "vacation": (2, 2), "vocabulary": (2, 3),
    # first-syllable stress
    "apple": (0, 2), "breakfast": (0, 5), "children": (0, 4),
    "company": (0, 3), "country": (0, 4), "daughter": (0, 5),
    "difficult": (0, 3), "elephant": (0, 2), "favourite": (0, 2),
    "foreign": (0, 3), "island": (0, 2), "kitchen": (0, 5),
    "language": (0, 3), "mother": (0, 4), "mountain": (0, 4),
    "necessary": (0, 3), "neighbour": (0, 5), "people": (0, 3),
    "popular": (0, 3), "probably": (0, 4), "question": (0, 4),
    "restaurant": (0, 3), "saturday": (0, 3), "sister": (0, 3),
    "station": (0, 3), "student": (0, 3), "teacher": (0, 5),
    "television": (0, 3), "thursday": (0, 5), "ticket": (0, 4),
    "tuesday": (0, 4), "usually": (0, 1), "water": (0, 2),
    "weather": (0, 5), "wednesday": (0, 6), "weekend": (0, 4),
    "window": (0, 3), "winter": (0, 3), "woman": (0, 3),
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
    fea += f"@wordGuard = [{' '.join(word_guard(f))}];\n"
    fea += "lookup StressColour {\n"
    # Preserve start-of-run capitalised forms, but reject CamelCase and
    # Unicode-letter prefixes. Mark the same stressed input positions as
    # the corresponding contextual substitution.
    for word, (start, length) in WORDS.items():
        seq = []
        for i, ch in enumerate(word.capitalize()):
            g = glyph_for(f, ch)
            seq.append(f"{g}'" if start <= i < start + length else g)
        fea += f"  ignore sub @wordGuard {' '.join(seq)} @bnd;\n"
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
