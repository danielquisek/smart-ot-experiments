#!/usr/bin/env python3
"""SmartOT Cognates: EN-CZ cognates (look-alike words a Czech learner
already half-knows: hotel, radio, film...) glow green as whole words.
Dictionary pattern-matched by calt + COLR; text layer untouched.

Boundary safety, three separate named lookups in application order:
  1. markMid   - any letter/digit preceded by a letter/digit becomes a
                 .mid twin, so only a word-initial letter stays plain.
  2. markInner - a .mid followed by another .mid becomes .inner, so only
                 a word-final letter stays .mid (works at end of text,
                 no trailing boundary glyph needed).
  3. dictWords - a dictionary word is exactly plain + .inner* + .mid;
                 "hotels", "xhotel", "hotel2" can never match.
Capitalised variants included; ALL-CAPS and plurals are not (by design:
the list is the exact forms)."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, letters_of

GREEN = (0x0E, 0x7A, 0x3D, 0xFF)

WORDS = ["information", "problem", "hotel", "radio", "telephone",
         "university", "student", "doctor", "music", "park", "film",
         "sport", "taxi", "pizza", "computer", "internet", "email",
         "test", "plan", "idea", "banana", "chocolate", "coffee",
         "hospital", "bank", "museum", "theatre", "concert", "festival"]
WORDS = list(dict.fromkeys(WORDS))  # task list repeats "chocolate"


def build(base_path, out_path, family):
    f = load(base_path)
    letters = list(dict.fromkeys(letters_of(f)))
    digits = [glyph_for(f, c) for c in "0123456789"]
    for g in letters + digits:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.mid", [(g, 0, 0)], adv)
        composite(f, f"{g}.inner", [(g, 0, 0)], adv)
    # green twins for every letter the dictionary uses (both cases)
    needed = []
    for w in WORDS:
        for form in (w, w.capitalize()):
            for ch in form:
                g = glyph_for(f, ch)
                assert g, (w, ch)
                if g not in needed:
                    needed.append(g)
    layers = {}
    for g in needed:
        composite(f, f"{g}.green", [(g, 0, 0)], f["hmtx"][g][0])
        layers[f"{g}.green"] = [(g, 0)]

    fea = f"@wordAll = [{' '.join(letters + [g + '.mid' for g in letters] + digits + [g + '.mid' for g in digits])}];\n"
    fea += f"@mid = [{' '.join([g + '.mid' for g in letters + digits])}];\n"
    fea += "lookup markMid {\n" + "".join(
        f"  sub @wordAll {g}' by {g}.mid;\n" for g in letters + digits) + "} markMid;\n"
    fea += "lookup markInner {\n" + "".join(
        f"  sub {g}.mid' @mid by {g}.inner;\n" for g in letters + digits) + "} markInner;\n"
    fea += "lookup toGreen {\n" + "".join(
        f"  sub {g} by {g}.green;\n  sub {g}.mid by {g}.green;\n"
        f"  sub {g}.inner by {g}.green;\n" for g in needed) + "} toGreen;\n"
    fea += "lookup dictWords {\n"
    for w in WORDS:
        for form in (w, w.capitalize()):
            gs = [glyph_for(f, ch) for ch in form]
            seq = [gs[0]] + [f"{g}.inner" for g in gs[1:-1]] + [f"{gs[-1]}.mid"]
            fea += "  sub " + " ".join(f"{g}' lookup toGreen" for g in seq) + ";\n"
    fea += "} dictWords;\n"
    fea += "feature calt { lookup markMid; lookup markInner; lookup dictWords; } calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREEN])
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["Hotel, radio, telephone, taxi.",
           "Music, film, sport, pizza, park.",
           "Information, problem, university.",
           "Student, doctor, hospital, bank.",
           "Museum, theatre, concert, festival.",
           "Computer, internet, email, test, plan.",
           "Chocolate, coffee, banana, idea.",
           "hotels, parking, filmed, taxis"]
VIDEO = ["Hotel, radio, telephone.", "Music, film and pizza!"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Cognates")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Cognates.ttf"))
    ap.add_argument("--family", default="SmartOT Cognates")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
