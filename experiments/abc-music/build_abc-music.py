#!/usr/bin/env python3
"""SmartOT ABCMusic: typed notes render on a treble staff above the text.

Type a space-separated note sequence -- "C D E F G A B c" -- or notes
with octave digits -- "C4 E4 G4 C5" -- and each note letter grows a
five-line staff above it with a filled note head (and stem) at the
right pitch height. Uppercase C-B is octave 4 (middle C up), lowercase
c-b is octave 5, as in ABC notation; a digit 4 or 5 after a letter sets
the octave explicitly. Ledger lines appear below/above the staff.
The text underneath is untouched.

Limits: rhythm is ignored -- every note is a plain filled head, and a
digit after a letter means octave here, not ABC duration. Accidentals
(^, _, =), key signatures, rests, chords, bar lines and octave marks
(' and ,) are not supported; sharps/flats would sit at the natural's
height. A sequence needs at least two space-separated notes (a lone
"C4" also works); ordinary text like "A B" will turn into notes too.
The staff sits above the baseline, so tight line spacing may crowd
the line above.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

STAFF = (0x8A, 0x97, 0xAD, 0xFF)
NOTE = (0x00, 0x57, 0xB8, 0xFF)
BOTTOM = 1050             # y of the bottom staff line (E4)
HALF = 55                 # half the staff-line spacing = one diatonic step
LETTER_STEP = {"C": 0, "D": 1, "E": 2, "F": 3, "G": 4, "A": 5, "B": 6}  # C4 = 0


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def y_of(step):
    return BOTTOM + (step - 2) * HALF


def staff_glyph(f, name, x1):
    pen = TTGlyphPen(None)
    for i in range(5):
        y = BOTTOM + i * 2 * HALF
        pen.moveTo((-25, y - 8)); pen.lineTo((x1, y - 8))
        pen.lineTo((x1, y + 8)); pen.lineTo((-25, y + 8)); pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)


def note_glyph(f, name, cx, step):
    """Filled elliptical head, stem, and any ledger lines, in one path."""
    cy = y_of(step)
    pen = TTGlyphPen(None)
    tilt = math.radians(-18)
    pts = []
    for i in range(24):
        a = 2 * math.pi * i / 24
        ex, ey = 98 * math.cos(a), 64 * math.sin(a)
        pts.append((cx + ex * math.cos(tilt) - ey * math.sin(tilt),
                    cy + ex * math.sin(tilt) + ey * math.cos(tilt)))
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    # stem: up on the right below the middle line (B4, step 6), else down
    if step < 6:
        sx0, sx1, sy0, sy1 = cx + 80, cx + 106, cy, cy + 340
    else:
        sx0, sx1, sy0, sy1 = cx - 106, cx - 80, cy - 340, cy
    pen.moveTo((sx0, sy0)); pen.lineTo((sx1, sy0))
    pen.lineTo((sx1, sy1)); pen.lineTo((sx0, sy1)); pen.closePath()
    # ledger lines: line-steps are even; staff covers 2..10
    for ls in range(-2, 16, 2):
        if 2 <= ls <= 10:
            continue
        if (ls < 2 and step <= ls) or (ls > 10 and step >= ls):
            y = y_of(ls)
            pen.moveTo((cx - 155, y - 8)); pen.lineTo((cx + 155, y - 8))
            pen.lineTo((cx + 155, y + 8)); pen.lineTo((cx - 155, y + 8))
            pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)

def fix_lsbs(f):
    """COLR layer glyphs are positioned by their lsb; it must equal xMin
    or renderers (FreeType) shift the layer left by xMin."""
    for name in list(f.getGlyphOrder()):
        if "." not in name:
            continue
        g = f["glyf"][name]
        g.recalcBounds(f["glyf"])
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def build_abc_music(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    space = glyph_for(f, " ")
    space_adv = f["hmtx"][space][0]

    # note forms: (typed char, step, octave digit or None)
    forms = []
    for ch, step in LETTER_STEP.items():
        forms.append((ch, step, None))
        forms.append((ch.lower(), step + 7, None))
        for octave in (4, 5):
            forms.append((ch, step + 7 * (octave - 4), str(octave)))

    twins = {}                    # (char, step, variant) -> twin name
    all_twins = []

    def twin(ch, step, variant):
        key = (ch, step, variant)
        if key in twins:
            return twins[key]
        g = glyph_for(f, ch)
        adv = f["hmtx"][g][0]
        # staff reach: cover the following space (and octave digit) so
        # consecutive notes share one continuous staff
        reach = {"long": adv + space_adv + 25,
                 "digitlong": adv + 640 + space_adv + 25,
                 "digit": adv + 640,
                 "short": adv + 60}[variant]
        staff = staff_glyph(f, f"{g}.staff{step}{variant}", reach)
        note = note_glyph(f, f"{g}.note{step}{variant}", adv // 2, step)
        name = f"{g}.abc{step}{variant}"
        composite(f, name, [(g, 0, 0), (staff, 0, 0), (note, 0, 0)], adv)
        layers[name] = [(g, 0xFFFF), (staff, 0), (note, 1)]
        twins[key] = name
        all_twins.append(name)
        return name

    note_chars = [c for c in "ABCDEFGabcdefg"]
    note_class = " ".join(glyph_for(f, c) for c in note_chars)
    # build every twin first so the twin class is complete
    for ch, step, digit in forms:
        for variant in (("digitlong", "digit") if digit else ("long", "short")):
            twin(ch, step, variant)
    twin_class = " ".join(sorted(set(all_twins)))

    conts = {}
    for ch in note_chars:
        g = glyph_for(f, ch)
        conts[ch] = f"{g}.cont"
        composite(f, conts[ch], [(g, 0, 0)], f["hmtx"][g][0])
    letters = [glyph_for(f, c) for c in
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    digits = [glyph_for(f, c) for c in "0123456789"]
    fea = f"@notes = [{note_class}];\n@notetwins = [{twin_class}];\n"
    fea += "@letters = [" + " ".join(sorted({g for g in letters if g})) + "];\n"
    fea += "@digits = [" + " ".join(digits) + "];\n"
    fea += "@notecont = [" + " ".join(conts.values()) + "];\n"
    # Protect: accidentals (Eb, F#) and glued letters (xC, CD) stay plain
    # instead of rendering as wrong/extra notes.
    hash_g = glyph_for(f, "#"); b_g = glyph_for(f, "b")
    fea += "feature calt {\n  lookup ABCProtect {\n"
    for ch in note_chars:
        g = glyph_for(f, ch)
        fea += f"    sub {g}' [{hash_g} {b_g}] by {conts[ch]};\n"
        fea += f"    sub {g}' @letters by {conts[ch]};\n"
        fea += f"    sub [@letters @digits @notecont] {g}' by {conts[ch]};\n"
    fea += "  } ABCProtect;\n  lookup ABCDigit {\n"
    for ch, step, digit in forms:
        if not digit:
            continue
        g, dg = glyph_for(f, ch), glyph_for(f, digit)
        fea += f"    ignore sub {g}' {dg} @letters;\n"
        fea += f"    ignore sub @letters {g}' {dg};\n"
    for ch, step, digit in forms:
        if not digit:
            continue
        g, dg = glyph_for(f, ch), glyph_for(f, digit)
        fea += f"    sub {g}' {dg} {space} @notes by {twin(ch, step, 'digitlong')};\n"
        fea += f"    sub {g}' {dg} by {twin(ch, step, 'digit')};\n"
    fea += "  } ABCDigit;\n  lookup ABCSeq {\n"
    for ch, step, digit in forms:
        if digit:
            continue
        g = glyph_for(f, ch)
        # note with a following note: staff reaches across the space
        fea += f"    sub {g}' {space} @notes by {twin(ch, step, 'long')};\n"
        # last note of a sequence (previous note already substituted)
        fea += f"    sub @notetwins {space} {g}' by {twin(ch, step, 'short')};\n"
    fea += "  } ABCSeq;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [STAFF, NOTE])
    fix_component_flags(f)
    fix_lsbs(f)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["C D E F G A B c ", "E E F G G F E D C C D E ",
           "C4 E4 G4 c5 ", "c B A G F E D C "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT ABCMusic")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-ABCMusic.ttf"))
    ap.add_argument("--family", default="SmartOT ABCMusic")
    args = ap.parse_args()
    print(build_abc_music(args.base, args.out, args.family))
