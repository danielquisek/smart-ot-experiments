#!/usr/bin/env python3
"""SmartOT Pronounce: Czech-style respelling above tricky English words.

Reuses the the translate experiment engine: dictionary word pattern-matched by
calt, respelling drawn as scaled glyph composites over the first letter,
centred over the word, in purple (COLR); the word itself stays foreground.
Appears once a word boundary (space/punctuation) follows. Capitalised
variants included. Text layer untouched.

Limits: fixed 80-word dictionary, one respelling per word (no dialect or
context variants -- schedule is the US "skedžul"), respellings are rough
Czech approximations, not IPA; no inflections ("hours", "debts" do not
match); a lower-case word at the very start of a text has no preceding
boundary to match against, so use the capitalised form there.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, word_guard

DICT = {
    "though": "dou", "through": "srú", "enough": "inaf", "island": "ajlend",
    "choir": "kvajr", "debt": "det", "subtle": "satl",
    "wednesday": "venzdej", "february": "februeri",
    "comfortable": "kamftbl", "vegetable": "vedžtbl", "schedule": "skedžul",
    "queue": "kjú", "colonel": "kérnl", "receipt": "risít",
    "honest": "onest", "hour": "aur", "tongue": "tang", "genre": "žánr",
    "recipe": "resipi",
    # -ough and friends
    "thought": "sót", "laugh": "láf", "cough": "kof", "tough": "taf",
    "dough": "dou", "thorough": "sara", "clothes": "klouz",
    "rhythm": "ridm", "yacht": "jot", "chaos": "kejos",
    "character": "keriktr", "chemistry": "kemistri", "stomach": "stamik",
    "machine": "mašín", "lieutenant": "leftenent", "squirrel": "skvirl",
    "iron": "ajrn", "chocolate": "čoklet", "temperature": "temprčr",
    "library": "lajbreri", "favourite": "fejvrit", "usually": "júžuli",
    "actually": "ekčuli", "rendezvous": "rondevú", "gaol": "džejl",
    "vase": "váz", "tomato": "tomátou", "pyjamas": "pidžámz",
    "honour": "onr", "knight": "najt", "know": "nou",
    "psychology": "sajkolodži", "quay": "kí", "scheme": "skím",
    "technique": "tekník", "unique": "juník", "colleague": "kolíg",
    "cupboard": "kabrd", "breakfast": "brekfest", "christmas": "krismas",
    "handkerchief": "henkrčif", "giraffe": "džiráf", "anxiety": "engzajeti",
    "exhibition": "eksibišn", "answer": "ánsr", "sword": "sórd",
    "climb": "klajm", "castle": "kásl", "listen": "lisn",
    "mortgage": "morgidž", "aisle": "ajl", "weight": "vejt",
    "height": "hajt", "business": "biznis", "women": "vimin",
    "busy": "bizi", "sugar": "šugr", "says": "sez", "again": "egen",
    "doubt": "daut",
}
PURPLE = (0x7B, 0x2C, 0xBF, 0xFF)
SCALE = 0.42


def scaled_twin(f, gname, scale=SCALE):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    tpen = TransformPen(pen, (scale, 0, 0, scale, 0, 0))
    f.getGlyphSet()[gname].draw(tpen)
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name


def build_pronounce(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    layers = {}
    variants = {}
    for en, resp in DICT.items():
        for form in (en, en.capitalize()):
            first = glyph_for(f, form[0])
            name = f"{first}.pr{en}"
            word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in form)
            resp_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * SCALE)
                         for ch in resp)
            x = (word_w - resp_w) // 2
            y = int(0.78 * upm)
            comps = [(first, 0, 0)]
            baked = []  # COLR v0 has no offsets: bake position into glyphs
            for ch in resp:
                g = glyph_for(f, ch)
                assert g, (en, resp, ch)
                small = scaled_twin(f, g)
                comps.append((small, x, y))
                lname = f"{small}.at{en}{x}"
                if lname not in f.getGlyphOrder():
                    composite(f, lname, [(small, x, y)], 0)
                baked.append((lname, 0))
                x += int(f["hmtx"][g][0] * SCALE)
            composite(f, name, comps, f["hmtx"][first][0])
            layers[name] = [(first, 0xFFFF)] + baked
            variants[form] = name
    spaces = [g for g in (glyph_for(f, " "), glyph_for(f, "\u00a0")) if g]
    boundary = spaces + [g for g in (glyph_for(f, c) for c in
                         ".,!?;:)]}\"-–/”’") if g]
    opening = spaces + [g for g in (glyph_for(f, c) for c in
                        "([{„“‚‘\"") if g]
    fea = f"@bnd = [{' '.join(boundary)}];\n@open = [{' '.join(opening)}];\n"
    fea += f"@wordGuard = [{' '.join(word_guard(f))}];\n"
    fea += "lookup PronounceAbove {\n"
    # Capitalised forms can begin a text run, but cannot begin inside
    # another word (including a word with an accented first character).
    for form in variants:
        if form == form.lower():
            continue
        rest = " ".join(glyph_for(f, ch) for ch in form[1:])
        fea += f"  ignore sub @wordGuard {glyph_for(f, form[0])}' {rest} @bnd;\n"
    for form, name in variants.items():
        rest = " ".join(glyph_for(f, ch) for ch in form[1:])
        pre = "@open " if form == form.lower() else ""
        fea += f"  sub {pre}{glyph_for(f, form[0])}' {rest} @bnd by {name};\n"
    fea += "} PronounceAbove;\n"
    fea += "feature calt {\n  lookup PronounceAbove;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [PURPLE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = ["Though, through, enough, island.",
         "Choir, debt, subtle, Wednesday.",
         "Queue, colonel, receipt, honest.",
         "Hour, tongue, genre, recipe.",
         "February, comfortable, vegetable.",
         "Schedule, though, island, queue."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Pronounce")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Pronounce.ttf"))
    ap.add_argument("--family", default="SmartOT Pronounce")
    args = ap.parse_args()
    print(build_pronounce(args.base, args.out, args.family))
