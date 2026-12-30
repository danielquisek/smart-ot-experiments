#!/usr/bin/env python3
"""SmartOT Prefix: a scaled SI value appears above, e.g.
1500 m -> 1.5 km, 500 ml -> 0.5 l, 3400 W -> 3.4 kW, and bare long
numbers get k/M/G: 12000 -> 12k, 1500000 -> 1.5M. A leading minus at
a boundary (hyphen or U+2212) is included: -1500 m -> -1.5 km,
-12000 -> -12k; after a digit/letter (3-1500 m) it is a range and
the value annotates positive. Pattern table, calt only, text untouched.

Table (enumerated, a font cannot divide):
  units m->km, g->kg, ml->l, mm->m, W->kW with values X00 (-> 0.X),
    X000 (-> X) and XY00 (-> X.Y), written with a space: "1500 m";
    cm->m with X00 (-> X) and XY0 (-> X.Y), e.g. "150 cm" -> 1.5 m.
  bare numbers: X000/XY00/XY000 -> k (3400 -> 3.4k, 12000 -> 12k),
    XY00000 -> X.YM, XY000000 -> XYM, XY0000000 -> XY0M,
    XY00000000 -> X.YG.
Limits: values outside those shapes (1234 m, 15000 m as km, 1500m
without the space, other units) show no unit annotation -- though a
bare-number entry may still fire for the number part (15000 m -> 15k
above the number; typing "1500 " already shows 1.5k, upgraded to
1.5 km once "m " is complete). Annotation appears after a boundary.
"""
# --- above-number annotation engine (pattern table + calt, text untouched) ---
# Stage 1 (ProtectDigits): a digit preceded by a digit/letter/./,/:/ is
# swapped for an identical .prot twin, so only the first digit of a number
# stays plain. Inner digits of a longer number can therefore never start
# a pattern (14200000 does not trigger 4200000), and a number glued to a
# letter does not trigger either. A number at start-of-text or after a
# space/bracket/minus keeps its plain first digit.
# ProtectMinus: a minus (hyphen or U+2212) preceded by a digit/letter/
# ./%/closing bracket/another minus is swapped for an identical .prot
# twin, so in 3-4200000 it reads as a range/subtraction and the number
# annotates positive, exactly as before. A minus at a boundary (start,
# space, opening bracket, =, ...) stays plain and marks the value
# negative (see Negate below).
# Stage 2..n (Annotate<len>): one named lookup per source length, longest
# first (stages must be separate lookups; within one lookup the first
# matching subtable wins per position). A pattern only fires when a
# boundary glyph (space/punctuation) follows, like the translate experiment, so
# the annotation pops in once the following space/punctuation is typed and
# a longer number (0.000420) never matches a shorter table entry.
# Final stage (Negate): a plain minus immediately before an annotated
# first glyph swaps for a twin of itself carrying a small minus ink
# just left of the annotation (which stays centred over the number, so
# the block sits ~90 units right of the whole token's centre). Twins
# are shared by annotation-left position rounded to a 40-unit grid, so
# a few dozen extra glyphs cover every pattern -- per-pattern negative
# variants of the annotation doubled the font size through baked COLR
# layer glyphs, and duplicating the pattern table with a '-' prefix
# would have doubled GSUB. Colour-only patterns (ratio green) need no
# ink; ColourMinus just paints the minus to match.
# The annotation is drawn as scaled glyph composites baked over the first
# glyph, centred over the whole source; COLR paints it, the composite is
# the mono fallback. Superscript parts use a smaller, raised twin.
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

SMALL = 0.42          # annotation scale
SUP = 0.30            # superscript scale
ANN_Y = 765           # annotation baseline (UPM 1000)
SUP_Y = 855           # superscript baseline
BOUNDARY = " .,!?;:)]}”’%"
MINUS = "\u2212"      # true minus: annotation sign, also accepted as input

def scaled_twin(f, gname, scale, suffix):
    name = f"{gname}.{suffix}"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name

def ann(text, sup=""):
    """Annotation spec: list of (char, is_superscript)."""
    return [(c, False) for c in text] + [(c, True) for c in sup]

def pattern_glyphs(f, source):
    """Glyph sequence a source string has after ProtectDigits."""
    out = []
    for i, ch in enumerate(source):
        g = glyph_for(f, ch)
        if ch.isdigit() and i > 0 and (source[i-1].isalnum() or source[i-1] in ".,/:"):
            g = g + ".prot"
        out.append(g)
    return out

def build_font(base_path, out_path, family, patterns, palette, colour_rest=False):
    """patterns: list of (source, spec_or_None, ann_colour_idx,
    base_colour_idx_or_None). spec None = colour only, no annotation."""
    f = load(base_path)
    layers = {}
    digits = [glyph_for(f, str(d)) for d in range(10)]
    for g in digits:  # protected twins, identical rendering
        composite(f, g + ".prot", [(g, 0, 0)], f["hmtx"][g][0])
    baked = {}
    variants = {}   # source -> (variant_name, glyph_seq, base_idx)
    neg_twins = {}   # source -> (hyphen_twin, minus_twin) carrying the ink
    twin_cache = {}
    hyphen = glyph_for(f, "-")
    minus = glyph_for(f, MINUS)
    for g in (hyphen, minus):  # protected twins, identical rendering
        composite(f, g + ".prot", [(g, 0, 0)], f["hmtx"][g][0])

    def make_variant(name, first, spec, ann_idx, base_idx, word_w):
        """Twin of `first` carrying `spec` centred over the source.
        Returns the annotation's left edge (None when colour-only)."""
        comps = [(first, 0, 0)]
        colr = [(first, 0xFFFF if base_idx is None else base_idx)]
        ann_left = None
        if spec:
            widths = [int(f["hmtx"][glyph_for(f, ch)][0] * (SUP if s else SMALL))
                      for ch, s in spec]
            x = ann_left = (word_w - sum(widths)) // 2
            for (ch, s), w in zip(spec, widths):
                g = glyph_for(f, ch)
                small = scaled_twin(f, g, SUP if s else SMALL,
                                    "sup" if s else "small")
                y = SUP_Y if s else ANN_Y
                comps.append((small, x, y))
                key = (small, x, y)
                if key not in baked:
                    lname = f"{small}.at{str(x).replace('-', 'm')}_{y}"
                    if lname not in f.getGlyphOrder():
                        composite(f, lname, [(small, x, y)], 0)
                    baked[key] = lname
                colr.append((baked[key], ann_idx))
                x += w
        composite(f, name, comps, f["hmtx"][first][0])
        layers[name] = colr
        return ann_left

    def minus_twin(sign, ann_left, ann_idx, base_idx):
        """Twin of the minus sign itself, with a small minus ink baked
        just left of where the annotation starts. Shared across patterns
        by ink position on a 40-unit grid."""
        small = scaled_twin(f, minus, SMALL, "small")
        dx = f["hmtx"][sign][0] + ann_left - int(f["hmtx"][minus][0] * SMALL)
        dx = round(dx / 40) * 40
        key = (sign, dx, ann_idx, base_idx)
        if key in twin_cache:
            return twin_cache[key]
        name = f"{sign}.neg{str(dx).replace('-', 'm')}c{ann_idx}"
        if base_idx is not None:
            name += f"b{base_idx}"
        bkey = (small, dx, ANN_Y)
        if bkey not in baked:
            lname = f"{small}.at{str(dx).replace('-', 'm')}_{ANN_Y}"
            if lname not in f.getGlyphOrder():
                composite(f, lname, [(small, dx, ANN_Y)], 0)
            baked[bkey] = lname
        composite(f, name, [(sign, 0, 0), (small, dx, ANN_Y)],
                  f["hmtx"][sign][0])
        layers[name] = [(sign, 0xFFFF if base_idx is None else base_idx),
                        (baked[bkey], ann_idx)]
        twin_cache[key] = name
        return name

    # dedupe, keep first; sort longest source first
    seen = {}
    for src, spec, ann_idx, base_idx in patterns:
        seen.setdefault(src, (spec, ann_idx, base_idx))
    items = sorted(seen.items(), key=lambda kv: -len(kv[0]))
    for i, (src, (spec, ann_idx, base_idx)) in enumerate(items):
        first = glyph_for(f, src[0])
        name = f"{first}.ann{i}"
        seq = pattern_glyphs(f, src)
        word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in src)
        ann_left = make_variant(name, first, spec, ann_idx, base_idx, word_w)
        variants[src] = (name, seq, base_idx)
        if spec:
            neg_twins[src] = tuple(
                minus_twin(g, ann_left, ann_idx, base_idx)
                for g in (hyphen, minus))
    # coloured twins for the rest of the source (ratio only)
    rest_twins = {}
    if colour_rest:
        for src, (name, seq, base_idx) in variants.items():
            for g in seq[1:]:
                base_g = g[:-5] if g.endswith(".prot") else g
                tname = f"{g}.c{base_idx}"
                if tname not in rest_twins:
                    composite(f, tname, [(base_g, 0, 0)], f["hmtx"][base_g][0])
                    layers[tname] = [(base_g, base_idx)]
                    rest_twins[tname] = True
        for g in (hyphen, minus):  # minus painted to match the ratio
            for idx in {base_idx for _, _, base_idx in variants.values()}:
                tname = f"{g}.c{idx}"
                if tname not in rest_twins:
                    composite(f, tname, [(g, 0, 0)], f["hmtx"][g][0])
                    layers[tname] = [(g, idx)]
                    rest_twins[tname] = True
    # --- feature file ---
    import unicodedata
    letters = [g for cp, g in sorted(f.getBestCmap().items())
               if unicodedata.category(chr(cp)).startswith("L")]
    glue = digits + [g + ".prot" for g in digits] + letters + \
        [glyph_for(f, c) for c in ".,/:"]
    glue = [g for g in glue if g]
    # a minus after any of these is a range/subtraction, not a sign;
    # after space/bracket/=/:/,/ it is a sign, so those are absent here
    minus_glue = digits + [g + ".prot" for g in digits] + letters + \
        [glyph_for(f, c) for c in ".%_)]}”’"] + \
        [hyphen, minus, hyphen + ".prot", minus + ".prot"]
    minus_glue = [g for g in minus_glue if g]
    fea = "@glue = [" + " ".join(glue) + "];\n"
    fea += "@minusglue = [" + " ".join(minus_glue) + "];\n"
    boundary = [glyph_for(f, c) for c in BOUNDARY]
    bclass = "[" + " ".join(b for b in boundary if b) + "]"
    fea += "feature calt {\n  lookup ProtectDigits {\n"
    for g in digits:
        fea += f"    sub @glue {g}' by {g}.prot;\n"
    fea += "  } ProtectDigits;\n"
    fea += "  lookup ProtectMinus {\n"
    fea += f"    sub @minusglue {hyphen}' by {hyphen}.prot;\n"
    fea += f"    sub @minusglue {minus}' by {minus}.prot;\n"
    fea += "  } ProtectMinus;\n"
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
    if colour_rest:
        fea += "  lookup ColourRest {\n"
        for src, (name, seq, base_idx) in variants.items():
            done = [name]
            for g in seq[1:]:
                tname = f"{g}.c{base_idx}"
                fea += f"    sub {' '.join(done)} {g}' by {tname};\n"
                done.append(tname)
        fea += "  } ColourRest;\n"
    fea += "  lookup Negate {\n"
    # grouped by twin with a lookahead class: one rule per twin instead
    # of one per pattern, which keeps GSUB compact
    for sign, slot in ((hyphen, 0), (minus, 1)):
        by_twin = {}
        for src, twins in neg_twins.items():
            by_twin.setdefault(twins[slot], []).append(variants[src][0])
        for twin, names in sorted(by_twin.items()):
            fea += f"    sub {sign}' [{' '.join(names)}] by {twin};\n"
    fea += "  } Negate;\n"
    if colour_rest:
        fea += "  lookup ColourMinus {\n"
        by_idx = {}
        for src, (name, seq, base_idx) in variants.items():
            if src not in neg_twins:   # colour-only: just paint the minus
                by_idx.setdefault(base_idx, []).append(name)
        for idx, look in sorted(by_idx.items()):
            lclass = "[" + " ".join(look) + "]"
            fea += f"    sub {hyphen}' {lclass} by {hyphen}.c{idx};\n"
            fea += f"    sub {minus}' {lclass} by {minus}.c{idx};\n"
        fea += "  } ColourMinus;\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, palette)
    rename(f, family)
    f.save(out_path)
    print(out_path, "patterns:", len(items))
    return out_path


GREEN = (0x0E, 0x7A, 0x3D, 0xFF)

def patterns():
    out = []
    for x in range(1, 10):
        out.append((f"{x}000", ann(f"{x}k"), 0, None))
        for y in range(10):
            if y:
                out.append((f"{x}{y}00", ann(f"{x}.{y}k"), 0, None))
            out.append((f"{x}{y}000", ann(f"{x}{y}k"), 0, None))
            out.append((f"{x}{y}00000", ann(f"{x}.{y}M"), 0, None))
            out.append((f"{x}{y}000000", ann(f"{x}{y}M"), 0, None))
            out.append((f"{x}{y}0000000", ann(f"{x}{y}0M"), 0, None))
            out.append((f"{x}{y}00000000", ann(f"{x}.{y}G"), 0, None))
    for unit, scaled in [("m", "km"), ("g", "kg"), ("ml", "l"),
                         ("mm", "m"), ("W", "kW")]:
        for x in range(1, 10):
            out.append((f"{x}00 {unit}", ann(f"0.{x} {scaled}"), 0, None))
            out.append((f"{x}000 {unit}", ann(f"{x} {scaled}"), 0, None))
            for y in range(1, 10):
                out.append((f"{x}{y}00 {unit}", ann(f"{x}.{y} {scaled}"), 0, None))
    for x in range(1, 10):
        out.append((f"{x}00 cm", ann(f"{x} m"), 0, None))
        for y in range(1, 10):
            out.append((f"{x}{y}0 cm", ann(f"{x}.{y} m"), 0, None))
    return out


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Prefix")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Prefix.ttf"))
    ap.add_argument("--family", default="SmartOT Prefix")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family, patterns(), [GREEN]))
