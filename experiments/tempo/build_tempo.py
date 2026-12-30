#!/usr/bin/env python3
"""SmartOT Tempo: a musical tempo shows its beat length above, e.g.
120 BPM -> "500 ms · 250" (milliseconds per beat, then per eighth
note -- the numbers a delay pedal or a DAW grid wants). Pattern
table, calt only, text untouched.

Table (enumerated, a font cannot divide): every integer tempo from
40 to 208 BPM, typed "120 BPM", "120BPM", "120 bpm" or "120bpm".
Milliseconds are 60000/BPM (eighth: 30000/BPM), rounded to the
nearest whole millisecond, so 174 BPM shows 345 ms · 172.
Limits: tempos outside 40-208, decimals (120.5 BPM), a bare number or
a bare "BPM", and a value at the very end of a text run with no
following space/punctuation show nothing; "Bpm" mixed case does not
match. The annotation appears once the following space or
punctuation is typed.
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


PURPLE = (0x6D, 0x28, 0xD9, 0xFF)
# palette: 0 = tempo annotation; the tempo itself stays ink
PALETTE = [PURPLE]

def patterns():
    out = []
    for bpm in range(40, 209):
        ann = f"{round(60000 / bpm)} ms · {round(30000 / bpm)}"
        for src in (f"{bpm} BPM", f"{bpm}BPM", f"{bpm} bpm", f"{bpm}bpm"):
            out.append((src, ann, 0, None))
    return out


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Tempo")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Tempo.ttf"))
    ap.add_argument("--family", default="SmartOT Tempo")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family, patterns(), PALETTE))
