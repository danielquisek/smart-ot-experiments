#!/usr/bin/env python3
"""SmartOT LanguageID: nine languages, one flag chip per sentence.

The first recognised whole word followed by a boundary labels the sentence.
An audited, frequency-ranked discriminative vocabulary is shipped as a
reproducible data file; almost all cross-dictionary spellings are excluded.
Lowercase and title case work, with exact diacritics (no accent stripping).
A small reviewed greeting exception preserves the original specimen.

The calt scanner marks word interiors, then recognises the initial letter
against one complete-word lookahead. It propagates the chosen colour through
the word, then a done state through the sentence until .!? reset it. No JS
or runtime dictionary. This is a conservative first-evidence heuristic, not
a statistical language classifier; foreign words or an unsupported language
can still mislabel it. The entire text must shape in one run.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
import json
from pathlib import Path
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen

from smartot_helpers import (add_glyph, composite, frame_glyph, glyph_for,
                             load, rect_glyph, rename, set_colr)

# Legacy cues are inputs to the vocabulary generator, not the live
# rule list. The generator excludes cross-dictionary overlaps except
# narrowly reviewed greetings.
LEGACY_WORDS = {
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
VOCABULARY = Path(__file__).with_name("vocabulary.json")

def word_lists():
    return json.loads(VOCABULARY.read_text(encoding="utf-8"))["words"]

LANG_COLOUR = {
    "EN": (0x00, 0x57, 0xB8, 0xFF),   # blue
    "CZ": (0xD9, 0x2B, 0x2B, 0xFF),   # red
    "DE": (0x9C, 0x6B, 0x00, 0xFF),   # dark gold (readable)
    "FR": (0x00, 0x7A, 0x7A, 0xFF),   # teal
    "ES": (0xE8, 0x6E, 0x00, 0xFF),   # orange
    "PL": (0xA1, 0x25, 0x48, 0xFF),   # burgundy
    "IT": (0x16, 0x70, 0x38, 0xFF),   # green
    "PT": (0x78, 0x3D, 0x87, 0xFF),   # purple
    "NL": (0x38, 0x4B, 0x95, 0xFF),   # indigo
}
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
BLACK = (0x1B, 0x1B, 0x2F, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
GOLD = (0xF2, 0xC2, 0x00, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
GREEN = (0x16, 0x80, 0x3C, 0xFF)
FRAME = (0x8A, 0x8F, 0x98, 0xFF)
PALETTE = list(LANG_COLOUR.values()) + [WHITE, BLACK, RED, GOLD, BLUE, FRAME, GREEN]
I_LANG = {k:i for i,k in enumerate(LANG_COLOUR)}
I_WHITE, I_BLACK, I_RED, I_GOLD, I_BLUE, I_FRAME, I_GREEN = range(len(I_LANG),len(I_LANG)+7)

LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
           "àâäèêëìîïòôöùûüÿñçßæœøåÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆŒØÅ"
           "ąćęłńóśźżĄĆĘŁŃÓŚŹŻãõÃÕĳĲ")
# glyphs the done-state propagates through (not .!? -- those reset)
CARRY = LETTERS + "“”‘’„‚\u00a0\u202f" + "0123456789 ,;:()[]{}\"'«»-–—/#$%^*+=<>@~`|\\€£¥©®°•…"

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
    elif code == "PL":
        rect(x0, y0, x1, y0+h//2, I_RED)
    elif code == "IT":
        rect(x0, y0, x0+w//3, y1, I_GREEN)
        rect(x0+2*w//3, y0, x1, y1, I_RED)
    elif code == "PT":
        rect(x0,y0,x0+w*2//5,y1,I_GREEN)
        rect(x0+w*2//5,y0,x1,y1,I_RED)
        # Simplified armillary sphere, legible at the tiny chip size.
        import math
        cx=x0+w*2/5;cy=y0+h/2;r=h*0.23
        circ=poly_glyph(f,"lid.PT.sphere",[(round(cx+r*math.cos(2*math.pi*i/24)),round(cy+r*math.sin(2*math.pi*i/24))) for i in range(24)])
        layers.append((circ,I_GOLD))
        rect(cx-r/3,cy-r/2,cx+r/3,cy+r/2,I_WHITE)
    elif code == "NL":
        rect(x0,y1-h//3,x1,y1,I_RED)
        rect(x0,y0,x1,y0+h//3,I_BLUE)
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
    WORDS = word_lists()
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
    twin_of = {}   # (code, src glyph) -> twin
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
                    outline=f["glyf"][twin]
                    outline.recalcBounds(f["glyf"])
                    f["hmtx"][twin]=(f["hmtx"][g][0],outline.xMin)
                    layers[twin] = [(g, I_LANG[code])] + list(extra)
                twin_of[(code, src)] = twin
    boundary_done = [glyph_for(f, c) for c in " ,;:)]}»\"”–—/\u00a0\u202f"]
    boundary_done = [b for b in boundary_done if b]
    boundary_end = [glyph_for(f, c) for c in ".!?"]
    done_class = sorted(set(done_of.values()))
    any_class = sorted(set(done_of.keys()))
    # All Unicode letters/marks/numbers in the base are word-like for the
    # left boundary guard. Recognition itself remains the supported Latin
    # spelling alphabet. No prefix match inside a larger word.
    wordlike = {g for cp,g in f.getBestCmap().items()
                if unicodedata.category(chr(cp))[0] in "LMN" or chr(cp) == "_"}
    def klass(name, values):
        return f"@{name} = [{' '.join(dict.fromkeys(values))}];\n"
    fea = klass("wordAll",sorted(wordlike)+[f"{g}.mid" for g in letters])
    fea += klass("done",done_class)+klass("any",any_class)
    fea += klass("boundaryDone",boundary_done)
    fea += klass("boundary",boundary_done+boundary_end)
    fea += klass("mid",[f"{g}.mid" for g in letters])
    fea += "lookup markMid {\n" + "".join(
        f"  sub @wordAll {g}' by {g}.mid;\n" for g in letters) + "} markMid;\n"
    fea += "lookup toDone {\n" + "".join(
        f"  sub {src} by {dst};\n" for src,dst in done_of.items()
    ) + "} toDone;\n"
    for code in WORDS:
        fea += klass("col"+code,[t for (lang,_),t in twin_of.items() if lang==code])
        for kind,first in (("F",True),("M",False)):
            pairs=[]
            for g in letters:
                src=g if first else f"{g}.mid"
                pairs.append(f"  sub {src} by {twin_of[(code,src)]};\n")
            fea += f"lookup lid{code}{kind} {{\n"+"".join(pairs)+f"}} lid{code}{kind};\n"
    # One initial-letter class per lowercase glyph: lowercase and title case
    # share the same lookahead. Mid letters remain literal lower case.
    initial={}
    for word in sorted({w for ws in WORDS.values() for w in ws}):
        ch=word[0]
        if ch not in initial:
            gs=[glyph_for(f,ch),glyph_for(f,ch.upper()) if len(ch.upper())==1 else None]
            gs=[g for g in gs if g]
            initial[ch]="lidInitial"+str(ord(ch))
            fea+=klass(initial[ch],gs)
    fea += "lookup scan useExtension {\n"
    fea += "  sub @done @any' lookup toDone;\n"
    for code in WORDS:
        fea += f"  sub @col{code} @mid' lookup lid{code}M;\n"
        fea += f"  sub @col{code} @boundaryDone' lookup toDone;\n"
    # One context pattern per spelling, rather than duplicating every word
    # for capitalization and boundary, or invoking a lookup for every
    # character. Subtables keep 16-bit layout offsets bounded.
    entries=sorted((word,code) for code,words in WORDS.items() for word in words)
    for i,(word,code) in enumerate(entries):
        if i and i%96==0:fea += "  subtable;\n"
        tail=" ".join(f"{glyph_for(f,ch)}.mid" for ch in word[1:])
        assert all(glyph_for(f,ch) for ch in word)
        fea += f"  sub @{initial[word[0]]}' lookup lid{code}F {tail} @boundary;\n"
    fea += "} scan;\nfeature calt { lookup markMid; lookup scan; } calt;\n"
    addOpenTypeFeaturesFromString(f, fea,tables={"GSUB"})
    set_colr(f, layers, PALETTE)
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1250)
    notice="Vocabulary: filtered AOSP LatinIME dictionaries; Apache 2.0; includes dictionaries © Lexiteria LLC, used by permission. See VOCABULARY.md and AOSP-NOTICE.txt."
    f["name"].setName(notice,10,3,1,0x409)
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


def make_proof(font_path, proof_path):
    """Render the published font directly with HarfBuzz/FreeType (COLR)."""
    from PIL import Image, ImageDraw, ImageFont, features
    if not features.check("raqm"):
        raise RuntimeError("Proof requires Pillow with RAQM shaping")
    img=Image.new("RGB",(1280,720),"white")
    draw=ImageDraw.Draw(img)
    title=ImageFont.truetype(font_path,40)
    caption=ImageFont.truetype(font_path,20)
    text=ImageFont.truetype(font_path,29)
    draw.text((64,45),"SmartOT LanguageID",font=title,fill="#161616",features=["-calt"])
    count=sum(map(len,word_lists().values()))
    draw.text((65,103),f"{count:,} discriminative words across {len(word_lists())} languages · first evidence wins",
              font=caption,fill="#666666",features=["-calt"])
    draw.line((64,143,1216,143),fill="#d7d7d7")
    samples=("Fresh vegetables grow in the garden.","Děkuji, dnes jsem velmi rád.",
             "Ich bin heute sehr glücklich.","Bonjour, merci beaucoup.",
             "Hola, muchas gracias.","Dziękuję za piękne kwiaty.",
             "Buongiorno, come stai?","Obrigado pela sua ajuda.",
             "Goedemorgen, hoe gaat het?","Xyzzy plover quux wibble.")
    for i,line in enumerate(samples):
        x=64+(i//5)*590;y=216+(i%5)*104
        draw.text((x,y),line,font=text,fill="#1b1b2f",anchor="ls",
                  embedded_color=True)
        if i%5!=4:draw.line((x,y+20,x+562,y+20),fill="#eeeeee")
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
