#!/usr/bin/env python3
"""SmartOT DateTime: times and dates recognised in-font (calt + COLR).

- Valid time H:MM / HH:MM gets a sun marker (06-18) or moon marker (19-05)
  drawn after the minutes: the last minute digit swaps to a wider twin
  glyph carrying the marker as a COLR layer. Text layer untouched.
- Invalid times (hour > 23 or minute > 59) are flagged red, no marker.
- Dates D.M. and D.M.YYYY are coloured blue.
Weekday computation is impossible in-font (no calendar arithmetic in GSUB),
so no weekday is shown."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import re
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, composite, add_glyph, set_colr, rename

INK = (0x1B, 0x1B, 0x2F, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
SUN = (0xF0, 0x9A, 0x00, 0xFF)
MOON = (0x3D, 0x3D, 0x9E, 0xFF)
PALETTE = [INK, BLUE, RED, SUN, MOON]  # 0..4
MARKER_W = 560


def sun_glyph(f, name, cx, adv):
    """Circle + 8 rays, centred at (cx, 340)."""
    cy, r = 340, 135
    pen = TTGlyphPen(None)
    pts = [(cx + r * math.cos(2 * math.pi * i / 28),
            cy + r * math.sin(2 * math.pi * i / 28)) for i in range(28)]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    for k in range(8):
        a = math.pi * k / 4
        dx, dy = math.cos(a), math.sin(a)
        px, py = -dy * 26, dx * 26  # half ray thickness, perpendicular
        x0, y0 = cx + dx * 175, cy + dy * 175
        x1, y1 = cx + dx * 255, cy + dy * 255
        pen.moveTo((x0 + px, y0 + py)); pen.lineTo((x1 + px, y1 + py))
        pen.lineTo((x1 - px, y1 - py)); pen.lineTo((x0 - px, y0 - py))
        pen.closePath()
    return add_glyph(f, name, pen.glyph(), adv, lsb=int(cx - 255))


def moon_glyph(f, name, cx, adv):
    """Crescent: outer arc minus an offset inner arc, centred near (cx, 340)."""
    cy, r = 340, 190
    pen = TTGlyphPen(None)
    # outer arc from upper tip round the left side to the lower tip
    outer = []
    for i in range(25):
        a = math.radians(55 + (305 - 55) * i / 24)
        outer.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    # inner arc back up: circle shifted right, tips shared with outer
    icx, ir = cx + 95, 158
    inner = []
    for i in range(25):
        # inner boundary sweeping through 180 (leftmost of the inner circle)
        ang = math.radians(235 - 110 * i / 24)
        inner.append((icx + ir * math.cos(ang), cy + ir * math.sin(ang)))
    pts = outer + inner
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), adv, lsb=int(cx - r))


def build_datetime(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    colon, period = glyph_for(f, ":"), glyph_for(f, ".")
    layers = {}

    # twins: red (invalid), blue (date) for digits/colon/period
    for g in digits + [colon, period]:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.bad", [(g, 0, 0)], adv)
        layers[f"{g}.bad"] = [(g, 2)]
        composite(f, f"{g}.date", [(g, 0, 0)], adv)
        layers[f"{g}.date"] = [(g, 1)]
    # sun/moon twins for the last minute digit (marker drawn right of digit;
    # per-digit marker glyph because digit advances are not tabular and
    # COLR v0 layers have no offset)
    for g in digits:
        adv = f["hmtx"][g][0]
        cx = adv + MARKER_W // 2
        sun_glyph(f, f"dt.sun.{g}", cx, adv + MARKER_W)
        moon_glyph(f, f"dt.moon.{g}", cx, adv + MARKER_W)
        composite(f, f"{g}.sun", [(g, 0, 0), (f"dt.sun.{g}", 0, 0)],
                  adv + MARKER_W)
        layers[f"{g}.sun"] = [(g, 0), (f"dt.sun.{g}", 3)]
        composite(f, f"{g}.moon", [(g, 0, 0), (f"dt.moon.{g}", 0, 0)],
                  adv + MARKER_W)
        layers[f"{g}.moon"] = [(g, 0), (f"dt.moon.{g}", 4)]

    fea = ""
    fea += "@digits = [" + " ".join(digits) + "];\n"
    fea += "@minTens = [" + " ".join(digits[:6]) + "];\n"      # 0-5
    fea += "@minBad = [" + " ".join(digits[6:]) + "];\n"       # 6-9
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    fea += "@guard = [" + " ".join(sorted({g for g in guard if g} | {colon, period})) + "];\n"

    def ignores(rule):
        plain = re.sub(r" lookup \w+", "", rule.strip().removeprefix("sub ").removesuffix(";"))
        return (f"  ignore sub @guard {plain};\n"
                f"  ignore sub {plain} @guard;\n")
    fea += "lookup toBad {\n" + "".join(
        f"  sub {g} by {g}.bad;\n" for g in digits + [colon]) + "} toBad;\n"
    fea += "lookup toDate {\n" + "".join(
        f"  sub {g} by {g}.date;\n" for g in digits + [period]) + "} toDate;\n"
    fea += "lookup toSun {\n" + "".join(
        f"  sub {g} by {g}.sun;\n" for g in digits) + "} toSun;\n"
    fea += "lookup toMoon {\n" + "".join(
        f"  sub {g} by {g}.moon;\n" for g in digits) + "} toMoon;\n"

    def bad(seq):
        return " ".join(f"{g}' lookup toBad" for g in seq)

    # 1. invalid times first: hour 24-99, or minute 60-99
    bad_rules = [
        f"  sub {bad([digits[2], '[' + ' '.join(digits[4:]) + ']'])} {colon}' lookup toBad @digits' lookup toBad @digits' lookup toBad;\n",
        f"  sub {'[' + ' '.join(digits[3:]) + ']' }' lookup toBad @digits' lookup toBad {colon}' lookup toBad @digits' lookup toBad @digits' lookup toBad;\n",
        f"  sub @digits' lookup toBad @digits' lookup toBad {colon}' lookup toBad @minBad' lookup toBad @digits' lookup toBad;\n",
        f"  sub @digits' lookup toBad {colon}' lookup toBad @minBad' lookup toBad @digits' lookup toBad;\n",
    ]
    fea += "lookup badTime {\n" + "".join(ignores(r) for r in bad_rules) \
        + "".join(bad_rules) + "} badTime;\n"

    # 2. valid times: sun 06-18, moon 19-05 (single + double digit hours)
    def hour_rules(hours, lookup):
        rules = []
        for h in hours:
            hg = " ".join(digits[int(c)] for c in h)
            rules.append(f"  sub {hg} {colon} @minTens @digits' lookup {lookup};\n")
        return "".join(ignores(r) for r in rules) + "".join(rules)

    # double-digit hours in an earlier pass than single-digit, so 19:30
    # cannot suffix-match as 9:30 (sun) and 10:30 not as 0:30 (moon)
    sun_hh = [f"{h:02d}" for h in range(6, 19)]
    moon_hh = [f"{h:02d}" for h in range(0, 6)] + [str(h) for h in range(19, 24)]
    sun_h = [str(h) for h in range(6, 10)]
    moon_h = [str(h) for h in range(0, 6)]
    fea += ("lookup timeHH {\n" + hour_rules(sun_hh, "toSun")
            + hour_rules(moon_hh, "toMoon") + "} timeHH;\n")
    fea += ("lookup timeH {\n" + hour_rules(sun_h, "toSun")
            + hour_rules(moon_h, "toMoon") + "} timeH;\n")

    # 3. dates: D.M.YYYY first (longest), then D.M. with trailing period
    def date_rules(day, month, year):
        # day 01-31 / month 01-12 (shape only, no per-month day counts)
        if day == 2:
            day_seqs = [["[" + " ".join(digits[:3]) + "]", "@digits"],
                        [digits[3], "[" + " ".join(digits[:2]) + "]"]]
        else:
            day_seqs = [["[" + " ".join(digits[1:]) + "]"]]
        if month == 2:
            mon_seqs = [[digits[0], "[" + " ".join(digits[1:]) + "]"],
                        [digits[1], "[" + " ".join(digits[:3]) + "]"]]
        else:
            mon_seqs = [["[" + " ".join(digits[1:]) + "]"]]
        out = []
        for day_seq in day_seqs:
            for mon_seq in mon_seqs:
                seq = (day_seq + [period] + mon_seq
                       + ([period] + ["@digits"] * 4 if year else [period]))
                out.append("  sub " + " ".join(
                    f"{g}' lookup toDate" for g in seq) + ";\n")
        return out

    for lname, year in (("dateYear", True), ("dateShort", False)):
        rules = [r for day in (2, 1) for month in (2, 1)
                 for r in date_rules(day, month, year)]
        fea += f"lookup {lname} {{\n" + "".join(ignores(r) for r in rules) \
            + "".join(rules) + f"}} {lname};\n"

    fea += ("feature calt {\n"
            "  lookup badTime;\n"
            "  lookup timeHH;\n"
            "  lookup timeH;\n"
            "  lookup dateYear;\n"
            "  lookup dateShort;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["Schůzka 9:30, oběd 12:00,",
           "film 20:45, přílet 23:15, chyba 25:70",
           "29.12.2026 a 1.1.2027, svátek 24.12.",
           "noc 3:15, ráno 6:05, večer 18:30 / 19:30"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT DateTime")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-DateTime.ttf"))
    ap.add_argument("--family", default="SmartOT DateTime")
    args = ap.parse_args()
    print(build_datetime(args.base, args.out, args.family))
