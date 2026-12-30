#!/usr/bin/env python3
"""SmartOT Bounce: a sentence bounces, settles, then bounces again.

Characters ride a bouncing-ball baseline: each bounce spans four
characters (baseline, up, peak, down) and every bounce is lower
than the last — peak heights 155, 132, 110, 88, 66, 47, 30, 15
units (UPM 1000) — until after 32 characters the text has settled
flat on the baseline, where it stays for the rest of the sentence.
A full stop (or ! / ?) drops a fresh ball: the next sentence
bounces high again and decays all over again. "Boing, boing,
lower, lower, still. Again, softer, softer." lands as written.

Mechanism: calt only, text layer untouched. encoded Latin, Greek and Cyrillic letters,
space and . , ! ? ; : each get 33 state twins
(.b0-.b31 for the eight decaying bounces, .bS for settled) with the
y-offset baked in as composite glyphs. One contextual lookup
propagates the position-in-sentence rightwards through glyph
identity: every character advances the bounce by one step, settled
stays settled, and sentence-ending punctuation hands state 0 to
whatever follows. The plain glyph is state 0, at the start of a run
or after an unsupported glyph; .b0 makes a fresh bounce explicit
after a full stop.

Honest limits: only the supported alphabet, spaces and punctuation bounce, so any other
glyph (digits, quotes, emoji) resets the ball to a full-height
bounce, as does a line break in most layout engines — wrapped lines
each start bouncing again; abbreviations and decimals end the
sentence as far as the font knows ("e.g." restarts the bounce
twice); a sentence longer than 32 characters runs flat until its
full stop, however exciting it is.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import composite, glyph_for, load, rename

from smartot_repertoire import cased_letters

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
LETTERS = LOWER + UPPER
PUNCT = '.,!?;:'
CHARSET = LETTERS + ' ' + PUNCT
PEAKS = [155, 132, 110, 88, 66, 47, 30, 15]  # one per bounce
PHASE = [0, 0.72, 1, 0.72]                    # baseline, up, peak, down
STATES = len(PEAKS) * len(PHASE)              # 32, plus settled


def offset(state):
    """Y-offset for a position state; state == STATES is settled."""
    if state >= STATES:
        return 0
    return round(PEAKS[state // len(PHASE)] * PHASE[state % len(PHASE)])


def build_bounce(base_path, out_path, family):
    f = load(base_path)
    LETTERS = cased_letters(f)
    CHARSET = LETTERS + " " + PUNCT
    twins = {}  # (char, state) -> twin name, state STATES = settled
    for ch in CHARSET:
        g = glyph_for(f, ch)
        if not g:
            continue
        adv = f["hmtx"][g][0]
        for state in range(STATES + 1):
            suffix = 'S' if state == STATES else str(state)
            name = f"{g}.b{suffix}"
            composite(f, name, [(g, 0, offset(state))], adv)
            f["hmtx"][name] = f["hmtx"][g]
            twins[(ch, state)] = name

    def cls(name, glyphs):
        glyphs = list(dict.fromkeys(g for g in glyphs if g))
        return f"@{name} = [{' '.join(glyphs)}];\n"

    def twin(ch, state):
        return twins.get((ch, state))

    plain = {c: glyph_for(f, c) for c in CHARSET if glyph_for(f, c)}
    fea = cls("plain", plain.values())
    fea += cls("plainStop", [plain[c] for c in '.!?' if c in plain])
    for state in range(STATES + 1):
        suffix = 'S' if state == STATES else str(state)
        fea += cls(f"s{suffix}", [twin(c, state) for c in CHARSET])
        fea += cls(f"stop{state}", [twin(c, state) for c in '.!?'])
    for state in range(STATES + 1):
        suffix = 'S' if state == STATES else str(state)
        fea += f"lookup toB{suffix} {{\n"
        for ch in CHARSET:
            if twin(ch, state):
                fea += f"  sub {plain[ch]} by {twin(ch, state)};\n"
        fea += f"}} toB{suffix};\n"

    fea += "lookup Bounce useExtension {\n"
    # 1. sentence end drops a fresh ball: what follows is state 0
    fea += "  sub @plainStop @plain' lookup toB0;\n"
    for state in range(STATES + 1):
        fea += f"  sub @stop{state} @plain' lookup toB0;\n  subtable;\n"
    # 2. plain is state 0, so the next character is state 1
    fea += "  sub @plain @plain' lookup toB1;\n"
    # 3. advance one step per character, then stay settled
    for state in range(STATES):
        nxt = 'S' if state + 1 == STATES else str(state + 1)
        fea += f"  sub @s{state} @plain' lookup toB{nxt};\n  subtable;\n"
    fea += "  sub @sS @plain' lookup toBS;\n"
    fea += "} Bounce;\n"
    fea += "feature calt {\n  lookup Bounce;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins))
    return out_path


SAMPLE = "Boing, boing, lower, lower, still. Again, softer, softer."


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Bounce")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Bounce.ttf"))
    ap.add_argument("--family", default="SmartOT Bounce")
    args = ap.parse_args()
    print(build_bounce(args.base, args.out, args.family))
