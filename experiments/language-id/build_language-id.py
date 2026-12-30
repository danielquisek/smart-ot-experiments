#!/usr/bin/env python3
"""SmartOT LanguageID: which language is this sentence? (calt + COLR)

Type a sentence in English, Czech, German, French or Spanish and,
once a characteristic word of one of those languages has been typed
(and finished with a space or punctuation), a little flag chip with
the language code -- EN, CZ, DE, FR, ES -- appears above that word
and the word itself is coloured. One label per sentence: the first
characteristic word wins, and the rest of the sentence is marked
done so later evidence words do not stack up more chips. A full
stop, question mark or exclamation mark resets the font, so the
next sentence is judged afresh. Text is untouched.

Mechanism: three staged lookups in one calt feature. (1) markMid
gives every non-initial letter of a run a .mid twin, so a word
pattern (plain first letter + mid rest + boundary) matches whole
words only. (2) One scan lookup holds, in order, a propagation
rule (a done glyph turns the following glyph done, chaining
rightwards through letters, spaces and commas but stopping at
.!?) and one rule per characteristic word (about 35 per language,
lowercase and Capitalised), swapping the word's letters for
coloured twins -- the first letter also carries the pre-baked flag
chip as COLR layers -- and the following space/comma for a done
twin. Because the scan runs left to right, the first trigger
labels the sentence and propagation then hides every later trigger
word from the patterns. Cross-language homographs (die, was, je,
ne, a, en, si, la, un...) are deliberately left out of the lists.

Honest limits: there is no minimum sentence length as such -- a
single characteristic word plus a space is enough (Bonjour labels
FR) -- but a sentence with no listed word gets no label at all,
however long it is, and the first evidence word decides even if
the rest of the sentence disagrees, so a foreign name, a quotation
or a loanword early in the sentence can mislabel it. Only the five
languages and their listed words are recognised; inflected forms
not in the lists do not count, ALL-CAPS words do not trigger, and
the chip needs about 1.15 em of clear space above the trigger
word. The EN chip flies the red cross of St George (England), not
the Union Jack, which does not survive at chip size.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import (add_glyph, composite, frame_glyph, glyph_for,
                             load, rect_glyph, rename, set_colr)

# Characteristic words per language. Homographs shared between the
# five languages are excluded on purpose (die/was EN-DE, je/ne CZ-FR,
# a/en/si/la/un/de/que FR-ES-CZ, son EN-ES, no EN-ES...).
WORDS = {
    "EN": ("the and is are were with this that have has from they them "
           "then than what when where which would could should there "
           "their about because very much many today tomorrow thank "
           "please hello morning people house because between through "
           "before after").split(),
    "CZ": ("jsem jsi jsme jste jsou není také velmi děkuji prosím ahoj "
           "dnes zítra včera protože když kde kdo proč jak ale nebo ano "
           "tohle škola město řeka příběh dobrý dobrá dobré ráno večer "
           "týden měsíc chci chce byl byla bylo byli máme máte čeština "
           "žluťoučký").split(),
    "DE": ("ich und ist sind nicht auch sehr danke bitte heute morgen "
           "gestern weil wenn wo wer warum wie aber oder ja nein das "
           "der mit von für über schön groß straße mädchen schon noch "
           "immer wieder zwischen während deutsch guten").split(),
    "FR": ("tu nous vous ils elles est sont avec pour dans merci "
           "bonjour demain hier parce quand où qui pourquoi comment "
           "mais oui non très beaucoup aussi toujours jamais chez être "
           "avoir faire aller venir voir savoir maison école français "
           "bonsoir").split(),
    "ES": ("yo tú nosotros vosotros ellos ellas es con para por "
           "gracias hola hoy mañana ayer porque cuando dónde quién "
           "cómo pero sí muy mucho también siempre nunca casa escuela "
           "español está están tiene tienen quiero bueno buena días "
           "señor niño niña").split(),
}
LANG_COLOUR = {
    "EN": (0x00, 0x57, 0xB8, 0xFF),   # blue
    "CZ": (0xD9, 0x2B, 0x2B, 0xFF),   # red
    "DE": (0x9C, 0x6B, 0x00, 0xFF),   # dark gold (readable)
    "FR": (0x00, 0x7A, 0x7A, 0xFF),   # teal
    "ES": (0xE8, 0x6E, 0x00, 0xFF),   # orange
}
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
BLACK = (0x1B, 0x1B, 0x2F, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
GOLD = (0xF2, 0xC2, 0x00, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
FRAME = (0x8A, 0x8F, 0x98, 0xFF)
PALETTE = [LANG_COLOUR[k] for k in ("EN", "CZ", "DE", "FR", "ES")] + \
          [WHITE, BLACK, RED, GOLD, BLUE, FRAME]
I_LANG = {k: i for i, k in enumerate(("EN", "CZ", "DE", "FR", "ES"))}
I_WHITE, I_BLACK, I_RED, I_GOLD, I_BLUE, I_FRAME = range(5, 11)

LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
           "àâäèêëìîïòôöùûüÿñçßæøåÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ")
# glyphs the done-state propagates through (not .!? -- those reset)
CARRY = LETTERS + "0123456789 ,;:()[]{}\"'«»-–—/#$%^*+=<>@~`|\\€£¥©®°•…"

CHIP_Y = 820          # chip bottom, above cap height
FLAG_W, FLAG_H = 460, 300
CODE_SCALE = 0.48


def scaled_twin(f, gname):
    name = f"{gname}.lid42"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(
        TransformPen(pen, (CODE_SCALE, 0, 0, CODE_SCALE, 0, 0)))
    add_glyph(f, name, pen.glyph(),
              int(f["hmtx"][gname][0] * CODE_SCALE))
    return name


def poly_glyph(f, name, pts):
    pen = TTGlyphPen(None)
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0,
                     lsb=int(min(p[0] for p in pts)))


def flag_layers(f, code):
    """Pre-baked flag + code chip as COLR layers above the word."""
    x0, y0 = -40, CHIP_Y + 40
    x1, y1 = x0 + FLAG_W, y0 + FLAG_H
    layers = []
    n = [0]

    def rect(rx0, ry0, rx1, ry1, idx):
        name = f"lid.{code}.r{n[0]}"; n[0] += 1
        layers.append((rect_glyph(f, name, int(rx0), int(ry0), int(rx1), int(ry1), 0), idx))

    rect(x0, y0, x1, y1, I_WHITE)                    # flag field
    w, h = FLAG_W, FLAG_H
    if code == "EN":                                 # St George cross
        rect(x0 + w * 0.43, y0, x0 + w * 0.57, y1, I_RED)
        rect(x0, y0 + h * 0.39, x1, y0 + h * 0.61, I_RED)
    elif code == "CZ":                               # white/red + triangle
        rect(x0, y0, x1, y0 + h // 2, I_RED)
        tri = poly_glyph(f, f"lid.{code}.tri",
                         [(x0, y0), (x0, y1), (x0 + w // 2, (y0 + y1) // 2)])
        layers.append((tri, I_BLUE))
    elif code == "DE":                               # black/red/gold
        rect(x0, y1 - h // 3, x1, y1, I_BLACK)
        rect(x0, y0 + h // 3, x1, y1 - h // 3, I_RED)
        rect(x0, y0, x1, y0 + h // 3, I_GOLD)
    elif code == "FR":                               # blue/white/red
        rect(x0, y0, x0 + w // 3, y1, I_BLUE)
        rect(x0 + 2 * w // 3, y0, x1, y1, I_RED)
    elif code == "ES":                               # red/gold/red 1:2:1
        rect(x0, y1 - h // 4, x1, y1, I_RED)
        rect(x0, y0 + h // 4, x1, y1 - h // 4, I_GOLD)
        rect(x0, y0, x1, y0 + h // 4, I_RED)
    frame = frame_glyph(f, f"lid.{code}.flagframe", x0, y0, x1, y1, 10, 0)
    layers.append((frame, I_FRAME))
    # language code letters right of the flag, baked at final
    # position: COLR v0 layers are drawn at the glyph origin, so a
    # composite layer glyph carrying the offset renders misplaced.
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    x = x1 + 70
    for ch in code:
        g = glyph_for(f, ch)
        small = scaled_twin(f, g)
        lname = f"lid.{code}.code{ch}"
        rec = DecomposingRecordingPen(f.getGlyphSet())
        f.getGlyphSet()[small].draw(rec)
        pen = TTGlyphPen(None)
        rec.replay(TransformPen(pen, (1, 0, 0, 1, int(x), CHIP_Y + 338)))
        glyph = pen.glyph()
        add_glyph(f, lname, glyph, 0)
        glyph.recalcBounds(f["glyf"])
        f["hmtx"][lname] = (0, glyph.xMin)
        layers.append((lname, I_LANG[code]))
        x += f["hmtx"][g][0] * CODE_SCALE
    return layers


def build_language_id(base_path, out_path, family):
    f = load(base_path)
    letters = [glyph_for(f, c) for c in dict.fromkeys(LETTERS)
               if glyph_for(f, c)]
    carry = [glyph_for(f, c) for c in dict.fromkeys(CARRY)
             if glyph_for(f, c)]
    for g in letters:
        composite(f, f"{g}.mid", [(g, 0, 0)], f["hmtx"][g][0])
    # done twins: ink copies the propagation state travels in
    done_of = {}
    for g in carry:
        composite(f, f"{g}.done", [(g, 0, 0)], f["hmtx"][g][0])
        done_of[g] = f"{g}.done"
    for g in letters:
        done_of[f"{g}.mid"] = f"{g}.done"
    layers = {}
    chips = {code: flag_layers(f, code) for code in WORDS}
    # coloured twins per language; first-letter twins carry the chip
    twin_of = {}   # (code, src glyph, is_first) -> twin
    for code in WORDS:
        for g in letters:
            for src, is_first in ((g, True), (f"{g}.mid", False)):
                twin = f"{g}.lid{code}{'F' if is_first else ''}"
                if twin in twin_of.values():
                    pass
                extra = chips[code] if is_first else []
                if twin not in f.getGlyphOrder():
                    composite(f, twin,
                              [(g, 0, 0)] + [(e[0], 0, 0) for e in extra],
                              f["hmtx"][g][0])
                    layers[twin] = [(g, I_LANG[code])] + list(extra)
                twin_of[(code, src)] = twin
    boundary_done = [glyph_for(f, c) for c in " ,;:)]}»\"'-–—/"]
    boundary_done = [b for b in boundary_done if b]
    boundary_end = [glyph_for(f, c) for c in ".!?"]
    done_class = sorted(set(done_of.values()) |
                        {t for t in twin_of.values()})
    any_class = sorted(set(done_of.keys()))
    fea = "@letters = [" + " ".join(letters) + "];\n"
    fea += "@wordAll = [" + " ".join(
        letters + [f"{g}.mid" for g in letters]) + "];\n"
    fea += "@done = [" + " ".join(done_class) + "];\n"
    fea += "@any = [" + " ".join(any_class) + "];\n"
    fea += "lookup markMid {\n" + "".join(
        f"  sub @wordAll {g}' by {g}.mid;\n" for g in letters) + "} markMid;\n"
    fea += "lookup toDone {\n" + "".join(
        f"  sub {src} by {dst};\n" for src, dst in done_of.items()
    ) + "} toDone;\n"
    # one lookup per (language, letter position kind) is wasteful;
    # instead one simple lookup per language mapping every src glyph
    # to its coloured twin, first-letter and mid alike is wrong (chip
    # would repeat), so keep two lookups per language.
    for code in WORDS:
        for kind, first in (("F", True), ("M", False)):
            pairs = []
            for g in letters:
                src = g if first else f"{g}.mid"
                pairs.append(f"  sub {src} by {twin_of[(code, src)]};\n")
            fea += (f"lookup lid{code}{kind} {{\n" + "".join(pairs) +
                    f"}} lid{code}{kind};\n")
    fea += "lookup scan {\n"
    fea += "  sub @done @any' lookup toDone;\n"
    for code, words in WORDS.items():
        for word in words:
            for form in (word, word.capitalize()):
                seq = []
                for wi, ch in enumerate(form):
                    g = glyph_for(f, ch)
                    src = g if wi == 0 else f"{g}.mid"
                    kind = "F" if wi == 0 else "M"
                    seq.append(f"{src}' lookup lid{code}{kind}")
                seq = " ".join(seq)
                fea += (f"  sub {seq} [{' '.join(boundary_done)}]' "
                        f"lookup toDone;\n")
                fea += f"  sub {seq} [{' '.join(boundary_end)}];\n"
    fea += "} scan;\n"
    fea += ("feature calt {\n  lookup markMid;\n  lookup scan;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1250)
    f.save(out_path)
    return out_path


LINES = [
    "The people have a house and the morning is very good.",
    "Děkuji, dnes jsem velmi rád a zítra půjdeme do školy.",
    "Ich bin heute sehr glücklich und morgen gehen wir.",
    "Bonjour, merci beaucoup, nous allons à la maison demain.",
    "Hola, muchas gracias, hoy es un día muy bueno.",
    "Xyzzy plover quux wibble.",
]
SAMPLE = ("The people have a house and the morning is very good. "
          "Děkuji, dnes jsem velmi rád. "
          "Bonjour, merci beaucoup, nous allons à la maison demain.")


def _glyph_polys(f, name):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    pen = DecomposingRecordingPen(f.getGlyphSet())
    f.getGlyphSet()[name].draw(pen)
    polys, cur, start, pos = [], None, None, None

    def quad(p0, p1, p2, n=10):
        return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
                for t in [i / n for i in range(1, n + 1)]]

    def cubic(p0, p1, p2, p3, n=12):
        return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] +
                 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
                 (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] +
                 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1])
                for t in [i / n for i in range(1, n + 1)]]

    for op, args in pen.value:
        if op == "moveTo":
            cur, start, pos = [args[0]], args[0], args[0]
        elif op == "lineTo":
            cur.append(args[0]); pos = args[0]
        elif op == "qCurveTo":
            pts = list(args)
            if pts[-1] is None:
                pts[-1] = start
            for i in range(len(pts) - 1):
                end = pts[i + 1] if i + 2 == len(pts) else (
                    (pts[i][0] + pts[i + 1][0]) / 2,
                    (pts[i][1] + pts[i + 1][1]) / 2)
                cur += quad(pos, pts[i], end)
                pos = end
        elif op == "curveTo":
            cur += cubic(pos, *args); pos = args[-1]
        elif op == "closePath":
            if cur:
                polys.append(cur)
            cur = None
    return polys


def make_proof(font_path, proof_path):
    """Shape with HarfBuzz; rasterise COLR layers from outlines
    (PIL alone renders COLR fonts monochrome)."""
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    f = TTFont(font_path)
    order = f.getGlyphOrder()
    colr = {g: [(layer.name, layer.colorID) for layer in layers]
            for g, layers in f["COLR"].ColorLayers.items()}
    pal = f["CPAL"].palettes[0]
    face = hb.Face(open(font_path, "rb").read())
    hb_font = hb.Font(face)
    img = Image.new("RGB", (1280, 860), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 30), "SmartOT LanguageID — one flag chip per "
              "sentence", font=title, fill=(110, 110, 110))
    size, scale, ss = 44, 44 / 1000, 3
    baselines = [170 + i * 118 for i in range(len(LINES))]
    for line, baseline in zip(LINES, baselines):
        buf = hb.Buffer(); buf.add_str(line); buf.guess_segment_properties()
        hb.shape(hb_font, buf)
        x = 48.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = order[info.codepoint]
            layers = colr.get(name, [(name, None)])
            for layer_glyph, pal_idx in layers:
                colour = ((27, 27, 47) if pal_idx is None or pal_idx == 0xFFFF
                          else (pal[pal_idx].red, pal[pal_idx].green,
                                pal[pal_idx].blue))
                polys = _glyph_polys(f, layer_glyph)
                if not polys:
                    continue
                xs = [p[0] for poly in polys for p in poly]
                ys = [p[1] for poly in polys for p in poly]
                w = max(1, int((max(xs) - min(xs)) * scale * ss) + 2)
                h = max(1, int((max(ys) - min(ys)) * scale * ss) + 2)
                mask = Image.new("L", (w, h), 0)
                for poly in polys:
                    m = Image.new("L", (w, h), 0)
                    ImageDraw.Draw(m).polygon(
                        [((px - min(xs)) * scale * ss,
                          (max(ys) - py) * scale * ss) for px, py in poly],
                        fill=255)
                    mask = ImageChops.difference(mask, m)
                mask = mask.resize((max(1, w // ss), max(1, h // ss)),
                                   Image.LANCZOS)
                layer_img = Image.new("RGB", mask.size, colour)
                img.paste(layer_img,
                          (int(x + (pos.x_offset + min(xs)) * scale),
                           int(baseline - (pos.y_offset + max(ys)) * scale)),
                          mask)
            x += pos.x_advance * scale
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT LanguageID")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-LanguageID.ttf"))
    ap.add_argument("--family", default="SmartOT LanguageID")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print(build_language_id(args.base, args.out, args.family))
    if args.proof:
        print(make_proof(args.out, _os.path.join(_here, "proof.png")))
