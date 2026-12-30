#!/usr/bin/env python3
"""SmartOT Verbs: 150 listed irregular past/participle forms glow orange as
whole words; for a listed set of regular verbs only the -ed ending is
coloured by pronunciation: /t/ blue, /d/ green, /ɪd/ purple.
Dictionary pattern-matched by calt + COLR; text layer untouched.

Boundary safety, three separate named lookups in application order:
  1. markMid   - any letter/digit preceded by a letter/digit becomes a
                 .mid twin, so only a word-initial letter stays plain.
  2. markInner - a .mid followed by another .mid becomes .inner, so only
                 a word-final letter stays .mid. This also keeps prefix
                 pairs apart: ran = r a.inner n.mid, rang = r a.inner
                 n.inner g.mid.
  3. dictWords - a dictionary word is exactly plain + .inner* + .mid;
                 "wentx", "xwent", "walkedx" can never match.
Capitalised variants included. The font cannot tell part of speech
("saw" the tool also glows) and -ed colouring covers only the listed
verbs, not every regular verb."""
import os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, letters_of

ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
PURPLE = (0x7B, 0x2D, 0x8E, 0xFF)
PALETTE = [ORANGE, BLUE, GREEN, PURPLE]
COLOURS = {"orange": 0, "blue": 1, "green": 2, "purple": 3}

IRREGULAR = ("went gone saw seen took taken bought thought taught caught "
             "brought wrote written spoke spoken broke broken chose chosen "
             "drove driven ate eaten gave given knew known ran sang sung "
             "swam swum began begun came become did done had made said "
             "found left felt kept slept met paid sat stood told "
             "understood won lost built sent spent grew drew fell forgot "
             "hid rode rang rose shook stole wore tore woke "
             "was were been became drank drunk flew flown threw thrown "
             "drawn fallen forgotten ridden rung worn shaken stolen "
             "sold heard held bit bitten blew blown forgave forgiven "
             "froze frozen mistook mistaken swore sworn torn grown "
             "hidden risen woken got laid led lent lit meant bound dug "
             "fed fought ground hung shot sought stuck stung struck "
             "swept swung wept dealt bent bled shrank shrunk sank sunk "
             "sprang sprung undertook undertaken withdrew withdrawn "
             "overcame overtook overtaken dreamt leapt learnt shown "
             "wove woven").split()
ED_T = ("walked watched helped finished laughed asked cooked jumped "
        "kissed looked missed washed").split()                 # /t/ blue
ED_D = ("played lived loved cleaned called answered arrived believed "
        "carried changed closed enjoyed").split()              # /d/ green
ED_ID = ("wanted needed decided visited started added collected counted "
         "ended expected invited waited").split()              # /ɪd/ purple

# entries: (word, [(position, colour), ...]); positions are letter indices
ENTRIES = []
for w in IRREGULAR:
    ENTRIES.append((w, [(i, "orange") for i in range(len(w))]))
for words, colour in [(ED_T, "blue"), (ED_D, "green"), (ED_ID, "purple")]:
    for w in words:
        assert w.endswith("ed")
        ENTRIES.append((w, [(len(w) - 2, colour), (len(w) - 1, colour)]))


def build(base_path, out_path, family):
    f = load(base_path)
    letters = list(dict.fromkeys(letters_of(f)))
    digits = [glyph_for(f, c) for c in "0123456789"]
    for g in letters + digits:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.mid", [(g, 0, 0)], adv)
        composite(f, f"{g}.inner", [(g, 0, 0)], adv)
    # coloured twins for every (letter, colour) the dictionary uses
    needed = {c: [] for c in COLOURS}
    for w, targets in ENTRIES:
        for form in (w, w.capitalize()):
            for i, colour in targets:
                g = glyph_for(f, form[i])
                assert g, (w, form[i])
                if g not in needed[colour]:
                    needed[colour].append(g)
    layers = {}
    for colour, gs in needed.items():
        for g in gs:
            composite(f, f"{g}.{colour}", [(g, 0, 0)], f["hmtx"][g][0])
            layers[f"{g}.{colour}"] = [(g, COLOURS[colour])]

    fea = f"@wordAll = [{' '.join(letters + [g + '.mid' for g in letters] + digits + [g + '.mid' for g in digits])}];\n"
    fea += f"@mid = [{' '.join([g + '.mid' for g in letters + digits])}];\n"
    fea += "lookup markMid {\n" + "".join(
        f"  sub @wordAll {g}' by {g}.mid;\n" for g in letters + digits) + "} markMid;\n"
    fea += "lookup markInner {\n" + "".join(
        f"  sub {g}.mid' @mid by {g}.inner;\n" for g in letters + digits) + "} markInner;\n"
    for colour, gs in needed.items():
        fea += f"lookup to{colour.capitalize()} {{\n" + "".join(
            f"  sub {g} by {g}.{colour};\n  sub {g}.mid by {g}.{colour};\n"
            f"  sub {g}.inner by {g}.{colour};\n" for g in gs) \
            + f"}} to{colour.capitalize()};\n"
    fea += "lookup dictWords {\n"
    for w, targets in ENTRIES:
        target = dict(targets)
        for form in (w, w.capitalize()):
            gs = [glyph_for(f, ch) for ch in form]
            seq = [gs[0]] + [f"{g}.inner" for g in gs[1:-1]] + [f"{gs[-1]}.mid"]
            fea += "  sub " + " ".join(
                f"{g}' lookup to{target[i].capitalize()}" if i in target else g
                for i, g in enumerate(seq)) + ";\n"
    fea += "} dictWords;\n"
    fea += "feature calt { lookup markMid; lookup markInner; lookup dictWords; } calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["I went, saw, took, bought, thought.",
           "She wrote, spoke, broke, chose, drove.",
           "We ate, gave, knew, ran, sang, swam.",
           "He began, came, did, had, made, said.",
           "walked, watched, helped, laughed",
           "played, lived, loved, cleaned, called",
           "wanted, needed, decided, started",
           "wentx, xwent, walkedx, walking"]
VIDEO = ["I went, saw and took it.", "walked, played, wanted."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Verbs")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Verbs.ttf"))
    ap.add_argument("--family", default="SmartOT Verbs")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
