#!/usr/bin/env python3
"""SmartOT Aspect: a screen/image resolution shows its aspect ratio
above, e.g. 1920x1080 -> 16:9, 1024x768 -> 4:3, 1080x1080 -> 1:1,
1200x628 -> \u22481.91:1. Pattern table, calt only, text untouched.

Table (enumerated, a font cannot divide):
  named resolutions (both 1920x1080 and 1920\u00d71080 spellings): common
    16:9 / 16:10 / 4:3 / 3:2 / 5:4 / 1:1 / 4:5 / 9:16 sizes plus
    ultrawide and social-card sizes; near-miss sizes (1366x768,
    1200x628, 3440x1440) are annotated with \u2248, not a fake exact ratio.
  generic WxH: exact multiples of 16:9, 9:16, 4:3, 3:4, 3:2, 2:3,
    16:10, 10:16, 1:1, 4:5, 5:4, 2:1 and 1:2 at common scale factors
    (320x180, 800x450, 640x480, ...), "x" spelling only.
Limits: any other WxH (1234x777, 1920x1079), spaces around the x
(1920 x 1080) and capital X show nothing; the ratio appears once a
following space/punctuation boundary is typed, so a resolution at the
very end of a text run needs a trailing space to pop in.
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


BLUE = (0x00, 0x57, 0xB8, 0xFF)

# named resolutions -> ratio annotation (\u2248 = near, not exact)
NAMED = {
    "640x480": "4:3", "800x600": "4:3", "1024x768": "4:3",
    "1152x864": "4:3", "1280x960": "4:3", "1600x1200": "4:3",
    "768x1024": "3:4", "600x800": "3:4",
    "1280x720": "16:9", "1600x900": "16:9", "1920x1080": "16:9",
    "2560x1440": "16:9", "3840x2160": "16:9", "5120x2880": "16:9",
    "7680x4320": "16:9", "1366x768": "\u224816:9",
    "720x1280": "9:16", "1080x1920": "9:16",
    "1280x800": "16:10", "1440x900": "16:10", "1680x1050": "16:10",
    "1920x1200": "16:10", "2560x1600": "16:10",
    "800x800": "1:1", "1024x1024": "1:1", "1080x1080": "1:1",
    "2048x2048": "1:1",
    "1080x1350": "4:5", "720x576": "5:4", "720x480": "3:2",
    "1200x628": "\u22481.91:1", "1200x630": "\u22481.9:1",
    "2048x858": "\u22482.39:1", "2560x1080": "\u22482.37:1",
    "3440x1440": "\u22482.39:1", "5120x2160": "\u22482.37:1",
    "1920x800": "12:5",
}

def patterns():
    out = []
    for src, ratio in NAMED.items():
        out.append((src, ratio, 0, None))
        out.append((src.replace("x", "\u00d7"), ratio, 0, None))
    # generic exact multiples of common ratios, small scale factors
    for a, b in [(16, 9), (9, 16), (4, 3), (3, 4), (3, 2), (2, 3),
                 (16, 10), (10, 16), (1, 1), (4, 5), (5, 4),
                 (2, 1), (1, 2)]:
        for k in (10, 20, 25, 40, 50, 60, 80, 100, 120, 160, 200, 240):
            w, h = a * k, b * k
            if 100 <= w <= 8000 and 100 <= h <= 8000:
                out.append((f"{w}x{h}", f"{a}:{b}", 0, None))
    return out


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Aspect")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Aspect.ttf"))
    ap.add_argument("--family", default="SmartOT Aspect")
    args = ap.parse_args()
    print(build_font(args.base, args.out, args.family, patterns(), [BLUE]))
