#!/usr/bin/env python3
"""Nonogram: a font that computes the row AND column clues of a 5×5 grid.

A complete nono[ddddd/ddddd/ddddd/ddddd/ddddd] token is recognized.
Each five-cell row becomes one of 32 independently prepared row glyphs;
five contextual passes read the bit at a given column from every row.
Each pass substitutes a separator/prefix with the appropriate run-length
clue. GPOS places the row and clue glyphs at their 2D coordinates.
There are 2**25 possible boards, but only 32 patterns for each local row
or column. Text is preserved; disabling calt reveals the original.
"""
import argparse
from itertools import product
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
sys.path.insert(0,str(ROOT/"src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.otlLib.builder import buildSinglePos,buildValue,buildLookup
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import add_glyph, composite, fea_class, glyph_for, letters_of, load, rename, set_colr

SIZE=128
GAP=5
GRID_X=310
CLUE_BASE=650
CLUE_STEP=108
ADVANCE=GRID_X+5*SIZE+38
PALETTE=[(25,43,51,255),(232,230,221,255),(26,108,115,255)]
PATTERNS=["".join(p) for p in product("01",repeat=5)]
SAMPLE="nono[01010/11111/10101/11111/01010]"
SECOND="nono[10101/01010/10101/01010/10101]"


def runs(bits):
    lengths=[len(s) for s in bits.split("0") if s]
    return lengths or [0]


def row(r,bits):
    return f"nono.r{r}.{bits}"


def col(c,bits):
    return f"nono.c{c}.{bits}"


def rect(pen,x0,y0,x1,y1):
    pen.moveTo((round(x0),round(y0)))
    pen.lineTo((round(x1),round(y0)))
    pen.lineTo((round(x1),round(y1)))
    pen.lineTo((round(x0),round(y1)))
    pen.closePath()


def build(base,out,family):
    f=load(base)
    assert f["head"].unitsPerEm==1000
    glyf=f["glyf"]
    glyphset=f.getGlyphSet()
    layers={}
    placements={}

    def draw_layer(name,draw):
        pen=TTGlyphPen(None)
        draw(pen)
        artwork=pen.glyph()
        if artwork.numberOfContours==0:return None
        artwork.recalcBounds(glyf)
        add_glyph(f,name,artwork,0,artwork.xMin)
        return name

    def clue(pen,value,cx,baseline,scale=.12):
        name=glyph_for(f,str(value))
        width=f["hmtx"][name][0]*scale
        glyphset[name].draw(TransformPen(pen,(scale,0,0,scale,cx-width/2,baseline)))

    def finish(name,components,color_layers):
        composite(f,name,[(n,0,0) for n in components],0)
        glyph=glyf[name];glyph.recalcBounds(glyf)
        f["hmtx"][name]=(0,glyph.xMin)
        layers[name]=color_layers

    # Unique artwork per local five-bit pattern, with five position
    # state glyphs referencing it. A row is drawn at y=0 and a column
    # clue at x=0: their actual placement is the custom GPOS lookup.
    for bits in PATTERNS:
        pref="nono.row."+bits
        def cells(pen,filled):
            for c,b in enumerate(bits):
                if (b=="1")==filled:
                    x=GRID_X+c*SIZE
                    rect(pen,x,0,x+SIZE-GAP,SIZE-GAP)
        def empty_fallback(pen):
            for c,b in enumerate(bits):
                if b=="0":
                    x=GRID_X+c*SIZE
                    # Distinguish empty from filled even without COLR.
                    rect(pen,x,0,x+SIZE-GAP,SIZE-GAP)
                    # Reverse winding for the counter; the bounds match
                    # the COLR tile, avoiding clipping in monochrome.
                    t=7
                    pen.moveTo((x+t,t));pen.lineTo((x+t,SIZE-GAP-t))
                    pen.lineTo((x+SIZE-GAP-t,SIZE-GAP-t))
                    pen.lineTo((x+SIZE-GAP-t,t));pen.closePath()
        clues=runs(bits)
        def row_text(pen):
            for i,v in enumerate(reversed(clues)):
                clue(pen,v,GRID_X-51-i*83,25)
        fill=draw_layer(pref+".fill",lambda p:cells(p,True))
        empty=draw_layer(pref+".empty",lambda p:cells(p,False))
        outline=draw_layer(pref+".emptyMono",empty_fallback)
        numbers=draw_layer(pref+".numbers",row_text)
        mono=[n for n in [fill,outline,numbers] if n]
        color=[(n,p) for n,p in [(fill,0),(empty,1),(numbers,2)] if n]
        for r in range(5):
            name=row(r,bits)
            finish(name,mono,color)
            placements[name]=buildValue({"YPlacement":(4-r)*SIZE})
        def col_text(pen):
            for i,v in enumerate(reversed(clues)):
                clue(pen,v,0,CLUE_BASE+i*CLUE_STEP)
        number=draw_layer("nono.col."+bits+".numbers",col_text)
        for c in range(5):
            name=col(c,bits)
            finish(name,[number],[(number,2)])
            placements[name]=buildValue({"XPlacement":GRID_X+c*SIZE+(SIZE-GAP)//2})

    anchors=["nono.start"]+[f"nono.sep{i}" for i in range(1,5)]
    for name in anchors+["nono.end"]:
        add_glyph(f,name,TTGlyphPen(None).glyph(),ADVANCE if name=="nono.end" else 0)
    set_colr(f,layers,PALETTE)
    d=[glyph_for(f,x) for x in "01"]
    n,o,lb,slash,rb=[glyph_for(f,x) for x in "no[/]"]
    word=list(dict.fromkeys(letters_of(f)+[glyph_for(f,x) for x in "0123456789_"]))
    fea="languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
    fea+=fea_class("NDigit",d)+fea_class("NWord",word)
    for r in range(5):
        fea+=fea_class(f"NRow{r}",[row(r,bits) for bits in PATTERNS])
        for c in range(5):
            for b in "01":
                fea+=fea_class(f"NR{r}C{c}B{b}",[row(r,bits) for bits in PATTERNS if bits[c]==b])
    for c in range(5):
        fea+=fea_class(f"NCol{c}",[col(c,bits) for bits in PATTERNS])

    fea+=f"lookup NPrefix {{ sub {n} {o} {n} {o} {lb} by {anchors[0]}; }} NPrefix;\n"
    suffix=f" {slash} ".join([" ".join(["@NDigit"]*5)]*5)+" "+rb
    context=f"{n}' {o}' {n}' {o}' {lb}' {suffix}"
    fea+=f"lookup NActivate {{\n ignore sub @NWord {context};\n ignore sub {context} @NWord;\n"
    fea+=f" sub {n}' lookup NPrefix {o}' {n}' {o}' {lb}' {suffix};\n}} NActivate;\n"
    feature_order=["NActivate"]
    for r in range(5):
        fea+=f"lookup NRowLig{r} {{\n"
        for bits in PATTERNS:
            inputs=" ".join(d[int(b)] for b in bits)
            fea+=f" sub {inputs} by {row(r,bits)};\n"
        fea+=f"}} NRowLig{r};\n"
        # Contextual row ligature; separator is already a state marker.
        fea+=f"lookup NRowPass{r} {{ sub {anchors[r]} @NDigit' lookup NRowLig{r} @NDigit' @NDigit' @NDigit' @NDigit'; }} NRowPass{r};\n"
        feature_order.append(f"NRowPass{r}")
        sep=slash if r<4 else rb
        output=anchors[r+1] if r<4 else "nono.end"
        fea+=f"lookup NSep{r} {{ sub @NRow{r} {sep}' by {output}; }} NSep{r};\n"
        feature_order.append(f"NSep{r}")
    # Each column context uses one bit class from each of the five
    # already-formed row ligatures, and the previous clue state classes.
    for c in range(5):
        fea+=f"lookup NColPass{c} {{\n"
        for bits in PATTERNS:
            parts=[]
            for r in range(5):
                parts.append(f"@NCol{r}" if r<c else anchors[r]+("'" if r==c else ""))
                parts.append(f"@NR{r}C{c}B{bits[r]}")
            parts.append("nono.end")
            fea+=f" sub {' '.join(parts)} by {col(c,bits)};\n"
        fea+=f"}} NColPass{c};\n"
        feature_order.append(f"NColPass{c}")
    fea+="feature calt { "+" ".join(f"lookup {name};" for name in feature_order)+" } calt;\n"
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})
    rename(f,family)

    # Append only our new single-positioning lookup to the base kern
    # features: ordinary kerning/mark tables and all pre-existing
    # lookup indices remain intact; the coverage contains new glyphs only.
    gpos=f["GPOS"].table
    lookup=buildLookup(buildSinglePos(placements,f.getReverseGlyphMap()))
    index=len(gpos.LookupList.Lookup)
    gpos.LookupList.Lookup.append(lookup)
    gpos.LookupList.LookupCount=len(gpos.LookupList.Lookup)
    for feature in gpos.FeatureList.FeatureRecord:
        if feature.FeatureTag=="kern":
            feature.Feature.LookupListIndex.append(index)
            feature.Feature.LookupCount=len(feature.Feature.LookupListIndex)
    f["OS/2"].usWinAscent=max(f["OS/2"].usWinAscent,1100)
    f.save(out)


def make_proof(font,out):
    from PIL import Image,ImageDraw,ImageFont
    img=Image.new("RGB",(1280,720),(248,247,243))
    draw=ImageDraw.Draw(img)
    title=ImageFont.truetype(str(font),50)
    label=ImageFont.truetype(str(font),22)
    tiny=ImageFont.truetype(str(font),18)
    canvas=ImageFont.truetype(str(font),355)
    draw.text((64,45),"Nonogram",font=title,fill=PALETTE[0])
    draw.text((64,110),"25 binary cells → five row clues + five column clues",font=label,fill=PALETTE[0])
    for x,token,caption in [(54,SAMPLE,"01  /  Robot"),(475,SECOND,"02  /  Checkerboard")]:
        draw.text((x,535),token,font=canvas,anchor="ls",
                  embedded_color=True,features=["calt"])
        draw.text((x,563),caption,font=label,fill=PALETTE[0])
        draw.text((x,605),token,font=tiny,fill=PALETTE[0],features=["-calt"])
    draw.text((915,205),"How to read it",font=label,fill=PALETTE[0])
    draw.text((915,253),"Numbers count runs of",font=tiny,fill=PALETTE[0])
    draw.text((915,278),"consecutive filled cells.",font=tiny,fill=PALETTE[0])
    for y,v,text in [(341,1,"1  /  filled"),(404,0,"0  /  empty")]:
        draw.rectangle((915,y,961,y+46),fill=PALETTE[0 if v else 1])
        draw.text((978,y+12),text,font=label,fill=PALETTE[0])
    draw.text((915,485),"Every clue is calculated",font=tiny,fill=PALETTE[0])
    draw.text((915,510),"by the font itself.",font=tiny,fill=PALETTE[0])
    img.save(out)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base",type=Path,default=ROOT/"base/SmartOT-Base.ttf")
    ap.add_argument("--out",type=Path,default=ROOT/"fonts-ttf/SmartOT-Nonogram.ttf")
    ap.add_argument("--family",default="SmartOT Nonogram")
    ap.add_argument("--proof",action="store_true")
    args=ap.parse_args()
    build(args.base,args.out,args.family)
    if args.proof:make_proof(args.out,HERE/"proof.png")
