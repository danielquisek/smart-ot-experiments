#!/usr/bin/env python3
"""SmartOT Buoyancy: light letters float, heavy letters sink.

Every letter sits at the height its width earns it: narrow letters
float up (i, j, l by +145 units, t by +107, f by +88, r by +85),
mid-width letters ride the baseline (a, e, s, n within about
20 units of it), and wide letters sink below it (w by -114, m by
-140). Capitals are wider, so they mostly sink too — A by -56, M and W by -150 (the cap) — except I,
which floats like its
lowercase (+133), and L, which sits exactly level. "Little fish float,
warm mammals sink below." does what it says.

Mechanism: calt only, text layer untouched. The offset is a graded
function of the glyph's own advance width, dy = 0.45 * (565 - adv)
clamped to +-150 (UPM 1000), so Czech diacritics inherit their base
letter's buoyancy for free (í floats, ř rises, ň rides level) and
digits join in (1 floats, the rest sink slightly). Each of the 92
letters and digits gets one composite twin (.buoy) with the offset
baked in; one calt lookup swaps them all in.

Honest limits: width is only a proxy for weight, so a wide-but-airy
letter sinks and a narrow-but-inky one floats; punctuation and
spaces stay on the baseline, so a full stop after a sunken word
sits higher than the word; descenders sink further still (a sunken
q or the tail of a floating j), and floating i/j dots ride very
high; unsupported glyphs stay level.
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import composite, glyph_for, load, rename

from smartot_repertoire import cased_letters

LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýž'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ'
CHARSET = LOWER + UPPER + '0123456789'
NEUTRAL_ADV = 565   # advance width that rides the baseline (a, L)
RATE = 0.45         # units of rise per unit narrower than neutral
MAX_DY = 150


def buoyancy(adv):
    """Vertical offset from advance width: narrow floats, wide sinks."""
    return max(-MAX_DY, min(MAX_DY, round(RATE * (NEUTRAL_ADV - adv))))


def build_buoyancy(base_path, out_path, family):
    f = load(base_path)
    CHARSET = cased_letters(f) + "0123456789"
    twins = {}
    for ch in CHARSET:
        g = glyph_for(f, ch)
        if not g:
            continue
        adv = f["hmtx"][g][0]
        name = f"{g}.buoy"
        composite(f, name, [(g, 0, buoyancy(adv))], adv)
        f["hmtx"][name] = f["hmtx"][g]
        twins[ch] = name

    fea = "lookup Buoyancy {\n"
    for ch, name in twins.items():
        fea += f"  sub {glyph_for(f, ch)} by {name};\n"
    fea += "} Buoyancy;\n"
    fea += "feature calt {\n  lookup Buoyancy;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    print(out_path, "twins:", len(twins))
    return out_path


SAMPLE = "Little fish float, warm mammals sink below."


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Buoyancy")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Buoyancy.ttf"))
    ap.add_argument("--family", default="SmartOT Buoyancy")
    args = ap.parse_args()
    print(build_buoyancy(args.base, args.out, args.family))
