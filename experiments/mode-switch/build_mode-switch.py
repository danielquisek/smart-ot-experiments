#!/usr/bin/env python3
"""ModeSwitch: a discrete variable axis switches a font's *function*.

MODE 0 = ordinary Inter, MODE 1 = TrueType construction, MODE 2 =
spacing metrics. GSUB FeatureVariations replace the calt feature's
lookup list at two disjoint normalized design-space regions.
No interpolated artwork, no alternate Unicode characters, and no
specimen script beyond setting the real axis. Colour layers are drawn
from the actual base outlines and hmtx metrics.
"""
import argparse
import math
import string
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
sys.path.insert(0,str(ROOT/"src"))
from fontTools.ttLib import newTable
from fontTools.ttLib.tables._f_v_a_r import Axis, NamedInstance
from fontTools.varLib.featureVars import addFeatureVariations
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename
from smartot_layout import restore_base_layout

# Foreground ink, light outline fill, handles, on-curve, off-curve,
# dimension guides, positive/negative bearing spans.
PALETTE=[(30,40,47,255),(150,157,160,255),(22,119,150,215),
         (222,66,47,255),(242,176,49,255),(97,108,116,255),
         (45,154,132,215),(222,66,47,215)]
TARGETS=string.ascii_letters+string.digits
SAMPLE="Hamburgefonts 123"


def polygon(pen, points):
    pts=[(round(x),round(y)) for x,y in points]
    pen.moveTo(pts[0])
    for point in pts[1:]: pen.lineTo(point)
    pen.closePath()


def rect(pen,x0,y0,x1,y1):
    if x0>=x1 or y0>=y1: return
    polygon(pen,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)])


def circle(pen,x,y,r):
    polygon(pen,[(x+r*math.cos(2*math.pi*i/16),y+r*math.sin(2*math.pi*i/16)) for i in range(16)])


def line(pen,p,q,thick):
    dx=q[0]-p[0];dy=q[1]-p[1];l=math.hypot(dx,dy)
    if not l:return
    nx=-dy/l*thick/2;ny=dx/l*thick/2
    polygon(pen,[(p[0]+nx,p[1]+ny),(p[0]-nx,p[1]-ny),
                 (q[0]-nx,q[1]-ny),(q[0]+nx,q[1]+ny)])


def setup_axis(font):
    fvar=newTable("fvar")
    axis=Axis()
    axis.axisTag="MODE";axis.minValue=0;axis.defaultValue=1;axis.maxValue=2
    axis.flags=0;axis.axisNameID=font["name"].addName("Display mode")
    fvar.axes=[axis]
    for v,label in enumerate(("Plain","Construction","Metrics")):
        instance=NamedInstance()
        instance.subfamilyNameID=font["name"].addName(label)
        instance.coordinates={"MODE":v}
        fvar.instances.append(instance)
    font["fvar"]=fvar
    gvar=newTable("gvar");gvar.version=1;gvar.reserved=0
    gvar.variations={g:[] for g in font.getGlyphOrder()}
    font["gvar"]=gvar
    buildStatTable(font,[dict(tag="MODE",name="Display mode",values=[
        dict(value=0,name="Plain"),dict(value=1,name="Construction",flags=2),
        dict(value=2,name="Metrics")])])


def build(base,out,family):
    f=load(base)
    assert f["head"].unitsPerEm==1000
    glyf=f["glyf"]
    glyphset=f.getGlyphSet()
    targets={glyph_for(f,ch) for ch in TARGETS}
    targets=sorted(targets,key=f.getReverseGlyphMap().get)
    layers={}
    construction={}
    metrics={}

    def layer(name,draw):
        pen=TTGlyphPen(None)
        draw(pen)
        artwork=pen.glyph()
        if artwork.numberOfContours==0:return None
        artwork.recalcBounds(glyf)
        add_glyph(f,name,artwork,0,artwork.xMin)
        return name

    def numerical(pen,value,cx,y,scale=.13):
        text=str(value)
        names=[glyph_for(f,ch) for ch in text]
        width=sum(f["hmtx"][n][0] for n in names)*scale
        px=cx-width/2
        for n in names:
            # Base numbers are actual font outlines; a number here is
            # a tiny outline overlay, not separate source characters.
            glyphset[n].draw(TransformPen(pen,(scale,0,0,scale,px,y)))
            px+=f["hmtx"][n][0]*scale

    for g in targets:
        outline=glyf[g]
        coords,ends,flags=outline.getCoordinates(glyf)
        advance,lsb=f["hmtx"][g]
        if not coords:continue
        contours=[];start=0
        for end in ends:
            contours.append(list(zip(coords[start:end+1],flags[start:end+1])))
            start=end+1
        # The control polygon connects every actual stored point. Implied
        # on-curve midpoints are not falsely presented as explicit nodes.
        def handles(pen):
            for contour in contours:
                for (p,pf),(q,qf) in zip(contour,contour[1:]+contour[:1]):
                    if not (pf&1 and qf&1):
                        line(pen,p,q,8)
        def oncurve(pen):
            for (x,y),flag in zip(coords,flags):
                if flag&1: circle(pen,x,y,18)
        def offcurve(pen):
            for (x,y),flag in zip(coords,flags):
                if not flag&1: rect(pen,x-14,y-14,x+14,y+14)
        construct=g+".modeconstruction"
        p=[(g,1)]
        for label,draw,color in (("handle",handles,2),("on",oncurve,3),("off",offcurve,4)):
            name=layer(g+".mode."+label,draw)
            if name:p.append((name,color))
        composite(f,construct,[(name,0,0) for name,_ in p],advance)
        bounds=glyf[construct]; bounds.recalcBounds(glyf)
        f["hmtx"][construct]=(advance,bounds.xMin)
        layers[construct]=p
        construction[g]=construct

        # hmtx defines actual left bearing; right bearing = advance -
        # LSB - outline bbox width. Keep the ink origin and every advance
        # unmodified so the same text maintains its existing spacing.
        x0=lsb
        x1=x0+outline.xMax-outline.xMin
        rsb=advance-x1
        def guides(pen):
            for x in (0,advance):
                rect(pen,x-4,-75,x+4,855)
                rect(pen,x-18,835,x+18,843)
            rect(pen,0,798,advance,806)
            for x in (x0,x1):
                rect(pen,x-3,-82,x+3,45)
            rect(pen,min(0,x0),-35,max(advance,x1),-29)
        def bearing(pen,negative=False):
            for a,b in ((0,x0),(x1,advance)):
                if (b-a<0)==negative:
                    rect(pen,min(a,b),-68,max(a,b),-43)
        def labels(pen):
            numerical(pen,advance,advance/2,865,.125)
            numerical(pen,lsb,advance*.23,-326,.105)
            numerical(pen,rsb,advance*.77,-326,.105)
        metric=g+".modemetrics"
        p=[]
        for label,draw,color in (("guide",guides,5),
                  ("positive",lambda pen:bearing(pen,False),6),
                  ("negative",lambda pen:bearing(pen,True),7)):
            name=layer(g+".mode."+label,draw)
            if name:p.append((name,color))
        p.append((g,0))
        name=layer(g+".mode.labels",labels)
        if name:p.append((name,5))
        composite(f,metric,[(name,0,0) for name,_ in p],advance)
        bounds=glyf[metric]; bounds.recalcBounds(glyf)
        f["hmtx"][metric]=(advance,bounds.xMin)
        layers[metric]=p
        metrics[g]=metric

    set_colr(f,layers,PALETTE)
    setup_axis(f)
    # FeatureVariation conditions are inclusive; split at consecutive
    # F2DOT14 representable positions to make threshold behaviour exact.
    addFeatureVariations(f,[
        ([{"MODE":(-.5,.5-1/16384)}],construction),
        ([{"MODE":(.5,1)}],metrics),
    ],featureTag="calt")
    # Keep geometrically neutral ink in the source's kerning and mark
    # classes, even though GSUB was extended rather than recompiled.
    # The helper only expands saved base tables when those are selected.
    for tag in ("GPOS","GDEF"):
        if tag in f: del f[tag]
    restore_base_layout(f)
    rename(f,family)
    f["OS/2"].usWinDescent=max(f["OS/2"].usWinDescent,350)
    f.save(out)


def make_proof(font,out):
    from PIL import Image,ImageDraw,ImageFont
    img=Image.new("RGB",(1280,720),(248,247,244))
    draw=ImageDraw.Draw(img)
    title=ImageFont.truetype(str(font),48)
    title.set_variation_by_axes([0])
    label=ImageFont.truetype(str(font),24)
    label.set_variation_by_axes([0])
    small=ImageFont.truetype(str(font),18)
    small.set_variation_by_axes([0])
    draw.text((64,45),"ModeSwitch",font=title,fill=PALETTE[0])
    draw.text((64,110),"One editable text. Three real OpenType modes.",font=label,fill=PALETTE[0])
    examples=[(0,"PLAIN","Original outlines"),(1,"CONSTRUCTION","Stored on/off-curve points"),(2,"METRICS","Advance and sidebearings")]
    for v,head,desc in examples:
        x=64+v*409
        framefont=ImageFont.truetype(str(font),195)
        framefont.set_variation_by_axes([v])
        draw.line((x,180,x+370,180),fill=(191,194,194))
        draw.text((x,197),str(v)+"  /  "+head,font=label,fill=PALETTE[0])
        draw.text((x,232),desc,font=small,fill=PALETTE[0])
        draw.text((x,475),"ag",font=framefont,anchor="ls",
                  embedded_color=True,fill=PALETTE[0],features=["calt"])
        draw.text((x,658),"MODE = "+str(v),font=small,fill=PALETTE[0])
    draw.text((64+409,575),"●  on-curve     ■  off-curve",font=small,fill=PALETTE[0])
    draw.text((64+818,575),"Top: advance   Bottom: LSB / RSB",font=small,fill=PALETTE[0])
    img.save(out)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base",type=Path,default=ROOT/"base/SmartOT-Base.ttf")
    ap.add_argument("--out",type=Path,default=ROOT/"fonts-ttf/SmartOT-ModeSwitch.ttf")
    ap.add_argument("--family",default="SmartOT ModeSwitch")
    ap.add_argument("--proof",action="store_true")
    args=ap.parse_args()
    build(args.base,args.out,args.family)
    if args.proof:make_proof(args.out,HERE/"proof.png")
