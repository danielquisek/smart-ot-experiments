#!/usr/bin/env python3
"""SmartOT ScaleBar: an architectural scale plus a measurement on the
drawing shows the real length above, e.g. "1:50 4 cm" -> 2 m,
"1:100 7,5 cm" -> 7,5 m, "1:20 40 mm" -> 80 cm. Cross-token
arithmetic from an enumerated table (a font cannot multiply), calt
only, text untouched.

Table (6 scales x 60 measurements x 2 spacings = 720 patterns):
  scales 1:20, 1:25, 1:50, 1:75, 1:100, 1:200;
  measurements: whole cm 1-20, half cm 0,5-19,5 (decimal comma),
    and mm 5-100 in 5 mm steps;
  unit spaced or glued ("4 cm" / "4cm", "40 mm" / "40mm").
  Real length under 1 m shows in cm; from 1 m up in metres rounded
  to the centimetre (two decimals, Czech decimal comma, trailing
  zeros dropped), so 1:75 7,5 cm shows 5,63 m for 5,625 m.
Limits: scale first, single space after it ("1:50 4 cm"); decimal
points ("4.5 cm"), other scales (1:10, 1:500), measurements off the
grid (21 cm, 3 mm), metres on the drawing ("1:50 4 m") and
measurement-first order show nothing. The annotation appears once a
boundary (space/punctuation) follows the unit, so a combo at the
very end of a text run shows nothing yet.
"""
# --- above-word annotation engine (pattern table + calt, text untouched) ---
# Adapted from experiments/pace/build_pace.py (itself from prefix):
# Stage 1 (Protect): a letter/digit preceded by a letter/digit/./,/:/ is
# swapped for an identical .prot twin, so only the first character of a
# word/number stays plain. A pattern therefore cannot start inside a
# longer word or number (11:50 is not 1:50, 14 cm is not 4 cm), while
# a source at start-of-text or after a space/bracket keeps its plain
# first character.
# Stage 2..n (Annotate<len>): one lookup per source length, longest
# first. A pattern only fires when a boundary glyph (space/
# punctuation) follows, so the annotation pops in once the following
# space/punctuation is typed and a longer word/number never matches
# a shorter table entry.
# No Claim stage (pace has one): no pattern can re-fire inside a
# matched span, because the only plain digit inside is the
# measurement's first, and what follows it is never a colon;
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


BLUE = (0x00, 0x57, 0xB8, 0xFF)   # blueprint blue
PALETTE = [BLUE]

SCALES = (20, 25, 50, 75, 100, 200)
# (label, length on the drawing in cm)
MEASUREMENTS = (
    [(f"{n} cm", Fraction(n)) for n in range(1, 21)]
    + [(f"{n},5 cm", Fraction(2 * n + 1, 2)) for n in range(20)]
    + [(f"{n} mm", Fraction(n, 10)) for n in range(5, 101, 5)]
)


def fmt_real(real_cm):
    """Real length: cm under a metre, else metres to the centimetre."""
    if real_cm < 100:
        # table values land on whole or half centimetres exactly
        whole = int(real_cm)
        return f"{whole},5 cm" if real_cm - whole else f"{whole} cm"
    hundredths = int(real_cm + Fraction(1, 2))  # cm == 0,01 m, half-up
    whole, frac = divmod(hundredths, 100)
    if not frac:
        return f"{whole} m"
    digits = f"{frac:02d}".rstrip("0")
    return f"{whole},{digits} m"


def patterns():
    out = []
    for scale in SCALES:
        for label, cm in MEASUREMENTS:
            ann = fmt_real(cm * scale)
            out.append((f"1:{scale} {label}", ann, 0))
            out.append((f"1:{scale} {label.replace(' ', '')}", ann, 0))
    return out


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT ScaleBar")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-ScaleBar.ttf"))
    ap.add_argument("--family", default="SmartOT ScaleBar")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family, patterns(), PALETTE))
