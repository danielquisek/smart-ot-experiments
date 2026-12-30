#!/usr/bin/env python3
"""SmartOT CapitalQuiz: guess the capital, get a verdict (calt + COLR).

Type a quiz line in the exact form "France = Paris": if the
capital is right the whole line -- country, equals sign and
answer -- turns green as soon as it is complete; finish a wrong
answer with a space or punctuation and it turns red instead. So
"Spain = Lisbon " is red even though Lisbon is a real capital
(Portugal's), and "France = Banana " is red too. The first letter
of the country and of the answer may be lower- or uppercase
("czechia = prague " works); the rest must be lowercase as listed.
Text is untouched -- only the colours change.

Mechanism: five staged lookups in one calt feature, applied by
HarfBuzz in definition order. (1) markQuiz swaps the "=" for an
ink "quiz" twin when a listed country (not glued to a preceding
letter or digit) stands before " = ". (2) propagate turns the
answer word's letters into ink "pending" twins, chaining rightwards
from the quiz equals sign through letters only. (3) green holds one
chained rule per table pair: the exact country, quiz equals and
pending capital followed by a boundary recolours every letter
green. (4) Forty red passes then convert pending letters to red
from the end of the word backwards -- a pending letter touching a
boundary or an already-red letter turns red, one letter per pass --
so any finished answer that was not the right capital ends up red,
whatever word it was, while an unfinished answer (no boundary yet)
stays ink. (5) redCountry recolours the country and equals sign
red when the answer's first letter came out red. Because green
runs before the red passes and consumes the pending letters, a
correct answer can never be repainted red.

Honest limits: only the table below is quizzed -- an unlisted
country, a missing or differently spaced "=" ("France=Paris",
double spaces), an ALL-CAPS country, or a glued-on letter
("xFrance", "France = Paris2") leaves the line plain ink. A
correct capital turns green at once, even at end of text; a wrong
answer only turns red once a trailing space or punctuation is
typed (a newline alone is not a boundary), so a half-typed answer
is never judged. An ALL-CAPS answer counts as wrong and reddens. Spellings are the plain-ASCII English forms in the
table (Reykjavik, Bogota, Kyiv), so an accented or alternative
spelling counts as a wrong answer and turns red once finished. Multiword
countries and capitals in the table work when right ("New Zealand
= Wellington ", "Costa Rica = San Jose "), but a wrong multiword
answer only reddens its first word. A wrong answer longer than
forty letters reddens only its last forty. Countries with
several capitals or disputed ones are left out; Bern (Switzerland)
and Amsterdam (Netherlands) are the conventional quiz answers.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename

# (country, capital) -- plain-ASCII English spellings, Capitalised
# words only; multiword names allowed on either side.
PAIRS = [
    # Europe
    ("France", "Paris"), ("Spain", "Madrid"), ("Portugal", "Lisbon"),
    ("Italy", "Rome"), ("Germany", "Berlin"),
    ("Netherlands", "Amsterdam"), ("Belgium", "Brussels"),
    ("Luxembourg", "Luxembourg"), ("Switzerland", "Bern"),
    ("Austria", "Vienna"), ("Czechia", "Prague"),
    ("Slovakia", "Bratislava"), ("Poland", "Warsaw"),
    ("Hungary", "Budapest"), ("Croatia", "Zagreb"), ("Serbia", "Belgrade"), ("Greece", "Athens"),
    ("Bulgaria", "Sofia"), ("Romania", "Bucharest"),
    ("Ukraine", "Kyiv"),
    ("Belarus", "Minsk"), ("Lithuania", "Vilnius"),
    ("Latvia", "Riga"), ("Estonia", "Tallinn"),
    ("Finland", "Helsinki"), ("Sweden", "Stockholm"),
    ("Norway", "Oslo"), ("Denmark", "Copenhagen"),
    ("Iceland", "Reykjavik"), ("Ireland", "Dublin"),
    ("United Kingdom", "London"), ("Russia", "Moscow"),
    ("Turkey", "Ankara"), # Asia
    ("Kazakhstan", "Astana"), ("Uzbekistan", "Tashkent"),
    ("Mongolia", "Ulaanbaatar"),
    ("China", "Beijing"), ("Japan", "Tokyo"),
    ("South Korea", "Seoul"), ("North Korea", "Pyongyang"),
    ("Vietnam", "Hanoi"),
    ("Thailand", "Bangkok"), ("Malaysia", "Kuala Lumpur"),
    ("Singapore", "Singapore"), ("Indonesia", "Jakarta"),
    ("Philippines", "Manila"), ("India", "New Delhi"), ("Pakistan", "Islamabad"),
    ("Bangladesh", "Dhaka"), ("Nepal", "Kathmandu"),
    ("Afghanistan", "Kabul"),
    ("Iran", "Tehran"), ("Iraq", "Baghdad"),
    ("Saudi Arabia", "Riyadh"), ("Oman", "Muscat"), ("Qatar", "Doha"), ("Kuwait", "Kuwait City"), ("Jordan", "Amman"),
    # Africa
    ("Egypt", "Cairo"), ("Algeria", "Algiers"), ("Morocco", "Rabat"),
    ("Ethiopia", "Addis Ababa"),
    ("Kenya", "Nairobi"), ("Uganda", "Kampala"), ("Ghana", "Accra"), ("Nigeria", "Abuja"),
    ("Niger", "Niamey"),
    ("Angola", "Luanda"),
    ("Mozambique", "Maputo"), ("Madagascar", "Antananarivo"),
    ("Burkina Faso", "Ouagadougou"),
    ("Somalia", "Mogadishu"),
    # Americas
    ("Canada", "Ottawa"), ("United States", "Washington"),
    ("Mexico", "Mexico City"), ("Guatemala", "Guatemala City"),
    ("Costa Rica", "San Jose"), ("Panama", "Panama City"),
    ("Cuba", "Havana"), ("Jamaica", "Kingston"),
    ("Dominican Republic", "Santo Domingo"), ("Colombia", "Bogota"),
    ("Ecuador", "Quito"),
    ("Peru", "Lima"), ("Brazil", "Brasilia"), ("Chile", "Santiago"),
    ("Argentina", "Buenos Aires"), ("Uruguay", "Montevideo"),
    # Oceania
    ("Australia", "Canberra"), ("New Zealand", "Wellington"),
    ("Fiji", "Suva"), ("Papua New Guinea", "Port Moresby"),
    ("Samoa", "Apia"), ("Tonga", "Nukualofa"),
    ("Vanuatu", "Port Vila"), ("Solomon Islands", "Honiara"),
]
assert len({c for c, _ in PAIRS}) == len(PAIRS), "duplicate country"
assert all(all(ch.isascii() and (ch.isalpha() or ch == " ")
               for ch in name) for pair in PAIRS for name in pair)

GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
           "äöüßàâçèêëîïôùûÿñøåæœãÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ"
           "αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
           "абвгдежзийклмнопрстуфхцчшщъыьэюяАБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ")
RED_PASSES = 40        # longest wrong answer fully reddened


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def fix_lsbs(f):
    """COLR layer glyphs are positioned by their lsb; it must equal
    xMin or renderers (FreeType) shift the layer."""
    for name in list(f.getGlyphOrder()):
        if "." not in name:
            continue
        g = f["glyf"][name]
        g.recalcBounds(f["glyf"])
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def build_capital_quiz(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    # verdict twins (COLR) and ink state twins (pending / quiz)
    for ch in LETTERS + "=":
        g = glyph_for(f, ch)
        if not g:
            continue
        adv = f["hmtx"][g][0]
        for suffix, idx in (("green", 0), ("red", 1)):
            name = f"{g}.{suffix}"
            composite(f, name, [(g, 0, 0)], adv)
            layers[name] = [(g, idx)]
        if ch != "=":
            composite(f, f"{g}.pend", [(g, 0, 0)], adv)
    equal = glyph_for(f, "=")
    composite(f, f"{equal}.quiz", [(equal, 0, 0)], f["hmtx"][equal][0])
    space = glyph_for(f, " ")
    # empty twin so spaces inside a verdict line can join the marked
    # run (feaLib allows only one contiguous run of marked glyphs)
    from fontTools.ttLib.tables._g_l_y_f import Glyph
    empty = Glyph()
    empty.numberOfContours = 0
    add_glyph(f, f"{space}.verdict", empty, f["hmtx"][space][0])

    def g(ch):
        return glyph_for(f, ch)

    boundary = [g(c) for c in " .,;:!?)]}\"'/-–—”’"]
    guard = [g(c) for c in LETTERS + "0123456789"]
    guard = [x for x in guard if x]
    boundary = [x for x in boundary if x]
    fea = "@guard = [" + " ".join(guard) + "];\n"
    fea += "@boundary = [" + " ".join(boundary) + "];\n"
    fea += "@letter = [" + " ".join(g(c) for c in LETTERS if g(c)) + "];\n"
    fea += "@pending = [" + " ".join(g(c) + ".pend" for c in LETTERS if g(c)) + "];\n"
    fea += "@redLetter = [" + " ".join(g(c) + ".red" for c in LETTERS if g(c)) + "];\n"
    fea += ("@redOrBoundary = [" + " ".join(
        boundary + [g(c) + ".red" for c in LETTERS if g(c)]) + "];\n")
    # word-initial letter classes: either case, plain or pending
    for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        fea += f"@cap{ch} = [{g(ch)} {g(ch.lower())}];\n"
        fea += (f"@pend{ch} = [{g(ch)}.pend {g(ch.lower())}.pend];\n")

    def seq(name, kind, mark=None, mark_first=False):
        """fea sequence for a country/capital name.

        kind "plain": plain glyphs (word initials either case).
        kind "answer": first word pending twins (propagation only
        reaches the first word), later words plain.
        mark: nested lookup name applied to every letter, or None.
        """
        toks = []
        for wi, word in enumerate(name.split(" ")):
            if wi:
                toks.append(space + (f"' lookup {mark}" if mark else ""))
            for li, ch in enumerate(word):
                if li == 0:
                    if kind == "answer" and wi == 0:
                        tok = f"@pend{ch}"
                    else:
                        tok = f"@cap{ch}"
                elif kind == "answer" and wi == 0:
                    tok = g(ch) + ".pend"
                else:
                    tok = g(ch)
                if mark:
                    tok += f"' lookup {mark}"
                elif mark_first and wi == 0 and li == 0:
                    tok += "'"
                toks.append(tok)
        return " ".join(toks)

    # simple substitution lookups used as nested lookups
    fea += "lookup toPending {\n" + "".join(
        f"  sub {g(c)} by {g(c)}.pend;\n" for c in LETTERS if g(c)
    ) + "} toPending;\n"
    for lookup, suffix in (("toGreen", "green"), ("toRed", "red")):
        fea += f"lookup {lookup} {{\n"
        for c in LETTERS:
            if not g(c):
                continue
            fea += f"  sub {g(c)} by {g(c)}.{suffix};\n"
            fea += f"  sub {g(c)}.pend by {g(c)}.{suffix};\n"
        fea += f"  sub {equal}.quiz by {equal}.{suffix};\n"
        fea += f"  sub {space} by {space}.verdict;\n"
        fea += f"}} {lookup};\n"

    # (1) mark the equals sign of a listed country
    fea += "lookup markQuiz {\n"
    for country, _ in PAIRS:
        fea += (f"  ignore sub @guard {seq(country, 'plain')} "
                f"{space} {equal}';\n")
    for country, _ in PAIRS:
        fea += (f"  sub {seq(country, 'plain')} {space} {equal}' "
                f"by {equal}.quiz;\n")
    fea += "} markQuiz;\n"
    # (2) pending state chains through the answer word
    fea += ("lookup propagate {\n"
            f"  sub {equal}.quiz {space} @letter' lookup toPending;\n"
            "  sub @pending @letter' lookup toPending;\n"
            "} propagate;\n")
    # (3) correct pairs turn green, at a boundary or end of text
    fea += "lookup green {\n"
    for country, capital in PAIRS:
        fea += (f"  sub {seq(country, 'plain', 'toGreen')} "
                f"{space}' lookup toGreen "
                f"{equal}.quiz' lookup toGreen "
                f"{space}' lookup toGreen "
                f"{seq(capital, 'answer', 'toGreen')} @boundary;\n")
    for country, capital in PAIRS:
        fea += (f"  ignore sub {seq(country, 'plain', mark_first=True)} "
                f"{space} {equal}.quiz {space} "
                f"{seq(capital, 'answer')} [@guard @pending];\n")
        fea += (f"  sub {seq(country, 'plain', 'toGreen')} "
                f"{space}' lookup toGreen "
                f"{equal}.quiz' lookup toGreen "
                f"{space}' lookup toGreen "
                f"{seq(capital, 'answer', 'toGreen')};\n")
    fea += "} green;\n"
    # (4) red conversion, one letter per pass from the word's end
    for i in range(RED_PASSES):
        fea += (f"lookup redPass{i} {{\n"
                "  sub @pending' lookup toRed @redOrBoundary;\n"
                f"}} redPass{i};\n")
    # (5) country + equals follow a red answer
    fea += "lookup redCountry {\n"
    for country, _ in PAIRS:
        fea += (f"  sub {seq(country, 'plain', 'toRed')} "
                f"{space}' lookup toRed "
                f"{equal}.quiz' lookup toRed {space} @redLetter;\n")
    fea += "} redCountry;\n"
    fea += ("feature calt {\n  lookup markQuiz;\n  lookup propagate;\n"
            "  lookup green;\n"
            + "".join(f"  lookup redPass{i};\n" for i in range(RED_PASSES))
            + "  lookup redCountry;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [GREEN, RED])
    fix_component_flags(f)
    fix_lsbs(f)
    for glyph in f["glyf"].glyphs.values():
        if not getattr(glyph, "components", None) and \
                getattr(glyph, "numberOfContours", 0) == 0:
            glyph.numberOfContours = 0   # empty glyphs, for WOFF2
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = ["France = Paris ", "Spain = Lisbon ",
         "czechia = prague ", "Japan = Seoul ",
         "Atlantis = Paris "]
SAMPLE = "France = Paris \nSpain = Lisbon "


def make_proof(font_path, proof_path):
    """Shape with HarfBuzz; draw glyph outlines with COLR colours
    into SVG, rasterised by resvg (PIL alone renders COLR fonts
    monochrome)."""
    import io

    import resvg_py
    import uharfbuzz as hb
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFont

    tt = TTFont(font_path)
    palette = [(c.red, c.green, c.blue) for c in tt["CPAL"].palettes[0]]
    colr = {name: [(layer.name, layer.colorID) for layer in layers]
            for name, layers in tt["COLR"].ColorLayers.items()}
    glyphset = tt.getGlyphSet()
    face = hb.Face(open(font_path, "rb").read())
    hb_font = hb.Font(face)
    size, scale = 64, 64 / 1000
    img = Image.new("RGB", (1280, 150 + len(LINES) * 118), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 34), "SmartOT CapitalQuiz — green if right, "
              "red if wrong", font=title, fill=(110, 110, 110))
    for i, line in enumerate(LINES):
        baseline = 190 + i * 118
        buf = hb.Buffer()
        buf.add_str(line)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf, {"calt": True})
        parts = ['<svg xmlns="http://www.w3.org/2000/svg" '
                 'width="1184" height="110">']
        x = 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = hb_font.get_glyph_name(info.codepoint)
            for layer_name, color_id in colr.get(name, [(name, 0xFFFF)]):
                fill = ("#1b1b2f" if color_id == 0xFFFF else
                        "rgb(%d,%d,%d)" % palette[color_id])
                pen = SVGPathPen(glyphset)
                glyphset[layer_name].draw(pen)
                d = pen.getCommands()
                if d:
                    parts.append(
                        f'<path d="{d}" fill="{fill}" '
                        f'transform="translate({x + pos.x_offset * scale:.2f} '
                        f'{82 - pos.y_offset * scale:.2f}) '
                        f'scale({scale:.5f} {-scale:.5f})"/>')
            x += pos.x_advance * scale
        parts.append("</svg>")
        png = resvg_py.svg_to_bytes(svg_string="".join(parts))
        line_img = Image.open(io.BytesIO(bytes(png))).convert("RGBA")
        img.paste(line_img, (48, baseline - 82), line_img)
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT CapitalQuiz")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-CapitalQuiz.ttf"))
    ap.add_argument("--family", default="SmartOT CapitalQuiz")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print(build_capital_quiz(args.base, args.out, args.family))
    if args.proof:
        print(make_proof(args.out, _os.path.join(_here, "proof.png")))
