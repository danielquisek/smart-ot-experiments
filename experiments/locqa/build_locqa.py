#!/usr/bin/env python3
"""SmartOT LocQA: localisation QA (calt + COLR).
Blue highlight: placeholders {name} {count} {0} %s %d %1$s %.2f.
Red: unmatched { with no } before the next space/punctuation (checked
first, lengths 1-10), and stray }. Orange underline: ALL-CAPS words of
4+ letters (untranslated-looking; OK/UI stay clean). Pink band: the
second space of a double space."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os, unicodedata
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, cmap, glyph_for, composite, rect_glyph,
                              frame_glyph, set_colr, rename, letters_of)

BLUE = (0x00, 0x57, 0xB8, 0xFF); LBLUE = (0xD6, 0xE8, 0xFA, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF); ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
PALETTE = [BLUE, LBLUE, RED, ORANGE, PINK]

def build(base_path, out_path, family):
    f = load(base_path)
    letters = letters_of(f)
    upper = [g for cp, g in sorted(cmap(f).items())
             if unicodedata.category(chr(cp)) == "Lu"]
    digits = [glyph_for(f, c) for c in "0123456789"]
    space = glyph_for(f, " ")
    bl, br = glyph_for(f, "{"), glyph_for(f, "}")
    pct, dollar, under, period = (glyph_for(f, c) for c in "%$_.")
    layers = {}

    def twin(g, suffix, idx, style="underline"):
        name = f"{g}.{suffix}"
        if name in f["glyf"]:
            return name
        adv, lsb = f["hmtx"][g]
        if style == "highlight":
            bg = f"{name}bg"
            rect_glyph(f, bg, 0, -120, adv, 760, adv)
            composite(f, name, [(bg, 0, 0), (g, 0, 0)], adv)
            layers[name] = [(bg, 1), (g, idx)]
        else:
            bar = f"{name}bar"
            rect_glyph(f, bar, max(0, lsb-4), -90, adv-lsb+4, -52, adv)
            composite(f, name, [(g, 0, 0), (bar, 0, 0)], adv)
            layers[name] = [(g, idx), (bar, idx)]
        return name

    word_glyphs = letters + digits + [under, glyph_for(f, "-")]
    for g in word_glyphs + [bl, br, pct, dollar, period]:
        twin(g, "blue", 0, "highlight")
        twin(g, "red", 2)
    twin(br, "blueclose", 0, "highlight")
    for g in upper:
        twin(g, "orange", 3)
    # double-space warn space (pink band + red frame/bar, as in Lint)
    sadv = f["hmtx"][space][0]
    rect_glyph(f, "space.warnfill", 4, -140, sadv-4, 620, sadv)
    frame_glyph(f, "space.warnframe", 4, -140, sadv-4, 620, 14, sadv)
    rect_glyph(f, "space.warnbar", 0, -90, sadv, -52, sadv)
    composite(f, "space.warn", [("space.warnframe", 0, 0),
                                ("space.warnbar", 0, 0)], sadv)
    layers["space.warn"] = [("space.warnfill", 4), ("space.warnframe", 2),
                            ("space.warnbar", 2)]

    fea = f"@word = [{' '.join(word_glyphs)}];\n"
    fea += f"@upper = [{' '.join(upper)}];\n@digits = [{' '.join(digits)}];\n"
    fea += f"@upperAll = [{' '.join(upper + [g+'.orange' for g in upper])}];\n"
    blue_cls = [f"{g}.blue" for g in word_glyphs] + [f"{bl}.blue"]
    fea += f"@blue = [{' '.join(blue_cls)}];\n"
    def simple_lookup(name, sources, suffix):
        s = f"lookup {name} {{\n"
        for g in sources:
            s += f"  sub {g} by {g}.{suffix};\n"
        return s + f"}} {name};\n"
    fea += simple_lookup("toBlue", word_glyphs + [bl, br, pct, dollar, period], "blue")
    fea += simple_lookup("toBlueClose", [br], "blueclose")
    fea += simple_lookup("toRed", word_glyphs + [bl, br], "red")
    fea += simple_lookup("toOrange", upper, "orange")
    fea += f"lookup toWarn {{ sub {space} by space.warn; }} toWarn;\n"

    # 1. unmatched {: no } before space / sentence punctuation
    fea += "lookup unmatched {\n"
    punct = [glyph_for(f, c) for c in ".,!?;:"]
    for length in range(0, 11):
        mid = " ".join(["@word' lookup toRed"] * length)
        fea += f"  sub {bl}' lookup toRed {mid} {space};\n".replace("  ", " ")
        for p in punct:
            fea += f"  sub {bl}' lookup toRed {mid} {p};\n".replace("  ", " ")
    fea += "} unmatched;\n"
    # 2. placeholders
    fea += "lookup placeholders {\n"
    fea += f"  sub {bl}' lookup toBlue @word;\n"
    fea += f"  sub {bl}' lookup toRed {br}' lookup toRed;\n"  # {} is empty, not valid
    fea += "  sub @blue @word' lookup toBlue;\n"
    fea += f"  sub @blue {br}' lookup toBlueClose;\n"
    conv = [glyph_for(f, c) for c in "sdfiucxXoeEgG"]
    conv = [g for g in conv if g]
    for c in conv:
        fea += f"  sub {pct}' lookup toBlue {c}' lookup toBlue;\n"
    # %1$s positional
    for c in conv:
        fea += (f"  sub {pct}' lookup toBlue @digits' lookup toBlue "
                f"{dollar}' lookup toBlue {c}' lookup toBlue;\n")
    # %.2f precision
    for c in conv:
        fea += (f"  sub {pct}' lookup toBlue {period}' lookup toBlue "
                f"@digits' lookup toBlue {c}' lookup toBlue;\n")
    fea += "} placeholders;\n"
    # 3. ALL-CAPS 4+: a capital with 3 capitals around it in some position
    fea += "lookup caps {\n"
    fea += "  sub @upper' lookup toOrange @upperAll @upperAll @upperAll;\n"
    fea += "  sub @upperAll @upper' lookup toOrange @upperAll @upperAll;\n"
    fea += "  sub @upperAll @upperAll @upper' lookup toOrange @upperAll;\n"
    fea += "  sub @upperAll @upperAll @upperAll @upper' lookup toOrange;\n"
    fea += "} caps;\n"
    # 4. double space + stray }
    fea += "lookup spacing {\n"
    fea += f"  sub {space} {space}' lookup toWarn;\n"
    fea += f"  sub space.warn {space}' lookup toWarn;\n"
    fea += f"  sub {br}' lookup toRed;\n"
    fea += "} spacing;\n"
    fea += ("feature calt { lookup unmatched; lookup placeholders; "
            "lookup caps; lookup spacing; } calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path

SAMPLES = ["Vítejte, {name}! Máte {count} zpráv.",
           "Soubor %s má %d kB, %1$s hotový.",
           "Chyba: {name chybí a  mezera navíc.",
           "ULOŽIT SOUBOR, ZRUŠIT akci, OK"]
VIDEO = ["Ahoj {name}, %d zpráv", "ULOŽIT  {count}"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT LocQA")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-LocQA.ttf"))
    ap.add_argument("--family", default="SmartOT LocQA")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
