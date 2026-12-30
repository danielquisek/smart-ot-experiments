#!/usr/bin/env python3
"""SmartOT Wave: text rides a sine wave, and exclamations raise it.

Every character sits on a sine baseline: an 8-phase cycle with
y-offsets 0, +62, +88, +62, 0, -62, -88, -62 units (amplitude 88,
UPM 1000), advancing one phase per character. The phase is
continuous across spaces, digits and punctuation, so a whole
sentence undulates as one wave instead of restarting at every word.
An exclamation mark raises the amplitude to x1.8 (offsets up to
+-158) for the rest of the sentence; the next full stop or question
mark calms it back down. "Calm sea. Suddenly huge! Ride it home.
Calm again." does exactly what it says.

Mechanism: calt only, text layer untouched. encoded Latin, Greek and Cyrillic letters,
digits, space and common punctuation get phase
twins with the y-offset baked in as composite glyphs: .w0-.w7 for
the calm wave (the plain glyph is also phase 0, at the start of a
run or after an unsupported glyph; .w0 makes calm phase 0 explicit
after a loud sentence ends) and .L0-.L7 for the loud wave after
a "!". One contextual lookup propagates (amplitude,
phase) rightwards: "!" twins switch the next character to the loud
set, loud "." and "?" twins switch back, everything else advances
the phase by one, wrapping 7 -> 0.

Honest limits: only the supported alphabet, digits and punctuation ride the wave, so any
other glyph (emoji, a tab) resets phase and amplitude to calm
phase 0; the wave also restarts at line breaks and shaping-run
boundaries, so wrapped lines do not continue each other's phase;
amplitude is a two-step switch, not proportional to the number of
exclamation marks ("!!!" is no higher than "!"); a closing quote
after a loud full stop calms the wave before the quote, because
the full stop hands back to the calm set.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import composite, glyph_for, load, rename

from smartot_repertoire import cased_letters

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
DIGITS = '0123456789'
PUNCT = '.,!?;:\'’‘“”"()-—–/'
CHARSET = LETTERS + DIGITS + ' ' + PUNCT
PHASES = 8
CALM = [0, 62, 88, 62, 0, -62, -88, -62]          # 88 * sin(2*pi*k/8)
LOUD = [round(1.8 * y) for y in CALM]              # amplitude x1.8


def build_wave(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f)
    CHARSET = LETTERS + DIGITS + " " + PUNCT
    twins = {}  # (char, kind, phase) -> twin name; kind w=calm, L=loud
    for ch in CHARSET:
        g = glyph_for(f, ch)
        if not g:
            continue
        adv = f["hmtx"][g][0]
        for phase in range(PHASES):
            name = f"{g}.w{phase}"
            composite(f, name, [(g, 0, CALM[phase])], adv)
            f["hmtx"][name] = f["hmtx"][g]
            twins[(ch, 'w', phase)] = name
        for phase in range(PHASES):
            name = f"{g}.L{phase}"
            composite(f, name, [(g, 0, LOUD[phase])], adv)
            f["hmtx"][name] = f["hmtx"][g]
            twins[(ch, 'L', phase)] = name

    def cls(name, glyphs):
        glyphs = list(dict.fromkeys(g for g in glyphs if g))
        return f"@{name} = [{' '.join(glyphs)}];\n"

    def twin(ch, kind, phase):
        return twins.get((ch, kind, phase))

    fea = cls("plain", [glyph_for(f, c) for c in CHARSET])
    for phase in range(PHASES):
        fea += cls(f"w{phase}",
                   [twin(c, 'w', phase) for c in CHARSET])
    for phase in range(PHASES):
        fea += cls(f"L{phase}",
                   [twin(c, 'L', phase) for c in CHARSET])
    for phase in range(PHASES):
        fea += f"lookup toW{phase} {{\n"
        for ch in CHARSET:
            if twin(ch, 'w', phase):
                fea += f"  sub {glyph_for(f, ch)} by {twin(ch, 'w', phase)};\n"
        fea += f"}} toW{phase};\n"
    for phase in range(PHASES):
        fea += f"lookup toL{phase} {{\n"
        for ch in CHARSET:
            if twin(ch, 'L', phase):
                fea += f"  sub {glyph_for(f, ch)} by {twin(ch, 'L', phase)};\n"
        fea += f"}} toL{phase};\n"

    bang = glyph_for(f, '!')
    fea += "lookup Wave {\n"
    # 1. "!" raises the amplitude for what follows (any current state)
    fea += f"  sub {bang} @plain' lookup toL1;\n"
    for phase in range(PHASES):
        nxt = (phase + 1) % PHASES
        fea += (f"  sub {twin('!', 'w', phase)} @plain' "
                f"lookup toL{nxt};\n")
    for phase in range(PHASES):
        nxt = (phase + 1) % PHASES
        fea += (f"  sub {twin('!', 'L', phase)} @plain' "
                f"lookup toL{nxt};\n")
    # 2. loud "." / "?" calm the wave back down (.w0 = calm phase 0,
    # explicit so the loud propagation below cannot re-fire)
    for ch in '.?':
        for phase in range(PHASES):
            nxt = (phase + 1) % PHASES
            fea += (f"  sub {twin(ch, 'L', phase)} @plain' "
                    f"lookup toW{nxt};\n")
    # 3. loud propagation: advance phase, stay loud
    for phase in range(PHASES):
        nxt = (phase + 1) % PHASES
        fea += f"  sub @L{phase} @plain' lookup toL{nxt};\n"
    # 4. calm propagation: plain is phase 0, wrap 7 -> plain
    fea += "  sub @plain @plain' lookup toW1;\n"
    fea += "  sub @w0 @plain' lookup toW1;\n"
    for phase in range(1, PHASES - 1):
        fea += f"  sub @w{phase} @plain' lookup toW{phase + 1};\n"
    fea += "} Wave;\n"
    fea += "feature calt {\n  lookup Wave;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Wave")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Wave.ttf"))
    ap.add_argument("--family", default="SmartOT Wave")
    args = ap.parse_args()
    print(build_wave(args.base, args.out, args.family))
