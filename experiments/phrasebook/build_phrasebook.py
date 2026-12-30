#!/usr/bin/env python3
"""SmartOT Phrasebook: interlinear EN->CZ sentence gloss (calt + COLR).

Twelve whole English sentences are pattern-matched by calt; when a
sentence is recognised (and a boundary follows it), every word gets
its Czech equivalent in context drawn small and blue above it, like
an interlinear gloss in a language textbook:

    ta   kočka  spí
    the  cat    sleeps

The gloss is word-by-word in sentence context, so articles gloss as
ten/ta/to and "a" as jedna, and a gloss may be two Czech words where
Czech needs them ("play" -> "si hraji" with diacritics). Text is
untouched: copy/paste and search still see the English sentence.

Limits: only the 12 sentences in SENTENCES, exact wording and single
spaces between words; the first word may be capitalised or not, the
rest must match as written (Prague/Czech keep their capital). A
boundary (space/punctuation) must follow the sentence, so a sentence
at the very end of a text run does not gloss until you type past it.
Words outside these sentences never gloss (that is Translate's job).
Long glosses over short words ("am"-style) can touch their neighbours,
and the gloss line needs generous line spacing.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

# (english sentence, [czech gloss per english word])
SENTENCES = [
    ("the cat sleeps", ["ta", "kočka", "spí"]),
    ("the dog runs fast", ["ten", "pes", "běží", "rychle"]),
    ("I love Prague", ["já", "miluji", "Prahu"]),
    ("we drink hot coffee", ["my", "pijeme", "horkou", "kávu"]),
    ("she reads a book", ["ona", "čte", "jednu", "knihu"]),
    ("my friend lives here", ["můj", "přítel", "bydlí", "tady"]),
    ("children play in park", ["děti", "si hrají", "v", "parku"]),
    ("good morning my friend", ["dobré", "ráno", "můj", "příteli"]),
    ("the train arrives tomorrow", ["ten", "vlak", "přijede", "zítra"]),
    ("I speak Czech slowly", ["já", "mluvím", "česky", "pomalu"]),
    ("we learn new words", ["my", "se učíme", "nová", "slova"]),
    ("thank you very much", ["děkuji", "ti", "velmi", "moc"]),
]

BLUE = (0x00, 0x57, 0xB8, 0xFF)
GLOSS_SCALE, GLOSS_Y = 0.40, 865


def scaled_twin(f, gname, scale=GLOSS_SCALE):
    name = f"{gname}.pb{int(scale * 100)}"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name


def gloss_twin(f, layers, word, gloss, tag):
    """First letter of `word`, with `gloss` centred above the whole word."""
    first = glyph_for(f, word[0])
    word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in word)
    gloss_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * GLOSS_SCALE)
                  for ch in gloss if glyph_for(f, ch))
    x = (word_w - gloss_w) // 2
    parts = []
    for ch in gloss:
        g = glyph_for(f, ch)
        if g is None:
            continue
        if ch != " ":
            lname = f"pb.g{tag}.{len(parts)}"
            composite(f, lname, [(scaled_twin(f, g), x, GLOSS_Y)], 0)
            parts.append((lname, 0))
        x += int(f["hmtx"][g][0] * GLOSS_SCALE)
    twin = f"{first}.pb{tag}"
    composite(f, twin, [(first, 0, 0)] + [(p[0], 0, 0) for p in parts],
              f["hmtx"][first][0])
    layers[twin] = [(first, 0xFFFF)] + parts
    return twin


def build(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    space = glyph_for(f, " ")
    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"'"]
    boundary = [b for b in boundary if b]
    bclass = " ".join(boundary)
    letters = [glyph_for(f, c) for c in
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"]
    lclass = " ".join(sorted({g for g in letters if g}))

    fea = ""
    rules = []
    for si, (sentence, glosses) in enumerate(SENTENCES):
        words = sentence.split(" ")
        assert len(words) == len(glosses), sentence
        # first word in both cases ("The cat sleeps." / "the cat sleeps.")
        first_forms = {words[0], words[0][0].upper() + words[0][1:],
                       words[0][0].lower() + words[0][1:]}
        for fi, first_word in enumerate(sorted(first_forms)):
            form_words = [first_word] + words[1:]
            # One rule per word (feaLib allows only one run of marked
            # glyphs per rule): each rule carries the whole sentence as
            # context and swaps that word's first letter for its gloss
            # twin. Context first-letters accept the plain glyph or the
            # already-glossed twin, since earlier rules have fired.
            lookups, twins = [], []
            for wi, (word, gloss) in enumerate(zip(form_words, glosses)):
                tag = f"s{si}f{fi}w{wi}"
                twin = gloss_twin(f, layers, word, gloss, tag)
                fea += (f"lookup pb{tag} {{ sub {glyph_for(f, word[0])} "
                        f"by {twin}; }} pb{tag};\n")
                lookups.append(f"pb{tag}")
                twins.append(twin)
            for wi in range(len(form_words)):
                seq, ignore = [], []
                for wj, word in enumerate(form_words):
                    if wj:
                        seq.append(space)
                        ignore.append(space)
                    first = glyph_for(f, word[0])
                    if wj == wi:
                        seq.append(f"{first}' lookup {lookups[wi]}")
                        ignore.append(f"{first}'")
                    else:
                        seq.append(f"[{first} {twins[wj]}]")
                        ignore.append(f"[{first} {twins[wj]}]")
                    seq.extend(glyph_for(f, ch) for ch in word[1:])
                    ignore.extend(glyph_for(f, ch) for ch in word[1:])
                # never gloss a sentence glued onto a preceding word
                rules.append(f"  ignore sub [{lclass}] {' '.join(ignore)} [{bclass}];\n")
                rules.append(f"  sub {' '.join(seq)} [{bclass}];\n")
    fea += "feature calt {\n" + "".join(rules) + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1300)
    f.save(out_path)
    return out_path


SAMPLES = ["the cat sleeps.", "we drink hot coffee.",
           "good morning my friend."]
VIDEO = ["the cat sleeps ", "I love Prague "]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Phrasebook")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Phrasebook.ttf"))
    ap.add_argument("--family", default="SmartOT Phrasebook")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
