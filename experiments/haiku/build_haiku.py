#!/usr/bin/env python3
"""SmartOT Haiku: English haiku lines counted and judged as you type.

Each recognised English word gets its syllable count in small blue
above it, and the running total is carried invisibly through the
line: a green "5✓" or "7✓" floats above the space where the total
reaches five or seven, a red "8✗" marks the space where it
overshoots, and ending a line with punctuation gives the verdict
above that punctuation -- green tick for 5 or 7, red cross with the
actual total otherwise. A word at the very end of the text shows
its count as soon as it is complete; the verdict still needs the
punctuation (or a trailing space at totals 5, 7 or 8).

How: calt cannot count, so the total lives in glyph identity. A
built-in dictionary of 204 common English words (1-4 syllables,
each also capitalised) is matched with the annotation-engine
pattern: protected inner letters, word-initial twins that
distinguish line-start from mid-line, the count baked above the
first letter. The space or punctuation after a matched word
becomes a carry glyph holding that word's count; a resolve lookup
then adds it to the total state held by the previous space
(backtracking over the word with length classes), producing
space/punctuation state glyphs .t0-.t9 whose baked annotations are
the ticks and verdicts. Punctuation resets the total, as does a
forced line break in most layout engines. Text layer untouched:
calt substitutions only.

Honest limits: only dictionary words count -- an unknown word (or a
typo, a name, an inflected form not in the table) breaks the line:
it and the rest of that line show no count and no verdict, which
is also how you spot the culprit (counting resumes after the next
punctuation); words must be separated by single spaces; mid-line
punctuation is treated as a line end and judged/reset there;
totals cap at "8✗" for anything over seven. English only.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from smartot_helpers import (BLUE, GREEN, RED, add_glyph, composite,
                             glyph_for, load, rename, set_colr)

HERE = os.path.dirname(os.path.abspath(__file__))
# English dictionary: word -> syllable count. Common, mostly
# nature words with unambiguous counts (no fire/hour/poem).
WORDS = {}
for _count, _words in [
    (1, "a an the and or here now dawn dusk night day sun moon star "
        "sky cloud rain snow wind storm mist frost ice sea lake "
        "stream sand stone rock hill field fields woods tree leaf "
        "leaves grass pine oak rose bird birds crow owl deer frog "
        "fish wing song sing at sleep wake wakes dream light dark "
        "bright soft still calm cold warm long small new green blue "
        "grey white black red clear fresh sweet wild on in by from "
        "with through near far down up all heart hand eyes path "
        "road door home time year spring blows too hard"),
    (2, "river water sunlight moonlight morning evening winter "
        "summer autumn shadow silent sleeping falling rising "
        "drifting floating flowing singing waiting watching hidden "
        "golden silver purple yellow meadow forest mountain valley "
        "island ocean window garden flower blossom willow feather "
        "sparrow robin heron rabbit spider cricket thunder rainbow "
        "sunset sunrise twilight midnight starlight snowflake "
        "puddle village cottage lantern candle story music whisper "
        "echo distant ancient gentle lonely quiet empty over after "
        "alone asleep awake slowly softly gently sleepy misty"),
    (3, "butterfly dragonfly waterfall tomorrow yesterday afternoon "
        "silently suddenly beautiful shimmering wandering listening "
        "horizon lavender sunflower honeybee evergreen wilderness "
        "solitude memory melody nightingale"),
    (4, "caterpillar dandelion magnolia wisteria honeysuckle "
        "constellation"),
]:
    for _w in _words.split():
        WORDS.setdefault(_w, _count)

BOUNDARY = " .,!?;:"
PUNCT = ".,!?;:"
SMALL = 0.42
COUNT_Y = 785     # per-word syllable count baseline
VERDICT_Y = 1060  # tick / verdict baseline, above the count row


def cls(name, glyphs):
    glyphs = list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n"


def scaled_twin(f, gname):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (SMALL, 0, 0, SMALL, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * SMALL))
    return name


def build_haiku(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    baked = {}

    def baked_layer(small, x, y):
        key = (small, x, y)
        if key not in baked:
            name = f"{small}.at{x}_{y}"
            if name not in f.getGlyphOrder():
                composite(f, name, [(small, x, y)], 0)
            baked[key] = name
        return baked[key]

    def annotated(name, base_glyph, adv, text, y, colour_idx, centre_w):
        """Glyph = base + small annotation centred over centre_w."""
        widths = [int(f["hmtx"][glyph_for(f, c)][0] * SMALL) for c in text]
        x = (centre_w - sum(widths)) // 2
        comps = [(base_glyph, 0, 0)]
        colr = [(base_glyph, 0xFFFF)]
        for ch, w in zip(text, widths):
            small = scaled_twin(f, glyph_for(f, ch))
            comps.append((small, x, y))
            colr.append((baked_layer(small, x, y), colour_idx))
            x += w
        composite(f, name, comps, adv)
        layers[name] = colr
        return name

    # dictionary variants: as listed + Capitalised for line starts
    variants = []  # (word, count)
    for word, count in sorted(WORDS.items()):
        variants.append((word, count))
        cap = word[0].upper() + word[1:]
        if cap != word:
            variants.append((cap, count))
    letters = sorted({c for word, _ in variants for c in word})
    plain = {c: glyph_for(f, c) for c in letters}
    assert all(plain.values()), [c for c, g in plain.items() if not g]
    for ch in letters:
        adv = f["hmtx"][plain[ch]][0]
        composite(f, f"{plain[ch]}.prot", [(plain[ch], 0, 0)], adv)
        composite(f, f"{plain[ch]}.mid", [(plain[ch], 0, 0)], adv)

    # per-word annotation glyphs on the first letter: .annS (line
    # start) and .annC (continuing a counted line), same picture
    ann = {}
    for i, (word, count) in enumerate(variants):
        first = plain[word[0]]
        word_w = sum(f["hmtx"][plain[c]][0] for c in word)
        for tag in ("annS", "annC"):
            name = f"{first}.{tag}{i}"
            annotated(name, first, f["hmtx"][first][0], str(count),
                      COUNT_Y, 0, word_w)
            ann[(word, tag)] = name

    # space / punctuation state glyphs: carry c1-c4 (invisible),
    # totals t0-t9 (t5/t7 green tick, t8 red overshoot, t9 plain over)
    space = glyph_for(f, " ")
    space_adv = f["hmtx"][space][0]
    for c in range(1, 5):
        composite(f, f"space.c{c}", [(space, 0, 0)], space_adv)
    for t in range(10):
        if t in (5, 7):
            annotated(f"space.t{t}", space, space_adv, f"{t}✓",
                      VERDICT_Y, 1, space_adv)
        elif t == 8:
            annotated(f"space.t{t}", space, space_adv, "8✗",
                      VERDICT_Y, 2, space_adv)
        else:
            composite(f, f"space.t{t}", [(space, 0, 0)], space_adv)
    punct_glyph = {}
    for p in PUNCT:
        g = glyph_for(f, p)
        punct_glyph[p] = g
        adv = f["hmtx"][g][0]
        for c in range(1, 5):
            composite(f, f"{g}.c{c}", [(g, 0, 0)], adv)
        for t in range(1, 9):
            ok = t in (5, 7)
            annotated(f"{g}.t{t}", g, adv, f"{t}{'✓' if ok else '✗'}",
                      VERDICT_Y, 1 if ok else 2, adv)

    # --- feature file ---
    fea = ""
    fea += cls("glue", [plain[c] for c in letters]
               + [f"{plain[c]}.prot" for c in letters])
    fea += cls("prot", [f"{plain[c]}.prot" for c in letters])
    fea += cls("boundary", [space] + [punct_glyph[p] for p in PUNCT])
    fea += cls("stateSpace", [f"space.t{t}" for t in range(10)]
               + [f"space.c{c}" for c in range(1, 5)])
    fea += cls("punctCarry", [f"{punct_glyph[p]}.c{c}" for p in PUNCT
                              for c in range(1, 5)])
    fea += cls("plainPunct", [punct_glyph[p] for p in PUNCT])
    for c in range(1, 5):
        fea += cls(f"annS{c}", [ann[(w, "annS")] for w, n in variants
                                if n == c])
        fea += cls(f"annC{c}", [ann[(w, "annC")] for w, n in variants
                                if n == c])
        fea += cls(f"annAny{c}", [ann[(w, tag)] for w, n in variants
                                  if n == c for tag in ("annS", "annC")])
        fea += cls(f"carry{c}", [f"space.c{c}"]
                   + [f"{punct_glyph[p]}.c{c}" for p in PUNCT])
    # nested lookups: boundary -> carry c; carry -> total t
    for c in range(1, 5):
        fea += f"lookup ToCarry{c} {{\n"
        fea += f"  sub space by space.c{c};\n"
        for p in PUNCT:
            fea += f"  sub {punct_glyph[p]} by {punct_glyph[p]}.c{c};\n"
        fea += f"}} ToCarry{c};\n"
    for t in range(10):
        fea += f"lookup ToT{t} {{\n"
        for c in range(1, 5):
            fea += f"  sub space.c{c} by space.t{t};\n"
            for p in PUNCT:
                # punctuation totals cap at t8 (the "8✗" verdict)
                fea += (f"  sub {punct_glyph[p]}.c{c} by "
                        f"{punct_glyph[p]}.t{max(1, min(t, 8))};\n")
        fea += f"}} ToT{t};\n"
    # match-start / match-continue / assign-carry / reset, one scan
    fea += "lookup Protect {\n" + "".join(
        f"  sub @glue {plain[c]}' by {plain[c]}.prot;\n" for c in letters)
    fea += "} Protect;\n"
    fea += "lookup MarkMid {\n" + "".join(
        f"  sub space {plain[c]}' by {plain[c]}.mid;\n" for c in letters)
    fea += "} MarkMid;\n"
    # nested lookups to swap a matched first letter for its ann twin
    for i, (word, count) in enumerate(variants):
        first = plain[word[0]]
        for tag, src in (("annS", first), ("annC", f"{first}.mid")):
            fea += (f"lookup To{tag}{i} {{\n"
                    f"  sub {src} by {ann[(word, tag)]};\n"
                    f"}} To{tag}{i};\n")
    # guard for end-of-text words: a glued letter/digit (plain,
    # protected or mid twin) means the word is not complete
    guard_chars = ("abcdefghijklmnopqrstuvwxyz"
                   "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
                   "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
                   "äöüßàâçèêëîïôùûÿñøåæœãÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ")
    guard = [glyph_for(f, c) for c in guard_chars]
    guard = [g for g in guard if g]
    guard += [f"{plain[c]}.prot" for c in letters]
    guard += [f"{plain[c]}.mid" for c in letters]
    fea += cls("guard", guard)
    rules = []
    for i, (word, count) in enumerate(variants):
        rest = " ".join(f"{plain[c]}.prot" for c in word[1:])
        rest = (" " + rest) if rest else ""
        rules.append(f"  sub {plain[word[0]]}' lookup ToannS{i}{rest} "
                     f"@boundary;\n")
        rules.append(f"  sub @stateSpace {plain[word[0]]}.mid' "
                     f"lookup ToannC{i}{rest} @boundary;\n")
    # (end-of-text words are handled by length-split lookups below,
    # after Match: an ignore for a short prefix word -- sun in
    # sunlight -- otherwise blocks the long word, because this
    # lookup is large enough for feaLib to split into subtables)
    max_len = max(len(w) for w, _ in variants)
    for c in range(1, 5):
        for length in range(1, max_len + 1):
            prots = " @prot" * (length - 1)
            rules.append(f"  sub @annAny{c}{prots} @boundary' "
                         f"lookup ToCarry{c};\n")
    rules.append("  sub @punctCarry space' by space.t0;\n")
    # recovery: punctuation after an unknown word also resets, so the
    # next line/sentence counts again
    rules.append("  sub @plainPunct space' by space.t0;\n")
    fea += "lookup Match {\n" + "".join(rules) + "} Match;\n"
    # word complete at end of text: show its count (no verdict yet).
    # One lookup per word length, longest first, so sunlight is
    # claimed before sun's ignore can block it (ignore rules are
    # lookup-local).
    eot_names = []
    for length in range(max_len, 0, -1):
        eot = []
        for i, (word, count) in enumerate(variants):
            if len(word) != length:
                continue
            rest = " ".join(f"{plain[c]}.prot" for c in word[1:])
            rest = (" " + rest) if rest else ""
            eot.append(f"  ignore sub {plain[word[0]]}'{rest} "
                       f"@guard;\n")
            eot.append(f"  sub {plain[word[0]]}' "
                       f"lookup ToannS{i}{rest};\n")
            eot.append(f"  ignore sub @stateSpace "
                       f"{plain[word[0]]}.mid'{rest} @guard;\n")
            eot.append(f"  sub @stateSpace {plain[word[0]]}.mid' "
                       f"lookup ToannC{i}{rest};\n")
        if eot:
            name = f"EOT{length}"
            eot_names.append(name)
            fea += f"lookup {name} {{\n" + "".join(eot) + f"}} {name};\n"
    # resolve carries into running totals, left to right
    rules = []
    for t in range(10):
        for c in range(1, 5):
            total = 9 if t >= 8 else min(t + c, 8)
            for length in range(1, max_len + 1):
                prots = " @prot" * (length - 1)
                rules.append(
                    f"  sub space.t{t} @annC{c}{prots} @carry{c}' "
                    f"lookup ToT{total};\n")
    for c in range(1, 5):
        for length in range(1, max_len + 1):
            prots = " @prot" * (length - 1)
            rules.append(f"  sub @annS{c}{prots} @carry{c}' "
                         f"lookup ToT{c};\n")
    fea += "lookup Resolve {\n" + "".join(rules) + "} Resolve;\n"
    fea += ("feature calt {\n  lookup Protect;\n  lookup MarkMid;\n"
            "  lookup Match;\n"
            + "".join(f"  lookup {n};\n" for n in eot_names)
            + "  lookup Resolve;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE, GREEN, RED])
    rename(f, family)
    f.save(out_path)
    print(out_path, "words:", len(WORDS), "variants:", len(variants),
          "glyphs:", len(f.getGlyphOrder()))
    return out_path


SAMPLE = ("mist on the river,\nsunlight wakes the sleeping fields,\n"
          "small birds sing at dawn.\nwind blows too hard.")
LINES = SAMPLE.split("\n")


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Haiku")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Haiku.ttf"))
    ap.add_argument("--family", default="SmartOT Haiku")
    args = ap.parse_args()
    print(build_haiku(args.base, args.out, args.family))
