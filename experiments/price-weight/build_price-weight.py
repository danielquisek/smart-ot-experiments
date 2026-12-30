#!/usr/bin/env python3
"""SmartOT PriceWeight: prices get heavier as they get bigger.

Currency amounts are styled by size, digits and currency together:
under 100 wght 300 condensed x0.95, 100-999 wght 600, 1000-9999
wght 750 expanded x1.03, 10000 and up wght 900 at opsz 32 expanded
x1.06. Kč, €, $ and £ work before or after the amount, glued or
spaced ("500Kč", "500 Kč", "€500", "€ 500"). Plain numbers without
a currency stay regular. Text layer untouched: calt substitutions
only.

Technique (variable axes): calt cannot change variation coordinates
per glyph, so digits, currency signs and separators are duplicated
instanced from Inter variable (base/Inter-Variable.ttf, OFL, from
google/fonts; axes wght 100-900 and opsz 14-32, no width axis) at
wght 300 / 600 / 750 / 900, outlines scaled UPM 2048 -> 1000 into
the base font as .p300 / .p600 / .p750 / .p900 twins (the Noto
Markdown trick); expansion/condensing is a horizontal outline
scale simulating a width axis. Kč first becomes one ligature glyph
(a composite of K + č, visually identical) so every currency is a
single glyph in the patterns. Matching is generated digit-class
patterns, most specific first: space- or separator-grouped amounts
("2 499 Kč", "1,250 $"), grouped with decimals, decimals by
integer part ("9,99 €" is light, "1 250,50 Kč" is 750), Czech
dash decimals ("500,- Kč", suffix only), then plain digit runs.
Ignore-rule guards block a letter, digit or underscore glued to
either end of the amount.

Honest limits: only Kč/€/$/£ count -- "500 CZK", "500 EUR" and
"500 korun" stay regular, and Kč renders as one glyph, so letter
spacing does not open it up; a leading minus stays regular
("-500 Kč" styles the amount only); leading zeros count as digits
("0500 Kč" reads as four digits); separator-grouped decimals
("1.250,50 €") only style the part after the last separator;
plain amounts cap at 10 digits and grouped at 9, longer runs stay
regular; a space-grouped reading wins over a list reading, so
"12 500 Kč" is one amount of 12500, never 12 and 500; a currency
between two amounts attaches to the first ("500 Kč 300" styles
500 Kč), unless that reading is blocked, when it can attach to
the second. Size cost: 255 KB TTF / 89 KB WOFF2, +89 twin glyphs (net smaller than base: feature tables are rebuilt) (base 336 KB).
"""

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (add_axis_twins, composite, glyph_for, load,
                             rename)

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = 'abcdefghijklmnopqrstuvwxyzáčďéěíňóřšťúůýžàâäèêëìîïòôöùûüÿñçßæøå'
UPPER = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ'
DIGITS = "0123456789"
CHARSET = DIGITS + "Kč€$£.,-" + " \u00a0\u202f"
# (suffix, wght, opsz, xscale)
TIERS = [("p300", 300, 14, 0.95), ("p600", 600, 14, 1.0),
         ("p750", 750, 14, 1.03), ("p900", 900, 32, 1.06)]


def tier_for(int_digits):
    if int_digits <= 2:
        return "p300"
    if int_digits == 3:
        return "p600"
    if int_digits == 4:
        return "p750"
    return "p900"


def shapes():
    """Amount shapes as (tokens, integer_digits, suffix_only).

    Tokens: d digit, s grouping space, . separator, - dash.
    Most specific first, longest integer part first within a group,
    so grouped/decimal readings win over the plain tail of the
    amount ("12 500 Kč" and "500,50 Kč" never style only "500"/"50").
    """
    out = []
    for head in (3, 2, 1):  # grouped with decimals: 1 250,50 / 1 250 000,50
        out.append((["d"] * head + ["s"] + ["d"] * 3 + ["s"] + ["d"] * 3
                    + ["."] + ["d"] * 2, head + 6, False))
        out.append((["d"] * head + ["s"] + ["d"] * 3 + ["."] + ["d"] * 2,
                    head + 3, False))
    for head in (3, 2, 1):  # separator-grouped: 1,250 / 1.250.000
        out.append((["d"] * head + ["."] + ["d"] * 3 + ["."] + ["d"] * 3,
                    head + 6, False))
        out.append((["d"] * head + ["."] + ["d"] * 3, head + 3, False))
    for head in (3, 2, 1):  # space-grouped: 2 499 / 12 500 000
        out.append((["d"] * head + ["s"] + ["d"] * 3 + ["s"] + ["d"] * 3,
                    head + 6, False))
        out.append((["d"] * head + ["s"] + ["d"] * 3, head + 3, False))
    for n in range(9, 0, -1):  # decimals: 9,99 then 9,9
        out.append((["d"] * n + ["."] + ["d"] * 2, n, False))
    for n in range(9, 0, -1):
        out.append((["d"] * n + ["."] + ["d"], n, False))
    for n in range(9, 0, -1):  # Czech dash decimal: 500,- Kč
        out.append((["d"] * n + [".", "-"], n, True))
    for n in range(10, 0, -1):  # plain digit runs
        out.append((["d"] * n, n, False))
    return out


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


def build_price_weight(base_path, out_path, family):
    f = load(base_path)
    twins = {suffix: add_axis_twins(f, base_path, suffix, wght=wght,
                                    opsz=opsz, xscale=xscale,
                                    chars=CHARSET, styled_kerning=True, here=HERE)
             for suffix, wght, opsz, xscale in TIERS}
    # Kč as one glyph (composite, same outlines/advance) so every
    # currency token is a single glyph in the amount patterns
    k_glyph, c_glyph = glyph_for(f, "K"), glyph_for(f, "č")
    k_adv = f["hmtx"][k_glyph][0]
    composite(f, "Kc.cur", [(k_glyph, 0, 0), (c_glyph, k_adv, 0)],
              k_adv + f["hmtx"][c_glyph][0])
    kc_tier = {}
    for suffix, _w, _o, _x in TIERS:
        k_twin, c_twin = twins[suffix]["K"], twins[suffix]["č"]
        adv = f["hmtx"][k_twin][0]
        name = f"Kc.{suffix}"
        composite(f, name, [(k_twin, 0, 0), (c_twin, adv, 0)],
                  adv + f["hmtx"][c_twin][0])
        kc_tier[suffix] = name
    fea = cls("digit", plain(f, DIGITS))
    fea += cls("sep", plain(f, ".,"))
    fea += cls("sp", plain(f, " \u00a0\u202f"))
    fea += cls("cur", ["Kc.cur"] + plain(f, "€$£"))
    # boundary guard: letter/digit/underscore glued to either end of
    # the amount blocks it; twins included so an already-styled
    # neighbour still counts
    alnum = (plain(f, LOWER + UPPER + DIGITS + "_")
             + [g for tw in twins.values() for g in tw.values()]
             + list(kc_tier.values()))
    fea += cls("alnum", alnum)
    for suffix, _w, _o, _x in TIERS:
        pairs = [(glyph_for(f, c), twins[suffix][c]) for c in twins[suffix]]
        pairs.append(("Kc.cur", kc_tier[suffix]))
        fea += simple_lookup("to" + suffix.capitalize(), pairs)
    hyphen = glyph_for(f, "-")
    fea += (f"lookup LigKc {{\n  sub {k_glyph} {c_glyph} by Kc.cur;\n"
            "} LigKc;\n")
    fea += "lookup PriceAmounts {\n"
    for tokens, int_digits, suffix_only in shapes():
        lookup = "to" + tier_for(int_digits).capitalize()

        def render(style):
            # style: "marked" (tier lookup on every glyph), "guard"
            # (first glyph marked, anchoring an ignore rule), "plain"
            parts = []
            for i, tok in enumerate(tokens):
                if tok == "d":
                    base = "@digit"
                elif tok == ".":
                    base = "@sep"
                elif tok == "-":
                    base = hyphen
                elif tok == "s":
                    base = "@sp"
                else:
                    raise ValueError(tok)
                if style == "marked":
                    parts.append(f"{base}' lookup {lookup}")
                elif style == "guard" and i == 0:
                    parts.append(f"{base}'")
                else:
                    parts.append(base)
            return " ".join(parts)

        num, num_guard, num_plain = (render("marked"), render("guard"),
                                     render("plain"))
        # currency after the amount, glued and spaced; the spacing
        # space is marked too (one marked run per rule), so spaces
        # have tier twins like every other amount glyph
        for mid, mid_marked in (("", ""), (" @sp", f" @sp' lookup {lookup}")):
            fea += f"  ignore sub @alnum {num_guard}{mid} @cur;\n"
            fea += f"  ignore sub {num_guard}{mid} @cur @alnum;\n"
            fea += f"  sub {num}{mid_marked} @cur' lookup {lookup};\n"
        if suffix_only:
            continue
        # currency before the amount, glued and spaced
        for mid, mid_marked in (("", ""), (" @sp", f" @sp' lookup {lookup}")):
            fea += f"  ignore sub @alnum @cur'{mid} {num_plain};\n"
            fea += f"  ignore sub @cur'{mid} {num_plain} @alnum;\n"
            fea += f"  sub @cur' lookup {lookup}{mid_marked} {num};\n"
    fea += "} PriceAmounts;\n"
    fea += ("feature calt {\n  lookup LigKc;\n  lookup PriceAmounts;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "50 Kč  500 Kč  5000 Kč  50000 Kč",
    "chléb 45 Kč, boty 2 499 Kč",
    "€9.99  $500  £5000  €50000",
    "plain 500 and 50000 stay regular",
]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT PriceWeight")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-PriceWeight.ttf"))
    ap.add_argument("--family", default="SmartOT PriceWeight")
    args = ap.parse_args()
    print(build_price_weight(args.base, args.out, args.family))
