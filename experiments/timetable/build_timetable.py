#!/usr/bin/env python3
"""Timetable: native half-hour interval comparisons on a two-row day grid.

Type day[08:00-10:30,09:30-11:00]. GSUB recognizes the two valid
intervals, lays out two zero-advance rows over a common time grid,
and compares their endpoints via contextual classes. Overlapping
appointments are hatched in both rows; touching endpoints are free.
Original text remains intact. No calendar, JS parser, or timezone.
"""
import argparse
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from smartot_helpers import load, glyph_for, word_guard, add_glyph, rename

N = 20
PITCH = 160
X0 = 410
WIDTH = X0 + N * PITCH + 220
INTERVALS = [(s,e) for s in range(N) for e in range(s+1,N+1)]
ROWS = ((385,590),(65,270))

def stamp(slot):
    return f"{8+slot//2:02d}:{30*(slot%2):02d}"

def name(kind,s,e):
    return f"tt.{kind}.{s:02d}.{e:02d}"

def overlaps(a,b):
    return a[0]<b[1] and b[0]<a[1]

def rect(p,x0,y0,x1,y1):
    p.moveTo((x0,y0));p.lineTo((x0,y1));p.lineTo((x1,y1));p.lineTo((x1,y0));p.closePath()

def outline(p,x0,y0,x1,y1,t=14):
    rect(p,x0,y0,x1,y1)
    p.moveTo((x0+t,y0+t));p.lineTo((x1-t,y0+t));p.lineTo((x1-t,y1-t));p.lineTo((x0+t,y1-t));p.closePath()

def polygon(p,pts):
    p.moveTo(pts[0])
    for xy in pts[1:]: p.lineTo(xy)
    p.closePath()

def build(base,out,family):
    f=load(base)
    gs=f.getGlyphSet()
    def raw(text):
        return " ".join(glyph_for(f,c) for c in text)
    def label(p,text,x,y,scale,align="left"):
        full=sum(f["hmtx"][glyph_for(f,c)][0] for c in text)*scale
        if align=="center": x-=full/2
        for c in text:
            g=glyph_for(f,c)
            recording=DecomposingRecordingPen(gs);gs[g].draw(recording)
            recording.replay(TransformPen(p,(scale,0,0,scale,x,y)))
            x+=f["hmtx"][g][0]*scale
    def add(n,p,advance):
        g=p.glyph()
        g.recalcBounds(f["glyf"])
        return add_glyph(f,n,g,advance,lsb=getattr(g,"xMin",0))
    def empty(n,advance=0):
        add(n,TTGlyphPen(None),advance)
    empty("tt.open");empty("tt.gap");empty("tt.end",WIDTH)
    p=TTGlyphPen(None)
    # Hour labels and half-hour ticks; slim baseline and row dividers.
    for i in range(N+1):
        x=X0+i*PITCH
        if i%4==0:
            label(p,stamp(i)[:2],x,715,.25,"center")
        if i%2==0:
            rect(p,x-7,643,x+7,688)
        else:
            rect(p,x-4,658,x+4,681)
    rect(p,X0,631,X0+N*PITCH,642)
    for y0,y1 in ROWS:
        rect(p,X0,y0-24,X0+N*PITCH,y0-16)
        rect(p,X0,y1+12,X0+N*PITCH,y1+20)
        # One-hour tick marks below each row, not obscured by block fill.
        for i in range(0,N+1,2):
            x=X0+i*PITCH;rect(p,x-5,y0-35,x+5,y0-15)
    label(p,"A",92,418,.25);label(p,"B",92,98,.25)
    add("tt.grid",p,0)

    for s,e in INTERVALS:
        empty(name("range",s,e))
        for row,(y0,y1) in enumerate(ROWS,1):
            # Flush time endpoints on the shared proportional axis.
            x0=X0+PITCH*s; x1=X0+PITCH*e
            p=TTGlyphPen(None);rect(p,x0,y0,x1,y1)
            add(name(f"r{row}",s,e),p,0)
            # Conflict: outline plus diagonal stripe polygons inside, and a
            # warning cross near the row label. Both rows are flagged.
            p=TTGlyphPen(None);outline(p,x0,y0,x1,y1,14)
            lo=x0+24;hi=x1-24;bottom=y0+24;top=y1-24
            # Clip diagonal band polygons to the inner rectangle by each
            # vertical side; use half-plane clipping for exact bounds.
            def clip_x(pts,bound,keep_left):
                out=[]
                for a,b in zip(pts,pts[1:]+pts[:1]):
                    ina=(a[0]<=bound if keep_left else a[0]>=bound)
                    inb=(b[0]<=bound if keep_left else b[0]>=bound)
                    if ina:out.append(a)
                    if ina!=inb:
                        t=(bound-a[0])/(b[0]-a[0]);out.append((bound,round(a[1]+t*(b[1]-a[1]))))
                return out
            for x in range(lo-(top-bottom)-60,hi+1,86):
                pts=[(x,bottom),(x+34,bottom),(x+34+top-bottom,top),(x+top-bottom,top)]
                pts=clip_x(clip_x(pts,lo,False),hi,True)
                if len(set(pts))>=3:polygon(p,pts)
            # Warning X separate from block; avoids a colour-only signal.
            cx=324;cy=(y0+y1)//2
            # One non-self-intersecting contour, so the crossing is solid.
            polygon(p,[(cx-40,cy-24),(cx-24,cy-40),(cx,cy-16),
                       (cx+24,cy-40),(cx+40,cy-24),(cx+16,cy),
                       (cx+40,cy+24),(cx+24,cy+40),(cx,cy+16),
                       (cx-24,cy+40),(cx-40,cy+24),(cx-16,cy)])
            add(name(f"c{row}",s,e),p,0)

    ranges=[name("range",s,e) for s,e in INTERVALS]
    rows={r:[name(r,s,e) for s,e in INTERVALS] for r in ("r1","r2","c1","c2")}
    fea=["languagesystem DFLT dflt; languagesystem latn dflt;"]
    def klass(n,items):
        fea.append(f"@{n} = [{' '.join(items)}];")
    klass("Ranges",ranges)
    klass("Word",sorted(set(word_guard(f)+ranges)))
    for r,items in rows.items():klass(r,items)
    fea.append("lookup Token {")
    fea.append(f"sub {raw('day[')} by tt.open;")
    for s,e in INTERVALS:
        fea.append(f"sub {raw(stamp(s)+'-'+stamp(e))} by {name('range',s,e)};")
    fea.append("} Token;")
    for lookup,src,dst in (("Grid","tt.open","tt.grid"),("Row1","@Ranges","@r1"),("Gap",raw(","),"tt.gap"),("Row2","@Ranges","@r2"),("End",raw("]"),"tt.end")):
        fea.append(f"lookup {lookup} {{ sub {src} by {dst}; }} {lookup};")
    comma=raw(",");close=raw("]")
    fea += ["lookup Activate {",
        f"ignore sub @Word tt.open' @Ranges {comma} @Ranges {close};",
        f"ignore sub tt.open' @Ranges {comma} @Ranges {close} @Word;",
        f"sub tt.open' lookup Grid @Ranges' lookup Row1 {comma}' lookup Gap @Ranges' lookup Row2 {close}' lookup End;",
        "} Activate;"]
    # The classes compare independent user-provided start/end slots. A
    # class of overlapping second intervals for each first interval is
    # far smaller than enumerating every possible chart/paired glyph.
    for s,e in INTERVALS:
        klass(f"Cross{s}_{e}",[name("r2",*b) for b in INTERVALS if overlaps((s,e),b)])
    fea += ["lookup FlagFirst { sub @r1 by @c1; } FlagFirst;",
            "lookup FlagSecond { sub @r2 by @c2; } FlagSecond;",
            ]
    compare=[]
    for i in range(0,len(INTERVALS),10):
        l=f"Compare{i//10}";compare.append(l);fea.append(f"lookup {l} {{")
        for s,e in INTERVALS[i:i+10]:
            fea.append(f"sub {name('r1',s,e)}' lookup FlagFirst tt.gap @Cross{s}_{e};")
        fea.append(f"}} {l};")
    fea += [
        "lookup Propagate { sub @c1 tt.gap @r2' lookup FlagSecond; } Propagate;",
        "lookup Restore {"]
    fea.append(f"sub tt.open by {raw('day[')};")
    for s,e in INTERVALS:
        fea.append(f"sub {name('range',s,e)} by {raw(stamp(s)+'-'+stamp(e))};")
    fea += ["} Restore;",
            "feature calt { lookup Token; lookup Activate; "+" ".join(f"lookup {l};" for l in compare)+" lookup Propagate; lookup Restore; } calt;"]
    addOpenTypeFeaturesFromString(f,"\n".join(fea),tables=["GSUB"])
    # Compatibility with older helper implementations of MultipleSubst.
    for lookup in f["GSUB"].table.LookupList.Lookup:
        if lookup.LookupType==2:
            for st in lookup.SubTable:
                st.mapping={k:list(v) if isinstance(v,tuple) else v for k,v in st.mapping.items()}
    rename(f,family);f.save(out)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base",type=Path,default=HERE.parent.parent/"base/SmartOT-Base.ttf")
    ap.add_argument("--out",type=Path,default=HERE.parent.parent/"fonts-ttf/SmartOT-Timetable.ttf")
    ap.add_argument("--family",default="SmartOT Timetable")
    args=ap.parse_args();build(args.base,args.out,args.family)
