#!/usr/bin/env python3
"""SmartOT Diff: unified-diff colouring inside the font (calt + COLR).
The text layer is untouched.

A font cannot see line starts, so this is a plain approximation of
diff structure, triggered by marker shapes wherever they occur:
- "+++ " / "--- " file headers: bold green / red marker, the rest of
  the segment green / red.
- "@@ " hunk headers: purple segment.
- "+ word" / "- word" added / removed segments: bold marker, the rest
  of the segment on a pale green / red band. The marker must not
  follow a word character (so a+b and well-known stay plain), but
  "a + b" in prose or arithmetic colours just the same -- the font
  has no idea whether it is looking at a diff. Real diff lines without
  a space after the marker ("+added") are not recognised.
- Segments are capped at 48 glyphs of propagation. All markers are
  marked before any propagation, so a segment stops at the next
  marker instead of bleeding into it; in flowing text a segment with
  no following marker simply runs out after the cap. It works best
  when each diff line is its own paragraph/shaping run, as in most
  editors. Context lines stay ink.
- Segments cover printable ASCII only; an accented letter inside one
  breaks the propagation chain.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             rect_glyph, set_colr, rename, fea_class)

GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
LGREEN = (0xDC, 0xF2, 0xE3, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
PURPLE = (0x6D, 0x28, 0xD9, 0xFF)
LPURPLE = (0xE9, 0xE2, 0xFA, 0xFF)
PALETTE = [GREEN, LGREEN, RED, PINK, PURPLE, LPURPLE]
I_ADD, I_LADD, I_DEL, I_LDEL, I_HUNK, I_LHUNK = range(6)

CAP = 48
# segment family -> (text colour, band colour or None)
FAMILIES = {"add": (I_ADD, I_LADD), "del": (I_DEL, I_LDEL),
            "hunk": (I_HUNK, I_LHUNK)}


def build_diff(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    glyphset = f.getGlyphSet()

    def banded(g, suffix, idx, bg_idx):
        name = f"{g}.{suffix}"
        if name in f["glyf"]:
            return name
        adv = f["hmtx"][g][0]
        if bg_idx is not None:
            bg = f"{name}bg"
            rect_glyph(f, bg, 0, -130, adv, 770, adv)
            composite(f, name, [(bg, 0, 0), (g, 0, 0)], adv)
            layers[name] = [(bg, bg_idx), (g, idx)]
        else:
            composite(f, name, [(g, 0, 0)], adv)
            layers[name] = [(name, idx)]
        return name

    def faux_bold(g, suffix, idx, bg_idx=None):
        name = f"{g}.{suffix}"
        if name in f["glyf"]:
            return name
        pen = TTGlyphPen(glyphset)
        glyphset[g].draw(pen)
        glyphset[g].draw(TransformPen(pen, (1, 0, 0, 1, 17, 0)))
        adv = f["hmtx"][g][0] + 17
        add_glyph(f, name, pen.glyph(), adv)
        if bg_idx is not None:
            bg = f"{name}bg"
            rect_glyph(f, bg, 0, -130, adv, 770, adv)
            layers[name] = [(bg, bg_idx), (name, idx)]
        else:
            layers[name] = [(name, idx)]
        return name

    charset = [glyph_for(f, c) for c in string.printable[:95]]
    charset = [g for g in charset if g]
    space = glyph_for(f, " ")
    plus, hyphen, at = (glyph_for(f, c) for c in "+-@")
    letters = [glyph_for(f, c) for c in string.ascii_letters]
    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_"]

    # segment state twins (state 0 is the space after a marker, or the
    # second @ of a hunk header)
    for fam, (idx, bg_idx) in FAMILIES.items():
        for g in charset:
            banded(g, f"{fam}base", idx, bg_idx)
            for n in range(0, CAP + 1):
                name = f"{g}.{fam}{n}"
                composite(f, name, [(f"{g}.{fam}base", 0, 0)],
                          f["hmtx"][g][0])
                layers[name] = [(f"{g}.{fam}basebg", bg_idx), (g, idx)]
    # markers
    faux_bold(plus, "addmark", I_ADD, I_LADD)
    faux_bold(hyphen, "delmark", I_DEL, I_LDEL)
    faux_bold(plus, "hdradd", I_ADD)
    faux_bold(hyphen, "hdrdel", I_DEL)
    faux_bold(at, "hunkmark", I_HUNK, I_LHUNK)
    for g in (plus, hyphen):
        name = f"{g}.safe"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])

    fea = ""
    fea += fea_class("charset", charset)
    fea += fea_class("letters", letters)
    fea += fea_class("wordChars", word_chars)
    for fam in FAMILIES:
        for n in range(0, CAP + 1):
            fea += fea_class(f"{fam}{n}",
                             [f"{g}.{fam}{n}" for g in charset])

    fea += "feature calt {\n"
    # mark every marker first, so propagation stops at the next one
    fea += "  lookup Guard {\n"
    fea += f"    sub @wordChars {plus}' by {plus}.safe;\n"
    fea += f"    sub @wordChars {hyphen}' by {hyphen}.safe;\n"
    fea += "  } Guard;\n"
    fea += "  lookup HdrAddMark {\n"
    fea += f"    sub {plus}' {plus} {plus} {space} by {plus}.hdradd;\n"
    fea += f"    sub {plus}.hdradd {plus}' {plus} {space} by {plus}.hdradd;\n"
    fea += f"    sub {plus}.hdradd {plus}.hdradd {plus}' {space} by {plus}.hdradd;\n"
    fea += f"    sub {plus}.hdradd {space}' by {space}.add0;\n"
    fea += "  } HdrAddMark;\n"
    fea += "  lookup HdrDelMark {\n"
    fea += f"    sub {hyphen}' {hyphen} {hyphen} {space} by {hyphen}.hdrdel;\n"
    fea += f"    sub {hyphen}.hdrdel {hyphen}' {hyphen} {space} by {hyphen}.hdrdel;\n"
    fea += f"    sub {hyphen}.hdrdel {hyphen}.hdrdel {hyphen}' {space} by {hyphen}.hdrdel;\n"
    fea += f"    sub {hyphen}.hdrdel {space}' by {space}.del0;\n"
    fea += "  } HdrDelMark;\n"
    fea += "  lookup HunkMark {\n"
    fea += f"    sub {at}' {at} {space} by {at}.hunkmark;\n"
    fea += f"    sub {at}.hunkmark {at}' by {at}.hunk0;\n"
    fea += "  } HunkMark;\n"
    fea += "  lookup AddMark {\n"
    fea += f"    sub {plus}' {space} @letters by {plus}.addmark;\n"
    fea += f"    sub {plus}.addmark {space}' by {space}.add0;\n"
    fea += "  } AddMark;\n"
    fea += "  lookup DelMark {\n"
    fea += f"    sub {hyphen}' {space} @letters by {hyphen}.delmark;\n"
    fea += f"    sub {hyphen}.delmark {space}' by {space}.del0;\n"
    fea += "  } DelMark;\n"
    # propagation, one glyph per lookup, capped
    for fam in FAMILIES:
        start = f"{space}.{fam}0" if fam != "hunk" else f"{at}.hunk0"
        fea += (f"  lookup {fam}Prop0 {{ sub {start} @charset' "
                f"by @{fam}1; }} {fam}Prop0;\n")
        for n in range(1, CAP):
            fea += (f"  lookup {fam}Prop{n} {{ sub @{fam}{n} @charset' "
                    f"by @{fam}{n + 1}; }} {fam}Prop{n};\n")
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Diff")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Diff.ttf"))
    ap.add_argument("--family", default="SmartOT Diff")
    args = ap.parse_args()
    print(build_diff(args.base, args.out, args.family))
