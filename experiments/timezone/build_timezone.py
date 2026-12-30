#!/usr/bin/env python3
"""SmartOT Timezone: type a whole-hour time with a zone, the same moment
in three other zones appears above it (calt + COLR). Text untouched.

  14:00 CET  ->  08:00 EST . 05:00 PST . 22:00 JST   (above)
  13:00 UTC  ->  14:00 CET . 08:00 EST . 22:00 JST   (above; GMT = UTC)

Trigger: H:00 or HH:00 (00-23), one space, then CET, UTC or GMT in
capitals, then a boundary (space/punctuation) -- so the annotation
appears once the next character is typed, and "14:00 CETX" or
"114:00 CET" never trigger (protect stage: a letter/digit preceded by
a letter/digit becomes an identical .safe twin, so only a genuine
start-of-token digit/letter stays plain).

Limits: STANDARD TIME ONLY -- daylight saving is ignored (CET is
always UTC+1 here, never CEST; EST/PST likewise never EDT/PDT), so in
summer the shown times can be an hour off. Whole hours only (:00;
14:30 shows nothing), clock times only (no date-shift marker when a
converted time falls on the previous/next day), and only CET/UTC/GMT
can be typed as the source zone -- "08:00 EST" typed in shows nothing.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, letters_of, fea_class

BLUE = (0x00, 0x57, 0xB8, 0xFF)
SCALE = 0.28
# source zone: (utc offset, [(shown zone, its offset), ...])
ZONES = {
    "CET": (1, [("EST", -5), ("PST", -8), ("JST", 9)]),
    "UTC": (0, [("CET", 1), ("EST", -5), ("JST", 9)]),
    "GMT": (0, [("CET", 1), ("EST", -5), ("JST", 9)]),
}


def annotation(hour, zone):
    offset, shown = ZONES[zone]
    return " · ".join(f"{(hour - offset + off) % 24:02d}:00 {name}"
                       for name, off in shown)


def scaled_twin(f, gname):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    # decompose first: a composite glyph (i, colon, periodcentered)
    # drawn through TransformPen keeps unscaled components
    rec = DecomposingRecordingPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(rec)
    rec.replay(TransformPen(pen, (SCALE, 0, 0, SCALE, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * SCALE))
    return name


def build_timezone(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    # quoteright/quotedblright sit in letters_of (via U+02BC/U+02DD);
    # they must stay plain or curly-apostrophe/boundary forms break
    quotes = {glyph_for(f, c) for c in "’”"}
    letters = [g for g in letters_of(f) if g not in quotes]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    # protect twins for every letter/digit
    for g in letters + digits:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])

    layers = {}
    variants = {}   # trigger text -> annotated first-digit glyph
    counter = 0
    for zone in ZONES:
        for hour in range(24):
            for form in sorted({f"{hour}:00 {zone}", f"{hour:02d}:00 {zone}"}):
                note = annotation(hour, zone)
                first = glyph_for(f, form[0])
                name = f"{first}.tz{counter}"
                counter += 1
                trig_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in form)
                note_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * SCALE)
                             for ch in note)
                x = (trig_w - note_w) // 2
                y = int(0.77 * upm)
                comps = [(first, 0, 0)]
                baked = []
                for ch in note:
                    g = glyph_for(f, ch)
                    small = scaled_twin(f, g)
                    comps.append((small, x, y))
                    lname = f"{small}.at{name}_{len(baked)}"
                    composite(f, lname, [(small, x, y)], 0)
                    baked.append((lname, 0))
                    x += int(f["hmtx"][g][0] * SCALE)
                composite(f, name, comps, f["hmtx"][first][0])
                layers[name] = [(first, 0xFFFF)] + baked
                variants[form] = name

    def seq(form):
        """Glyph sequence as it looks after the protect stage: a
        letter/digit preceded by a letter/digit is its .safe twin."""
        out, prev_alnum = [], False
        for ch in form:
            g = glyph_for(f, ch)
            out.append(f"{g}.safe" if prev_alnum and ch.isalnum() else g)
            prev_alnum = ch.isalnum()
        return out

    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"-–/”’"]
    boundary = [b for b in boundary if b]
    fea = fea_class("letters", letters)
    fea += fea_class("safeLetters", [f"{g}.safe" for g in letters])
    fea += fea_class("digits", digits)
    fea += fea_class("safeDigits", [f"{g}.safe" for g in digits])
    fea += fea_class("bnd", boundary)
    fea += "lookup protect {\n" + "".join(
        f"  sub [@letters @safeLetters @digits @safeDigits] {g}' by {g}.safe;\n"
        for g in letters + digits) + "} protect;\n"
    fea += "lookup annotate {\n"
    # longest triggers first (two-digit hours before one-digit)
    for form in sorted(variants, key=len, reverse=True):
        s = seq(form)
        fea += f"  sub {s[0]}' {' '.join(s[1:])} @bnd by {variants[form]};\n"
    fea += "} annotate;\n"
    fea += "feature calt {\n  lookup protect;\n  lookup annotate;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    print(out_path, len(variants), "triggers")
    return out_path


LINES = ["Call at 14:00 CET sharp.",
         "Standup 9:00 CET, deploy 23:00 CET.",
         "Flight lands 13:00 UTC / 0:00 GMT."]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Timezone")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Timezone.ttf"))
    ap.add_argument("--family", default="SmartOT Timezone")
    args = ap.parse_args()
    print(build_timezone(args.base, args.out, args.family))
