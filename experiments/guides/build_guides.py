#!/usr/bin/env python3
"""SmartOT Guides: typographic guide lines through every glyph
(calt + COLR).

Every letter, digit and punctuation glyph is swapped for a twin
carrying five thin guide lines across its full advance width, the
letter itself in ink on top: baseline (pale red), x-height (pale
blue), cap height (pale green), ascender (pale purple) and
descender (pale orange). Metrics come from the base font at UPM
1000: x-height 546 and cap height 728 from OS/2 (sxHeight /
sCapHeight), ascender 969 and descender -241 from hhea/OS/2 typo
metrics. Note Inter's glyph ascenders (h, l, b) actually top out at
cap height 728, so the ascender/descender lines shown are the typo
line-box metrics, floating clear of the glyphs -- that is what
makes all five lines distinct and visible. Text layer untouched;
with COLR unsupported the lines still show, in monochrome.

Line joins: each twin's lines span exactly its advance (0 to
advance width), so within a word the segments meet edge to edge and
read as continuous rules. They break where there is no twin --
spaces, symbols, emoji, unencoded glyphs -- and at line breaks.
GPOS kerning from the base font is preserved, so a kerned pair can
show a hairline overlap or gap at the join. Lines are drawn behind
the letter, so a stem crossing a guide stays solid ink.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import INK, load, cmap, composite, rect_glyph, set_colr, rename

# (name, y at UPM 1000 or None to read from font, pale colour)
LINES = [
    ("descender", "desc", (0xF5, 0xB4, 0x5A, 0xFF)),
    ("baseline", 0, (0xF0, 0x78, 0x78, 0xFF)),
    ("xheight", "x", (0x78, 0xAA, 0xF0, 0xFF)),
    ("capheight", "cap", (0x6E, 0xC8, 0x8C, 0xFF)),
    ("ascender", "asc", (0xBE, 0x8C, 0xE6, 0xFF)),
]


def build_guides(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    scale = upm / 1000
    metrics = {
        "asc": f["hhea"].ascent,
        "desc": f["hhea"].descent,
        "cap": f["OS/2"].sCapHeight,
        "x": f["OS/2"].sxHeight,
    }
    thick = max(8, int(0.012 * upm))
    palette = [INK] + [colour for _, _, colour in LINES]
    layers = {}

    # one rect glyph per (line, advance width), shared by all twins
    rects = {}

    def line_rect(idx, y, adv):
        key = (idx, adv)
        if key not in rects:
            name = f"guide.line{idx}.w{adv}"
            rect_glyph(f, name, 0, y - thick // 2, adv,
                       y - thick // 2 + thick, 0)
            rects[key] = name
        return rects[key]

    # every letter, digit and punctuation glyph in the cmap
    targets = []
    seen = set()
    for cp, g in sorted(cmap(f).items()):
        cat = unicodedata.category(chr(cp))
        if cat[0] in "LNP" and g not in seen:
            seen.add(g)
            targets.append(g)

    fea = "feature calt {\n"
    for g in targets:
        adv = f["hmtx"][g][0]
        twin = f"{g}.guide"
        comps, lay = [], []
        for idx, (name, yspec, _colour) in enumerate(LINES, start=1):
            y = metrics[yspec] if isinstance(yspec, str) else int(yspec * scale)
            r = line_rect(idx, y, adv)
            comps.append((r, 0, 0))
            lay.append((r, idx))
        comps.append((g, 0, 0))
        lay.append((g, 0))
        composite(f, twin, comps, adv)
        layers[twin] = lay
        fea += f"  sub {g} by {twin};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, palette)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Guides")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Guides.ttf"))
    ap.add_argument("--family", default="SmartOT Guides")
    args = ap.parse_args()
    print(build_guides(args.base, args.out, args.family))
