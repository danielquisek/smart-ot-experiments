#!/usr/bin/env python3
"""SmartOT PricePerUnit: a pack quantity and price show the unit price
above, e.g. "500 g 89 Kč" -> 178 Kč/kg, "750 ml 59 Kč" -> 78,7 Kč/l,
"500 g 4 €" -> 8 €/kg. Cross-token arithmetic from an enumerated
table (a font cannot divide), calt only, text untouched.

Table (17 quantities x 60 prices = 1020 patterns):
  mass -> per kg: 100/200/250/300/400/500/750 g, 1/1,5/2 kg;
  volume -> per l: 250/330/500/750 ml, 1/1,5/2 l.
  Kč prices: 9, 15, 19, 25, 29, 35, 39, 45, 49, 55, 59, 65, 69, 75,
    79, 85, 89, 95, 99, 109, 119, 129, 139, 149, 159, 169, 179, 189,
    199, 219, 239, 249, 279, 299, 349, 399, 449, 499.
  € prices: whole euros 1-20, 25, 30.
  Unit price rounded to 0,1 (Czech decimal comma, trailing ,0 dropped).
Limits: exact form only -- quantity first, single spaces, decimal
comma ("500 g 89 Kč"); glued forms ("500g 89Kč"), haléře/cents
("89,90 Kč"), decimal points ("1.5 kg"), other quantities, prices or
currencies, and price-first order show nothing. The annotation
appears once a boundary (space/punctuation) follows the currency, so
a combo at the very end of a text run shows nothing yet.
"""
# --- above-word annotation engine (pattern table + calt, text untouched) ---
# Adapted from experiments/pace/build_pace.py (itself from prefix):
# Stage 1 (Protect): a letter/digit preceded by a letter/digit/./,/:/ is
# swapped for an identical .prot twin, so only the first character of a
# word/number stays plain. A pattern therefore cannot start inside a
# longer word or number (1500 g is not 500 g, 188 Kč is not 88 Kč),
# while a source at start-of-text or after a space/bracket keeps its
# plain first character.
# Stage 2..n (Annotate<len>): one lookup per source length, longest
# first. A pattern only fires when a boundary glyph (space/
# punctuation) follows, so the annotation pops in once the following
# space/punctuation is typed and a longer word/number never matches
# a shorter table entry.
# No Claim stage (pace has one): no pattern can re-fire inside a
# matched span, because the only plain digit inside is the price's
# first, and what follows it is space + currency, never a unit;
# the full-table shaping check confirms every pattern fires once.
# The annotation is drawn as scaled glyph composites baked over the
# first glyph, centred over the whole source; COLR paints it, the
# composite is the mono fallback.
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fractions import Fraction

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

SMALL = 0.42     # annotation scale
ANN_Y = 765      # annotation baseline (UPM 1000)
BOUNDARY = " .,!?;:)]}%\u201d\u2019-"

def scaled_twin(f, gname):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (SMALL, 0, 0, SMALL, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * SMALL))
    return name

def pattern_glyphs(f, source):
    """Glyph sequence a source string has after the Protect stage."""
    out = []
    for i, ch in enumerate(source):
        g = glyph_for(f, ch)
        if (ch.isalnum() and i > 0
                and (source[i-1].isalnum() or source[i-1] in ".,/:")):
            g = g + ".prot"
        out.append(g)
    return out

def build_font(base_path, out_path, family, patterns, palette):
    """patterns: list of (source, annotation_text, annotation_colour_idx)."""
    f = load(base_path)
    layers = {}
    # dedupe, keep first; sort longest source first
    seen = {}
    for src, spec, ann_idx in patterns:
        seen.setdefault(src, (spec, ann_idx))
    items = sorted(seen.items(), key=lambda kv: -len(kv[0]))
    # protected twins for every alphanumeric character used in a source
    prot_chars = sorted({c for src, _ in items for c in src if c.isalnum()})
    for ch in prot_chars:
        g = glyph_for(f, ch)
        composite(f, g + ".prot", [(g, 0, 0)], f["hmtx"][g][0])
    baked = {}
    variants = {}   # source -> (variant_name, glyph_seq)
    for i, (src, (spec, ann_idx)) in enumerate(items):
        first = glyph_for(f, src[0])
        name = f"{first}.ann{i}"
        seq = pattern_glyphs(f, src)
        comps = [(first, 0, 0)]
        colr = [(first, 0xFFFF)]
        word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in src)
        widths = [int(f["hmtx"][glyph_for(f, ch)][0] * SMALL) for ch in spec]
        x = (word_w - sum(widths)) // 2
        for ch, w in zip(spec, widths):
            small = scaled_twin(f, glyph_for(f, ch))
            comps.append((small, x, ANN_Y))
            key = (small, x)
            if key not in baked:
                lname = f"{small}.at{str(x).replace('-', 'm')}_{ANN_Y}"
                if lname not in f.getGlyphOrder():
                    composite(f, lname, [(small, x, ANN_Y)], 0)
                baked[key] = lname
            colr.append((baked[key], ann_idx))
            x += w
        composite(f, name, comps, f["hmtx"][first][0])
        layers[name] = colr
        variants[src] = (name, seq)
    # --- feature file ---
    import unicodedata
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    glue = digits + letters + [glyph_for(f, c) + ".prot"
                               for c in prot_chars] + \
        [glyph_for(f, c) for c in ".,/:"]
    glue = [g for g in glue if g]
    fea = "@glue = [" + " ".join(glue) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    bclass = "[" + " ".join(b for b in boundary if b) + "]"
    fea += "feature calt {\n  lookup Protect {\n"
    for ch in prot_chars:
        g = glyph_for(f, ch)
        fea += f"    sub @glue {g}' by {g}.prot;\n"
    fea += "  } Protect;\n"
    by_len = {}
    for src, _ in items:
        by_len.setdefault(len(src), []).append(src)
    for length in sorted(by_len, reverse=True):
        fea += f"  lookup Annotate{length} {{\n"
        for src in by_len[length]:
            name, seq = variants[src]
            rest = " ".join(seq[1:])
            fea += f"    sub {seq[0]}' {rest} {bclass} by {name};\n"
        fea += f"  }} Annotate{length};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, palette)
    rename(f, family)
    f.save(out_path)
    print(out_path, "patterns:", len(items))
    return out_path


GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
PALETTE = [GREEN]

# (label, amount in kg or l, per-unit label)
QUANTITIES = (
    [(f"{g} g", Fraction(g, 1000), "kg")
     for g in (100, 200, 250, 300, 400, 500, 750)]
    + [("1 kg", Fraction(1), "kg"), ("1,5 kg", Fraction(3, 2), "kg"),
       ("2 kg", Fraction(2), "kg")]
    + [(f"{ml} ml", Fraction(ml, 1000), "l")
       for ml in (250, 330, 500, 750)]
    + [("1 l", Fraction(1), "l"), ("1,5 l", Fraction(3, 2), "l"),
       ("2 l", Fraction(2), "l")]
)
PRICES = (
    [("Kč", p) for p in (9, 15, 19, 25, 29, 35, 39, 45, 49, 55, 59, 65,
                          69, 75, 79, 85, 89, 95, 99, 109, 119, 129, 139,
                          149, 159, 169, 179, 189, 199, 219, 239, 249,
                          279, 299, 349, 399, 449, 499)]
    + [("€", p) for p in list(range(1, 21)) + [25, 30]]
)


def fmt_unit_price(value):
    """Fraction -> Czech decimal, rounded half-up to 0,1, ,0 dropped."""
    tenths = int(value * 10 + Fraction(1, 2))  # value is positive
    whole, tenth = divmod(tenths, 10)
    return f"{whole},{tenth}" if tenth else str(whole)


def patterns():
    out = []
    for label, amount, per in QUANTITIES:
        for cur, price in PRICES:
            unit = fmt_unit_price(Fraction(price) / amount)
            out.append((f"{label} {price} {cur}",
                        f"{unit} {cur}/{per}", 0))
    return out


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT PricePerUnit")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-PricePerUnit.ttf"))
    ap.add_argument("--family", default="SmartOT PricePerUnit")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family, patterns(), PALETTE))
