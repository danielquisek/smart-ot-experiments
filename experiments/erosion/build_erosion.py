#!/usr/bin/env python3
"""SmartOT Erosion: the word "čas" wears away each time it returns.

Every occurrence of the Czech word čas (or sentence-initial Čas) in a
text renders one step more eroded than the last: wght 400 ink ->
320 -> 240 -> 170 -> 110, fading through greys, letters jittering
off the baseline and drifting apart. The fifth and later occurrences
are barely there. The rest of the text is untouched and the text
layer never changes (calt substitutions only), so copying the
paragraph still gives plain "čas čas čas čas čas".

How: calt cannot count, so the count is carried in glyph identity.
Every scoped glyph (ASCII + Czech letters, digits, space and common
punctuation) is first seeded to an identical .s0 twin, then one
left-to-right lookup propagates the occurrence count through the
text: a .s0 glyph behind a state-k glyph inherits state k, while
č-a-s (or Č-a-s) between boundaries is recognised as the next
occurrence, its letters swapped for erosion-stage twins .e1-.e5
instanced from Inter variable (base/Inter-Variable.ttf, wght axis)
with COLR grey layers, and the count it leaves behind increments.
State twins are plain composites, so the paragraph looks normal
except for the decaying word itself.

Honest limits: only the one hero word is tracked, in exactly the
forms čas/Čas -- časy, času, ČAS or "time" never erode and never
count; the word must be bounded by space/punctuation (a trailing
space or full stop after the last čas is needed for it to register);
characters outside the scoped set (ä, ß, emoji) reset the count to
zero, as does a line break in most layout engines; the count caps
at five, so occurrence six looks like occurrence five.
Size cost: 250 KB TTF / 83 KB WOFF2 (base 336 KB).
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
SCOPED = LOWER + UPPER + "0123456789" + " .,!?;:()'’-—–\"„“”«»%"
# characters that may bound the hero word (before and after)
BOUNDARY = " .,!?;:()'’-—–\"„“”«»"
HERO = [("č", "a", "s"), ("Č", "a", "s")]
STAGES = 5
WGHTS = [400, 320, 240, 170, 110]
# COLR palette: fading greys for stages 2-5 (stage 1 stays ink)
PALETTE = [(0x55, 0x55, 0x66, 0xFF), (0x88, 0x88, 0x96, 0xFF),
           (0xB4, 0xB4, 0xBE, 0xFF), (0xD2, 0xD2, 0xDA, 0xFF)]
# per-stage baseline jitter (dy per hero letter) and extra advance
JITTER = {1: (0, 0, 0), 2: (0, -4, 5), 3: (8, -9, 12),
          4: (-12, 10, -16), 5: (18, -22, 26)}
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
                    layers[name] = [(src, stage - 2)]
                ero[(ch, stage, pos)] = name

    # state twins: every scoped glyph in states 0..5, visually plain
    for ch in scoped:
        for k in range(STAGES + 1):
            composite(f, f"{plain[ch]}.s{k}", [(plain[ch], 0, 0)], adv[ch])
    # hero initials seed to a distinct twin, so the start-of-text rule
    # cannot fire inside a longer word (nečas): any preceding scoped
    # glyph first inherits it into a plain state twin
    seed = {}
    for word in HERO:
        ch = word[0]
        seed[ch] = f"{plain[ch]}.seed"
        composite(f, seed[ch], [(plain[ch], 0, 0)], adv[ch])

    fea = ""
    fea += cls("scopedS0", [f"{plain[c]}.s0" for c in scoped]
               + list(seed.values()))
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
        c0, c1, c2 = word
        for k in range(STAGES + 1):
            stage = min(k + 1, STAGES)
            rules.append(
                f"  sub @boundary{k} {seed[c0]}' "
                f"lookup ToE{stage}p0w{wi} {plain[c1]}.s0 {plain[c2]}.s0 "
                f"@boundaryS0;\n")
    for wi, word in enumerate(HERO):
        c0, c1, c2 = word
        for stage in range(1, STAGES + 1):
            rules.append(
                f"  sub {ero[(c0, stage, 0)]} {plain[c1]}.s0' "
                f"lookup ToE{stage}p1w{wi} {plain[c2]}.s0 @boundaryS0;\n")
            rules.append(
                f"  sub {ero[(c1, stage, 1)]} {plain[c2]}.s0' "
                f"lookup ToE{stage}p2w{wi} @boundaryS0;\n")
    for k in range(STAGES + 1):
        rules.append(f"  sub @state{k} @scopedS0' lookup ToS{k};\n")
    for wi, word in enumerate(HERO):
        c0, c1, c2 = word
        rules.append(
            f"  sub {seed[c0]}' lookup ToE1p0w{wi} "
            f"{plain[c1]}.s0 {plain[c2]}.s0 @boundaryS0;\n")
    fea += "lookup Scan {\n" + "".join(rules) + "} Scan;\n"
    fea += ("feature calt {\n  lookup Seed;\n  lookup Scan;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "glyphs:", len(f.getGlyphOrder()))
    return out_path


SAMPLE = ("Čas plyne, čas se vrací, čas bolí, čas hojí "
          "a čas nakonec všechno odnese.")
LINES = ["Čas plyne, čas se vrací, čas bolí,",
         "čas hojí a čas nakonec všechno odnese."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Erosion")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Erosion.ttf"))
    ap.add_argument("--family", default="SmartOT Erosion")
    args = ap.parse_args()
    print(build_erosion(args.base, args.out, args.family))
