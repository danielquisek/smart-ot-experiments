#!/usr/bin/env python3
"""PixelCanvas: an 8 × 8 raster painted by ordinary OpenType glyphs.

The exact token pix[dddddddd/dddddddd/…/dddddddd] (eight rows, each
eight digits 0–3) activates a ligature only after its complete grammar
has been matched. A contextual substitution walks the cells in order:
each digit becomes one of four position-specific tiles with zero
advance. The final glyph reserves the canvas width. No whole-picture
glyphs are precomputed, and no application code draws the grid.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import add_glyph, fea_class, glyph_for, letters_of, load, rename, rect_glyph, set_colr

SIZE = 112
GAP = 3
LEFT = 36
BOTTOM = 0
ADVANCE = 8 * SIZE + 2 * LEFT
PALETTE = [(237, 232, 222, 255), (26, 39, 50, 255),
           (230, 82, 49, 255), (244, 186, 73, 255)]

# An original sunrise over a valley, with a reflected band of light.
SAMPLE = "pix[00033000/00333300/00333300/11033110/21111112/22211222/00233000/00033000]"
SECOND = "pix[01100110/12311231/12222221/01222210/00122100/00011000/00000000/00000000]"


def cell(row, col):
    return f"px.r{row}c{col}"


def tile(row, col, color):
    return f"{cell(row,col)}.v{color}"


def rect(pen, x0, y0, x1, y1):
    pen.moveTo((x0, y0))
    pen.lineTo((x1, y0))
    pen.lineTo((x1, y1))
    pen.lineTo((x0, y1))
    pen.closePath()


def build(base, out, family):
    f = load(base)
    assert f["head"].unitsPerEm == 1000
    glyf = f["glyf"]

    for name in ["px.start", "px.end"] + [f"px.sep{r}" for r in range(1,8)]:
        add_glyph(f, name, TTGlyphPen(None).glyph(), ADVANCE if name == "px.end" else 0)

    layers = {}
    for r in range(8):
        for c in range(8):
            x = LEFT + c * SIZE
            y = BOTTOM + (7-r) * SIZE
            shape = cell(r,c) + ".layer"
            rect_glyph(f, shape, x, y, x + SIZE-GAP, y + SIZE-GAP, 0)
            for v in range(4):
                name = tile(r,c,v)
                # Four distinct grayscale fallback shapes; COLRv0 paints
                # every full-size cell in the chosen palette instead.
                pen = TTGlyphPen(None)
                if v == 0:
                    rect(pen, x+46, y+46, x+62, y+62)
                elif v == 1:
                    rect(pen, x, y, x+SIZE-GAP, y+SIZE-GAP)
                elif v == 2:
                    for offs in (0,38,76):
                        rect(pen, x+offs, y, x+offs+24, y+SIZE-GAP)
                else:
                    for offs in (0,38,76):
                        rect(pen, x, y+offs, x+SIZE-GAP, y+offs+24)
                g = pen.glyph()
                g.recalcBounds(glyf)
                add_glyph(f,name,g,0,g.xMin)
                layers[name] = [(shape,v)]
    set_colr(f,layers,PALETTE)

    d = [glyph_for(f,x) for x in "0123"]
    p,i,x,lb,slash,rb = [glyph_for(f,ch) for ch in "pix[/]"]
    word = list(dict.fromkeys(letters_of(f) + [glyph_for(f,ch) for ch in "0123456789_"]))
    fea = "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
    fea += fea_class("PXDigit",d) + fea_class("PXWord",word)
    for r in range(8):
        for c in range(8):
            fea += fea_class(f"PX{r}_{c}", [tile(r,c,v) for v in range(4)])

    # A compact 72-glyph look-ahead: each of the 64 digit positions is
    # a four-glyph class, so it admits 4**64 possible pictures.
    suffix = " ".join(["@PXDigit"]*8)
    suffix = f" {slash} ".join([suffix]*8) + " " + rb
    fea += f"lookup PXPrefix {{ sub {p} {i} {x} {lb} by px.start; }} PXPrefix;\n"
    fea += "lookup PXActivate {\n"
    # Explicit token boundary at both sides, ASCII digits/underscore
    # and Unicode letters do not count as token delimiters.
    context = f"{p}' {i}' {x}' {lb}' {suffix}"
    fea += f" ignore sub @PXWord {context};\n"
    fea += f" ignore sub {context} @PXWord;\n"
    fea += f" sub {p}' lookup PXPrefix {i}' {x}' {lb}' {suffix};\n"
    fea += "} PXActivate;\n"

    fea += "lookup PXDraw {\n"
    prev = "px.start"
    for r in range(8):
        if r:
            fea += f" sub {prev} {slash}' by px.sep{r};\n"
            prev = f"px.sep{r}"
        for c in range(8):
            cls = f"@PX{r}_{c}"
            fea += f" sub {prev} @PXDigit' by {cls};\n"
            prev = cls
    fea += f" sub {prev} {rb}' by px.end;\n"
    fea += "} PXDraw;\n"
    fea += "feature calt { lookup PXActivate; lookup PXDraw; } calt;\n"
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})
    rename(f,family)
    f.save(out)


def make_proof(font_path,out_path):
    from PIL import Image,ImageDraw,ImageFont
    img = Image.new("RGB",(1280,720),(248,246,241))
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path,52)
    label = ImageFont.truetype(font_path,23)
    tiny = ImageFont.truetype(font_path,15)
    canvas = ImageFont.truetype(font_path,360)
    draw.text((64,45),"PixelCanvas",font=title,fill=PALETTE[1])
    draw.text((66,110),"64 editable digits, one pixel image. OpenType only.",font=label,fill=PALETTE[1])
    for n,(x,token,caption) in enumerate([(62,SAMPLE,"01  /  Sunrise"),(485,SECOND,"02  /  Heart")]):
        draw.text((x,535),token,font=canvas,anchor="ls",embedded_color=True,features=["calt"])
        draw.text((x+12,560),caption,font=label,fill=PALETTE[1])
        for r,row in enumerate(token[4:-1].split("/")):
            # Show source text as text, not the rendered artwork.
            draw.text((x+12+(r%4)*93,601+(r//4)*29),row,font=tiny,fill=PALETTE[1],features=["-calt"])
    draw.text((922,177),"Palette",font=label,fill=PALETTE[1])
    for v,color in enumerate(PALETTE):
        y=226+70*v
        draw.rectangle((924,y,976,y+51),fill=color)
        draw.text((991,y+11),str(v),font=label,fill=PALETTE[1])
    img.save(out_path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base",default=ROOT/"base/SmartOT-Base.ttf",type=Path)
    ap.add_argument("--out",default=ROOT/"fonts-ttf/SmartOT-PixelCanvas.ttf",type=Path)
    ap.add_argument("--family",default="SmartOT PixelCanvas")
    ap.add_argument("--proof",action="store_true")
    args = ap.parse_args()
    build(args.base,args.out,args.family)
    if args.proof:
        make_proof(args.out,HERE/"proof.png")
