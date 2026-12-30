#!/usr/bin/env python3
"""SmartOT 59 English and Czech listed short/long vowel spelling cues.

Type pick/peak, sit/seat, byt/být or stala/stála: short vowel spellings turn orange and long spellings blue. Exact lowercase, title and uppercase forms support 59 listed spellings.

Limits: Selected contrast words only, not a general phonology engine. Some orthographic examples are approximate; read/live keep one listed pronunciation. Other vowel lengths and context variants stay plain.
"""
import os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, letters_of, word_guard

ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
PALETTE = [ORANGE, BLUE]
COLOURS = {"orange": 0, "blue": 1}

SHORT_I = "ship sit live fill bit grin pin chip slip rid lick pick hill kill tin bin fit hit mill dip still pill".split()
LONG_EE_EA = "sheep seat leave feel beat green peel cheap sleep read leak peak heel keel teen bean feet heat meal deep steel peel".split()
assert len(SHORT_I) == len(LONG_EE_EA)
PAIRS = list(zip(SHORT_I, LONG_EE_EA))

# entries: (word, [(position, colour), ...]); positions are letter indices
ENTRIES = []
for w in SHORT_I:
    i = w.index("i")
    ENTRIES.append((w, [(i, "orange")]))
for w in dict.fromkeys(LONG_EE_EA):
    i = max(w.find("ee"), w.find("ea"))
    assert i >= 0, w
    ENTRIES.append((w, [(i, "blue"), (i + 1, "blue")]))

# Czech vowel-length pairs: (short-vowel word, long-vowel word);
# the vowel is the second letter in each. byt (flat) / být (to be),
# dal (gave) / dál (further), pas (passport) / pás (belt).
CZ_PAIRS = [("byt", "být"), ("dal", "dál"), ("pas", "pás"), ("rada", "ráda"), ("pan", "pán"), ("vina", "vína"), ("stala", "stála"), ("vola", "volá")]
for short, long in CZ_PAIRS:
    i = next(i for i, (a, b) in enumerate(zip(short, long)) if a != b)
    ENTRIES.append((short, [(i, "orange")]))
    ENTRIES.append((long, [(i, "blue")]))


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


SAMPLES = ["ship / sheep    sit / seat",
           "live / leave    fill / feel",
           "bit / beat      grin / green",
           "pin / peel      chip / cheap",
           "slip / sleep    rid / read",
           "byt / být       dal / dál",
           "pas / pás       Byt / Být",
           "Ship, Sheep, Sit, Seat.",
           "ships, sheepish, sitting, byty"]
VIDEO = ["ship, sheep, sit, seat.", "live, leave, fill, feel."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Minimal")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Minimal.ttf"))
    ap.add_argument("--family", default="SmartOT Minimal")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
