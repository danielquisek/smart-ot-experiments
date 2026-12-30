#!/usr/bin/env python3
"""SmartOT DataPlot: type a chart into ordinary text.

Original implementation inspired by the idea of inline chart fonts.
bars[20,55,80] draws an absolute 0–100 bar series; line[10,40,25]
draws a continuous sparkline; ring[73] draws a circular percentage.
No parser/rendering script at runtime. GSUB validates explicit, closed
expressions, changes tokens to chart glyphs, and restores unmatched tokens.
The underlying characters, including the brackets, never change.

The two real gvar axes affect the charts only: wdth 75–125 changes
horizontal dimensions and advance widths; wght 100–900 changes strokes
and bars. Inter prose stays at the regular base. Bars and rings have
integer resolution; line values are rounded to the closest 5 percentage
points, which keeps the segment table small.

Limits: lowercase keywords, no internal spaces or leading zeroes, 1–12
integer values 0–100 for bars/line, 1 value for ring. An incomplete,
out-of-range, overlong or malformed expression remains literal. The
whole expression must be shaped in one run (avoid line/style breaks).
"""
import argparse
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from smartot_helpers import add_glyph, glyph_for, letters_of, load, rename

ADV_BAR, ADV_LINE = 220, 260
Y_BAR, H_BAR = 65, 650
Y_LINE, H_LINE = 105, 600
RING_CX, RING_CY, RING_R = 350, 370, 310
WEIGHT_THICKNESS = (28, 54, 100)
BAR_WIDTH = (82, 138, 184)
RING_WIDTH = (52, 94, 155)


def polygon(pen, points):
    pts = [(round(x), round(y)) for x, y in points]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def rect(pen, x0, y0, x1, y1):
    polygon(pen, [(x0,y0),(x1,y0),(x1,y1),(x0,y1)])


def circle(pen, cx, cy, r):
    polygon(pen, [(cx+r*math.cos(2*math.pi*i/32),
                   cy+r*math.sin(2*math.pi*i/32)) for i in range(32)])


def arc(pen, start, end, outer, inner):
    """Fixed-radius annular sector, clockwise from 12 o'clock."""
    if end <= start:
        return
    steps = max(1, math.ceil((end-start)*72))
    def pts(r):
        return [(RING_CX+r*math.sin(2*math.pi*(start+(end-start)*i/steps)),
                 RING_CY+r*math.cos(2*math.pi*(start+(end-start)*i/steps)))
                for i in range(steps+1)]
    if end-start == 1:
        polygon(pen, pts(outer)[:-1])
        polygon(pen, list(reversed(pts(inner)[:-1])))
    else:
        polygon(pen, pts(outer)+list(reversed(pts(inner))))


def make_outline(draw, weight):
    pen = TTGlyphPen(None)
    draw(pen, weight)
    return pen.glyph()


def token(v):
    return f"plot.num{v:03}"


def bar(v):
    return f"plot.bar{v:03}"


def ring(v):
    return f"plot.ring{v:03}"


def segment(a,b):
    return f"plot.seg{a:03}_{b:03}"


def point(a):
    return f"plot.point{a:03}"


def q(v):
    return min(100, ((v+2)//5)*5)


def build_data_plot(base_path, out_path, family):
    f = load(base_path)
    assert f["head"].unitsPerEm == 1000
    variations = {}
    glyf = f["glyf"]

    def variable_glyph(name, adv, draw):
        """Generate gvar deltas while keeping the left phantom at x=0.

        Width changes x coordinates and the right phantom (advance).
        Weight changes stroke geometry only. Their independent deltas
        remain compatible at all corners of the design space.
        """
        default = make_outline(draw, 1)
        default.recalcBounds(glyf)
        add_glyph(f, name, default, adv, getattr(default,"xMin",0))
        coords = list(default.coordinates) if hasattr(default,"coordinates") else []
        var = []
        for value, support in ((0.75,(-1,-1,0)),(1.25,(0,1,1))):
            delta = [(round(x*value)-x,0) for x,y in coords]
            delta += [(0,0),(round(adv*value)-adv,0),(0,0),(0,0)]
            var.append(TupleVariation({"wdth":support},delta))
        for weight, support in ((0,(-1,-1,0)),(2,(0,1,1))):
            other = make_outline(draw, weight)
            oc = list(other.coordinates) if hasattr(other,"coordinates") else []
            assert len(oc)==len(coords)
            assert getattr(other,"endPtsOfContours",[])==getattr(default,"endPtsOfContours",[])
            delta = [(xx-x, yy-y) for (x,y),(xx,yy) in zip(coords,oc)] + [(0,0)]*4
            var.append(TupleVariation({"wght":support},delta))
        variations[name] = var

    # Temporary numeric/prefix glyphs are never visible: valid tokens
    # become graphs; any unconsumed token is restored to its input glyphs.
    for v in range(101):
        add_glyph(f,token(v),TTGlyphPen(None).glyph(),0)
    for n in ("bar","line","ring"):
        variable_glyph("plot.start."+n,55,lambda pen,w:None)
    variable_glyph("plot.end",55,lambda pen,w:None)
    variable_glyph("plot.separator",0,lambda pen,w:None)

    for v in range(101):
        def draw_bar(pen, weight, v=v):
            # A continuous thin horizontal datum, even for zero.
            rect(pen,0,Y_BAR-14,ADV_BAR,Y_BAR)
            if v:
                half=BAR_WIDTH[weight]/2
                rect(pen,ADV_BAR/2-half,Y_BAR,ADV_BAR/2+half,
                     Y_BAR+H_BAR*v/100)
        variable_glyph(bar(v),ADV_BAR,draw_bar)
        def draw_ring(pen,weight,v=v):
            fraction=v/100
            arc(pen,0,fraction,RING_R,RING_R-RING_WIDTH[weight])
            arc(pen,fraction,1,RING_R,RING_R-20)
        variable_glyph(ring(v),700,draw_ring)

    for a in range(0,101,5):
        h0=Y_LINE+H_LINE*a/100
        for b in range(0,101,5):
            h1=Y_LINE+H_LINE*b/100
            def draw_segment(pen,weight,h0=h0,h1=h1):
                t=WEIGHT_THICKNESS[weight]/2
                # Extend with a short flat overlap at each join so
                # rasterisation cannot reveal hairline seams between glyphs.
                polygon(pen,[(-8,h0-t),(0,h0-t),(ADV_LINE,h1-t),
                             (ADV_LINE+8,h1-t),(ADV_LINE+8,h1+t),
                             (ADV_LINE,h1+t),(0,h0+t),(-8,h0+t)])
            variable_glyph(segment(a,b),ADV_LINE,draw_segment)
        def draw_point(pen,weight,h0=h0):
            circle(pen,0,h0,WEIGHT_THICKNESS[weight]/2)
        variable_glyph(point(a),70,draw_point)

    # Build small finite-state substitutions: tokenize the number first,
    # activate the prefix only if the entire bracketed list is valid,
    # then propagate from chart glyph to next token. No combinatorial
    # enumeration of datasets. Restore every unmatched temporary token.
    d=[glyph_for(f,str(i)) for i in range(10)]
    lb,rb,comma=[glyph_for(f,c) for c in "[],"]
    word=list(dict.fromkeys(letters_of(f)+d+[glyph_for(f,'_')]))
    names=["bars","line","ring"]
    prefixes={k:[glyph_for(f,c) for c in k]+[lb] for k in names}
    def klass(name,gs):
        return f"@{name} = [{' '.join(dict.fromkeys(gs))}];\n"
    fea=klass("plotDigits",d)+klass("plotNonzero",d[1:])
    fea+=klass("plotLeft",[lb,comma])+klass("plotRight",[rb,comma])
    fea+=klass("plotWord",word)
    fea+=klass("plotNum",[token(v) for v in range(101)])
    fea+=klass("plotBar",[bar(v) for v in range(101)])
    fea+=klass("plotRing",[ring(v) for v in range(101)])
    fea+=klass("plotSeg",[segment(a,b) for a in range(0,101,5) for b in range(0,101,5)])
    fea+=klass("plotPoint",[point(a) for a in range(0,101,5)])
    for a in range(0,101,5):
        fea+=klass("plotQ"+str(a),[token(v) for v in range(101) if q(v)==a])
    fea+="lookup PlotToken3 {\n"
    fea+=f" sub {d[1]} {d[0]} {d[0]} by {token(100)};\n"
    fea+="} PlotToken3;\nlookup PlotToken2 {\n"
    for v in range(10,100):
        fea+=f" sub {d[v//10]} {d[v%10]} by {token(v)};\n"
    fea+="} PlotToken2;\nlookup PlotToken1 {\n"
    for v in range(10):
        fea+=f" sub {d[v]} by {token(v)};\n"
    fea+="} PlotToken1;\nlookup PlotTokenize {\n"
    fea+=f" sub @plotLeft {d[1]}' lookup PlotToken3 {d[0]}' {d[0]}' @plotRight;\n"
    fea+=f" sub @plotLeft @plotNonzero' lookup PlotToken2 @plotDigits' @plotRight;\n"
    fea+=f" sub @plotLeft @plotDigits' lookup PlotToken1 @plotRight;\n"
    fea+="} PlotTokenize;\n"
    for k,out in zip(names,("bar","line","ring")):
        fea+=f"lookup PlotPrefix{out} {{ sub {' '.join(prefixes[k])} by plot.start.{out}; }} PlotPrefix{out};\n"
    fea+="lookup PlotActivate {\n"
    for k in names:
        seq=" ".join(g+"'" for g in prefixes[k])
        fea+=f" ignore sub @plotWord {seq};\n"
    for k,out in zip(names,("bar","line","ring")):
        seq=" ".join([prefixes[k][0]+"' lookup PlotPrefix"+out]+[g+"'" for g in prefixes[k][1:]])
        for n in range(1,2 if k=="ring" else 13):
            tail=(" "+comma+" ").join(["@plotNum"]*n)
            fea+=f" sub {seq} {tail} {rb};\n"
    fea+="} PlotActivate;\nlookup PlotBars {\n"
    fea+=" sub plot.start.bar @plotNum' by @plotBar;\n"
    fea+=f" sub @plotBar {comma} @plotNum' by @plotBar;\n"
    fea+="} PlotBars;\nlookup PlotRings {\n"
    fea+=" sub plot.start.ring @plotNum' by @plotRing;\n"
    fea+="} PlotRings;\nlookup PlotLines {\n"
    for a in range(0,101,5):
        for b in range(0,101,5):
            for prefix in ("plot.start.line",f"@plotSeg {comma}"):
                fea+=f" sub {prefix} @plotQ{a}' {comma} @plotQ{b} by {segment(a,b)};\n"
        for prefix in ("plot.start.line",f"@plotSeg {comma}"):
            fea+=f" sub {prefix} @plotQ{a}' {rb} by {point(a)};\n"
    fea+="} PlotLines;\nlookup PlotPunctuation {\n"
    fea+=f" sub @plotBar {comma}' @plotBar by plot.separator;\n"
    fea+=f" sub @plotSeg {comma}' [@plotSeg @plotPoint] by plot.separator;\n"
    fea+=f" sub [@plotBar @plotRing @plotPoint] {rb}' by plot.end;\n"
    fea+="} PlotPunctuation;\nlookup PlotRestore {\n"
    # GSUB single and multiple substitution cannot coexist in one lookup.
    # Separate the single-digit restores explicitly.
    for v in range(10,101):
        fea+=f" sub {token(v)} by {' '.join(d[int(c)] for c in str(v))};\n"
    fea+="} PlotRestore;\nlookup PlotRestoreSingle {\n"
    for v in range(10):
        fea+=f" sub {token(v)} by {d[v]};\n"
    fea+="} PlotRestoreSingle;\n"
    fea+="feature calt { lookup PlotTokenize; lookup PlotActivate; lookup PlotBars; lookup PlotRings; lookup PlotLines; lookup PlotPunctuation; lookup PlotRestore; lookup PlotRestoreSingle; } calt;\n"
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})

    # Create real variable data on the existing Inter-based static font.
    fb=FontBuilder(font=f)
    fb.setupFvar([("wdth",75,100,125,"Chart width"),
                  ("wght",100,400,900,"Chart weight")],[])
    fb.setupGvar(variations)
    buildStatTable(f,[
        dict(tag="wdth",name="Chart width",ordering=0,
             values=[dict(value=100,name="Normal",flags=2)]),
        dict(tag="wght",name="Chart weight",ordering=1,
             values=[dict(value=400,name="Regular",flags=2)]),
    ])
    rename(f,family)
    f.save(out_path)
    return out_path


def make_proof(font_path, out_path):
    from PIL import Image, ImageDraw, ImageFont
    img=Image.new("RGB",(1280,720),"white")
    draw=ImageDraw.Draw(img)
    title=ImageFont.truetype(font_path,32)
    draw.text((64,45),"SmartOT DataPlot — inline data made of glyphs",font=title,fill=(30,30,30))
    labels=ImageFont.truetype(font_path,22)
    draw.text((64,93),"Type a closed expression, then adjust the chart's width and weight.",
              font=labels,fill=(100,100,100))
    examples=("bars[20,55,80,40,100]","line[10,40,25,90,65]","ring[73]")
    cols=(310,705,1060)
    for x,example in zip(cols,examples):
        draw.text((x,155),example,font=labels,fill=(100,100,100),features=["-calt"])
    for i,(width,weight) in enumerate(((75,100),(100,400),(125,900))):
        y=248+155*i
        draw.line((64,y-36,1216,y-36),fill=(234,234,234),width=1)
        draw.text((64,y+12),f"Width {width}",font=labels,fill=(70,70,70))
        draw.text((64,y+42),f"Weight {weight}",font=labels,fill=(70,70,70))
        font=ImageFont.truetype(font_path,108)
        font.set_variation_by_axes([width,weight])
        for x,example in zip(cols,examples):
            draw.text((x,y),example,font=font,fill=(20,20,20))
    img.save(out_path)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description="Build SmartOT DataPlot")
    ap.add_argument("--base",default=str(HERE.parent.parent/"base"/"SmartOT-Base.ttf"))
    ap.add_argument("--out",default=str(HERE/"SmartOT-DataPlot.ttf"))
    ap.add_argument("--family",default="SmartOT DataPlot")
    ap.add_argument("--proof",action="store_true")
    args=ap.parse_args()
    print(build_data_plot(args.base,args.out,args.family))
    if args.proof: make_proof(args.out,HERE/"proof.png")
