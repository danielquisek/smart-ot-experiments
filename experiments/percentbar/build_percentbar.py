#!/usr/bin/env python3
"""SmartOT PercentBar: integer percents get a progress bar underneath.

Type 5%, 25%, 50%, 87%, 100% (Czech spaced 25 % / 25<NBSP>% too) and a
segmented track appears under the whole token, filled left-to-right in
proportion to the value. Fill length is the exact value (segment ends are
computed from the real advances of the digits typed, so 11% and 88% both
fill 11/88% of their own token width); colour is bucketed by tens
(nearest ten) on a green -> orange -> red ramp. Over 100% the bar is full,
taller, red, and the % carries a small overflow tick above the bar.

How: staged calt lookups. (0) digits after a decimal comma/point are
marked .cont so 12,5% does not half-match as 5%. (1) exact 100% / 100 %.
(2) overflow: 3-6 digit numbers >100 (first digit non-zero) + %.
(3) 1- and 2-digit values, enumerated per value so each position's twin
knows the value; the first digit's twin encodes the value and drives the
next position via backtrack, left to right. Each twin is the original
glyph plus COLR layers: a pale track segment under the glyph and a
coloured fill segment whose width is that glyph's share of the fill.
Text layer untouched: copy/paste keeps "25 %".

Limits: integers only (12,5% gets no bar, by design above); no leading
zeros (025% bars only the 25% part); 7+ digit percents bar only the last
6 digits as overflow; a negative percent gets no bar (digits after a
hyphen or minus are marked .cont, so -25% and \u221225% stay plain).
The bar appears once the % is typed.
"""
import os

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, rect_glyph, set_colr, rename

HERE = os.path.dirname(_os.path.abspath(__file__))
TRACK = (0xD8, 0xDE, 0xE8, 0xFF)
OVERFLOW_RED = (0xD9, 0x2B, 0x2B, 0xFF)
BAR_Y0, BAR_Y1 = -162, -96          # normal bar, below baseline
OV_Y0, OV_Y1 = -192, -80             # overflow bar: taller
INSET = 8                            # segment inset each side


def ramp(bucket):
    """bucket 0..100 step 10: green -> orange (60) -> red (100)."""
    green, orange, red = (14, 122, 61), (232, 126, 0), (217, 43, 43)
    if bucket <= 60:
        a, b, t = green, orange, bucket / 60
    else:
        a, b, t = orange, red, (bucket - 60) / 40
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (0xFF,)


PALETTE = [ramp(b) for b in range(0, 101, 10)] + [TRACK, OVERFLOW_RED]
TRACK_IDX, OV_IDX = 11, 12


def build_percentbar(base_path, out_path, family):
    f = load(base_path)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    percent = glyph_for(f, "%")
    spaces = [glyph_for(f, " "), glyph_for(f, "\u00a0")]
    adv = {g: f["hmtx"][g][0] for g in digits + [percent] + spaces}
    layers = {}
    rects = {}

    def rect(name, x0, y0, x1, y1):
        if name not in rects:
            rect_glyph(f, name, x0, y0, x1, y1, 0)
            rects[name] = True
        return name

    def twin(glyph, name, fill_frac, colour_idx, overflow=False):
        """Original glyph + track segment + fill segment (COLR layers)."""
        if name in layers:
            return name
        a = adv[glyph]
        composite(f, name, [(glyph, 0, 0)], a)
        y0, y1 = (OV_Y0, OV_Y1) if overflow else (BAR_Y0, BAR_Y1)
        track = rect(f"bar.track.{glyph}.{'ov' if overflow else 'n'}",
                     INSET, y0, a - INSET, y1)
        lay = [(glyph, 0xFFFF), (track, TRACK_IDX)]
        if fill_frac > 0:
            w = max(28, round((a - 2 * INSET) * fill_frac))
            fill = rect(f"bar.fill.{glyph}.{'ov' if overflow else 'n'}.{w}",
                        INSET, y0, INSET + w, y1)
            lay.append((fill, colour_idx))
        if overflow and glyph == percent:
            tick = rect("bar.ovtick", a - 78, -62, a - 22, -30)
            lay.append((tick, OV_IDX))
        layers[name] = lay
        return name

    def token_twins(glyphs, value, tag):
        """Twin names for a token; fill = value% of total advance, L-to-R."""
        total = sum(adv[g] for g in glyphs)
        bucket = min(100, ((value + 5) // 10) * 10)
        names, cum = [], 0
        for i, g in enumerate(glyphs):
            frac = max(0.0, min(1.0, (value / 100 * total - cum) / adv[g]))
            names.append(twin(g, f"{g}.pb{tag}p{i}", round(frac, 2),
                              bucket // 10))
            cum += adv[g]
        return names

    fea = ""
    # stage 0: decimal-tail guard, 12,5% / 12.5% must not match as 5%
    cont = {}
    for d in range(10):
        cont[d] = f"{digits[d]}.cont"
        composite(f, cont[d], [(digits[d], 0, 0)], adv[digits[d]])
    seps = [glyph_for(f, ","), glyph_for(f, ".")]
    hyphen = glyph_for(f, "-"); uminus = glyph_for(f, "\u2212")
    fea += "lookup pbGuard {\n"
    # leading zero (025% is not 25%) -- but not the middle zero of 100%
    fea += f"  ignore sub @pbD {digits[0]}' @pbD;\n"
    fea += f"  sub {digits[0]}' @pbD by {cont[0]};\n"
    for sep in seps:
        for d in range(10):
            fea += f"  sub @pbD {sep} {digits[d]}' by {cont[d]};\n"
    for sign in (hyphen, uminus):
        if sign:
            for d in range(10):
                fea += f"  sub {sign} {digits[d]}' by {cont[d]};\n"
    # 7+-digit percents: inert from the 7th digit on
    for d in range(10):
        fea += "  sub " + " ".join(["@pbD"] * 6) + f" {digits[d]}' by {cont[d]};\n"
    for d in range(10):
        fea += f"  sub @pbCont {digits[d]}' by {cont[d]};\n"
    fea += "} pbGuard;\n"
    fea = ("@pbD = [" + " ".join(digits) + "];\n"
           "@pbCont = [" + " ".join(cont[d] for d in range(10)) + "];\n") + fea

    # stage 1: exact 100, unspaced + spaced
    fea += "lookup pb100 {\n"
    for si, sp in enumerate([None] + spaces):
        glyphs = [digits[1], digits[0], digits[0]] + ([sp] if sp else []) + [percent]
        names = token_twins(glyphs, 100, f"100s{si}")
        for i, (g, n) in enumerate(zip(glyphs, names)):
            back = " ".join(names[:i])
            look = " ".join(glyphs[i + 1:])
            fea += f"  sub {back + ' ' if back else ''}{g}' {look} by {n};\n" \
                if look else f"  sub {back} {g}' by {n};\n"
    fea += "} pb100;\n"

    # stage 2: overflow, 3-6 digits, first non-zero (100 already taken)
    ov_digit = {d: twin(digits[d], f"{digits[d]}.pbov", 1.0, OV_IDX, True)
                for d in range(10)}
    ov_space = {sp: twin(sp, f"{sp}.pbov", 1.0, OV_IDX, True) for sp in spaces}
    ov_pct = twin(percent, f"{percent}.pbov", 1.0, OV_IDX, True)
    ov_class = "[" + " ".join(ov_digit[d] for d in range(10)) + "]"
    d_class = "[" + " ".join(digits) + "]"
    nz_class = "[" + " ".join(digits[1:]) + "]"
    fea += "lookup pbOverflow {\n"
    for length in (6, 5, 4, 3):
        for si, sp in enumerate([None] + spaces):
            tail = ([sp] if sp else []) + [percent]
            # position 0
            look = " ".join([d_class] * (length - 1) + tail)
            for d in range(1, 10):
                fea += f"  sub {digits[d]}' {look} by {ov_digit[d]};\n"
            # middle digit positions
            for i in range(1, length):
                look = " ".join([d_class] * (length - 1 - i) + tail)
                for d in range(10):
                    fea += (f"  sub {ov_class} {digits[d]}' {look} "
                            f"by {ov_digit[d]};\n")
            # space / percent positions
            if sp:
                fea += (f"  sub {ov_class} {sp}' {percent} "
                        f"by {ov_space[sp]};\n")
                fea += f"  sub {ov_space[sp]} {percent}' by {ov_pct};\n"
            else:
                fea += f"  sub {ov_class} {percent}' by {ov_pct};\n"
    fea += "} pbOverflow;\n"

    # stage 3: 1- and 2-digit values, enumerated; rule order within the
    # lookup matters: earlier positions first, 2-digit before 1-digit so
    # the ones digit of 25% is not taken as a 5% token.
    rules_by_pos = {0: [], 1: [], 2: [], 3: []}
    for si, sp in enumerate([None] + spaces):
        tail = ([sp] if sp else []) + [percent]
        for v in range(100):                      # two-digit, incl. 00-09
            glyphs = [digits[v // 10], digits[v % 10]] + tail
            names = token_twins(glyphs, v, f"v{v}s{si}")
            for i, (g, n) in enumerate(zip(glyphs, names)):
                back = " ".join(names[:i])
                look = " ".join(glyphs[i + 1:])
                r = f"  sub {back + ' ' if back else ''}{g}'"
                r += f" {look} by {n};\n" if look else f" by {n};\n"
                rules_by_pos[i].append(r)
        for v in range(10):                       # one-digit
            glyphs = [digits[v]] + tail
            names = token_twins(glyphs, v, f"w{v}s{si}")
            for i, (g, n) in enumerate(zip(glyphs, names)):
                back = " ".join(names[:i])
                look = " ".join(glyphs[i + 1:])
                r = f"  sub {back + ' ' if back else ''}{g}'"
                r += f" {look} by {n};\n" if look else f" by {n};\n"
                # one-digit position 0 must come after two-digit pos 1
                rules_by_pos[1 if i == 0 else i + 1].append(r)
    fea += "lookup pbValue {\n"
    for pos in (0, 1, 2, 3):
        fea += "".join(rules_by_pos[pos])
    fea += "} pbValue;\n"
    fea += ("feature calt {\n  lookup pbGuard;\n  lookup pb100;\n"
            "  lookup pbOverflow;\n  lookup pbValue;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


def names(path, text):
    return [g for g, *_ in shape(path, text)[1]]




LINES = [
    "5%   25%   50%   87%   100%   150%",
    "Sleva 25 % a růst 87 %; plno 100 %.",
    "0%  10%  30%  60%  90%  200%",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT PercentBar")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-PercentBar.ttf"))
    ap.add_argument("--family", default="SmartOT PercentBar")
    args = ap.parse_args()
    print(build_percentbar(args.base, args.out, args.family))
