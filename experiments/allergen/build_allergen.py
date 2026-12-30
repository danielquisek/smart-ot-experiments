#!/usr/bin/env python3
"""SmartOT Allergen: the EU's 14 declarable allergens flag red underlined
in ingredient text, Czech and English (mléko/milk, vejce/egg,
arašídy/peanuts, oxid siřičitý/sulphites ...), by calt + COLR.
Text untouched.

One warning colour for all 14 groups: fourteen group colours would need a
legend to mean anything, and in an ingredient list the useful signal is
simply "allergen here — read this word". The underline bar keeps the flag
visible even where the red is hard to tell from ink.

Scope: the allergen names themselves plus common label forms — plurals,
Czech adjective forms (mléčná, pšeničná, sójový), the gluten cereals by
name (pšenice/wheat, žito/rye, ječmen/barley, oves/oats, špalda/spelt),
obvious direct ingredients (sýr/cheese, máslo/butter, tofu, tahini) and
the sulphite E-numbers E220-E228. Not composite products whose recipe
varies (bread, pasta, mayonnaise, chocolate) and not generic words
(mouka/flour, rice flour is fine). Exact listed forms only, in lowercase,
Capitalised, Title Case (phrases) and ALL-CAPS — the casings labels
actually use, ALL-CAPS being how allergens are often emphasised.

Word-boundary engine (multi-stage, separate named lookups in order,
generalised from FalseFriends to phrases and E-numbers):
 1. protect: a letter preceded by a letter/digit -> identical .safe twin,
    so only a word-initial letter stays plain.
 2. long-protect (longest forms first): a listed form followed by another
    letter/digit has its first letter -> .longsafe (or .extsafe when the
    form is a prefix of a longer listed form, e.g. egg in eggs, soy in
    soybean, so the longer form can still match from .extsafe).
 3. colour (longest first): exact sequence plain/.extsafe + .safe rest
    -> red underlined .flag twins; the space inside a phrase gets the
    underline bar only, so the flag runs unbroken under the phrase.
So milkshake, eggplant, nutmeg and factual-style embeddings do not flag,
while milk, milk-free and (milk) do. Plant milks and butters flag by
word (kokosové mléko, kakaové máslo, peanut butter) — the font reads
words, not recipes. Not a safety tool: always read the label."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                              set_colr, rename, letters_of, fea_class)

RED = (0xD9, 0x2B, 0x2B, 0xFF)

# The EU 14, Czech + English label forms. Order is documentary only;
# matching is longest-first.
ALLERGENS = {
    # 1. cereals containing gluten
    "gluten": ["lepek", "lepku", "gluten",
               "pšenice", "pšeničná", "pšeničné", "pšeničný", "wheat",
               "žito", "žitná", "žitné", "žitný", "rye",
               "ječmen", "ječná", "ječné", "ječný", "barley",
               "oves", "ovesná", "ovesné", "ovesný", "oat", "oats",
               "špalda", "špaldová", "špaldové", "špaldový", "spelt",
               "kamut", "bulgur", "kuskus", "couscous",
               "krupice", "semolina", "slad", "sladový", "malt"],
    # 2. crustaceans
    "crustaceans": ["korýši", "korýš", "crustaceans", "crustacean",
                    "shellfish",
                    "krevety", "kreveta", "shrimp", "shrimps",
                    "prawn", "prawns", "krab", "krabi", "crab", "crabs",
                    "humr", "lobster", "langusta", "langoustine"],
    # 3. eggs
    "eggs": ["vejce", "vaječná", "vaječné", "vaječný", "egg", "eggs",
             "žloutek", "žloutky", "yolk", "yolks",
             "bílek", "bílky", "albumin", "albumen", "lysozym", "lysozyme"],
    # 4. fish
    "fish": ["ryby", "ryba", "rybí", "fish",
             "tuňák", "tuna", "losos", "salmon", "treska", "cod",
             "sardinky", "sardine", "sardines", "makrela", "mackerel",
             "sleď", "herring", "ančovičky", "anchovy", "anchovies",
             "kapr", "carp", "pstruh", "trout", "štika", "pike",
             "candát", "úhoř", "eel", "halibut", "platýs", "surimi"],
    # 5. peanuts
    "peanuts": ["arašídy", "arašíd", "arašídová", "arašídové", "arašídový",
                "peanuts", "peanut", "buráky", "burák", "podzemnice",
                "groundnut", "groundnuts"],
    # 6. soybeans
    "soy": ["sója", "soja", "sójová", "sójové", "sójový",
            "sojová", "sojové", "sojový",
            "soy", "soya", "soybean", "soybeans",
            "tofu", "tempeh", "edamame"],
    # 7. milk
    "milk": ["mléko", "mléka", "mléčná", "mléčné", "mléčný", "milk",
             "sýr", "sýry", "cheese", "máslo", "butter",
             "jogurt", "yoghurt", "yogurt", "tvaroh",
             "smetana", "cream", "syrovátka", "whey",
             "kasein", "casein", "laktóza", "lactose",
             "kefír", "kefir", "podmáslí", "buttermilk", "ghee"],
    # 8. tree nuts (coconut is not an EU-listed nut, so it is absent)
    "nuts": ["ořechy", "ořech", "ořechová", "ořechové", "ořechový",
             "oříšky", "oříšek", "nuts", "nut", "tree nuts",
             "mandle", "mandlová", "mandlové", "mandlový",
             "almond", "almonds",
             "lískové", "lískový", "hazelnut", "hazelnuts",
             "vlašské", "vlašský", "walnut", "walnuts",
             "kešu", "cashew", "cashews",
             "pistácie", "pistachio", "pistachios",
             "pekanové", "pekanový", "pecan", "pecans",
             "makadamové", "makadamový", "macadamia",
             "kaštany", "chestnut", "chestnuts"],
    # 9. celery
    "celery": ["celer", "celerová", "celerové", "celerový",
               "celery", "celeriac"],
    # 10. mustard
    "mustard": ["hořčice", "hořčičná", "hořčičné", "hořčičný", "mustard"],
    # 11. sesame
    "sesame": ["sezam", "sezamová", "sezamové", "sezamový",
               "sesame", "tahini"],
    # 12. sulphur dioxide / sulphites, E-numbers included
    "sulphites": ["oxid siřičitý", "siřičitany", "siřičitan",
                  "sulphites", "sulphite", "sulfites", "sulfite",
                  "sulphur dioxide", "sulfur dioxide",
                  "e220", "e221", "e222", "e223", "e224",
                  "e226", "e227", "e228"],
    # 13. lupin
    "lupin": ["lupina", "lupinová", "lupinové", "lupinový",
              "lupin", "lupine", "vlčí bob"],
    # 14. molluscs
    "molluscs": ["měkkýši", "měkkýš", "molluscs", "mollusc",
                 "mollusks", "mollusk",
                 "mušle", "mussel", "mussels", "ústřice",
                 "oyster", "oysters", "hřebenatky",
                 "scallop", "scallops", "chobotnice", "octopus",
                 "sépie", "squid", "kalamáry", "kalamár",
                 "šneci", "snail", "snails", "škeble", "clam", "clams"],
}
WORDS = [w for forms in ALLERGENS.values() for w in forms]
assert len(WORDS) == len(set(WORDS)), "duplicate allergen form"


def forms(word):
    """Casings labels use: lower, Capitalised, Title Case, ALL-CAPS."""
    cap = word[0].upper() + word[1:]
    title = " ".join(w[0].upper() + w[1:] for w in word.split(" "))
    return sorted({word, cap, title, word.upper()})


def build_allergen(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    letters = letters_of(f)
    digits = [glyph_for(f, c) for c in "0123456789"]
    bar_y, bar_t = -int(0.09 * upm), max(20, int(0.035 * upm))
    layers = {}
    # identical twins: .safe (non-initial), .extsafe/.longsafe (first letter)
    for g in letters:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    all_forms = [form for w in WORDS for form in forms(w)]
    first_letters = sorted({glyph_for(f, form[0]) for form in all_forms})
    for g in first_letters:
        for suffix in ("extsafe", "longsafe"):
            composite(f, f"{g}.{suffix}", [(g, 0, 0)], f["hmtx"][g][0])
    # red underlined flag twins for every letter/digit a form can contain,
    # plus the space (bar only) so phrase underlines run unbroken
    flag_glyphs = sorted({glyph_for(f, c) for form in all_forms
                          for c in form})
    for g in flag_glyphs:
        adv, lsb = f["hmtx"][g]
        bar = f"{g}.flagbar"
        rect_glyph(f, bar, lsb, bar_y,
                   adv - lsb if adv - lsb > lsb else adv, bar_y + bar_t, adv)
        composite(f, f"{g}.flag", [(g, 0, 0), (bar, 0, 0)], adv)
        layers[f"{g}.flag"] = [(g, 0), (bar, 0)]

    is_prefix = {form: any(other != form and other.startswith(form)
                           for other in all_forms) for form in all_forms}
    is_extension = {form: any(other != form and form.startswith(other)
                              for other in all_forms) for form in all_forms}

    def seq(form):
        """Glyph sequence as it looks after the protect stage: a letter
        after a letter/digit is .safe, a word-initial letter (start of
        form or after the phrase space) and digits stay plain."""
        out = []
        for i, c in enumerate(form):
            g = glyph_for(f, c)
            if c.isalpha() and i and form[i - 1].isalnum():
                out.append(f"{g}.safe")
            else:
                out.append(g)
        return out

    def continuation(form, other):
        """Glyph that follows `form` inside longer listed `other`, as it
        looks after protect (safe letter, plain digit/space/word-initial)."""
        c = other[len(form)]
        g = glyph_for(f, c)
        if c.isalpha() and form[-1].isalnum():
            return f"{g}.safe"
        return g

    fea = fea_class("letters", letters)
    fea += fea_class("safeLetters", [f"{g}.safe" for g in letters])
    fea += fea_class("digits", digits)
    fea += "lookup toFlag {\n"
    for g in flag_glyphs:
        fea += f"  sub {g} by {g}.flag;\n"
        if g in letters:
            fea += f"  sub {g}.safe by {g}.flag;\n"
    fea += "".join(f"  sub {g}.extsafe by {g}.flag;\n"
                   f"  sub {g}.longsafe by {g}.flag;\n"
                   for g in first_letters)
    fea += "} toFlag;\n"
    # stage 1: protect non-initial letters
    fea += "lookup protect {\n" + "".join(
        f"  sub [@letters @safeLetters @digits] {g}' by {g}.safe;\n"
        for g in letters) + "} protect;\n"
    # stage 2: long-protect, longest forms first, one lookup per length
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
                # continuation of a longer listed form -> .extsafe (the
                # longer form may still match); any other extra
                # letter/digit -> .longsafe (this form must not match)
                ext = sorted({continuation(form, o) for o in all_forms
                              if o != form and o.startswith(form)})
                dev = [f"{g}.safe" for g in letters
                       if f"{g}.safe" not in ext] + \
                      [g for g in digits if g not in ext]
                fea += (f"  sub {first}' {rest} [{' '.join(ext)}] "
                        f"by {g0}.extsafe;\n")
                fea += (f"  sub {first}' {rest} [{' '.join(dev)}] "
                        f"by {g0}.longsafe;\n")
            else:
                fea += (f"  sub {first}' {rest} [@safeLetters @digits] "
                        f"by {g0}.longsafe;\n")
        fea += f"}} {name};\n"
    # stage 3: colour exact forms, longest first, one lookup per length
    colour_lookups = []
    for length in sorted({len(x) for x in all_forms}, reverse=True):
        name = f"flagForms{length}"
        colour_lookups.append(name)
        fea += f"lookup {name} {{\n"
        for form in all_forms:
            if len(form) != length:
                continue
            g0 = glyph_for(f, form[0])
            first = f"[{g0} {g0}.extsafe]" if is_extension[form] else g0
            marked = [f"{first}' lookup toFlag"]
            for i, g in enumerate(seq(form)[1:], 1):
                if form[i - 1] == " " and g in first_letters:
                    # a listed form starting at this word (nut in tree
                    # nuts) may already have marked its first letter
                    # .extsafe/.longsafe in stage 2; the phrase as a
                    # whole was still exact, or stage 2 would have
                    # longsafe'd the phrase's own first letter
                    marked.append(
                        f"[{g} {g}.extsafe {g}.longsafe]' lookup toFlag")
                else:
                    marked.append(f"{g}' lookup toFlag")
            fea += "  sub " + " ".join(marked) + ";\n"
        fea += f"}} {name};\n"
    fea += ("feature calt {\n  lookup protect;\n"
            + "".join(f"  lookup {n};\n" for n in long_lookups)
            + "".join(f"  lookup {n};\n" for n in colour_lookups)
            + "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [RED])
    rename(f, family)
    f.save(out_path)
    print(out_path, len(WORDS), "listed forms,", len(all_forms), "casings")
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Allergen")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Allergen.ttf"))
    ap.add_argument("--family", default="SmartOT Allergen")
    args = ap.parse_args()
    print(build_allergen(args.base, args.out, args.family))
