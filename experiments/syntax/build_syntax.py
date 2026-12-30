#!/usr/bin/env python3
"""SmartOT Syntax: code syntax highlighting inside the font (calt + COLR).

Keywords purple, strings green, numbers orange, comments grey. The text
layer is untouched; all of this is contextual substitution + COLR twins.

How it works, and the honest approximations (a font sees a glyph run,
not a language):
- Strings: a quote opens a string only after an operator/bracket/space
  (and, after a space, only if a non-space follows), then a numbered
  state twin (.str1, .str2, ...) propagates green one glyph per lookup
  up to a cap of 40 glyphs. Either quote type closes either. Escapes
  (\\") are not understood, a string longer than the cap stops being
  green and its closing quote may then be mistaken for an opening one,
  and a quote glued to a word (return"x") does not open a string.
  Concatenated strings ("a""b") only colour the first span.
  Apostrophes inside words (don't) do not open one either.
- Comments: # or // greys the following glyphs via the same numbered
  propagation, capped at 48 glyphs, because the font cannot see line
  ends -- in flowing text the grey simply runs out after the cap.
  Strings are resolved first, so a quoted span inside a comment stays
  green and breaks the grey chain; a # inside a string stays green.
  // is always a comment (floor division and URLs included).
- Keywords: a fixed list, exact case, matched as whole words. Word
  characters after the first are pre-marked .safe, so "define" and
  "xdef" do not light up. A keyword at the very end of a shaping run
  needs a following boundary glyph (space/punctuation) to trigger.
- Numbers: decimal digits (with . or , between digits) orange.
  Hex, exponents and the minus sign are not understood.
- String/comment spans cover printable ASCII only; an accented letter
  inside one breaks the propagation chain.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename, fea_class

PURPLE = (0x6D, 0x28, 0xD9, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
GREY = (0x6B, 0x72, 0x80, 0xFF)
PALETTE = [PURPLE, GREEN, ORANGE, GREY]
KW, STR, NUM, CMT = 0, 1, 2, 3

KEYWORDS = ["def", "return", "if", "else", "for", "while", "class",
            "import", "from", "function", "const", "let", "var", "new",
            "true", "false", "null", "None", "True", "False", "print"]
STR_CAP = 40
CMT_CAP = 48


def build_syntax(base_path, out_path, family):
    f = load(base_path)
    layers = {}

    def twin(g, suffix, idx=None):
        name = f"{g}.{suffix}"
        if name not in f["glyf"]:
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            if idx is not None:
                layers[name] = [(name, idx)]
        return name

    charset = [glyph_for(f, c) for c in string.printable[:95]]
    charset = [g for g in charset if g]
    quotes = [glyph_for(f, '"'), glyph_for(f, "'")]
    str_target = [g for g in charset if g not in quotes]
    space = glyph_for(f, " ")
    non_space = [g for g in charset if g != space]

    # --- twins -------------------------------------------------------
    for n in range(1, STR_CAP + 1):
        for g in str_target:
            twin(g, f"str{n}", STR)
    for q in quotes:
        twin(q, "stropen", STR)
        twin(q, "strend", STR)
    for n in range(1, CMT_CAP + 1):
        for g in charset:
            twin(g, f"cmt{n}", CMT)
    twin(glyph_for(f, "#"), "cmt0", CMT)
    twin(glyph_for(f, "/"), "cmt0", CMT)

    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_"]
    for g in word_chars:
        twin(g, "safe")
    kw_letters = sorted({glyph_for(f, c) for w in KEYWORDS for c in w})
    for g in kw_letters:
        twin(g, "kw", KW)
    digits = [glyph_for(f, str(d)) for d in range(10)]
    for g in digits + [glyph_for(f, "."), glyph_for(f, ",")]:
        twin(g, "num", NUM)

    # --- feature -----------------------------------------------------
    fea = ""
    fea += fea_class("strTarget", str_target)
    fea += fea_class("nonSpace", non_space)
    for n in range(1, STR_CAP + 1):
        fea += fea_class(f"str{n}", [f"{g}.str{n}" for g in str_target])
    fea += fea_class("strOpen", [f"{q}.stropen" for q in quotes])
    fea += fea_class("strAll", [f"{q}.stropen" for q in quotes] +
                     [f"{g}.str{n}" for n in range(1, STR_CAP + 1)
                      for g in str_target])
    fea += fea_class("cmtTarget", charset)
    for n in range(1, CMT_CAP + 1):
        fea += fea_class(f"cmt{n}", [f"{g}.cmt{n}" for g in charset])
    fea += fea_class("wordPlain", word_chars)
    fea += fea_class("wordSafe", [f"{g}.safe" for g in word_chars])
    fea += fea_class("wordAll", word_chars + [f"{g}.safe" for g in word_chars])
    fea += fea_class("digitPlain", digits)
    fea += fea_class("digitSafe", [f"{g}.safe" for g in digits])
    fea += fea_class("digitNum", [f"{g}.num" for g in digits])

    # A quote opens after an operator/bracket, or after a space when a
    # non-space follows (so a closing quote after a space, "hi ", is
    # not mistaken for an opening one).
    op_boundary = [glyph_for(f, c) for c in "([{=:;,+-*/<>|&%^~)]}"]
    fea += fea_class("opBoundary", op_boundary)

    fea += "feature calt {\n"
    # strings: open, propagate, close.
    fea += "  lookup StrOpen {\n"
    for q in quotes:
        fea += f"    sub @opBoundary {q}' by {q}.stropen;\n"
        fea += f"    sub {space} {q}' @nonSpace by {q}.stropen;\n"
    fea += "  } StrOpen;\n"
    fea += "  lookup StrProp0 { sub @strOpen @strTarget' by @str1; } StrProp0;\n"
    for n in range(1, STR_CAP):
        fea += (f"  lookup StrProp{n} "
                f"{{ sub @str{n} @strTarget' by @str{n + 1}; }} StrProp{n};\n")
    fea += "  lookup StrClose {\n"
    for q in quotes:
        fea += f"    sub @strAll {q}' by {q}.strend;\n"
    fea += "  } StrClose;\n"

    # comments: # anywhere, // anywhere; propagate grey to the cap.
    hash_g, slash_g = glyph_for(f, "#"), glyph_for(f, "/")
    fea += "  lookup CmtStart {\n"
    fea += f"    sub {hash_g}' by {hash_g}.cmt0;\n"
    fea += f"    sub {slash_g}' {slash_g} by {slash_g}.cmt0;\n"
    fea += "  } CmtStart;\n"
    fea += (f"  lookup CmtProp0 {{ sub [{hash_g}.cmt0 {slash_g}.cmt0] "
            f"@cmtTarget' by @cmt1; }} CmtProp0;\n")
    for n in range(1, CMT_CAP):
        fea += (f"  lookup CmtProp{n} "
                f"{{ sub @cmt{n} @cmtTarget' by @cmt{n + 1}; }} CmtProp{n};\n")

    # protect non-initial word characters, then whole-word keywords.
    fea += "  lookup SafeMark { sub @wordAll @wordPlain' by @wordSafe; } SafeMark;\n"
    boundary = [glyph_for(f, c) for c in " .,!?;:)]}([{=<>+-*/%|&^~"]
    boundary += quotes + [f"{q}.stropen" for q in quotes]
    boundary += [f"{hash_g}.cmt0", f"{slash_g}.cmt0"]
    fea += fea_class("kwBoundary", boundary)
    words = sorted(KEYWORDS, key=len, reverse=True)
    half = (len(words) + 1) // 2
    for chunk_i, chunk in enumerate((words[:half], words[half:])):
        fea += f"  lookup Keywords{chunk_i} {{\n"
        for w in chunk:
            gs = [glyph_for(f, c) for c in w]
            for i, g in enumerate(gs):
                before = " ".join(f"{x}.kw" for x in gs[:i])
                cur = g if i == 0 else f"{g}.safe"
                after = " ".join(f"{x}.safe" for x in gs[i + 1:])
                ctx = " ".join(x for x in (before, f"{cur}'", after) if x)
                fea += f"    sub {ctx} @kwBoundary by {g}.kw;\n"
        fea += f"  }} Keywords{chunk_i};\n"

    # numbers: word-initial digits, then safe digits / separators.
    fea += "  lookup NumStart { sub @digitPlain' by @digitNum; } NumStart;\n"
    fea += "  lookup NumRest {\n"
    fea += "    sub @digitNum @digitSafe' by @digitNum;\n"
    for sep in (".", ","):
        sg = glyph_for(f, sep)
        fea += f"    sub @digitNum {sg}' @digitNum by {sg}.num;\n"
    fea += "  } NumRest;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Syntax")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Syntax.ttf"))
    ap.add_argument("--family", default="SmartOT Syntax")
    args = ap.parse_args()
    print(build_syntax(args.base, args.out, args.family))
