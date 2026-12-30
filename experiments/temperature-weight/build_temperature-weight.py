#!/usr/bin/env python3
"""SmartOT TemperatureWeight: hotter values get heavier and wider.

Temperature values step through four buckets by weight + width,
no colour: freezing (<=0 C) wght 300 condensed x0.88, cool
(1-15 C) wght 400 regular width, warm (16-25 C) wght 600, hot
(26+ C) wght 850 expanded x1.12. The sign, decimal part, degree
sign and unit take the bucket style too. Values may be glued
("21°C") or spaced with one space / NBSP either side of the
degree sign ("21 °C", "21° C"); plain numbers without °C/°F stay
regular. Text layer untouched: calt substitutions only.

°F is converted, not bucketed by its raw number: freezing
<=32 F, cool 33-59 F, warm 60-77 F, hot 78+ F (the Celsius
thresholds converted, rounded to whole degrees), so 72°F is
warm, not hot.

Technique (variable axes): calt cannot change variation coordinates
per glyph -- and this Inter variable font has no width axis anyway
(only opsz/wght) -- so digits/signs/degree/separators/spaces are
duplicated instanced from Inter variable (base/Inter-Variable.ttf,
OFL, from google/fonts) at the four bucket weights / opsz 14,
scaled horizontally x0.88 / x1.0 / x1.0 / x1.12 (advances
included, simulated condensed/expanded), outlines scaled UPM
2048 -> 1000 into the base font as .tfreeze / .tcool / .twarm /
.thot twins, plus .tfreezeEnd etc. for the unit letters (the Noto
Markdown trick). Staging: (1) markCont -- a digit preceded by a
Latin letter or a digit becomes a .cont twin, so only a
value-initial digit stays plain and "abc21°C" cannot fire;
(2) markFrac -- digits after a decimal separator become .frac;
(3) markUnitBlock -- a C/F followed by a letter/digit becomes an
inert .block twin, so "21°Celsius" cannot fire; (4) classify --
the sign or first digit is bucketed by lookahead through the
integer part (grouped digit classes per bucket), optional
decimal part, optional spaces, degree sign and unit, with ignore
guards so the digit after a sign or separator never reclassifies
on its own; (5) propagate -- the bucket spreads rightwards
through the remaining digits, separator, spaces and degree sign in
one pass, and the unit converts to an End twin that does not
propagate further, so a following number or word is never
infected ("21°C 36°C" buckets each value on its own).

Honest limits: horizontal scaling is not a true width axis --
stems thicken/thin sideways with the digits, a simulation that
reads fine at x0.88/x1.12; the bucket is decided by the integer
part only, so 25.9°C is warm and 0.9°C is freezing; integer part
1-3 digits (100+ is always hot, a leading-zero 3-digit value like
007°C does not fire), at most 2 decimal digits, one optional
space/NBSP either side of ° (two spaces or a tab do not fire);
negative values are always freezing, even -1°F; the cool bucket
is wght 400 at regular width, i.e. it looks like ordinary text
by design -- the step shows against its neighbours; a value
glued to a preceding letter does not fire, but a sign may follow
text ("x-5°C" freezes).
Size cost: 247 KB TTF / 89 KB WOFF2, +102 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import add_axis_twins, composite, glyph_for, load, rename

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýžàâäèêëìîïòôöùûüÿñçßæøå'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ'
LETTERS = LOWER + UPPER
DIGITS = "0123456789"
NBSP = "\u00a0"
# bucket: (suffix, wght, xscale)
BUCKETS = [("tfreeze", 300, 0.88), ("tcool", 400, 1.0),
           ("twarm", 600, 1.0), ("thot", 850, 1.12)]


def bucket_c(v):
    return ("tfreeze" if v <= 0 else "tcool" if v <= 15
            else "twarm" if v <= 25 else "thot")


def bucket_f(v):
    # Celsius thresholds converted: 0/15/25 C = 32/59/77 F
    return ("tfreeze" if v <= 32 else "tcool" if v <= 59
            else "twarm" if v <= 77 else "thot")


def cls(name, glyphs):
    glyphs = list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n"


def plain(f, chars):
    return [glyph_for(f, ch) for ch in dict.fromkeys(chars)
            if glyph_for(f, ch)]


def simple_lookup(name, pairs):
    out = f"lookup {name} {{\n"
    out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
    return out + f"}} {name};\n"


def inline(glyphs):
    glyphs = list(dict.fromkeys(glyphs))
    return glyphs[0] if len(glyphs) == 1 else f"[{' '.join(glyphs)}]"


def build_temperature_weight(base_path, out_path, family):
    f = load(base_path)
    twin_chars = DIGITS + "-−+°., " + NBSP
    twins, end_twins = {}, {}
    for suffix, wght, xscale in BUCKETS:
        twins[suffix] = add_axis_twins(
            f, base_path, suffix, wght=wght, chars=twin_chars,
            xscale=xscale, styled_kerning=True, here=HERE)
        end_twins[suffix] = add_axis_twins(
            f, base_path, suffix + "End", wght=wght, chars="CF",
            xscale=xscale, styled_kerning=True, here=HERE)
    digits = [glyph_for(f, d) for d in DIGITS]
    letters = plain(f, LETTERS)
    for g in digits:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.cont", [(g, 0, 0)], adv)
        composite(f, f"{g}.frac", [(g, 0, 0)], adv)
    cont = [f"{g}.cont" for g in digits]
    frac = [f"{g}.frac" for g in digits]
    unit = {ch: glyph_for(f, ch) for ch in "CF"}
    for g in unit.values():
        composite(f, f"{g}.block", [(g, 0, 0)], f["hmtx"][g][0])
    sep = plain(f, ".,")
    spaces = plain(f, " " + NBSP)
    degree = glyph_for(f, "°")
    signs = plain(f, "-−+")
    fea = (cls("letters", letters) + cls("plainDigit", digits)
           + cls("cont", cont) + cls("frac", frac)
           + cls("digitOrCont", digits + cont)
           + cls("letterDigit", letters + digits + cont + frac)
           + cls("sep", sep) + cls("spaces", spaces)
           + cls("unit", list(unit.values()))
           # plain digits included: the first digit after a sign
           # is plain (not .cont) and must take the bucket; within
           # a matched value a bucket glyph is only ever followed
           # by value glyphs, and the unit End twin stops the chain
           + cls("next", digits + cont + frac + sep + spaces
                 + [degree]))
    for suffix, _wght, _x in BUCKETS:
        fea += cls("src_" + suffix, list(twins[suffix].values()))
    bucket_signs = [twins[s][ch] for s, _w, _x in BUCKETS
                    for ch in "-−+" if ch in twins[s]]
    fea += cls("signOrBucketSign", signs + bucket_signs)
    # staging 1-3: continuation / fraction digits, blocked units
    fea += ("lookup markCont {\n"
            + "".join(f"  sub @letters {g}' by {g}.cont;\n"
                      f"  sub @digitOrCont {g}' by {g}.cont;\n"
                      for g in digits)
            + "} markCont;\n")
    fea += ("lookup markFrac {\n"
            + "".join(f"  sub @digitOrCont @sep {g}' by {g}.frac;\n"
                      f"  sub @frac {g}' by {g}.frac;\n"
                      # 2nd+ decimal digits were marked .cont by
                      # markCont (digit after digit); reclaim them
                      f"  sub @frac {g}.cont' by {g}.frac;\n"
                      for g in digits)
            + "} markFrac;\n")
    fea += ("lookup markUnitBlock {\n"
            + "".join(f"  sub {g}' @letterDigit by {g}.block;\n"
                      for g in unit.values())
            + "} markUnitBlock;\n")
    # bucket substitution lookups (classify + propagate share them)
    for suffix, _wght, _x in BUCKETS:
        pairs = []
        for ch, twin in twins[suffix].items():
            pairs.append((glyph_for(f, ch), twin))
            if ch in DIGITS:
                g = glyph_for(f, ch)
                pairs += [(f"{g}.cont", twin), (f"{g}.frac", twin)]
        fea += simple_lookup("to_" + suffix, pairs)
        fea += simple_lookup(
            "to_" + suffix + "End",
            [(unit[ch], end_twins[suffix][ch]) for ch in "CF"])
    # classify: grouped integer-part patterns per unit
    def intpart_patterns(bucket):
        """[(tokens, bucket)] tokens[0] is the value-initial digit."""
        pats = []
        # 1 digit, grouped by bucket
        groups = {}
        for d in range(10):
            groups.setdefault(bucket(d), []).append(digits[d])
        for b, gs in groups.items():
            pats.append(([inline(gs)], b))
        # 2 digits: group tens digits with the same ones-bucket
        # signature; ones token is a .cont class per bucket
        sig_groups = {}
        for t in range(10):
            sig = tuple(bucket(t * 10 + o) for o in range(10))
            sig_groups.setdefault(sig, []).append(t)
        for sig, ts in sig_groups.items():
            ones = {}
            for o in range(10):
                ones.setdefault(sig[o], []).append(cont[o])
            for b, gs in ones.items():
                pats.append(([inline([digits[t] for t in ts]),
                              "@cont" if len(gs) == 10 else inline(gs)], b))
        # 3 digits (first non-zero): always hot when positive
        pats.append(([inline(digits[1:]), "@cont", "@cont"], "thot"))
        return pats

    decimals = [[], ["@sep", "@frac"], ["@sep", "@frac", "@frac"]]

    def tails(unit_glyph):
        return [[degree, unit_glyph],
                ["@spaces", degree, unit_glyph],
                [degree, "@spaces", unit_glyph],
                ["@spaces", degree, "@spaces", unit_glyph]]

    minus = inline(plain(f, "-−"))
    plus = glyph_for(f, "+")
    # negative shapes: any 1-3 digit integer part, always freezing
    neg_shapes = [["@plainDigit"], ["@plainDigit", "@cont"],
                  [inline(digits[1:]), "@cont", "@cont"]]
    fea += "lookup classify {\n"
    fea += "  ignore sub @signOrBucketSign @plainDigit';\n"
    fea += "  ignore sub @sep @plainDigit';\n"
    for unit_ch, bucket in (("C", bucket_c), ("F", bucket_f)):
        for tail in tails(unit[unit_ch]):
            for dec in decimals:
                for shape in neg_shapes:
                    toks = [minus + "' lookup to_tfreeze"] + shape \
                        + dec + tail
                    fea += "  sub " + " ".join(toks) + ";\n"
                for intpart, b in intpart_patterns(bucket):
                    # mark the first glyph (plus sign or first
                    # digit): marking the digit after a plus would
                    # be blocked by the sign ignore guard above
                    for prefix in ([], [plus]):
                        toks = list(prefix) + list(intpart) + dec + tail
                        toks[0] += f"' lookup to_{b}"
                        fea += "  sub " + " ".join(toks) + ";\n"
    fea += "} classify;\n"
    # propagate the bucket rightwards; unit takes an End twin
    fea += "lookup propagate {\n"
    for suffix, _wght, _x in BUCKETS:
        fea += (f"  sub @src_{suffix} @next' lookup to_{suffix};\n"
                f"  sub @src_{suffix} @unit' lookup to_{suffix}End;\n")
    fea += "} propagate;\n"
    fea += ("feature calt {\n"
            "  lookup markCont;\n  lookup markFrac;\n"
            "  lookup markUnitBlock;\n  lookup classify;\n"
            "  lookup propagate;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "-5°C  8°C  21°C  36°C",
    "0°C 15°C 16°C 25°C 26°C",
    "32°F 59°F 72°F 95°F -12 °C",
    "plain 36, 21,5 °C, abc21°C",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT TemperatureWeight")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-TemperatureWeight.ttf"))
    ap.add_argument("--family", default="SmartOT TemperatureWeight")
    args = ap.parse_args()
    print(build_temperature_weight(args.base, args.out, args.family))
