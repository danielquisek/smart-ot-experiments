#!/usr/bin/env python3
"""SmartOT ReadingRuler: alternate lines sit on a soft yellow band,
like the tinted ruler strip early readers slide down a page. Line 1
plain, line 2 banded, line 3 plain... Text layer untouched.

How: hard line breaks are given zero-width glyphs in the cmap
(U+000A and U+2028 -> nl, U+2029 -> ps, U+000D -> cr, U+0009 -> tab),
because the base font has no glyph for them and a font can only count
what reaches it as a glyph. Every covered character gets two twins:
.r0 (plain, inherits the text colour) and .r1 (ink letter over an
opaque pale-yellow rect spanning the full advance, -230..960, so
spaces band too and the stripe is continuous; opaque rather than
translucent so it does not depend on COLR alpha support). One
left-to-right calt lookup carries the parity glyph to glyph: a glyph
after an .r1 glyph becomes .r1, after .r0 becomes .r0, and a newline
toggles (nl after .r0 becomes nl.r1 = "next line banded", after .r1
becomes nl.r0). CR and tab carry the parity unchanged, so CRLF counts
once; a paragraph separator (U+2029) resets the next line to plain.
Propagation is one glyph at a time inside a single lookup, so there
is no line-length cap: a 300-character line bands to the end.

Honest limits: this only counts line breaks that are shaped in the
same run as the text. Browsers and most editors shape line by line,
so there every line starts a fresh run, resets to plain, and soft
wraps never toggle -- the banding shows in engines that shape a whole
paragraph (with its newline glyphs) as one run. Covered characters
are Latin letters to U+017F (Czech diacritics included; decomposed
sequences that normalise to a precomposed letter work too), digits, ASCII punctuation and common typographic symbols,
space and no-break spaces; anything else (Greek, Cyrillic, emoji, a
combining mark with no precomposed form) breaks the chain, the rest of that line resets to
plain, and the parity flips from the next line on. A lone CR does
not count as a line break. Kerning between banded twins is lost,
which is what keeps the stripe gapless.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib.tables._g_l_y_f import Glyph

from smartot_helpers import (INK, load, cmap, glyph_for, add_glyph,
                              composite, rect_glyph, set_colr, rename,
                              fea_class)

BAND = (0xF9, 0xE2, 0x9C, 0xFF)   # pale ruler yellow, opaque
PALETTE = [BAND, INK]
BAND_Y0, BAND_Y1 = -230, 960      # descender to above Czech capitals
EXTRA = "„“”‚‘’«»‹›–—…•·°€£¥¢§©®™±×÷¼½¾←→↑↓★☆♥✓\u00a0\u202f\u2009\u2007"


def build_reading_ruler(base_path, out_path, family):
    f = load(base_path)
    cm = cmap(f)
    chars = {chr(cp) for cp in cm
             if cp < 0x180 and unicodedata.category(chr(cp)).startswith("L")}
    chars |= set(string.printable[:95]) | set(EXTRA)
    glyphs = sorted({glyph_for(f, c) for c in chars if glyph_for(f, c)})
    space_adv = f["hmtx"][glyph_for(f, " ")][0]

    layers = {}
    band_bg = {}

    def bg_for(adv):
        if adv not in band_bg:
            name = f"rulerbg{adv}"
            # overlap each side hides hairline seams at joins
            rect_glyph(f, name, -10, BAND_Y0, adv + 10, BAND_Y1, adv)
            band_bg[adv] = name
        return band_bg[adv]

    for g in glyphs:
        adv = f["hmtx"][g][0]
        composite(f, f"{g}.r0", [(g, 0, 0)], adv)
        bg = bg_for(adv)
        composite(f, f"{g}.r1", [(bg, 0, 0), (g, 0, 0)], adv)
        layers[f"{g}.r1"] = [(bg, 0), (g, 1)]

    # zero-width state glyphs for the breaks themselves; tab is a
    # space-width carrier so it does not break the chain either
    def empty(name, adv):
        g = Glyph()
        g.numberOfContours = 0
        return add_glyph(f, name, g, adv)

    for name, adv in (("nl", 0), ("nl.r0", 0), ("nl.r1", 0),
                      ("cr", 0), ("cr.r0", 0), ("cr.r1", 0),
                      ("ps", 0), ("ps.r0", 0),
                      ("tab", space_adv), ("tab.r0", space_adv)):
        empty(name, adv)
    bg = bg_for(space_adv)
    composite(f, "tab.r1", [(bg, 0, 0)], space_adv)
    layers["tab.r1"] = [(bg, 0)]

    for table in f["cmap"].tables:
        if table.isUnicode():
            table.cmap[0x0009] = "tab"
            table.cmap[0x000A] = "nl"
            table.cmap[0x000D] = "cr"
            table.cmap[0x2028] = "nl"
            table.cmap[0x2029] = "ps"

    fea = fea_class("ALL", glyphs)
    fea += fea_class("R0", [f"{g}.r0" for g in glyphs]
                     + ["nl.r0", "cr.r0", "tab.r0", "ps.r0"])
    fea += fea_class("R1", [f"{g}.r1" for g in glyphs]
                     + ["nl.r1", "cr.r1", "tab.r1"])
    for suf in ("r0", "r1"):
        pairs = [(g, f"{g}.{suf}") for g in glyphs]
        pairs += [("nl", f"nl.{suf}"), ("cr", f"cr.{suf}"),
                  ("tab", f"tab.{suf}")]
        if suf == "r0":
            pairs.append(("ps", "ps.r0"))
        name = "to" + suf.upper()
        fea += f"lookup {name} {{\n" + "".join(
            f"  sub {a} by {b};\n" for a, b in pairs) + f"}} {name};\n"

    fea += "lookup ruler {\n"
    # carry the parity along the line
    fea += "  sub @R1 @ALL' lookup toR1;\n"
    fea += "  sub @R0 @ALL' lookup toR0;\n"
    # a hard line break toggles it
    fea += "  sub @R1 nl' lookup toR0;\n"
    fea += "  sub @R0 nl' lookup toR1;\n"
    # CR / tab carry it unchanged (CRLF counts once, at the LF)
    fea += "  sub @R1 cr' lookup toR1;\n"
    fea += "  sub @R0 cr' lookup toR0;\n"
    fea += "  sub @R1 tab' lookup toR1;\n"
    fea += "  sub @R0 tab' lookup toR0;\n"
    # paragraph separator resets to plain
    fea += "  sub @R1 ps' lookup toR0;\n"
    fea += "  sub @R0 ps' lookup toR0;\n"
    # run start (or after an uncovered glyph): line 1 is plain, so a
    # leading newline bands the line after it
    fea += "  sub @ALL' lookup toR0;\n"
    fea += "  sub nl' lookup toR1;\n"
    fea += "  sub cr' lookup toR0;\n"
    fea += "  sub tab' lookup toR0;\n"
    fea += "  sub ps' lookup toR0;\n"
    fea += "} ruler;\n"
    fea += "feature calt {\n  lookup ruler;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    print(out_path, "covered glyphs:", len(glyphs))
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT ReadingRuler")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-ReadingRuler.ttf"))
    ap.add_argument("--family", default="SmartOT ReadingRuler")
    args = ap.parse_args()
    print(build_reading_ruler(args.base, args.out, args.family))
