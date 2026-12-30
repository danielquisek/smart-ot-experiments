#!/usr/bin/env python3
"""SmartOT 144 selected English–Czech or broadly international look-alike word cues glow green.

Type hotel, radio, taxi, typography or technology. A curated list of 144 recognisable international terms colours on exact whole-word matching using lowercase, title and uppercase forms.

Limits: Selected spelling/lexical cues, not proof of cognacy or identical meaning. Unlisted plurals and derivations stay plain. No language identification.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, letters_of, word_guard

GREEN = (0x0E, 0x7A, 0x3D, 0xFF)

WORDS = ["information", "problem", "hotel", "radio", "telephone",
         "university", "student", "doctor", "music", "park", "film",
         "sport", "taxi", "pizza", "computer", "internet", "email",
         "test", "plan", "idea", "banana", "chocolate", "coffee",
         "hospital", "bank", "museum", "theatre", "concert", "festival"]

WORDS += ['accent', 'alphabet', 'anatomy', 'animation', 'architecture', 'archive', 'astronomy', 'atlas', 'audio', 'biology', 'catalogue', 'chemistry', 'cinema', 'clinic', 'code', 'comedy', 'communication', 'conference', 'contrast', 'culture', 'database', 'decimal', 'democracy', 'demonstration', 'diagram', 'digital', 'diploma', 'director', 'drama', 'ecology', 'economy', 'electronics', 'energy', 'episode', 'experiment', 'export', 'finance', 'formula', 'format', 'gallery', 'geometry', 'grammar', 'graphic', 'history', 'icon', 'illustration', 'import', 'institute', 'instrument', 'laboratory', 'laser', 'literature', 'logo', 'material', 'mathematics', 'media', 'menu', 'method', 'microphone', 'mineral', 'mobile', 'model', 'module', 'monument', 'opera', 'orchestra', 'organization', 'palette', 'panorama', 'parameter', 'photo', 'photograph', 'physics', 'pixel', 'planet', 'platform', 'politics', 'president', 'program', 'programme', 'project', 'psychology', 'publication', 'republic', 'rhythm', 'robot', 'seminar', 'signal', 'simulation', 'software', 'spectrum', 'stadium', 'strategy', 'structure', 'studio', 'symbol', 'system', 'technique', 'technician', 'technology', 'television', 'terminal', 'text', 'theme', 'theory', 'topology', 'tourist', 'tradition', 'transport', 'triangle', 'typography', 'video', 'virus', 'volume', 'zoology']
WORDS = list(dict.fromkeys(WORDS))  # task list repeats "chocolate"


def build(base_path, out_path, family):
    f = load(base_path)
    # green twins for every letter the dictionary uses (both cases)
    needed = []
    for w in WORDS:
        for form in (w, w.capitalize(), w.upper()):
            for ch in form:
                g = glyph_for(f, ch)
                assert g, (w, ch)
                if g not in needed:
                    needed.append(g)
    layers = {}
    for g in needed:
        composite(f, f"{g}.green", [(g, 0, 0)], f["hmtx"][g][0])
        layers[f"{g}.green"] = [(g, 0)]

    fea = "@guard = [" + " ".join(word_guard(f)) + "];\n"
    fea += "lookup toGreen {\n" + "".join(f"sub {g} by {g}.green;\n" for g in needed) + "} toGreen;\n"
    fea += "lookup dictWords useExtension {\n"
    for w in sorted(WORDS,key=len,reverse=True):
        for form in dict.fromkeys((w,w.capitalize(),w.upper())):
            gs = [glyph_for(f,ch) for ch in form]
            marked = " ".join(g+"'" for g in gs)
            fea += f"ignore sub @guard {marked}, {marked} @guard;\n"
            fea += "sub " + " ".join(g+"' lookup toGreen" for g in gs) + ";\n"
    fea += "} dictWords; feature calt { lookup dictWords; } calt;\n"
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
