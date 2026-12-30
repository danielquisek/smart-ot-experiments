#!/usr/bin/env python3
"""SmartOT 139 fixed rough Czech-style respellings of tricky English words.

Type though, through, island, wrist or cliché. A Czech-style approximation appears above the first letter. Reverse contextual substitutions recognise 139 exact entries, with lowercase, title and uppercase at shaping-run boundaries.

Limits: One rough editorial respelling per listed word, not IPA, pronunciation coaching or dialect detection. Unlisted inflections and context variants remain plain; accented respellings use supported base glyphs.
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

# Additional rough Czech respellings; fixed editorial senses/dialects.
for _w,_p in {'salmon': 'samen', 'column': 'kolam', 'autumn': 'ótam', 'hymn': 'him', 'gnome': 'noum', 'wrist': 'rist', 'wreck': 'rek', 'whistle': 'visl', 'muscle': 'masl', 'design': 'dizajn', 'sign': 'sajn', 'foreign': 'forin', 'campaign': 'kempejn', 'plumber': 'plamr', 'lamb': 'lem', 'comb': 'koum', 'tomb': 'túm', 'bomb': 'bom', 'crumb': 'kram', 'thumb': 'sam', 'numb': 'nam', 'heir': 'ér', 'heirloom': 'érlúm', 'honesty': 'onesti', 'knock': 'nok', 'knee': 'ní', 'knit': 'nit', 'knife': 'najf', 'write': 'rajt', 'wrong': 'rong', 'wrap': 'rep', 'psychic': 'sajkik', 'pneumonia': 'njúmounia', 'pseudonym': 'súdonym', 'mnemonic': 'nemonik', 'ballet': 'balej', 'bouquet': 'bukej', 'buffet': 'bufej', 'cliché': 'klišej', 'cuisine': 'kvizín', 'depot': 'depou', 'elite': 'ilít', 'epitome': 'ipitemi', 'facade': 'fasád', 'genre': 'žánr', 'lingerie': 'lonžerej', 'mischief': 'misčif', 'souvenir': 'súvenýr', 'subtlety': 'satlti', 'indict': 'indajt', 'indictment': 'indajtment', 'victuals': 'vitlz', 'hiccup': 'hikap', 'museum': 'mjuzíam', 'ocean': 'oušn', 'sure': 'šúr', 'issue': 'išú', 'colonel': 'kérnl', 'quay': 'kí', 'queueing': 'kjúing', 'niece': 'nís', 'ceiling': 'síling'}.items(): DICT.setdefault(_w,_p)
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
        for form in dict.fromkeys((en,en.capitalize(),en.upper())):
            first = glyph_for(f, form[0])
            key = "".join(c if c.isascii() else f"u{ord(c):04X}" for c in en)
            name = f"{first}.pr{key}"+(".upper" if form==en.upper() and form!=en.capitalize() else "")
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
                lname = f"{small}.at{key}{x}"
                if lname not in f.getGlyphOrder():
                    composite(f, lname, [(small, x, y)], 0)
                layer=f["glyf"][lname]; layer.recalcBounds(f["glyf"])
                f["hmtx"][lname]=(0,layer.xMin)
                baked.append((lname, 0))
                x += int(f["hmtx"][g][0] * SCALE)
            composite(f, name, comps, f["hmtx"][first][0])
            g=f["glyf"][name];g.recalcBounds(f["glyf"]);f["hmtx"][name]=(f["hmtx"][first][0],g.xMin)
            layers[name] = [(first, 0xFFFF)] + baked
            variants[form] = name
    # A single reverse contextual lookup can annotate thousands of
    # dictionary forms without creating one nested lookup per word.
    # First protect noninitial letters; then reverse rules distinguish
    # prefixes of longer tokens from exact standalone words.
    initials=sorted({glyph_for(f,form[0]) for form in variants})
    safe={g:g+".wordSafe" for g in initials}
    for g,name in safe.items():
        composite(f,name,[(g,0,0)],f["hmtx"][g][0])
    guard=sorted(set(word_guard(f))|set(safe.values()))
    fea="@guard = ["+" ".join(guard)+"];\n"
    fea+="@initial = ["+" ".join(initials)+"];\n@protected = ["+" ".join(safe[g] for g in initials)+"];\n"
    fea+="lookup Protect { sub @guard @initial' by @protected; } Protect;\n"
    fea+="lookup Annotate useExtension {\n"
    for form,name in sorted(variants.items(),key=lambda item:-len(item[0])):
        first=glyph_for(f,form[0])
        rest=" ".join(safe.get(g,g) for g in (glyph_for(f,ch) for ch in form[1:]))
        fea+=f"rsub {first}' {rest} @guard by {safe[first]};\n"
        fea+=f"rsub {first}' {rest} by {name};\n"
    fea+="} Annotate; lookup Cleanup { sub @protected by @initial; } Cleanup;\n"
    fea+="feature calt { lookup Protect; lookup Annotate; lookup Cleanup; } calt;\n"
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
