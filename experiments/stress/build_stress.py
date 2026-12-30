#!/usr/bin/env python3
"""SmartOT 335 listed English words with orthographic stress spans highlighted blue.

Type photograph, photography or communication and the selected stressed letter span turns blue. There are 335 manually marked entries, with lowercase, title and uppercase whole-word matching at either end of a shaping run.

Limits: Editorial orthographic spans, not phonemic transcription or sentence stress. Existing ambiguous record/present entries retain noun stress. Unlisted words and context variants stay plain.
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

# Additional editorial orthographic stress spans (not phonemic IPA).
for _w,_span in {'accountant': (2, 5), 'acquire': (2, 5), 'advantage': (2, 3), 'adventure': (2, 3), 'advice': (2, 4), 'afford': (2, 4), 'agree': (2, 3), 'alone': (1, 4), 'amazing': (1, 3), 'announce': (2, 6), 'annoy': (2, 3), 'apologise': (1, 3), 'approach': (2, 6), 'approve': (2, 5), 'arise': (1, 4), 'assist': (2, 4), 'avoid': (1, 4), 'belong': (2, 4), 'below': (2, 3), 'beside': (2, 4), 'career': (2, 4), 'celebrate': (0, 3), 'children': (0, 4), 'command': (3, 4), 'commit': (3, 3), 'communication': (7, 2), 'complete': (3, 5), 'concern': (3, 4), 'connect': (3, 4), 'consult': (3, 4), 'contribute': (3, 4), 'debate': (2, 4), 'declare': (2, 5), 'define': (2, 4), 'delay': (2, 3), 'demand': (2, 4), 'depend': (2, 4), 'deserve': (2, 5), 'destroy': (2, 5), 'device': (2, 4), 'digital': (0, 2), 'electric': (1, 3), 'election': (1, 3), 'energy': (0, 1), 'enclose': (2, 5), 'encourage': (2, 4), 'engage': (2, 4), 'enlarge': (2, 5), 'entertain': (2, 3), 'equip': (1, 4), 'eventual': (1, 4), 'exchange': (2, 6), 'excuse': (2, 4), 'exist': (2, 3), 'expand': (2, 4), 'expect': (2, 4), 'experience': (2, 3), 'explore': (2, 5), 'express': (2, 5), 'famous': (0, 3), 'feature': (0, 3), 'final': (0, 2), 'flexible': (0, 4), 'focus': (0, 2), 'forest': (0, 2), 'formal': (0, 3), 'frequent': (0, 3), 'friendly': (0, 6), 'furniture': (0, 3), 'garden': (0, 3), 'gentle': (0, 3), 'happy': (0, 3), 'helpful': (0, 3), 'honest': (0, 2), 'hungry': (0, 3), 'image': (0, 2), 'industry': (2, 3), 'inform': (2, 4), 'injure': (2, 4), 'insist': (2, 4), 'instruct': (2, 6), 'intend': (2, 4), 'interpret': (2, 3), 'invest': (2, 4), 'involve': (2, 5), 'jealous': (0, 4), 'journey': (0, 4), 'kindness': (0, 4), 'knowledge': (0, 4), 'labour': (0, 2), 'legal': (0, 2), 'lifetime': (0, 4), 'local': (0, 2), 'manage': (0, 3), 'method': (0, 4), 'million': (0, 3), 'mistake': (0, 3), 'modern': (0, 3), 'necessary': (0, 2), 'neighbour': (0, 5), 'notice': (0, 3), 'number': (0, 3), 'observe': (2, 5), 'obtain': (2, 4), 'occasion': (2, 2), 'offer': (0, 3), 'opinion': (1, 3), 'opposite': (0, 2), 'order': (0, 2), 'organise': (0, 2), 'outside': (0, 3), 'paper': (0, 2), 'paragraph': (0, 3), 'patient': (0, 2), 'perform': (3, 4), 'persuade': (3, 5), 'photograph': (0, 3), 'polite': (0, 2), 'possible': (0, 3), 'predict': (3, 4), 'prevent': (3, 4), 'problem': (0, 4), 'proceed': (3, 4), 'produce': (3, 4), 'profession': (3, 4), 'promote': (3, 4), 'pronounce': (3, 6), 'propose': (3, 4), 'punish': (0, 3), 'purpose': (0, 3), 'react': (2, 3), 'recommend': (5, 4), 'reduce': (2, 4), 'refer': (2, 3), 'reflect': (2, 5), 'relate': (2, 4), 'release': (2, 5), 'rely': (2, 2), 'remain': (2, 4), 'remind': (2, 4), 'remove': (2, 4), 'repair': (2, 4), 'replace': (2, 5), 'reply': (2, 3), 'require': (2, 5), 'resolve': (2, 5), 'respect': (2, 5), 'retain': (2, 4), 'reveal': (2, 4), 'safety': (0, 3), 'satisfy': (0, 3), 'secret': (0, 2), 'select': (2, 4), 'sentence': (0, 3), 'serious': (0, 2), 'service': (0, 3), 'signal': (0, 3), 'silent': (0, 2), 'simple': (0, 3), 'social': (0, 2), 'software': (0, 4), 'steady': (0, 5), 'strategy': (0, 4), 'super': (0, 2), 'study': (0, 3), 'suggest': (3, 4), 'supply': (3, 3), 'surround': (3, 5), 'survive': (3, 4), 'symbol': (0, 3), 'system': (0, 3), 'technical': (0, 4), 'technology': (4, 3), 'tendency': (0, 4), 'theory': (0, 3), 'total': (0, 2), 'trouble': (0, 4), 'travel': (0, 4), 'truly': (0, 3), 'typical': (0, 3), 'unique': (1, 5), 'value': (0, 3), 'variety': (2, 2), 'version': (0, 3), 'victory': (0, 3), 'volume': (0, 3), 'welcome': (0, 3), 'welfare': (0, 3), 'window': (0, 3), 'wisdom': (0, 3), 'wonder': (0, 3), 'yellow': (0, 3)}.items(): WORDS.setdefault(_w,_span)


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
    fea += "lookup StressColour useExtension {\n"
    # Explicit token guards allow both run boundaries, all case forms,
    # and reject Unicode letters/digits/marks attached to a word.
    for word,(start,length) in sorted(WORDS.items(),key=lambda item:-len(item[0])):
        for form in dict.fromkeys((word,word.capitalize(),word.upper())):
            gs=[glyph_for(f,ch) for ch in form]
            marked=" ".join(g+"'" for g in gs)
            fea += f"ignore sub @wordGuard {marked}, {marked} @wordGuard;\n"
            seq=" ".join(g+"' lookup ToBlue" if start<=i<start+length else g+"'" for i,g in enumerate(gs))
            fea += f"sub {seq};\n"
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
