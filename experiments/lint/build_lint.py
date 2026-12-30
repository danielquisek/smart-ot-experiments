#!/usr/bin/env python3
"""SmartOT Lint: Czech typographic checks flag themselves (calt + COLR).

Flags, in red with a pink band behind a flagged space: a single-letter
preposition/conjunction (v k s z o u a i, either case) followed by a
regular space instead of a non-breaking space; a double space; a space
before closing punctuation or after an opening bracket; a straight
double quote (Czech wants \u201e \u201c); a hyphen used as a dash
(spaced, or in a digit range); three dots instead of an ellipsis;
missing space after , ; : or after a full stop before a capital; and a
digit glued to K\u010d (400K\u010d). Correct text (non-breaking space
after the preposition, proper quotes/dashes) stays ink. Text layer
untouched.

Limits: pattern rules, not a grammar checker. A single letter at the
start of a word is protected by lookback, but unusual cases (initials,
abbreviations, code, URLs) can false-flag; only the checks listed
above exist, and only for Czech conventions.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (RED, PINK, load, cmap, glyph_for, composite,
                             rect_glyph, frame_glyph, set_colr, rename,
                             letters_of, fea_class)


def build_lint(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    prep_chars = "vkszo uai".replace(" ", "") + "VKSZO UAI".replace(" ", "")
    prep = [glyph_for(f, c) for c in prep_chars]
    prep = [g for g in prep if g]
    letters = letters_of(f)
    digits = [glyph_for(f, c) for c in "0123456789"]
    quotes = [glyph_for(f, c) for c in "„“‚‘«\"'("]
    quotes = [g for g in quotes if g]
    space = glyph_for(f, " ")
    space_adv = f["hmtx"][space][0]

    # warn variants: letter + underline bar (mono fallback), COLR paints letter+bar red
    bar_y = -int(0.09 * upm)
    bar_t = max(20, int(0.035 * upm))
    layers = {}
    for g in prep:
        adv, lsb = f["hmtx"][g]
        bar = f"{g}.warnbar"
        rect_glyph(f, bar, lsb, bar_y, adv - lsb if adv - lsb > lsb else adv, bar_y + bar_t, adv)
        warn = f"{g}.warn"
        composite(f, warn, [(g, 0, 0), (bar, 0, 0)], adv)
        layers[warn] = [(g, 0), (bar, 0)]
        # protected (word-final) twin: identical rendering
        composite(f, f"{g}.safe", [(g, 0, 0)], adv)
    # space.warn: pink band behind (COLR), thin frame outline (mono fallback)
    inset = max(4, int(0.004 * upm))
    fill = "space.warnfill"
    rect_glyph(f, fill, inset, -int(0.14 * upm), space_adv - inset,
               int(0.62 * upm), space_adv)
    frame_glyph(f, "space.warnframe", inset, -int(0.14 * upm), space_adv - inset,
                int(0.62 * upm), max(10, int(0.014 * upm)), space_adv)
    rect_glyph(f, "space.warnbar", 0, bar_y, space_adv, bar_y + bar_t, space_adv)
    composite(f, "space.warn",
              [("space.warnframe", 0, 0), ("space.warnbar", 0, 0)], space_adv)
    layers["space.warn"] = [(fill, 1), ("space.warnframe", 1),  # frame pink in COLR, outline only as mono fallback
                            ("space.warnbar", 0)]

    fea = ""
    fea += fea_class("letters", letters)
    # backtrack for protection must also see already-protected glyphs,
    # otherwise "však" flags its final k (a became a.safe first)
    fea += fea_class("lettersP", letters + [f"{g}.safe" for g in prep])
    fea += fea_class("prep", prep)
    fea += fea_class("next", letters + digits + quotes)
    fea += fea_class("digits", digits)
    fea += "lookup protect {\n"
    for g in prep:
        fea += f"  sub @lettersP {g}' by {g}.safe;\n"
    fea += "} protect;\n"
    fea += "lookup flagPrep {\n"
    for g in prep:
        fea += f"  sub {g} by {g}.warn;\n"
    fea += "} flagPrep;\n"
    fea += f"lookup flagSpace {{ sub {space} by space.warn; }} flagSpace;\n"

    # --- Lint v2: more Czech typographic checks ---
    # warn twins for punctuation that can be flagged
    punct_chars = {'"': "quotedbl", "-": "hyphen", ".": "period",
                   ",": "comma", ";": "semicolon", ":": "colon",
                   "!": "exclam", "?": "question", "'": "quotesingle",
                   ")": "parenright", "(": "parenleft"}
    punct = {}
    for ch in punct_chars:
        g = glyph_for(f, ch)
        if not g:
            continue
        punct[ch] = g
        adv, lsb = f["hmtx"][g]
        bar = f"{g}.warnbar"
        rect_glyph(f, bar, max(0, lsb - 10), bar_y,
                   min(adv, adv - lsb + 10) if adv - lsb > lsb else adv,
                   bar_y + bar_t, adv)
        composite(f, f"{g}.warn", [(g, 0, 0), (bar, 0, 0)], adv)
        layers[f"{g}.warn"] = [(g, 0), (bar, 0)]
    fea += "lookup flagPunct {\n"
    for g in punct.values():
        fea += f"  sub {g} by {g}.warn;\n"
    fea += "} flagPunct;\n"
    upper = [g for cp, g in sorted(cmap(f).items())
             if unicodedata.category(chr(cp)) == "Lu"]
    fea += fea_class("upper", upper)
    closing_punct = [punct[c] for c in ".,!?;:)" if c in punct]
    fea += fea_class("closingPunct", closing_punct)

    rules = []
    # 1. single-letter preposition/conjunction + regular space
    rules.append("  sub @prep' lookup flagPrep space' lookup flagSpace @next;\n")
    # 2. double space: flag the second space
    rules.append("  sub space space' lookup flagSpace;\n")
    # 3. space before closing punctuation (Czech: no space before . , ! ? : ;)
    rules.append("  sub space' lookup flagSpace @closingPunct;\n")
    # 4. space after opening bracket
    if "(" in punct:
        rules.append(f"  sub {punct['(']} space' lookup flagSpace;\n")
    # 5. straight double quote anywhere = should be „ “ in Czech text
    if '"' in punct:
        rules.append(f"  sub {punct['\"']}' lookup flagPunct;\n")
    # 6. hyphen as dash: spaced hyphen, or digit range (should be en dash)
    if "-" in punct:
        h = punct["-"]
        rules.append(f"  sub space {h}' lookup flagPunct space;\n")
        rules.append(f"  sub @digits {h}' lookup flagPunct @digits;\n")
    # 7. three dots instead of ellipsis …
    if "." in punct:
        d = punct["."]
        rules.append(f"  sub {d}' lookup flagPunct {d}' lookup flagPunct {d}' lookup flagPunct;\n")
    # 8. missing space after , ; : before a letter
    for ch in ",;:":
        if ch in punct:
            rules.append(f"  sub {punct[ch]}' lookup flagPunct @letters;\n")
    # 9. missing space after full stop before a capital (Konec.Další)
    if "." in punct:
        rules.append(f"  sub {punct['.']}' lookup flagPunct @upper;\n")
    # 10. digit glued to Kč (400Kč should be 400 Kč)
    k_glyph, ccaron = glyph_for(f, "K"), glyph_for(f, "č")
    if k_glyph and ccaron:
        fea += (f"lookup flagK {{ sub {k_glyph} by {k_glyph}.warn; }} flagK;\n"
                if f"{k_glyph}.warn" in layers else "")
        if f"{k_glyph}.warn" not in layers:
            adv, lsb = f["hmtx"][k_glyph]
            rect_glyph(f, f"{k_glyph}.warnbar", lsb, bar_y, adv - lsb,
                       bar_y + bar_t, adv)
            composite(f, f"{k_glyph}.warn",
                      [(k_glyph, 0, 0), (f"{k_glyph}.warnbar", 0, 0)], adv)
            layers[f"{k_glyph}.warn"] = [(k_glyph, 0),
                                         (f"{k_glyph}.warnbar", 0)]
            fea += f"lookup flagK {{ sub {k_glyph} by {k_glyph}.warn; }} flagK;\n"
        rules.append(f"  sub @digits {k_glyph}' lookup flagK {ccaron};\n")

    fea += ("feature calt {\n"
            "  lookup protect;\n"
            + "".join(rules)
            + "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [RED, PINK])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Lint")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Lint.ttf"))
    ap.add_argument("--family", default="SmartOT Lint")
    args = ap.parse_args()
    print(build_lint(args.base, args.out, args.family))
