#!/usr/bin/env python3
"""SmartOT Minimal: minimal-pair vowel contrast for Czech learners.
Short-i words (ship, sit, live...) colour only the i orange; long ee/ea
words (sheep, seat, leave...) colour only the vowel team blue, so the
pair difference is the only thing that lights up. Czech vowel-length
pairs work the same way: the short vowel in byt/dal/pas is orange, the
long vowel in být/dál/pás blue. Dictionary pattern-matched by
calt + COLR; text layer untouched.

Boundary safety, three separate named lookups in application order:
  1. markMid   - any letter/digit preceded by a letter/digit becomes a
                 .mid twin, so only a word-initial letter stays plain.
  2. markInner - a .mid followed by another .mid becomes .inner, so only
                 a word-final letter stays .mid.
  3. dictWords - a dictionary word is exactly plain + .inner* + .mid;
                 "ships", "sheepish", "sitting" can never match.
Capitalised variants included. Only the listed pairs are covered
(10 English, 3 Czech), and the font cannot know that "read" is
sometimes /red/ or adjectival "live" is /laɪv/ - it always shows the
listed pronunciation."""
import os
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, letters_of

ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
PALETTE = [ORANGE, BLUE]
COLOURS = {"orange": 0, "blue": 1}

SHORT_I = "ship sit live fill bit grin pin chip slip rid".split()
LONG_EE_EA = "sheep seat leave feel beat green peel cheap sleep read".split()
assert len(SHORT_I) == len(LONG_EE_EA)
PAIRS = list(zip(SHORT_I, LONG_EE_EA))

# entries: (word, [(position, colour), ...]); positions are letter indices
ENTRIES = []
for w in SHORT_I:
    i = w.index("i")
    ENTRIES.append((w, [(i, "orange")]))
for w in LONG_EE_EA:
    i = max(w.find("ee"), w.find("ea"))
    assert i >= 0, w
    ENTRIES.append((w, [(i, "blue"), (i + 1, "blue")]))

# Czech vowel-length pairs: (short-vowel word, long-vowel word);
# the vowel is the second letter in each. byt (flat) / být (to be),
# dal (gave) / dál (further), pas (passport) / pás (belt).
CZ_PAIRS = [("byt", "být"), ("dal", "dál"), ("pas", "pás")]
for short, long in CZ_PAIRS:
    ENTRIES.append((short, [(1, "orange")]))
    ENTRIES.append((long, [(1, "blue")]))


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
