#!/usr/bin/env python3
"""SmartOT Diff colouring: +/− lines green/red (spaced or real +added/−removed at line start), @@ hunks purple, file headers bold.

Type diff lines and additions turn green, removals red, hunk headers purple and file headers bold. A plus or minus at the start of a line colours the rest of that line, carried along by invisible state twins, up to a forty-eight character cap. Ordinary prose with a plus sign can colour too, because the font only sees characters. The supported span alphabet now includes selected Czech, Slovak, Polish, Romanian and Western European accented Latin letters.

Limits: Segments cap at 48 chars, printable ASCII plus selected accented European Latin letters; unspaced markers need a letter at line start (+} and space-indented lines missed, a line starting -word colours), while prose a + b still colours.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             rect_glyph, set_colr, rename, fea_class,
                             letters_of)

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

    charset = [glyph_for(f, c) for c in string.printable[:95] + 'áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽäöüÄÖÜßàâçèêëîïôùûÿÀÂÇÈÊËÎÏÔÙÛŸñÑąęłńóśźżĄĘŁŃÓŚŹŻľĺŕäôĽĹŔÄÔćĆăĂșȘțȚ']
    charset = list(dict.fromkeys(g for g in charset if g))
    space = glyph_for(f, " ")
    plus, hyphen, at = (glyph_for(f, c) for c in "+-@")
    letters = [glyph_for(f, c) for c in string.ascii_letters]
    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_" + 'áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽäöüÄÖÜßàâçèêëîïôùûÿÀÂÇÈÊËÎÏÔÙÛŸñÑąęłńóśźżĄĘŁŃÓŚŹŻľĺŕäôĽĹŔÄÔćĆăĂșȘțȚ']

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
    safe = []
    for g in (plus, hyphen):
        name = f"{g}.safe"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        safe.append(name)
    # guarded signs get segment twins too, so propagation can pass
    # through them ("+added well-known", "a+b" inside a segment)
    for fam, (idx, bg_idx) in FAMILIES.items():
        for g in safe:
            banded(g, f"{fam}base", idx, bg_idx)
            for n in range(0, CAP + 1):
                name = f"{g}.{fam}{n}"
                composite(f, name, [(f"{g}.{fam}base", 0, 0)],
                          f["hmtx"][g][0])
                layers[name] = [(f"{g}.{fam}basebg", bg_idx), (g, idx)]

    # anything that can precede a marker in prose: printable ASCII,
    # any letter, NBSP and common typographic punctuation. A + or -
    # after one of these is not at a line start.
    guard_prev = list(charset)
    for g in letters_of(f) + [glyph_for(f, c) for c in
                              "\u00a0\u2014\u2013\u201c\u201d\u2018\u2019"
                              "\u00ab\u00bb\u2026\u2022\u00b7\u2212"]:
        if g and g not in guard_prev:
            guard_prev.append(g)
    prop_src = charset + safe

    fea = ""
    fea += fea_class("propSrc", prop_src)
    fea += fea_class("letters", letters)
    fea += fea_class("wordChars", word_chars)
    fea += fea_class("guardPrev", guard_prev)
    fea += fea_class("lettersAdd1", [f"{g}.add1" for g in letters])
    fea += fea_class("lettersDel1", [f"{g}.del1" for g in letters])
    for fam in FAMILIES:
        for n in range(0, CAP + 1):
            fea += fea_class(f"{fam}{n}",
                             [f"{g}.{fam}{n}" for g in prop_src])

    fea += "feature calt {\n"
    # mark every marker first, so propagation stops at the next one
    fea += "  lookup Guard {\n"
    fea += f"    sub @wordChars {plus}' by {plus}.safe;\n"
    fea += f"    sub @wordChars {hyphen}' by {hyphen}.safe;\n"
    # unspaced marker candidate with anything before it is prose
    # ("a +b"), not a line start; only run-initial +word/-word fires.
    # Headers are safe: their signs are followed by a sign or space,
    # never directly by a letter.
    fea += f"    sub @guardPrev {plus}' @letters by {plus}.safe;\n"
    fea += f"    sub @guardPrev {hyphen}' @letters by {hyphen}.safe;\n"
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
    # unspaced "+added": Guard has already safed every plus with a
    # preceding glyph, so this only fires at a run/line start
    fea += f"    sub {plus}' @letters by {plus}.addmark;\n"
    fea += f"    sub {plus}.addmark @letters' by @lettersAdd1;\n"
    fea += "  } AddMark;\n"
    fea += "  lookup DelMark {\n"
    fea += f"    sub {hyphen}' {space} @letters by {hyphen}.delmark;\n"
    fea += f"    sub {hyphen}.delmark {space}' by {space}.del0;\n"
    fea += f"    sub {hyphen}' @letters by {hyphen}.delmark;\n"
    fea += f"    sub {hyphen}.delmark @letters' by @lettersDel1;\n"
    fea += "  } DelMark;\n"
    # propagation, one glyph per lookup, capped
    for fam in FAMILIES:
        start = f"{space}.{fam}0" if fam != "hunk" else f"{at}.hunk0"
        fea += (f"  lookup {fam}Prop0 {{ sub {start} @propSrc' "
                f"by @{fam}1; }} {fam}Prop0;\n")
        for n in range(1, CAP):
            fea += (f"  lookup {fam}Prop{n} {{ sub @{fam}{n} @propSrc' "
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
