#!/usr/bin/env python3
"""SmartOT 188 listed irregular English past forms and 148 regular -ed forms colour by one pronunciation.

Type went or saw and the listed irregular form turns orange; type baked, called or wanted and the -ed ending colours by its sound: blue /t/, green /d/, purple /ɪd/. Whole-word matching covers lowercase, title and uppercase.

Limits: 188 listed irregular forms plus 148 listed regular -ed forms. It cannot determine grammatical usage or pronunciation from context, so saw the tool may also colour; arbitrary new verbs stay plain.
"""
import os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, letters_of, word_guard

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


IRREGULAR += ['arose', 'arisen', 'awoke', 'awoken', 'bore', 'borne', 'born', 'bred', 'burnt', 'clung', 'crept', 'fled', 'flung', 'forbade', 'forbidden', 'forsook', 'forsaken', 'knelt', 'leant', 'misled', 'mown', 'proven', 'sewn', 'shone', 'shorn', 'slung', 'smelt', 'smote', 'smitten', 'sown', 'spat', 'spun', 'spoilt', 'spread', 'stridden', 'strode', 'striven', 'wrung']

ED_T += ['baked', 'brushed', 'danced', 'dropped', 'escaped', 'fixed', 'guessed', 'hoped', 'kicked', 'knocked', 'locked', 'packed', 'passed', 'picked', 'pressed', 'pushed', 'reached', 'stopped', 'talked', 'touched', 'typed', 'worked', 'wrapped', 'slipped', 'clapped', 'crossed', 'dressed', 'promised', 'noticed']

ED_D += ['agreed', 'allowed', 'amazed', 'annoyed', 'appeared', 'arranged', 'belonged', 'borrowed', 'cheered', 'climbed', 'compared', 'copied', 'cried', 'described', 'discovered', 'filled', 'followed', 'happened', 'imagined', 'joined', 'learned', 'listened', 'moved', 'named', 'opened', 'ordered', 'planned', 'prepared', 'remembered', 'repaired', 'returned', 'saved', 'seemed', 'shared', 'smiled', 'stayed', 'studied', 'travelled', 'traveled', 'tried', 'turned', 'used', 'warned', 'worried']

ED_ID += ['accepted', 'acted', 'adapted', 'admitted', 'assisted', 'attended', 'corrected', 'created', 'demanded', 'depended', 'deposited', 'divided', 'edited', 'elected', 'greeted', 'guided', 'hunted', 'included', 'invented', 'landed', 'lifted', 'loaded', 'minded', 'noted', 'painted', 'planted', 'pointed', 'printed', 'protected', 'recorded', 'repeated', 'rested', 'selected', 'tested', 'treated', 'trusted', 'updated', 'voted', 'wasted']

IRREGULAR = list(dict.fromkeys(IRREGULAR))
ED_T = list(dict.fromkeys(ED_T))
ED_D = list(dict.fromkeys(ED_D))
ED_ID = list(dict.fromkeys(ED_ID))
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
    # coloured twins for every (letter, colour) the dictionary uses
    needed = {c: [] for c in COLOURS}
    for w, targets in ENTRIES:
        for form in (w, w.capitalize(), w.upper()):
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

    fea = "@guard = [" + " ".join(word_guard(f)) + "];\n"
    for colour,gs in needed.items():
        fea += f"lookup to{colour.capitalize()} {{\n" + "".join(
            f"sub {g} by {g}.{colour};\n" for g in gs) + f"}} to{colour.capitalize()};\n"
    fea += "lookup dictWords useExtension {\n"
    for w,targets in sorted(ENTRIES,key=lambda entry:-len(entry[0])):
        target=dict(targets)
        for form in dict.fromkeys((w,w.capitalize(),w.upper())):
            gs=[glyph_for(f,ch) for ch in form]
            marked=" ".join(g+"'" for g in gs)
            fea += f"ignore sub @guard {marked}, {marked} @guard;\n"
            fea += "sub "+" ".join(f"{g}' lookup to{target[i].capitalize()}" if i in target else g+"'"
                                for i,g in enumerate(gs))+";\n"
    fea += "} dictWords; feature calt { lookup dictWords; } calt;\n"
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
