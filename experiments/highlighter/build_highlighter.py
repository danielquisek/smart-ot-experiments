#!/usr/bin/env python3
"""SmartOT Highlighter: ==marked text== gets a translucent marker band
behind it, drawn in the font (calt + COLR). The text layer is untouched;
the == markers stay visible but dimmed grey.

Syntax (Obsidian-style highlight, plus colour codes):
    ==yellow==   ==p:pink==   ==g:green==   ==b:blue==

How: numbered propagation twins (like Markdown's bold spans). The opener
== (plus optional colour code) dims, then each following glyph swaps to
a twin carrying a wobbly band layer behind the letter. Band top/bottom
edges and alpha vary with position in the span (8 phases), so the stroke
looks hand-drawn and streaky rather than a flat rectangle; the first
glyph's band has a slanted leading edge, like a marker landing.

Rules, mirroring Markdown's span conventions:
- The opener must not follow a word character and must be followed by a
  non-space, so "2 == 2", "a==b" and "== spaced ==" stay plain.
- Spans cap at 32 glyphs. Past the cap the text (and the closing ==)
  simply stays plain; an unclosed == highlights 32 glyphs and stops.
- Inner glyphs are printable ASCII plus Czech diacritics; "=" inside a
  span ends the highlight (the closing marker is the first == found),
  and any other glyph (e.g. an emoji or a German umlaut) breaks the
  propagation chain. No nesting: an opener inside a span starts a
  new span there and the outer remainder stays plain (==a ==b== c==
  highlights "a " and "b"). Glued spans (==a====b==) both highlight;
  a run of three or more equals (===x===) stays plain.
- The colour code needs text right after the colon: "==p: pink==" is a
  yellow span containing "p: pink", not a pink span.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import string

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             set_colr, rename, fea_class)

INK = (0x1B, 0x1B, 0x2F, 0xFF)
DIM = (0x9A, 0xA3, 0xB2, 0xFF)
# marker colours (RGB); alpha varies by phase for a streaky stroke
COLOURS = {
    "Y": (0xFF, 0xD6, 0x00),   # yellow (default, ==text==)
    "P": (0xFF, 0x6E, 0xB4),   # pink   (==p:text==)
    "G": (0x5E, 0xE6, 0x7A),   # green  (==g:text==)
    "B": (0x5E, 0xBE, 0xFF),   # blue   (==b:text==)
}
CODES = {"p": "P", "g": "G", "b": "B"}
PHASES = 8
ALPHAS = [150, 132, 158, 140, 166, 136, 154, 144]  # per phase, /255
PALETTE = [INK, DIM] + [COLOURS[c] + (ALPHAS[p],)
                        for c in "YPGB" for p in range(PHASES)]
I_INK, I_DIM = 0, 1


def pal_idx(colour, phase):
    return 2 + "YPGB".index(colour) * PHASES + phase


SPAN_CAP = 32
CZECH = "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"


def band_glyph(f, adv, phase, first=False):
    """Wobbly marker band spanning one glyph's advance.

    Top/bottom edges undulate with the phase (position in span), so
    neighbouring glyphs meet at slightly different heights. The first
    glyph of a span gets a slanted leading edge.
    """
    name = f"hlband.{adv}.{phase}" + (".first" if first else "")
    if name in f["glyf"]:
        return name
    t = phase * 2.1
    top_l = 668 + round(15 * math.sin(t))
    top_m = 672 + round(19 * math.sin(t + 1.3))
    top_r = 668 + round(15 * math.sin(t + 2.6))
    bot_l = -104 + round(13 * math.cos(t + 0.7))
    bot_m = -110 + round(16 * math.cos(t + 2.0))
    bot_r = -104 + round(13 * math.cos(t + 3.3))
    x0, x1, xm = -2, adv + 2, adv // 2
    lead = 34 if first else 0  # slanted marker landing on glyph 1
    pen = TTGlyphPen(None)
    pen.moveTo((x0, bot_l))
    pen.lineTo((xm, bot_m)); pen.lineTo((x1, bot_r))
    pen.lineTo((x1, top_r)); pen.lineTo((xm, top_m))
    pen.lineTo((x0 + lead, top_l))
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), adv, lsb=x0)


def build_highlighter(base_path, out_path, family):
    f = load(base_path)
    layers = {}

    def dim_twin(g, suffix):
        name = f"{g}.{suffix}"
        if name not in f["glyf"]:
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            layers[name] = [(g, I_DIM)]
        return name

    charset = [glyph_for(f, c) for c in string.printable[:95] + CZECH]
    charset = [g for g in dict.fromkeys(charset) if g]
    space = glyph_for(f, " ")
    equal, colon = glyph_for(f, "="), glyph_for(f, ":")
    non_space = [g for g in charset if g != space]
    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_" + CZECH]
    target = [g for g in charset if g != equal]  # "=" ends the span

    # numbered banded twins, one family per colour
    for colour in "YPGB":
        for g in target:
            adv = f["hmtx"][g][0]
            for n in range(1, SPAN_CAP + 1):
                phase = (n - 1) % PHASES
                band = band_glyph(f, adv, phase, first=(n == 1))
                name = f"{g}.hl{colour}{n}"
                composite(f, name, [(band, 0, 0), (g, 0, 0)], adv)
                layers[name] = [(band, pal_idx(colour, phase)), (g, I_INK)]
    # marker twins: opener per colour, closer shared, code+colon dimmed
    for colour in "YPGB":
        dim_twin(equal, f"open{colour}")
    dim_twin(equal, "close")
    composite(f, f"{equal}.safe", [(equal, 0, 0)], f["hmtx"][equal][0])
    for code, colour in CODES.items():
        dim_twin(glyph_for(f, code), "dim")
        dim_twin(colon, f"dim{colour}")

    fea = ""
    fea += fea_class("nonSpace", non_space)
    fea += fea_class("wordChars", word_chars)
    fea += fea_class("target", target)
    for colour in "YPGB":
        for n in range(1, SPAN_CAP + 1):
            fea += fea_class(f"hl{colour}{n}",
                             [f"{g}.hl{colour}{n}" for g in target])
    fea += fea_class("hlAll", [f"{g}.hl{c}{n}" for c in "YPGB"
                               for n in range(1, SPAN_CAP + 1)
                               for g in target])
    fea += fea_class("guardPrev", [equal, f"{equal}.safe"]
                     + [f"{g}.hl{c}{n}" for c in "YPGB"
                        for n in range(1, SPAN_CAP + 1) for g in target])

    # nested substitution lookups (defined before the chained ones;
    # HarfBuzz applies lookups in definition order)
    for colour in "YPGB":
        fea += (f"lookup toOpen{colour} {{ sub {equal} by {equal}.open{colour};"
                f" }} toOpen{colour};\n")
    fea += f"lookup toClose {{ sub {equal} by {equal}.close; " \
           f"sub {equal}.safe by {equal}.close; }} toClose;\n"
    fea += "lookup toDim { " + "".join(
        f"sub {glyph_for(f, code)} by {glyph_for(f, code)}.dim; "
        for code in CODES) + "} toDim;\n"
    for colour in "PGB":
        fea += (f"lookup toDim{colour} {{ sub {colon} by {colon}.dim{colour};"
                f" }} toDim{colour};\n")

    fea += "feature calt {\n"
    # an = after a word character can never open (a==b, code, equations);
    # it may still close a span, so the close lookup accepts .safe
    fea += (f"  lookup Guard {{ sub @wordChars {equal}' by {equal}.safe;"
            f" }} Guard;\n")
    # Two open/propagate/close rounds: the second round lets a span
    # glued to the previous span's closing marker (==a====b==) open,
    # which the first round cannot see because its opener is still
    # part of the first span's closing == at that point. Opener
    # guards: not after =/.safe/a highlighted glyph (so ===x===,
    # a===b and a nested == stay plain or close the span), and not
    # followed by another = (empty spans and === runs stay plain).
    guard_prev = "@guardPrev"
    for rnd in (1, 2):
        # colour-coded openers first, so ==p: is not yellow "p:..."
        fea += f"  lookup OpenCode{rnd} {{\n"
        for code, colour in CODES.items():
            cg = glyph_for(f, code)
            fea += (f"    ignore sub {guard_prev} {equal}' {equal}' "
                    f"{cg} {colon} @nonSpace;\n")
            fea += (f"    ignore sub {equal}' {equal}' {cg} {colon} "
                    f"{equal};\n")
            fea += (f"    sub {equal}' lookup toOpen{colour} {equal}' "
                    f"lookup toOpen{colour} {cg}' lookup toDim {colon}' "
                    f"lookup toDim{colour} @nonSpace;\n")
        fea += f"  }} OpenCode{rnd};\n"
        fea += (f"  lookup OpenYellow{rnd} {{\n"
                f"    ignore sub {guard_prev} {equal}' {equal}' "
                f"@nonSpace;\n"
                f"    ignore sub {equal}' {equal}' {equal};\n"
                f"    sub {equal}' lookup toOpenY {equal}' "
                f"lookup toOpenY @nonSpace;\n"
                f"  }} OpenYellow{rnd};\n")
        # propagation: numbered twins count the span, capping it
        for colour in "YPGB":
            start = (f"{equal}.open{colour}" if colour == "Y"
                     else f"{colon}.dim{colour}")
            fea += (f"  lookup prop{colour}0r{rnd} {{ sub {start} "
                    f"@target' by @hl{colour}1; }} prop{colour}0r{rnd};\n")
            for n in range(1, SPAN_CAP):
                fea += (f"  lookup prop{colour}{n}r{rnd} "
                        f"{{ sub @hl{colour}{n} @target' "
                        f"by @hl{colour}{n + 1}; }} "
                        f"prop{colour}{n}r{rnd};\n")
        # closing == right after the highlighted run
        fea += f"  lookup Close{rnd} {{\n"
        fea += (f"    sub @hlAll {equal}' lookup toClose {equal}' "
                f"lookup toClose;\n")
        fea += (f"    sub @hlAll {equal}.safe' lookup toClose {equal}' "
                f"lookup toClose;\n")
        fea += f"  }} Close{rnd};\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "Read the ==important part== first, ==p:check the date==, "
    "==g:tick it off==, ==b:see page 4==.",
    "==yellow== ==p:pink== ==g:green== ==b:blue== markers",
    "2 == 2, a==b and == spaced == stay plain.",
]
VIDEO_LINES = ["Read the ==important part== first,",
               "then ==p:check the date==."]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Highlighter")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Highlighter.ttf"))
    ap.add_argument("--family", default="SmartOT Highlighter")
    args = ap.parse_args()
    print(build_highlighter(args.base, args.out, args.family))
