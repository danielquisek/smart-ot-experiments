#!/usr/bin/env python3
"""SmartOT Gender: articles coloured by gender, German first plus
Spanish/French/Italian/Czech/Dutch forms (calt + COLR, underlined
twins). Exact word forms only
(lowercase, Capitalised, UPPER); an article inside a longer word
(diese, denn, dass, denen) does not trigger. Text untouched.

Simple fixed mapping (documented ambiguity: the font cannot know the
noun or even the language, so each of the 28 forms gets one colour):
  masculine blue:  der den dem des ein einen einem eines   (DE)
                   el los un   le les   il lo gli   ten    (ES/FR/IT/CZ)
  feminine red:    die einer eine                          (DE)
                   la las una   une                       (ES/FR/IT)
                   ta                                      (CZ)
  neuter green:    das   to   het                          (DE/CZ/NL)
Shared forms colour once for every language that uses them: la/una
(ES+IT, la also FR), un (ES+FR+IT). Dutch de is deliberately left
out: it is also the Spanish/French/Italian preposition "of/from",
so it would colour constantly in the wrong language.
Ambiguous in real use: die/den/der also serve German plurals,
des/dem/ein/einem/eines also serve neuter, der/einer also serve
feminine dative/genitive; les is the French plural for both genders
(here fixed blue, as the plural of le); le is also the Italian
feminine plural; ten/ta/to are Czech demonstratives (ten/ta/to =
"that"), and to/ten/ta/la also occur as ordinary words in other
languages (English to/ten, ...). Here they always show the colour
above.

Word-boundary engine (multi-stage, separate named lookups in order):
 1. protect: a letter preceded by a letter/digit -> identical .safe twin.
 2. long-protect (longest first): article + another letter/digit ->
    first letter .longsafe, or .extsafe when the article is a prefix of
    a longer article (ein/eine in einen/einer), so the longer can match.
 3. colour (longest first): exact sequence -> .masc/.fem/.neut twins.
    No trailing space needed."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                              set_colr, rename, letters_of, fea_class)

BLUE = (0x00, 0x57, 0xB8, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
ARTICLES = {}
for _w in "der den dem des ein einen einem eines".split():
    ARTICLES[_w] = "masc"
for _w in "die einer eine".split():
    ARTICLES[_w] = "fem"
ARTICLES["das"] = "neut"
for _w in "el los un le les il lo gli ten".split():   # ES/FR/IT/CZ masc
    ARTICLES[_w] = "masc"
for _w in "la las una une ta".split():                # ES/FR/IT/CZ fem
    ARTICLES[_w] = "fem"
for _w in "to het".split():                           # CZ/NL neut
    ARTICLES[_w] = "neut"
PALETTE_INDEX = {"masc": 0, "fem": 1, "neut": 2}


def forms(word):
    return [word, word.capitalize(), word.upper()]


def build_gender(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    letters = letters_of(f)
    digits = [glyph_for(f, c) for c in "0123456789"]
    bar_y, bar_t = -int(0.09 * upm), max(20, int(0.035 * upm))
    layers = {}
    for g in letters:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    first_letters = sorted({glyph_for(f, form[0])
                            for w in ARTICLES for form in forms(w)})
    for g in first_letters:
        for suffix in ("extsafe", "longsafe"):
            composite(f, f"{g}.{suffix}", [(g, 0, 0)], f["hmtx"][g][0])
    # coloured underlined twins per gender for a-zA-Z
    colour_letters = [glyph_for(f, c) for c in
                      "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    for g in colour_letters:
        adv, lsb = f["hmtx"][g]
        bar = f"{g}.genderbar"
        rect_glyph(f, bar, lsb, bar_y,
                   adv - lsb if adv - lsb > lsb else adv, bar_y + bar_t, adv)
        for suffix, idx in PALETTE_INDEX.items():
            composite(f, f"{g}.{suffix}", [(g, 0, 0), (bar, 0, 0)], adv)
            layers[f"{g}.{suffix}"] = [(g, idx), (bar, idx)]

    all_forms = [form for w in ARTICLES for form in forms(w)]
    is_prefix = {form: any(o != form and o.startswith(form)
                           for o in all_forms) for form in all_forms}
    is_extension = {form: any(o != form and form.startswith(o)
                              for o in all_forms) for form in all_forms}

    def seq(form):
        return [glyph_for(f, form[0])] + \
               [f"{glyph_for(f, c)}.safe" for c in form[1:]]

    fea = fea_class("letters", letters)
    fea += fea_class("safeLetters", [f"{g}.safe" for g in letters])
    fea += fea_class("digits", digits)
    for suffix in PALETTE_INDEX:
        fea += f"lookup to{suffix.capitalize()} {{\n" + "".join(
            f"  sub {g} by {g}.{suffix};\n  sub {g}.safe by {g}.{suffix};\n"
            for g in colour_letters)
        fea += "".join(f"  sub {g}.extsafe by {g}.{suffix};\n"
                       for g in first_letters)
        fea += f"}} to{suffix.capitalize()};\n"
    fea += "lookup protect {\n" + "".join(
        f"  sub [@letters @safeLetters @digits] {g}' by {g}.safe;\n"
        for g in letters) + "} protect;\n"
    long_lookups = []
    for length in sorted({len(x) for x in all_forms}, reverse=True):
        name = f"longProtect{length}"
        long_lookups.append(name)
        fea += f"lookup {name} {{\n"
        for form in all_forms:
            if len(form) != length:
                continue
            g0 = glyph_for(f, form[0])
            first = f"[{g0} {g0}.extsafe]" if is_extension[form] else g0
            rest = " ".join(seq(form)[1:])
            if is_prefix[form]:
                # extra letter continues a longer listed word -> .extsafe
                # (longer word may still match); any other extra letter
                # -> .longsafe (this word must not match either, e.g.
                # einex where eine is both prefix and extension)
                ext = sorted({f"{glyph_for(f, o[len(form)])}.safe"
                              for o in all_forms
                              if o != form and o.startswith(form)})
                dev = [f"{g}.safe" for g in letters
                       if f"{g}.safe" not in ext] + digits
                fea += (f"  sub {first}' {rest} [{' '.join(ext)}] "
                        f"by {g0}.extsafe;\n")
                fea += (f"  sub {first}' {rest} [{' '.join(dev)}] "
                        f"by {g0}.longsafe;\n")
            else:
                fea += (f"  sub {first}' {rest} [@safeLetters @digits] "
                        f"by {g0}.longsafe;\n")
        fea += f"}} {name};\n"
    colour_lookups = []
    for length in sorted({len(x) for x in all_forms}, reverse=True):
        name = f"colourArticles{length}"
        colour_lookups.append(name)
        fea += f"lookup {name} {{\n"
        for form in all_forms:
            if len(form) != length:
                continue
            suffix = ARTICLES[form.lower()]
            g0 = glyph_for(f, form[0])
            first = f"[{g0} {g0}.extsafe]" if is_extension[form] else g0
            marked = [f"{first}' lookup to{suffix.capitalize()}"] + \
                     [f"{g}' lookup to{suffix.capitalize()}"
                      for g in seq(form)[1:]]
            fea += "  sub " + " ".join(marked) + ";\n"
        fea += f"}} {name};\n"
    fea += ("feature calt {\n  lookup protect;\n"
            + "".join(f"  lookup {n};\n" for n in long_lookups)
            + "".join(f"  lookup {n};\n" for n in colour_lookups)
            + "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE, RED, GREEN])
    rename(f, family)
    f.save(out_path)
    print(out_path, len(ARTICLES), "articles")
    return out_path


LINES = [
    "Der Mann und die Frau sehen das Kind.",
    "El hombre y la mujer, le chat",
    "et la maison, ten pes a ta kočka.",
    "Il cane, lo zaino, gli amici, het huis.",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Gender")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Gender.ttf"))
    ap.add_argument("--family", default="SmartOT Gender")
    args = ap.parse_args()
    print(build_gender(args.base, args.out, args.family))
