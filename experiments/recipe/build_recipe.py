#!/usr/bin/env python3
"""SmartOT Recipe: US recipe quantities show their metric equivalent
above, e.g. 1 cup -> 240 ml, 2 tbsp -> 30 ml, 4 oz -> 112 g,
350\u00b0F -> 177\u00b0C; a bare fraction shows its double, 1/2 -> \u00d72: 1
(for scaling a recipe up). Pattern table, calt only, text untouched.

Table (enumerated, a font cannot multiply; 1 cup = 240 ml,
1 tbsp = 15 ml, 1 tsp = 5 ml, 1 oz = 28 g, 1 lb = 454 g):
  cup/cups for 1/4, 1/3, 1/2, 2/3, 3/4, 1, 1 1/2, 2, 3, 4;
  tbsp/Tbsp and tsp/Tsp for 1/4, 1/2, 1, 2, 3, 4, 6, 8;
  oz for 1/2 and 1-16; lb/lbs for 1/2, 1, 2, 3, 4, 5, 10;
  oven temperatures 250-500 \u00b0F in 25-degree steps ("350\u00b0F" or
    "350 \u00b0F") -> \u00b0C;
  doubling for bare 1/4, 1/3, 1/2, 2/3, 3/4 and 1 1/2, shown as
    "\u00d72: ..." -- a fraction with a unit shows the conversion instead
    (1/2 cup -> 120 ml, not the double).
Limits: other quantities (5 cups, 1/5 cup, 20 oz), decimals
(0.5 cup), spelled-out units (tablespoon), fluid ounces, gas marks,
temperatures off the 25-degree grid or typed "350F" without the degree
sign, and a quantity at the very end of a text run with no following
space/punctuation show nothing. A bare fraction anywhere (not just in
a recipe) shows its double.
"""
# --- above-word annotation engine (pattern table + calt, text untouched) ---
# Adapted from experiments/prefix/build_prefix.py, extended for word-like
# and multi-word sources:
# Stage 1 (Protect): a letter/digit preceded by a letter/digit/./,/:/ is
# swapped for an identical .prot twin, so only the first character of a
# word/number stays plain. A pattern therefore cannot start inside a
# longer word or number (XA4, 11920x1080), while a source at start-of-text
# or after a space/bracket/minus keeps its plain first character.
# Stage 2..n (Annotate<len> + Claim<len>): one lookup pair per source
# length, longest first. A pattern only fires when a boundary glyph
# (space/punctuation) follows, so the annotation pops in once the
# following space/punctuation is typed and a longer word/number never
# matches a shorter table entry. Claim then swaps the rest of the matched
# span for identical .claimed twins (coloured when the pattern carries a
# base colour), so a shorter pattern cannot re-fire inside it
# (1/2 inside "1 1/2 cup", Letter inside "US Letter").
# The annotation is drawn as scaled glyph composites baked over the first
# glyph, centred over the whole source; COLR paints it, the composite is
# the mono fallback.
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

SMALL = 0.42     # annotation scale
ANN_Y = 765           # annotation baseline (UPM 1000)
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
    """patterns: list of (source, annotation_text_or_None,
    annotation_colour_idx, base_colour_idx_or_None). A base colour paints
    the whole matched source; None leaves it ink."""
    f = load(base_path)
    layers = {}
    # dedupe, keep first; sort longest source first
    seen = {}
    for src, spec, ann_idx, base_idx in patterns:
        seen.setdefault(src, (spec, ann_idx, base_idx))
    items = sorted(seen.items(), key=lambda kv: -len(kv[0]))
    # protected twins for every alphanumeric character used in a source
    prot_chars = sorted({c for src, _ in items for c in src if c.isalnum()})
    for ch in prot_chars:
        g = glyph_for(f, ch)
        composite(f, g + ".prot", [(g, 0, 0)], f["hmtx"][g][0])
    baked = {}
    variants = {}   # source -> (variant_name, glyph_seq, base_idx)
    for i, (src, (spec, ann_idx, base_idx)) in enumerate(items):
        first = glyph_for(f, src[0])
        name = f"{first}.ann{i}"
        seq = pattern_glyphs(f, src)
        comps = [(first, 0, 0)]
        colr = [(first, 0xFFFF if base_idx is None else base_idx)]
        if spec:
            word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in src)
            widths = [int(f["hmtx"][glyph_for(f, ch)][0] * SMALL)
                      for ch in spec]
            x = (word_w - sum(widths)) // 2
            for ch, w in zip(spec, widths):
                small = scaled_twin(f, glyph_for(f, ch))
                comps.append((small, x, ANN_Y))
                key = (small, x)
                if key not in baked:
                    lname = f"{small}.at{x}_{ANN_Y}"
                    if lname not in f.getGlyphOrder():
                        composite(f, lname, [(small, x, ANN_Y)], 0)
                    baked[key] = lname
                colr.append((baked[key], ann_idx))
                x += w
        composite(f, name, comps, f["hmtx"][first][0])
        layers[name] = colr
        variants[src] = (name, seq, base_idx)
    # claimed twins for the rest of each source
    claim_twin = {}
    for src, (name, seq, base_idx) in variants.items():
        for g in seq[1:]:
            tname = f"{g}.c{base_idx}" if base_idx is not None else f"{g}.claimed"
            if tname not in claim_twin:
                base_g = g[:-5] if g.endswith(".prot") else g
                composite(f, tname, [(base_g, 0, 0)], f["hmtx"][base_g][0])
                if base_idx is not None:
                    layers[tname] = [(base_g, base_idx)]
                claim_twin[(g, base_idx)] = tname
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
    for src, (spec, ann_idx, base_idx) in items:
        by_len.setdefault(len(src), []).append(src)
    for length in sorted(by_len, reverse=True):
        fea += f"  lookup Annotate{length} {{\n"
        for src in by_len[length]:
            name, seq, _ = variants[src]
            rest = " ".join(seq[1:])
            fea += f"    sub {seq[0]}' {rest} {bclass} by {name};\n"
        fea += f"  }} Annotate{length};\n"
        fea += f"  lookup Claim{length} {{\n"
        for src in by_len[length]:
            name, seq, base_idx = variants[src]
            done = [name]
            for g in seq[1:]:
                tname = claim_twin[(g, base_idx)]
                fea += f"    sub {' '.join(done)} {g}' by {tname};\n"
                done.append(tname)
        fea += f"  }} Claim{length};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, palette)
    rename(f, family)
    f.save(out_path)
    print(out_path, "patterns:", len(items))
    return out_path


ORANGE = (0xE8, 0x6E, 0x00, 0xFF)

def fmt(value):
    """240 -> '240', 7.5 -> '7.5'."""
    return str(int(value)) if value == int(value) else f"{value:.1f}"

FRACTIONS = [("1/4", 0.25), ("1/3", 1 / 3), ("1/2", 0.5),
             ("2/3", 2 / 3), ("3/4", 0.75)]

def patterns():
    out = []
    # cups -> ml
    for label, v in FRACTIONS + [("1", 1), ("1 1/2", 1.5),
                                 ("2", 2), ("3", 3), ("4", 4)]:
        for unit in ("cup", "cups"):  # both: "1 1/2 cup" and "1 1/2 cups"
            out.append((f"{label} {unit}", f"{fmt(round(v * 240))} ml", 0, None))
    # spoons -> ml
    for unit, ml in (("tbsp", 15), ("tsp", 5)):
        for label, v in [("1/4", 0.25), ("1/2", 0.5), ("1", 1), ("2", 2),
                         ("3", 3), ("4", 4), ("6", 6), ("8", 8)]:
            for form in (unit, unit.capitalize()):
                out.append((f"{label} {form}", f"{fmt(v * ml)} ml", 0, None))
    # ounces / pounds -> g
    for label, v in [("1/2", 0.5)] + [(str(n), n) for n in range(1, 17)]:
        out.append((f"{label} oz", f"{fmt(round(v * 28))} g", 0, None))
    for label, v in [("1/2", 0.5), ("1", 1), ("2", 2), ("3", 3),
                     ("4", 4), ("5", 5), ("10", 10)]:
        for form in ("lb", "lbs"):
            out.append((f"{label} {form}", f"{fmt(round(v * 454))} g", 0, None))
    # oven temperatures
    for fahr in range(250, 501, 25):
        ann = f"{round((fahr - 32) * 5 / 9)}\u00b0C"
        out.append((f"{fahr}\u00b0F", ann, 0, None))
        out.append((f"{fahr} \u00b0F", ann, 0, None))
    # bare-fraction doubling (unit forms above claim their span first)
    for label, doubled in [("1/4", "1/2"), ("1/3", "2/3"), ("1/2", "1"),
                           ("2/3", "1 1/3"), ("3/4", "1 1/2"),
                           ("1 1/2", "3")]:
        out.append((label, f"\u00d72: {doubled}", 0, None))
    return out


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Recipe")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Recipe.ttf"))
    ap.add_argument("--family", default="SmartOT Recipe")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family, patterns(), [ORANGE]))
