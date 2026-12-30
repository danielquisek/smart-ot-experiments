#!/usr/bin/env python3
"""SmartOT Legal: contract-reading aids (calt + COLR).
Blue highlight: defined terms (capitalised words in „ “ or " " quotes).
Purple shall / teal will (inconsistency made visible). Clause numbers
1.1 / 2.3.4 before a capital: navy, wider, thick underline. Number word
vs parenthesised digit: five (6) / pět (6) / fünf (6) / cinco (6) /
quatre (6) red, matching five (5) green. Number words one-ten in
English, Czech, German, Spanish and French (six is the same word and
value in English and French, listed once; the following " (digit)"
keeps words like French un and Spanish uno/dos from firing in
ordinary text, and whole-word .safe marking keeps un from matching
inside uno).
Staged lookups: protect non-initial letters (.safe) for word boundaries,
then clause, number-check, shall/will, defined-term propagation."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                              set_colr, rename, letters_of)

BLUE = (0x00, 0x57, 0xB8, 0xFF); LBLUE = (0xD6, 0xE8, 0xFA, 0xFF)
PURPLE = (0x6D, 0x28, 0xD9, 0xFF); TEAL = (0x00, 0x7A, 0x7A, 0xFF)
NAVY = (0x14, 0x1E, 0x5A, 0xFF); RED = (0xD9, 0x2B, 0x2B, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF); LRED = (0xFA, 0xDD, 0xDD, 0xFF)
LGREEN = (0xDC, 0xF2, 0xE3, 0xFF)
PALETTE = [BLUE, LBLUE, PURPLE, TEAL, NAVY, RED, GREEN, LRED, LGREEN]

NUMBERS = [("one",1),("two",2),("three",3),("four",4),("five",5),("six",6),
           ("seven",7),("eight",8),("nine",9),("ten",10),
           ("jeden",1),("jedna",1),("dva",2),("tři",3),("čtyři",4),("pět",5),
           ("šest",6),("sedm",7),("osm",8),("devět",9),("deset",10),
           # German
           ("eins",1),("zwei",2),("drei",3),("vier",4),("fünf",5),
           ("sechs",6),("sieben",7),("acht",8),("neun",9),("zehn",10),
           # Spanish
           ("uno",1),("dos",2),("tres",3),("cuatro",4),("cinco",5),
           ("seis",6),("siete",7),("ocho",8),("nueve",9),("diez",10),
           # French (six already listed above, same word and value)
           ("un",1),("deux",2),("trois",3),("quatre",4),("cinq",5),
           ("sept",7),("huit",8),("neuf",9),("dix",10)]
assert len({w for w, _ in NUMBERS}) == len(NUMBERS), "duplicate number word"

def build(base_path, out_path, family):
    f = load(base_path)
    letters = letters_of(f)
    import unicodedata
    from smartot_helpers import cmap
    upper = [g for cp, g in sorted(cmap(f).items())
             if unicodedata.category(chr(cp)) == "Lu"]
    layers = {}
    for g in letters:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])

    def twin(g, suffix, idx, style="underline", bg_idx=None):
        name = f"{g}.{suffix}"
        if name in f["glyf"]:
            return name
        adv, lsb = f["hmtx"][g]
        if style == "highlight":
            bg = f"{name}bg"
            rect_glyph(f, bg, 0, -120, adv, 760, adv)
            composite(f, name, [(bg, 0, 0), (g, 0, 0)], adv)
            layers[name] = [(bg, bg_idx), (g, idx)]
        elif style == "bgonly":
            bg = f"{name}bg"
            rect_glyph(f, bg, 0, -120, adv, 760, adv)
            composite(f, name, [(bg, 0, 0)], adv)
            layers[name] = [(bg, bg_idx)]
        elif style == "clause":
            bar = f"{name}bar"
            rect_glyph(f, bar, max(0, lsb-2), -95, adv-lsb+2, -38, adv+30)
            composite(f, name, [(g, 15, 0), (bar, 15, 0)], adv+30)
            layers[name] = [(g, idx), (bar, idx)]
        else:  # underline
            bar = f"{name}bar"
            rect_glyph(f, bar, max(0, lsb-4), -90, adv-lsb+4, -52, adv)
            composite(f, name, [(g, 0, 0), (bar, 0, 0)], adv)
            layers[name] = [(g, idx), (bar, idx)]
        return name

    space = glyph_for(f, " "); period = glyph_for(f, ".")
    digits = [glyph_for(f, c) for c in "0123456789"]
    parens = [glyph_for(f, c) for c in "()"]
    quotes_open = [glyph_for(f, c) for c in "„“\""]
    quotes_close = [glyph_for(f, c) for c in "“”\""]
    quotes_open = [g for g in quotes_open if g]
    quotes_close = [g for g in quotes_close if g]

    # twins
    for g in letters + quotes_open + quotes_close:
        twin(g, "blue", 0, "highlight", bg_idx=1)
        twin(g, "blueclose", 0, "highlight", bg_idx=1)
    twin(space, "blue", 0, "bgonly", bg_idx=1)
    for g in digits + [period]:
        twin(g, "clause", 4, "clause")
    word_glyphs = []
    all_words = [w for w, v in NUMBERS] + [w.capitalize() for w, v in NUMBERS] + \
                ["shall", "Shall", "will", "Will"]
    for w in all_words:
        for ch in w:
            g = glyph_for(f, ch)
            if g not in word_glyphs: word_glyphs.append(g)
    for g in word_glyphs:
        composite(f, f"{g}.ok", [(g, 0, 0)], f["hmtx"][g][0])
        twin(g, "purple", 2); twin(g, "teal", 3)
        twin(g, "red", 5); twin(g, "green", 6)
    for g in digits + parens:
        twin(g, "red", 5); twin(g, "green", 6)
    twin(space, "red", 5, "bgonly", bg_idx=7)
    twin(space, "green", 6, "bgonly", bg_idx=8)

    def pat(word, lookup):
        gs = [glyph_for(f, ch) for ch in word]
        seq = [gs[0]] + [f"{g}.safe" for g in gs[1:]]
        return " ".join(f"{g}' lookup {lookup}" for g in seq)

    fea = f"@letters = [{' '.join(letters)}];\n"
    fea += f"@lettersAll = [{' '.join(letters + [g+'.safe' for g in letters])}];\n"
    fea += f"@upper = [{' '.join(upper)}];\n@digits = [{' '.join(digits)}];\n"
    blue_cls = [f"{g}.blue" for g in letters] + [f"{g}.blue" for g in quotes_open] + [f"{space}.blue"]
    fea += f"@blue = [{' '.join(blue_cls)}];\n"
    fea += "lookup toSafe {\n" + "".join(
        f"  sub {g} by {g}.safe;\n" for g in letters) + "} toSafe;\n"
    def simple_lookup(name, sources, suffix):
        s = f"lookup {name} {{\n"
        for g in sources:
            s += f"  sub {g} by {g}.{suffix};\n"
            if g in letters:
                s += f"  sub {g}.safe by {g}.{suffix};\n"
        return s + f"}} {name};\n"
    fea += simple_lookup("toBlue", letters + quotes_open + quotes_close + [space], "blue")
    fea += simple_lookup("toBlueClose", quotes_close, "blueclose")
    fea += simple_lookup("toClause", digits + [period], "clause")
    fea += simple_lookup("toPurple", word_glyphs, "purple")
    fea += simple_lookup("toTeal", word_glyphs, "teal")
    fea += simple_lookup("toOk", word_glyphs, "ok")
    fea += simple_lookup("toRed", word_glyphs + digits + parens + [space], "red")
    fea += simple_lookup("toGreen", word_glyphs + digits + parens + [space], "green")

    fea += "lookup protect { sub @lettersAll @letters' lookup toSafe; } protect;\n"
    # clause numbers before space + capital
    fea += "lookup clauses {\n"
    for groups in [(1,1,1),(2,1),(1,2),(2,2),(1,1)]:
        seq = []
        for gi, n in enumerate(groups):
            if gi: seq.append(f"{period}' lookup toClause")
            seq += ["@digits' lookup toClause"] * n
        fea += f"  sub {' '.join(seq)} {space} @upper;\n"
        for q in quotes_open:
            fea += f"  sub {' '.join(seq)} {space} {q} @upper;\n"
    fea += "} clauses;\n"
    # number word vs (digit)
    fea += "lookup numcheck {\n"
    lp, rp = parens
    for word, val in NUMBERS:
        for w in [word, word.capitalize()]:
            for d in range(10):
                lk = "toGreen" if d == val else "toRed"
                fea += (f"  sub {pat(w, lk)} {space}' lookup {lk} {lp}' lookup {lk} "
                        f"{digits[d]}' lookup {lk} {rp}' lookup {lk};\n")
            lk = "toGreen" if val == 10 else "toRed"
            fea += (f"  sub {pat(w, lk)} {space}' lookup {lk} {lp}' lookup {lk} "
                    f"{digits[1]}' lookup {lk} {digits[0]}' lookup {lk} {rp}' lookup {lk};\n")
    fea += "} numcheck;\n"
    # shall / will (guard longer words first)
    fea += "lookup modals {\n"
    for w in ["shall", "Shall", "will", "Will"]:
        fea += f"  sub {pat(w, 'toOk')} @lettersAll;\n"
    for w in ["shall", "Shall"]:
        fea += f"  sub {pat(w, 'toPurple')};\n"
    for w in ["will", "Will"]:
        fea += f"  sub {pat(w, 'toTeal')};\n"
    fea += "} modals;\n"
    # defined terms
    fea += "lookup defined {\n"
    for q in quotes_open:
        fea += f"  sub {q}' lookup toBlue @upper' lookup toBlue;\n"
    fea += "  sub @blue @lettersAll' lookup toBlue;\n"
    fea += f"  sub @blue {space}' lookup toBlue @lettersAll' lookup toBlue;\n"
    for q in quotes_close:
        fea += f"  sub @blue {q}' lookup toBlueClose;\n"
    fea += "} defined;\n"
    fea += ("feature calt { lookup protect; lookup clauses; lookup numcheck; "
            "lookup modals; lookup defined; } calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path

SAMPLES = ["1.1 „Supplier“ shall deliver five (6) copies.",
           "2.3.4 „Base Font“ will run pět (5) let.",
           '3.2 The "Client" will pay ten (9) faktur.',
           "4.1 Platnost tři (3) roky, jeden (2) dodatek.",
           "5.1 Lieferung fünf (6) Stück, drei (3) Jahre.",
           "6.1 Entrega cinco (5) copias, diez (9) días.",
           "7.1 Livraison quatre (4) exemplaires, sept (7) jours."]
VIDEO = ["1.1 „Supplier“ shall pay", "five (6), will sign."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Legal")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Legal.ttf"))
    ap.add_argument("--family", default="SmartOT Legal")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
