#!/usr/bin/env python3
"""SmartOT Erosion: the word "time" wears away each time it returns.

Every occurrence of the word time (or sentence-initial Time) -- or
its Czech twin čas (Čas) -- in a text renders one step more eroded
than the last: wght 400 ink ->
320 -> 240 -> 170 -> 110, fading through greys, letters jittering
off the baseline and drifting apart. The fifth and later occurrences
are barely there. The rest of the text is untouched and the text
layer never changes (calt substitutions only), so copying the
paragraph still gives plain "time time time time time".

How: calt cannot count, so the count is carried in glyph identity.
Every scoped glyph (ASCII + Czech letters, digits, space and common
punctuation) is first seeded to an identical .s0 twin, then one
left-to-right lookup propagates the occurrence count through the
text: a .s0 glyph behind a state-k glyph inherits state k, while
t-i-m-e (or T-i-m-e) between boundaries is recognised as the next
occurrence, its letters swapped for erosion-stage twins .e1-.e5
instanced from Inter variable (base/Inter-Variable.ttf, wght axis)
with COLR grey layers, and the count it leaves behind increments.
State twins are plain composites, so the paragraph looks normal
except for the decaying word itself. English and Czech share one
count: "time čas time" erodes stages 1, 2, 3 -- the state machine
does not care which hero word incremented it.

Honest limits: only the hero words are tracked, in exactly the
forms time/Time and čas/Čas -- times, timed, TIME, časy or ČAS
never erode and never count; the word must be bounded by
space/punctuation on both sides
(start and end of text count as boundaries);
characters outside the scoped set (ä, ß, emoji) reset the count to
zero, as does a line break (wrapped or forced) in most layout
engines; the count caps at five, so occurrence six looks like
occurrence five. A glued longer word (times, timed) neither
erodes nor resets the count.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (add_axis_twins, composite, glyph_for, load,
                             rename, set_colr)

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = "abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
SCOPED = LOWER + UPPER + "0123456789" + " .,!?;:()[]{}<>\'\u2019-—–\"„“”«»%/\\|@#£$€¥+*=~^_`§•·"
# characters that may bound the hero word (before and after)
BOUNDARY = " .,!?;:()[]{}<>\'\u2019-—–\"„“”«»/\\|@#•·"
# one shared occurrence count across both languages (see docstring)
HERO = [tuple("time"), tuple("Time"), tuple("čas"), tuple("Čas")]
STAGES = 5
WGHTS = [400, 320, 240, 170, 110]
# COLR palette: fading greys for stages 2-5 (stage 1 stays ink)
PALETTE = [(0x55, 0x55, 0x66, 0xFF), (0x88, 0x88, 0x96, 0xFF),
           (0xB4, 0xB4, 0xBE, 0xFF), (0xD2, 0xD2, 0xDA, 0xFF)]
# per-stage baseline jitter (dy per hero letter) and extra advance
JITTER = {1: (0, 0, 0, 0), 2: (0, -4, 5, -2), 3: (8, -9, 12, -6),
          4: (-12, 10, -16, 8), 5: (18, -22, 26, -14)}
DRIFT = {1: 0, 2: 6, 3: 16, 4: 34, 5: 58}


def cls(name, glyphs):
    glyphs = list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n"


def build_erosion(base_path, out_path, family):
    f = load(base_path)
    scoped = [c for c in dict.fromkeys(SCOPED) if glyph_for(f, c)]
    plain = {c: glyph_for(f, c) for c in scoped}
    adv = {c: f["hmtx"][plain[c]][0] for c in scoped}

    # erosion-stage twins for the hero letters (axis instances + fade)
    hero_chars = sorted({c for word in HERO for c in word})
    axis = {}
    for stage in range(2, STAGES + 1):
        axis[stage] = add_axis_twins(f, base_path, f"ax{stage}",
                                     wght=WGHTS[stage - 1],
                                     chars="".join(hero_chars), here=HERE)
    layers = {}
    ero = {}  # (char, stage, position) -> glyph name
    for word in HERO:
        for pos, ch in enumerate(word):
            for stage in range(1, STAGES + 1):
                name = f"{plain[ch]}.e{stage}p{pos}"
                src = plain[ch] if stage == 1 else axis[stage][ch]
                composite(f, name, [(src, 0, JITTER[stage][pos])],
                          adv[ch] + DRIFT[stage])
                if stage > 1:
                    # COLR layers draw at the origin: bake the jitter
                    # into a positioned wrapper glyph
                    placed = f"{src}.at0_{JITTER[stage][pos]}".replace(
                        "-", "m")
                    if placed not in f.getGlyphOrder():
                        composite(f, placed,
                                  [(src, 0, JITTER[stage][pos])], 0)
                    layers[name] = [(placed, stage - 2)]
                ero[(ch, stage, pos)] = name

    # state twins: every scoped glyph in states 0..5, visually plain
    for ch in scoped:
        for k in range(STAGES + 1):
            composite(f, f"{plain[ch]}.s{k}", [(plain[ch], 0, 0)], adv[ch])
    # hero initials seed to a distinct twin, so the start-of-text rule
    # cannot fire inside a longer word (sometimes): any preceding scoped
    # glyph first inherits it into a plain state twin
    seed = {}
    for word in HERO:
        ch = word[0]
        seed[ch] = f"{plain[ch]}.seed"
        composite(f, seed[ch], [(plain[ch], 0, 0)], adv[ch])

    fea = ""
    fea += cls("scopedS0", [f"{plain[c]}.s0" for c in scoped]
               + list(seed.values()))
    unscoped = [glyph_for(f, c) for c in
                "äöüßàâçèêëîïôùûÿñøåæœãÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ"
                "αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
                "абвгдежзийклмнопрстуфхцчшщъыьэюя"
                "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ0123456789"]
    fea += cls("unscopedLetter", unscoped)
    fea += cls("gluedAfter", [f"{plain[c]}.s0" for c in scoped]
               + list(seed.values()) + [g for g in unscoped if g])
    fea += cls("boundaryS0", [f"{plain[c]}.s0" for c in BOUNDARY
                              if c in plain])
    for k in range(STAGES + 1):
        fea += cls(f"boundary{k}", [f"{plain[c]}.s{k}" for c in BOUNDARY
                                    if c in plain])
        state = [f"{plain[c]}.s{k}" for c in scoped]
        if k >= 1:  # hero letters of stage k leave count k behind them
            state += [ero[(ch, k, pos)] for word in HERO
                      for pos, ch in enumerate(word)]
        fea += cls(f"state{k}", state)
    # nested single-sub lookups: inherit state k / become erosion stage
    for k in range(STAGES + 1):
        fea += f"lookup ToS{k} {{\n" + "".join(
            f"  sub {plain[c]}.s0 by {plain[c]}.s{k};\n"
            for c in scoped if k > 0)
        fea += "".join(f"  sub {seed[ch]} by {plain[ch]}.s{k};\n"
                       for ch in seed)
        fea += f"}} ToS{k};\n"
    for wi, word in enumerate(HERO):
        for pos, ch in enumerate(word):
            for stage in range(1, STAGES + 1):
                fea += f"lookup ToE{stage}p{pos}w{wi} {{\n"
                src = seed[ch] if pos == 0 else f"{plain[ch]}.s0"
                fea += (f"  sub {src} by "
                        f"{ero[(ch, stage, pos)]};\n")
                fea += f"}} ToE{stage}p{pos}w{wi};\n"
    # seed: every scoped glyph starts in state 0
    fea += "lookup Seed {\n" + "".join(
        f"  sub {plain[c]} by {seed.get(c, plain[c] + '.s0')};\n"
        for c in scoped)
    fea += "} Seed;\n"
    # one left-to-right scan: hero recognition first, then inheritance,
    # then the start-of-text hero (no boundary glyph before it)
    rules = []
    for wi, word in enumerate(HERO):
        rest = " ".join(f"{plain[c]}.s0" for c in word[1:])
        for k in range(STAGES + 1):
            stage = min(k + 1, STAGES)
            rules.append(
                f"  sub @boundary{k} {seed[word[0]]}' "
                f"lookup ToE{stage}p0w{wi} {rest} @boundaryS0;\n")
    for wi, word in enumerate(HERO):
        for stage in range(1, STAGES + 1):
            for pos in range(1, len(word)):
                tail = " ".join(f"{plain[c]}.s0" for c in word[pos + 1:])
                tail = (" " + tail) if tail else ""
                rules.append(
                    f"  sub {ero[(word[pos - 1], stage, pos - 1)]} "
                    f"{plain[word[pos]]}.s0' "
                    f"lookup ToE{stage}p{pos}w{wi}{tail} @boundaryS0;\n")
    # hero at end of text: same recognition without a trailing
    # boundary, ignored when a scoped glyph follows (glued word).
    # A glued longer word (times) first inherits the count into its
    # seed letter, so the ignore cannot reset the count.
    for wi, word in enumerate(HERO):
        rest = " ".join(f"{plain[c]}.s0" for c in word[1:])
        for k in range(STAGES + 1):
            rules.append(
                f"  sub @boundary{k} {seed[word[0]]}' "
                f"lookup ToS{k} {rest} @gluedAfter;\n")
    for wi, word in enumerate(HERO):
        rest = " ".join(f"{plain[c]}.s0" for c in word[1:])
        for k in range(STAGES + 1):
            stage = min(k + 1, STAGES)
            rules.append(
                f"  ignore sub @boundary{k} {seed[word[0]]}' "
                f"{rest} @gluedAfter;\n")
            rules.append(
                f"  sub @boundary{k} {seed[word[0]]}' "
                f"lookup ToE{stage}p0w{wi} {rest};\n")
    for wi, word in enumerate(HERO):
        for stage in range(1, STAGES + 1):
            for pos in range(1, len(word)):
                tail = " ".join(f"{plain[c]}.s0" for c in word[pos + 1:])
                tail = (" " + tail) if tail else ""
                rules.append(
                    f"  ignore sub {ero[(word[pos - 1], stage, pos - 1)]} "
                    f"{plain[word[pos]]}.s0'{tail} @gluedAfter;\n")
                rules.append(
                    f"  sub {ero[(word[pos - 1], stage, pos - 1)]} "
                    f"{plain[word[pos]]}.s0' "
                    f"lookup ToE{stage}p{pos}w{wi}{tail};\n")
    for k in range(STAGES + 1):
        rules.append(f"  sub @state{k} @scopedS0' lookup ToS{k};\n")
    for wi, word in enumerate(HERO):
        rest = " ".join(f"{plain[c]}.s0" for c in word[1:])
        # glued to an unscoped letter on the left (ätime) stays plain
        rules.append(
            f"  ignore sub @unscopedLetter {seed[word[0]]}' "
            f"{rest} @boundaryS0;\n")
        rules.append(
            f"  ignore sub @unscopedLetter {seed[word[0]]}' "
            f"{rest};\n")
        rules.append(
            f"  sub {seed[word[0]]}' lookup ToE1p0w{wi} "
            f"{rest} @boundaryS0;\n")
        rules.append(
            f"  sub {seed[word[0]]}' lookup ToS0 {rest} "
            f"@gluedAfter;\n")
        rules.append(
            f"  ignore sub {seed[word[0]]}' {rest} @gluedAfter;\n")
        rules.append(
            f"  sub {seed[word[0]]}' lookup ToE1p0w{wi} {rest};\n")
    fea += "lookup Scan {\n" + "".join(rules) + "} Scan;\n"
    fea += ("feature calt {\n  lookup Seed;\n  lookup Scan;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    for name in list(f.getGlyphOrder()):
        if ".at" in name:
            g = f["glyf"][name]
            g.recalcBounds(f["glyf"])
            adv_g, _ = f["hmtx"][name]
            f["hmtx"][name] = (adv_g, getattr(g, "xMin", 0))
    rename(f, family)
    f.save(out_path)
    print(out_path, "glyphs:", len(f.getGlyphOrder()))
    return out_path


SAMPLE = "Time, time, time, time, time."
LINES = [SAMPLE]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Erosion")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Erosion.ttf"))
    ap.add_argument("--family", default="SmartOT Erosion")
    args = ap.parse_args()
    print(build_erosion(args.base, args.out, args.family))
