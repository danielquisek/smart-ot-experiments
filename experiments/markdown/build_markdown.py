#!/usr/bin/env python3
"""SmartOT Markdown: a simplified Markdown homage inside the font
(calt + COLR). Not a Markdown renderer -- the source stays visible and
the text layer is untouched; markers dim and spans restyle in place.

- Headings: "# " and "## " restyle the following glyphs bigger,
  faux-bold and coloured (deep blue / teal) via numbered propagation
  twins, capped at 36 glyphs. A font cannot see line starts, so the
  trigger is simply hashes + space anywhere: "a # b" becomes a heading
  too, and "### " is not supported (the third hash starts an H1).
- Bold: **span** -- markers dim grey, inner glyphs faux-bold ink,
  capped at 32 glyphs. The opening ** must not follow a word character
  and must be followed by a non-space, so "** bold **" and intraword
  a**b**c stay plain. Single-asterisk italic is not supported.
- Code: `span` -- crimson on a pale band, capped at 32 glyphs, same
  opening rules as bold. Code is resolved before bold, headings before
  both, so there is no nesting: markup inside a heading or code span
  keeps the outer style.
- Lists: "- " (not after a word character) colours the hyphen orange.
  In flowing text "a - b" triggers it too; the font cannot see lines.
- Spans cover printable ASCII only; an accented letter inside a span
  breaks the propagation chain. A span longer than its cap simply
  stops being styled, and its closing marker may then be misread.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             rect_glyph, set_colr, rename, fea_class)

H1 = (0x0B, 0x3D, 0x91, 0xFF)
H2 = (0x00, 0x7A, 0x7A, 0xFF)
INK = (0x1B, 0x1B, 0x2F, 0xFF)
DIM = (0x9A, 0xA3, 0xB2, 0xFF)
CRIMSON = (0xB8, 0x1B, 0x4A, 0xFF)
PALE = (0xE9, 0xEC, 0xF2, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
PALETTE = [H1, H2, INK, DIM, CRIMSON, PALE, ORANGE]
I_H1, I_H2, I_INK, I_DIM, I_CODE, I_PALE, I_LIST = range(7)

HEAD_CAP = 36
SPAN_CAP = 32


def build_markdown(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    glyphset = f.getGlyphSet()

    def twin(g, suffix, idx=None):
        name = f"{g}.{suffix}"
        if name not in f["glyf"]:
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            if idx is not None:
                layers[name] = [(name, idx)]
        return name

    def faux_bold(g, suffix, idx, scale=1.0, dx=17):
        """Scaled, double-struck copy of g as a single outline glyph."""
        name = f"{g}.{suffix}"
        if name in f["glyf"]:
            return name
        pen = TTGlyphPen(glyphset)
        glyphset[g].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
        glyphset[g].draw(TransformPen(pen, (scale, 0, 0, scale, dx, 0)))
        adv = int(f["hmtx"][g][0] * scale) + dx
        add_glyph(f, name, pen.glyph(), adv)
        if idx is not None:
            layers[name] = [(name, idx)]
        return name

    def banded(g, suffix, idx, bg_idx):
        """Glyph on a pale background band (inline code)."""
        name = f"{g}.{suffix}"
        if name in f["glyf"]:
            return name
        adv = f["hmtx"][g][0]
        bg = f"{name}bg"
        rect_glyph(f, bg, 0, -130, adv, 770, adv)
        composite(f, name, [(bg, 0, 0), (g, 0, 0)], adv)
        layers[name] = [(bg, bg_idx), (g, idx)]
        return name

    charset = [glyph_for(f, c) for c in string.printable[:95]]
    charset = [g for g in charset if g]
    space = glyph_for(f, " ")
    hash_g, star, grave, hyphen = (glyph_for(f, c) for c in "#*`-")
    non_space = [g for g in charset if g != space]
    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_"]

    # heading twins: scaled faux-bold, one family per level
    for suffix, idx, scale in (("ha", I_H1, 1.34), ("hb", I_H2, 1.18)):
        for g in charset:
            faux_bold(g, f"{suffix}base", None, scale=scale,
                      dx=int(17 * scale))
            for n in range(0, HEAD_CAP + 1):
                name = f"{g}.{suffix}{n}"
                composite(f, name, [(f"{g}.{suffix}base", 0, 0)],
                          f["hmtx"][f"{g}.{suffix}base"][0])
                layers[name] = [(name, idx)]
    # bold twins
    bold_target = [g for g in charset if g != star]
    for g in bold_target:
        faux_bold(g, "bdbase", None)
        for n in range(1, SPAN_CAP + 1):
            name = f"{g}.bd{n}"
            composite(f, name, [(f"{g}.bdbase", 0, 0)],
                      f["hmtx"][f"{g}.bdbase"][0])
            layers[name] = [(name, I_INK)]
    twin(star, "bdopen", I_DIM)
    twin(star, "bdclose", I_DIM)
    twin(star, "safe")
    # code twins
    code_target = [g for g in charset if g != grave]
    for g in code_target:
        banded(g, "cdbase", I_CODE, I_PALE)
        for n in range(1, SPAN_CAP + 1):
            name = f"{g}.cd{n}"
            composite(f, name, [(f"{g}.cdbase", 0, 0)],
                      f["hmtx"][f"{g}.cdbase"][0])
            layers[name] = [(f"{g}.cdbasebg", I_PALE), (g, I_CODE)]
    banded(grave, "cdopen", I_DIM, I_PALE)
    banded(grave, "cdclose", I_DIM, I_PALE)
    twin(grave, "safe")
    # list marker
    faux_bold(hyphen, "list", I_LIST)
    twin(hyphen, "safe")

    fea = ""
    fea += fea_class("charset", charset)
    fea += fea_class("nonSpace", non_space)
    fea += fea_class("wordChars", word_chars)
    for suffix in ("ha", "hb"):
        for n in range(0, HEAD_CAP + 1):
            fea += fea_class(f"{suffix}{n}",
                             [f"{g}.{suffix}{n}" for g in charset])
    fea += fea_class("boldTarget", bold_target)
    for n in range(1, SPAN_CAP + 1):
        fea += fea_class(f"bd{n}", [f"{g}.bd{n}" for g in bold_target])
    fea += fea_class("bdAll", [f"{g}.bd{n}" for n in range(1, SPAN_CAP + 1)
                               for g in bold_target])
    fea += fea_class("codeTarget", code_target)
    for n in range(1, SPAN_CAP + 1):
        fea += fea_class(f"cd{n}", [f"{g}.cd{n}" for g in code_target])
    fea += fea_class("cdAll", [f"{g}.cd{n}" for n in range(1, SPAN_CAP + 1)
                               for g in code_target])

    fea += "feature calt {\n"
    # headings first (H2 before H1 so ## is not read as # + #)
    fea += "  lookup Head2Mark {\n"
    fea += f"    sub {hash_g}' {hash_g} {space} by {hash_g}.hb0;\n"
    fea += f"    sub {hash_g}.hb0 {hash_g}' {space} by {hash_g}.hb0;\n"
    fea += f"    sub {hash_g}.hb0 {space}' by {space}.hb0;\n"
    fea += "  } Head2Mark;\n"
    fea += "  lookup Head1Mark {\n"
    fea += f"    sub {hash_g}' {space} by {hash_g}.ha0;\n"
    fea += f"    sub {hash_g}.ha0 {space}' by {space}.ha0;\n"
    fea += "  } Head1Mark;\n"
    for suffix in ("ha", "hb"):
        fea += (f"  lookup {suffix}Prop0 {{ sub {space}.{suffix}0 "
                f"@charset' by @{suffix}1; }} {suffix}Prop0;\n")
        for n in range(1, HEAD_CAP):
            fea += (f"  lookup {suffix}Prop{n} {{ sub @{suffix}{n} "
                    f"@charset' by @{suffix}{n + 1}; }} {suffix}Prop{n};\n")
    # code before bold: markers after a word character are closers, so
    # protect them; an opener must be followed by a non-space.
    fea += "  lookup CodeGuard {\n"
    fea += f"    sub @wordChars {grave}' by {grave}.safe;\n"
    fea += f"    sub @wordChars {star}' by {star}.safe;\n"
    fea += f"    sub @wordChars {hyphen}' by {hyphen}.safe;\n"
    fea += "  } CodeGuard;\n"
    fea += "  lookup CodeOpen {\n"
    fea += f"    sub {grave}' @nonSpace by {grave}.cdopen;\n"
    fea += "  } CodeOpen;\n"
    fea += (f"  lookup cdProp0 {{ sub {grave}.cdopen @codeTarget' "
            f"by @cd1; }} cdProp0;\n")
    for n in range(1, SPAN_CAP):
        fea += (f"  lookup cdProp{n} {{ sub @cd{n} @codeTarget' "
                f"by @cd{n + 1}; }} cdProp{n};\n")
    fea += "  lookup CodeClose {\n"
    fea += f"    sub @cdAll {grave}.safe' by {grave}.cdclose;\n"
    fea += f"    sub @cdAll {grave}' by {grave}.cdclose;\n"
    fea += f"    sub {grave}.cdopen {grave}.safe' by {grave}.cdclose;\n"
    fea += f"    sub {grave}.cdopen {grave}' by {grave}.cdclose;\n"
    fea += "  } CodeClose;\n"
    # bold
    fea += "  lookup BoldOpen {\n"
    fea += f"    sub {star}' {star} @nonSpace by {star}.bdopen;\n"
    fea += f"    sub {star}.bdopen {star}' by {star}.bdopen;\n"
    fea += "  } BoldOpen;\n"
    fea += (f"  lookup bdProp0 {{ sub {star}.bdopen @boldTarget' "
            f"by @bd1; }} bdProp0;\n")
    for n in range(1, SPAN_CAP):
        fea += (f"  lookup bdProp{n} {{ sub @bd{n} @boldTarget' "
                f"by @bd{n + 1}; }} bdProp{n};\n")
    fea += "  lookup BoldClose {\n"
    fea += f"    sub @bdAll {star}.safe' by {star}.bdclose;\n"
    fea += f"    sub @bdAll {star}' by {star}.bdclose;\n"
    fea += f"    sub {star}.bdclose {star}' by {star}.bdclose;\n"
    fea += f"    sub {star}.bdclose {star}.safe' by {star}.bdclose;\n"
    fea += "  } BoldClose;\n"
    # list marker
    fea += "  lookup ListMark {\n"
    fea += f"    sub {hyphen}' {space} @nonSpace by {hyphen}.list;\n"
    fea += "  } ListMark;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Markdown")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Markdown.ttf"))
    ap.add_argument("--family", default="SmartOT Markdown")
    args = ap.parse_args()
    print(build_markdown(args.base, args.out, args.family))
