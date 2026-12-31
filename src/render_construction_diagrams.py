#!/usr/bin/env python3
"""Generate 16:9, source-faithful glyph construction diagrams.

Every drawing is extracted from the shipped WOFF2 (including COLR layers),
and glyph runs are shaped by HarfBuzz with the smart feature off/on. Pure
variable paint and MODE use their genuine axis settings. This is a static
inspection sheet, not a reconstruction of the experiment in browser code.
Dependencies: fonttools[woff], uharfbuzz. Run from repository root.
"""
import argparse
import hashlib
import io
import json
import re
from collections import defaultdict
from html import escape
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.varLib.varStore import VarStoreInstancer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "construction"
W, H = 1600, 900
INK, MUTED, LINE, PAPER = "#202020", "#646464", "#dededb", "#fafaf8"
RED = "#d72a35"

# Short, legible exact inputs. The remaining experiments use their own specimen.
EXAMPLES = {
    "calendar": ["2026-01 ", "2028-02 ", "2035-12 "],
    "qr": ["qr:displaay ", "qr:hello ", "qr:praha "],
    "fen": ["fen:start ", "fen:e4 ", "fen:italian "],
    "wordle": ["SHEEP/SPEED", "LEVEL/HELLO", "CRANE/SLATE"],
    "life": ["...###.... ", "..#####... "],
    "gender": ["El hombre y la mujer, to dítě.", "das Kind, die Frau, der Mann."],
    "entities": ["09:30, anna@mail.com, €1,250", "Anna Novak", "15 January 2027"],
    "redact": ["jane.smith@example.com", "+44 7700 900123"],
    "rarity": ["the people, serendipity, house", "ephemeral quixotic zephyr!"],
    "language-id": ["Hello, how are you?", "Děkuji, dnes jsem rád.", "Ich bin heute glücklich.", "Bonjour, merci."],
    "tetris": ["tetris[HH]", "tetris[H]", "tetris[]"],
    "hangman": ["9etaoin", "9eta", "9 "],
    "nonogram": ["nono[01010/11111/10101/11111/01010]", "nono[10101/01010/10101/01010/10101]"],
    "tennis": ["tennis[AAAABBBBAB]", "tennis[AAABBBA]", "tennis4[AAAAAAAAAAAAAAAA]"],
    "pixelcanvas": ["pix[00033000/00333300/00333300/11033110/21111112/22211222/00233000/00033000]"],
    "mode-switch": ["Ag Qy"],
    "variable-colr": ["Gradient"],
    "gradients": ["chrome sunset glass "],
    "animated-svg": ["wave spin pulse "],
    "burn": ["Fire catches dry timber, flames die."],
    "melt": ["Warm sunshine slowly melts."],
    "freeze": ["Winter frost slowly freezes."],
    "wave": ["Calm sea. Huge! Ride it home."],
    "wind": ["A breeze, then gusts bend."],
    "bounce": ["Boing, boing, lower, lower, still."],
    "lint": ['a  bird. He said "hello" ,'],
    "log": ["08:52:43 ERROR connection failed", "INFO retrying"],
    "allergen": ["milk, egg, wheat, sesame"],
    "gravity": ["Everything falls down."],
    "data": ["Revenue -12.5 %, profit 400 €."],
    "highlighter": ["==this== ==p:date== ==g:tick=="],
    "wordshape": ["The quick brown fox."],
    "vowels": ["A quiet afternoon at the café."],
    "medical": ["Glucose 4.8 mmol/l", "CRP 48 mg/l"],
    "zwj": ["👨\u200d🔧 👩\u200d💻 🧑\u200d🎨", "a\u200d★ e\u200d♥ Z\u200d★"],
    "axis-demo": ["wght=100 Thin","wght=600 Semibold","wght=900 Black","opsz=32 Optical"],
}
# Draw selected real glyphs of the same letter/number where this reveals
# the changing outline or state more clearly than unrelated letters.
INVENTORY = {
    "gravity": ["a", "a.g3", "a.g7"],
    "life": ["period.life0_000", "numbersign.life3_010", "numbersign.life4_111"],
    "language-id": ["h.lidENF", "h.lidCZF", "h.lidDEF"],
    "gender": ["a.masc", "a.fem", "a.neut"],
    "spacing": ["period", "period.wide", "space"],
    "wave": ["a.w0", "a.w2", "a.L2"],
    "freeze": ["a.f1", "a.f4", "a.f7"],
    "melt": ["a.m1", "a.m4", "a.m7"],
    "burn": ["a.b0e", "a.b0c", "a.b5c"],
    "sprout": ["a.spr0", "a.spr1", "a.spr2"],
    "wind": ["a.w0", "a.w3", "a.w7"],
    "bounce": ["a.b0", "a.b2", "a.b26"],
    "echo": ["a", "a.e1.at", "a.echo"],
    "emphasis": ["a", "a.w800"],
    "question-doubt": ["a", "a.doubt"],
    "formality": ["a.slang", "a", "a.formal"],
    "code-mono": ["i", "i.mono", "W.mono"],
    "reading-level": ["a.light", "a", "a.mono"],
    "heading-optical": ["a", "a.head"],
    "volume": ["a.v600", "a.v750", "a.v900"],
    "urgency": ["a.calm", "a", "a.urg"],
    "axis-demo": ["a.w100", "a.w600", "a.w900"],
    "wordle": ["A.green", "A.yellow", "A.grey"],
    "chart": ["chart.bar1", "chart.bar5", "chart.bar9"],
    "spark": ["spark.1.9", "spark.9.2", "spark.5.5"],
    "area": ["area.1.9", "area.9.2", "area.5.5"],
    "buoyancy": ["i.buoy", "a.buoy", "m.buoy"],
}
def fmt(x): return f"{x:.3f}".rstrip("0").rstrip(".") or "0"
def txt(x,y,s,size=24,color=INK,anchor="start",weight=400):
    return f'<text x="{fmt(x)}" y="{fmt(y)}" font-family="Arial, Helvetica, sans-serif" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(s))}</text>'
def rect(x,y,w,h,fill="none",stroke=LINE,rx=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>'
def line(x1,y1,x2,y2,stroke=LINE,dash=""):
    return f'<line x1="{fmt(x1)}" y1="{fmt(y1)}" x2="{fmt(x2)}" y2="{fmt(y2)}" stroke="{stroke}"'+(f' stroke-dasharray="{dash}"' if dash else "")+'/>'
def truncate(s, n): return s if len(s)<=n else s[:n-1]+"…"
def union(boxes):
    b=[x for x in boxes if x is not None]
    return (min(x[0] for x in b),min(x[1] for x in b),max(x[2] for x in b),max(x[3] for x in b)) if b else None
def shift(b,x,y): return None if b is None else (b[0]+x,b[1]+y,b[2]+x,b[3]+y)

class Font:
    def __init__(self,path):
        self.f=TTFont(path)
        self.f.flavor=None
        b=io.BytesIO();self.f.save(b)
        self.face=hb.Face(b.getvalue())
        self.order=self.f.getGlyphOrder()
        self.gsets={}
        self.paths={}
        self.bounds={}
        self.defs={}
        self.colors=self.f["CPAL"].palettes[0] if "CPAL" in self.f else []
        self.colr=self.f.get("COLR")
        self.v0=getattr(self.colr,"ColorLayers",{}) if self.colr else {}
        self.paint={}
        if self.colr and self.colr.version==1:
            self.paint={r.BaseGlyph:r.Paint for r in self.colr.table.BaseGlyphList.BaseGlyphPaintRecord}
        self.upm=self.f["head"].unitsPerEm
    def shape(self,s,on=True,loc=()):
        font=hb.Font(self.face);hb.ot_font_set_funcs(font)
        if loc:font.set_variations(dict(loc))
        buf=hb.Buffer();buf.add_str(s);buf.guess_segment_properties()
        hb.shape(font,buf,{"calt":int(on)})
        x=y=0
        out=[]
        for i,p in zip(buf.glyph_infos,buf.glyph_positions):
            out.append((self.order[i.codepoint],x+p.x_offset,y+p.y_offset,i.cluster,p.x_advance))
            x+=p.x_advance;y+=p.y_advance
        return out
    def gs(self,loc):
        if loc not in self.gsets:self.gsets[loc]=self.f.getGlyphSet(location=dict(loc) if loc else None)
        return self.gsets[loc]
    def outline(self,g,loc):
        key=(g,loc)
        if key not in self.paths:
            gs=self.gs(loc);p=SVGPathPen(gs,ntos=fmt);bp=BoundsPen(gs)
            gs[g].draw(p);gs[g].draw(bp)
            d=p.getCommands()
            pid="p"+str(len(self.paths))
            self.paths[key]=pid if d else None;self.bounds[key]=bp.bounds
            if d:self.defs[pid]=f'<path id="{pid}" d="{d}"/>'
        return self.paths[key],self.bounds[key]
    def color(self,i,alpha=1):
        if i==0xffff:return INK,alpha
        c=self.colors[i];return f"#{c.red:02x}{c.green:02x}{c.blue:02x}", c.alpha/255*alpha
    def var_delta(self, idx, loc):
        if idx==0xffffffff or not loc or not self.colr or not getattr(self.colr.table,"VarStore",None):return 0
        normalized={}
        for a in self.f["fvar"].axes:
            v=dict(loc).get(a.axisTag,a.defaultValue)
            normalized[a.axisTag]=(v-a.defaultValue)/(a.maxValue-a.defaultValue if v>=a.defaultValue else a.defaultValue-a.minValue) if v!=a.defaultValue else 0
        indexmap=self.colr.table.VarIndexMap
        if indexmap is not None:idx=indexmap.mapping[idx]
        return VarStoreInstancer(self.colr.table.VarStore,self.f["fvar"].axes,normalized)[idx]
    def gradient(self,g,p,loc):
        # The two shipped COLRv1 fonts use PaintGlyph with a vertical linear
        # or variable linear gradient. Their third point is horizontal.
        if p.Format!=10 or p.Paint.Format not in (4,5):return None
        q=p.Paint; gid="g"+str(len(self.defs)); key=("gradient",g,loc)
        if key in self.paths:return self.paths[key],p.Glyph
        v=getattr(q,"VarIndexBase",0xffffffff)
        points=[getattr(q,a)+self.var_delta(v+i,loc) if v!=0xffffffff else getattr(q,a) for i,a in enumerate(("x0","y0","x1","y1"))]
        stops=[]
        for c in q.ColorLine.ColorStop:
            idx=getattr(c,"VarIndexBase",0xffffffff);offset=c.StopOffset
            alpha=c.Alpha
            if idx!=0xffffffff:offset+=self.var_delta(idx,loc)/16384;alpha+=self.var_delta(idx+1,loc)/16384
            col,opacity=self.color(c.PaletteIndex,alpha)
            stops.append(f'<stop offset="{fmt(max(0,min(1,offset)))}" stop-color="{col}" stop-opacity="{fmt(opacity)}"/>')
        self.defs[gid]=f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{fmt(points[0])}" y1="{fmt(points[1])}" x2="{fmt(points[2])}" y2="{fmt(points[3])}">'+"".join(stops)+"</linearGradient>"
        self.paths[key]=gid
        return gid,p.Glyph
    def glyph(self,g,loc=(),layers=None):
        # Each component is (path-id, fill, opacity, bounds).
        shapes=[]
        if layers is None and g in self.v0:
            layers=[(a.name,a.colorID) for a in self.v0[g]]
        if layers is not None:
            for n,i in layers:
                pid,b=self.outline(n,loc);color,opacity=self.color(i)
                if pid and opacity:shapes.append((pid,color,opacity,b))
        elif g in self.paint:
            r=self.gradient(g,self.paint[g],loc)
            if r:
                gid,n=r;pid,b=self.outline(n,loc)
                if pid:shapes.append((pid,"url(#"+gid+")",1,b))
            else:
                raise ValueError(f"Unrecognised COLR paint: {g}")
        else:
            pid,b=self.outline(g,loc)
            if pid:shapes.append((pid,INK,1,b))
        return shapes
    def visual(self,g,loc=(),layers=None):
        q=self.glyph(g,loc,layers)
        return [(p,c,o,b,0,0) for p,c,o,b in q]
    def run(self,run,loc=()):
        return [(pid,c,o,shift(b,x,y),x,y)
                for g,x,y,_,_ in run for pid,c,o,b in self.glyph(g,loc)]
    def appearance(self,g,loc=()):
        # Glyph identities may carry invisible state; compare actual outline
        # and paint geometry, not only the glyph name. Include advance.
        return (self.advance(g,loc),tuple((self.defs[pid].split(' d="',1)[-1],c,round(o,4)) for pid,c,o,_ in self.glyph(g,loc)))
    def visible(self,g,loc=()): return bool(self.glyph(g,loc))
    def advance(self,g,loc=()): return round(self.gs(loc)[g].width)

def draw(shapes,box,fitbounds=None,baseline=False,advance=None):
    x,y,w,h=box;b=fitbounds or union([v[3] for v in shapes])
    if not b:return txt(x+w/2,y+h/2+8,"(empty glyph)",22,MUTED,"middle")
    bw=max(1,b[2]-b[0]);bh=max(1,b[3]-b[1]);s=min(w/bw,h/bh)
    ox=x+w/2-(b[0]+b[2])*s/2;oy=y+h/2+(b[1]+b[3])*s/2
    body=[]
    if baseline and y<=oy<=y+h:
        body.append(line(x,oy,x+w,oy,"#c9c9c5","4 5"))
    if advance is not None:
        for xx in (ox,ox+s*advance):
            if x<=xx<=x+w:body.append(line(xx,y,xx,y+h,"#c9c9c5","4 5"))
    body.append(f'<g transform="translate({fmt(ox)} {fmt(oy)}) scale({fmt(s)} {fmt(-s)})">')
    for pid,c,o,_,dx,dy in shapes:
        body.append(f'<use xlink:href="#{pid}" transform="translate({fmt(dx)} {fmt(dy)})" fill="{c}" fill-opacity="{fmt(o)}"/>')
    body.append("</g>")
    return "".join(body)

def changed(ft, before, after, loc=()):
    raw=defaultdict(set)
    for n,_,_,cl,_ in before:raw[cl].add(n)
    return [g for g,_,_,c,_ in after if g not in raw[c] and ft.visible(g,loc)]
def visually_changed(ft,before,after,loc=()):
    raw=defaultdict(set)
    for n,_,_,cl,_ in before:raw[cl].add(ft.appearance(n,loc))
    return [g for g,_,_,c,_ in after if ft.visible(g,loc) and ft.appearance(g,loc) not in raw[c]]
def key(g):
    # Prefer different kinds of glyph (row vs column, colours, styles).
    suffix=g.split(".",1)[-1]
    return re.sub(r"\d+","",suffix).split(".")[0]
def choose(ft, runs, loc=()):
    allg=[];picked=[];seen=set()
    for before,after in runs:
        group=list(dict.fromkeys(visually_changed(ft,before,after,loc)))
        # Retain exact lookalike state variants only when no visible change
        # can be isolated (spacing/positioning-only demonstrations).
        if not group:group=list(dict.fromkeys(changed(ft,before,after,loc)))
        if group:
            # One visible alternate per distinct input first. Prefer a
            # colour/composite glyph over visually ordinary state carriers.
            group.sort(key=lambda g:(len(ft.v0.get(g,[]))>1, bool(g in ft.paint)),reverse=True)
            allg.extend(group)
            first=next((x for x in group if x not in picked),None)
            if first and len(picked)<3:picked.append(first);seen.add(key(first))
    for g in dict.fromkeys(allg):
        if len(picked)>=3:break
        if g not in picked and key(g) not in seen:picked.append(g);seen.add(key(g))
    for g in dict.fromkeys(allg):
        if len(picked)>=3:break
        if g not in picked:picked.append(g)
    return picked, list(dict.fromkeys(allg))

def short_shape(ft,run,loc,box):
    # Source glyphs in very long delimited expressions are wrapped in this
    # illustration only; shaping was done before wrapping.
    if len(run)>43:
        n=(len(run)+39)//40; step=(len(run)+n-1)//n
        chunks=[run[i:i+step] for i in range(0,len(run),step)]
        x,y,w,h=box
        # Reset the display origin per chunk, but keep one scale.
        pieces=[]
        for chunk in chunks:
            minx=chunk[0][1]
            pieces.append(ft.run([(g,xx-minx,yy,cl,adv) for g,xx,yy,cl,adv in chunk],loc))
        common=union([z[3] for piece in pieces for z in piece])
        return "".join(draw(piece,(x,y+k*h/len(pieces),w,h/len(pieces)-8),fitbounds=common) for k,piece in enumerate(pieces))
    return draw(ft.run(run,loc),box)

def diagram(entry,path):
    ft=Font(path);slug=entry["slug"];name=entry["name"]
    inputs=EXAMPLES.get(slug) or [s for s in entry["sample"].splitlines() if s.strip()]
    rawloc=();onloc=()
    xlabel="Input · contextual alternates off"
    ylabel="Result · contextual alternates on"
    if slug=="mode-switch":rawloc=(("MODE",0),);onloc=(("MODE",1),);xlabel="Input · MODE 0";ylabel="Result · MODE 1"
    if slug=="variable-colr":rawloc=(("wght",100),);onloc=(("wght",900),);xlabel="Weight 100 · same text";ylabel="Weight 900 · varying paint + outlines"
    runs=[(ft.shape(s,False if slug!="variable-colr" else True,rawloc),ft.shape(s,True,onloc)) for s in inputs]
    ix=next((i for i,(a,b) in enumerate(runs) if visually_changed(ft,a,b,onloc)),0)
    before,after=runs[ix]
    picks,all_changed=choose(ft,runs,onloc)
    cards=[(g,onloc,"") for g in picks]
    label="Selected stored glyphs"
    if slug in INVENTORY:
        names=INVENTORY[slug]
        assert all(g in ft.order for g in names), (slug,names)
        cards=[(g,onloc,"") for g in names]
        label="Related glyphs stored in the font"
    if slug=="pixelcanvas":
        # Pick an actual shaped tile of each palette colour. Retain its
        # exact position on the common canvas so the assembly is apparent.
        tiles={}
        for g,*_ in after:
            m=re.fullmatch(r"px\.r([0-7])c([0-7])\.v([0-3])",g)
            if m:tiles.setdefault(int(m[3]),g)
        cards=[(tiles[c],onloc,f"Colour {c} · zero advance") for c in sorted(tiles)]
        label="Four actual positioned tile glyphs"
    if slug=="calendar":label="Three of 192 month-specific alternate glyphs"
    if slug=="mode-switch":
        a=ft.shape("A",True,(("MODE",0),))[0][0];b=ft.shape("A",True,(("MODE",1),))[0][0];c=ft.shape("A",True,(("MODE",2),))[0][0]
        cards=[(a,(("MODE",0),),"MODE 0 · plain"),(b,(("MODE",1),),"MODE 1 · construction"),(c,(("MODE",2),),"MODE 2 · metrics")]
        label="Three glyph sets selected by the MODE axis"
    if slug=="variable-colr":
        g=ft.shape("G",True,onloc)[0][0]
        cards=[(g,(("wght",v),),f"wght {v} · actual variable outline") for v in (100,400,900)]
        label="Same glyph, three positions on the weight axis"
    if not cards:
        # Some experiments act directly on advances or use glyphs that
        # happen to keep their name. Check the actual run for differences.
        candidates=list(dict.fromkeys(g for g,_,_,_,_ in after if ft.visible(g,onloc)))
        cards=[(g,onloc,"Stored glyph") for g in candidates[:3]]
        if not cards:raise ValueError("No visible glyphs")
        label="Glyphs in the shaped example"
    # If only a single changed glyph exists, include its source glyph(s) for
    # context rather than inventing additional alternate drawings.
    if len(cards)<3 and slug not in INVENTORY:
        names={c[0] for c in cards}
        for g,_,_,_,_ in before:
            if len(cards)==3:break
            if g not in names and ft.visible(g,rawloc):
                cards.append((g,rawloc,"Original input glyph"));names.add(g)
    primary,ploc,_=max(cards,key=lambda c:len(ft.v0.get(c[0],[])))
    if slug=="calendar":primary,ploc,_=cards[0]
    ls=ft.v0.get(primary,[])
    # Select representative actual layer glyphs, not an imagined explosion.
    maxlayers=4
    indices=list(range(len(ls)))
    if slug=="calendar":
        indices=[0,2,3,7]  # original digit, weekend fill, grid, day labels
    elif len(ls)>maxlayers:
        indices=sorted(set([0,1,len(ls)//2,len(ls)-1]))
    rows= [(a.name,a.colorID) for i,a in enumerate(ls) if i in indices]
    haslayers=len(rows)>1 and slug!="pixelcanvas"
    # Distinct bottom panels leave enough space for the actual glyph drawings.
    out=[rect(0,0,W,H,PAPER,"none"),txt(46,57,name,38,INK,weight=600),
         txt(1554,54,"INSIDE THE FONT",23,MUTED,"end",600),
         line(46,76,1554,76)]
    out += [txt(46,109,"01",21,RED,weight=600),txt(89,109,xlabel,24,INK,weight=600),
            txt(843,109,"02",21,RED,weight=600),txt(887,109,ylabel,24,INK,weight=600)]
    out += [rect(46,125,712,244,"#ffffff"),rect(842,125,712,244,"#ffffff")]
    rawsh=ft.run(before,rawloc); onsh=ft.run(after,onloc)
    rawb=union([z[3] for z in rawsh]);onb=union([z[3] for z in onsh])
    common=None
    if rawb and onb and len(before)<=43:
        widths=[b[2]-b[0] for b in (rawb,onb)]
        if min(widths)>0 and max(widths)/min(widths)<3:
            common=union([rawb,onb])
    if common:
        out += [draw(rawsh,(72,148,660,197),fitbounds=common),draw(onsh,(867,148,660,197),fitbounds=common)]
    else:
        out += [short_shape(ft,before,rawloc,(72,148,660,197)),draw(onsh,(867,148,662,197))]
    out += [line(779,247,821,247,RED),f'<path d="M810 237L821 247L810 257" fill="none" stroke="{RED}" stroke-width="2"/>']
    detail="Printed outlines and advances from the font file"
    if slug=="variable-colr":detail="No contextual substitution: one glyph changes with its axis coordinates."
    elif slug=="animated-svg":detail="Static COLR rendering; the SVG table contains the animation."
    elif slug=="mode-switch":detail="FeatureVariations selects the glyph set at each MODE coordinate."
    else:
        changes=len(changed(ft,before,after,onloc))
        if slug=="calendar":
            detail="First digit ‘2’ → two.cal202601 · the other date glyphs retain their original shapes and positions."
        else:
            detail=f"{len(before)} input glyphs → {len(after)} output glyphs · {changes} substituted {'glyph' if changes==1 else 'glyphs'} with outlines"
    out += [txt(46,401,detail,23,MUTED),line(46,422,1554,422)]
    if not common:out += [txt(1554,401,"Examples scaled to fit",18,MUTED,"end")]
    out += [txt(46,455,"03",21,RED,weight=600),txt(89,455,label,24,INK,weight=600),
            txt(1554,455,f"{len(ft.order):,} glyphs in file",20,MUTED,"end")]
    if haslayers:cardtop,cardh=471,219
    else:cardtop,cardh=471,366
    cardw=(1508-(len(cards)-1)*16)/len(cards)
    commoncards=None
    if slug in INVENTORY or slug in ("variable-colr","mode-switch","calendar"):
        commoncards=union([z[3] for g,loc,_ in cards for z in ft.visual(g,loc)])
        # Include the baseline in position-sensitive glyph comparisons.
        if commoncards and slug in ("gravity","wave","bounce","buoyancy","wind"):
            commoncards=union([commoncards,(0,0,1,1)])
    if slug=="spacing":
        commoncards=union([commoncards,(0,-50,max(ft.advance(g,loc) for g,loc,_ in cards),260)])
    if slug=="pixelcanvas":
        commoncards=union([z[3] for z in onsh])

    for i,(g,loc,subtitle) in enumerate(cards):
        x=46+i*(cardw+16)
        out.append(rect(fmt(x),cardtop,fmt(cardw),cardh,"#ffffff"))
        box=(x+18,cardtop+14,cardw-36,cardh-78)
        if slug=="pixelcanvas":
            # Use the actual canvas bounds as a positional guide.
            xb,yb,wb,hb_=box; side=min(wb,hb_)
            gx=xb+(wb-side)/2;gy=yb+(hb_-side)/2
            for k in range(9):
                out.append(line(gx+k*side/8,gy,gx+k*side/8,gy+side,"#ddd"))
                out.append(line(gx,gy+k*side/8,gx+side,gy+k*side/8,"#ddd"))
        out.append(draw(ft.visual(g,loc),box,fitbounds=commoncards,baseline=slug!="pixelcanvas",advance=ft.advance(g,loc) if slug=="spacing" else None))
        out.append(txt(x+cardw/2,cardtop+cardh-34,truncate(g,37),22,INK,"middle"))
        adv=ft.advance(g,loc)
        out.append(txt(x+cardw/2,cardtop+cardh-10,subtitle or f"Advance {adv} units",18,MUTED,"middle"))
    if haslayers:
        out.append(txt(46,725,"04",21,RED,weight=600))
        out.append(txt(89,725,f"{len(rows)} of {len(ls)} layers in {truncate(primary,39)}",23,INK,weight=600))
        lw=(1508-(len(rows)-1)*14)/len(rows)
        full=union([z[3] for z in ft.visual(primary,ploc)])
        for i,(g,col) in enumerate(rows):
            x=46+i*(lw+14)
            color,_=ft.color(col)
            out.append(rect(fmt(x),742,fmt(lw),111,"#bdbdbb" if color.upper()=="#FFFFFF" else "#ffffff"))
            out.append(draw(ft.visual(g,ploc,[(g,col)]),(x+10,748,lw-20,72),fitbounds=full))
            out.append(txt(x+lw/2,843,truncate(g,30),18,MUTED,"middle"))
        if len(rows) < len(ls):
            footer=f"Selected layers shown in place. The finished glyph uses all {len(ls)} layers."
        else:
            footer="Individual layers shown in their original relative positions. Combine them to obtain the alternate above."
    else:
        if slug=="pixelcanvas":footer="Each square is already offset to its position on the canvas. Zero advances let all 64 tiles overlay."
        elif commoncards:footer="Glyphs are shown at a common scale and origin; dashed lines indicate the baseline. Advances are in font units."
        else:footer="Individual glyphs are enlarged to fit; the dashed line is the baseline. Advances are in font units."
    out.append(txt(46,879,footer,18,MUTED))
    title=f"{name}: actual source glyphs, shaped result and selected glyphs"
    data=f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" role="img" aria-label="{escape(title,quote=True)}" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><title>{escape(title)}</title><defs>'+''.join(ft.defs.values())+'</defs>'+''.join(out)+'</svg>\n'
    meta={"slug":slug,"font":path.name,"font_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"input":inputs[ix],
          "input_glyphs":[g for g,*_ in before],"output_glyphs":[g for g,*_ in after],
          "cards":[{"glyph":g,"axes":dict(loc),"advance":ft.advance(g,loc)} for g,loc,_ in cards],"layers":[g for g,_ in rows],
          "changed_visible":len(changed(ft,before,after,onloc)),"glyph_count":len(ft.order)}
    return data,meta

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--slug",action="append");a=p.parse_args()
    OUT.mkdir(exist_ok=True)
    entries=json.loads((ROOT/"experiments.json").read_text())
    manifest=[]
    for e in entries:
        if a.slug and e["slug"] not in a.slug:continue
        path=ROOT/"fonts"/f"SmartOT-{e['name']}.woff2"
        art,meta=diagram(e,path);(OUT/f"{e['slug']}.svg").write_text(art)
        manifest.append(meta)
        print(e["slug"], meta["changed_visible"], [c["glyph"] for c in meta["cards"]], len(art),flush=True)
    if a.slug and (OUT/"manifest.json").is_file():
        by_slug={m["slug"]:m for m in json.loads((OUT/"manifest.json").read_text())}
        by_slug.update({m["slug"]:m for m in manifest})
        manifest=[by_slug[e["slug"]] for e in entries if e["slug"] in by_slug]
    if not a.slug or (OUT/"manifest.json").is_file():
        (OUT/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
if __name__=="__main__":main()
