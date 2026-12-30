#!/usr/bin/env python3
"""Circuit: Boolean logic gate schematics and composable binary state in GSUB.

Standalone exact calls produce a gate; each chained stage reads the binary
state of the immediately previous output glyph, combines it with its explicit
input (or inverts it), and becomes the next output glyph. This is a finite
state transducer with 26 possible stage transitions, not a program
dictionary. All text outside recognized invocations is untouched.
"""
import argparse
from itertools import product
from pathlib import Path
import math
import sys
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"))
from smartot_helpers import (load,glyph_for,cmap,add_glyph,composite,rename,
                             set_colr,rect_pen,circle_pen,fea_class)

GATES=("AND","OR","XOR","NAND","NOR","XNOR","NOT")
PALETTE=[(0x87,0x88,0x88,255),(0x08,0x84,0x70,255)]
FOREGROUND=0xFFFF
WIDTH=1720
SHIFT=170

def evaluate(gate,a,b=None):
    if gate=="NOT": return 1-a
    if gate in ("AND","NAND"): y=a&b
    elif gate in ("OR","NOR"): y=a|b
    else: y=a^b
    return 1-y if gate in ("NAND","NOR","XNOR") else y

def quad(a,b,c,steps=20):
    return [((1-t)**2*a[0]+2*t*(1-t)*b[0]+t*t*c[0],
             (1-t)**2*a[1]+2*t*(1-t)*b[1]+t*t*c[1])
            for t in (i/steps for i in range(steps+1))]

def poly(pen, points):
    pen.moveTo(points[0])
    for p in points[1:]: pen.lineTo(p)
    pen.closePath()

def stroke(pen, points, width=30):
    """Draw a monoline path using union of small segment quadrilaterals."""
    r=width/2
    for (x,y),(X,Y) in zip(points,points[1:]):
        h=math.hypot(X-x,Y-y)
        if h<0.01:continue
        nx,ny=-(Y-y)*r/h,(X-x)*r/h
        # Same winding as rect_pen/circle_pen, even for reversed segments.
        poly(pen,[(x+nx,y+ny),(x-nx,y-ny),(X-nx,Y-ny),(X+nx,Y+ny)])
    for x,y in points: circle_pen(pen,x,y,r)

def gate_outline(gate):
    x=550; y0=95; y1=685; cy=390; tip=1140
    base={"NAND":"AND","NOR":"OR","XNOR":"XOR"}.get(gate,gate)
    if base=="AND":
        path=[(x,y0),(845,y0)]+[(845+295*math.cos(-math.pi/2+i*math.pi/24),
                                cy+295*math.sin(-math.pi/2+i*math.pi/24)) for i in range(1,25)]
        paths=[path+[(x,y1),(x,y0)]]
        rear=x
    elif base in ("OR","XOR"):
        back=quad((x,y0),(x+270,cy),(x,y1))
        front=quad((x,y1),(x+400,y1+15),(tip,cy))+quad((tip,cy),(x+400,y0-15),(x,y0))[1:]
        paths=[back+front[1:]]
        rear=x+104
        if base=="XOR":
            extra=quad((x-70,y0),(x+200,cy),(x-70,y1))
            paths.append(extra); rear-=70
    else:
        paths=[[(x,y0),(tip,cy),(x,y1),(x,y0)]]
        rear=x
    negated=gate in ("NOT","NAND","NOR","XNOR")
    return paths,rear,tip,negated

def build(base_path,out_path,family):
    f=load(base_path)
    glyphs={c:glyph_for(f,c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789(),>_"}
    token=lambda s:" ".join(glyphs[c] for c in s)
    layers={}
    groups={0:[],1:[]}

    def positioned(name, glyph, adv):
        glyph.recalcBounds(f["glyf"])
        return add_glyph(f,name,glyph,adv,lsb=glyph.xMin)


    def diagram(gate,a,b,stage=False):
        result=evaluate(gate,a,b)
        name=f"circuit.{'stage' if stage else 'call'}.{gate}.{a}{'' if b is None else b}.out{result}"
        shift=SHIFT if stage else 0
        adv=WIDTH+shift
        paths,rear,tip,negated=gate_outline(gate)

        # The gate geometry and name stay in the current text foreground.
        gatepen=TTGlyphPen(f.getGlyphSet())
        for path in paths:
            stroke(gatepen,[(x+shift,y) for x,y in path])
        if negated:
            cx=tip+50+shift
            circle_pen(gatepen,cx,390,50)
            circle_pen(gatepen,cx,390,26,reverse=True)
        if stage:
            stroke(gatepen,[(35,335),(90,390),(35,445)],26)
        text_width=sum(f["hmtx"][glyphs[c]][0] for c in gate)*.24
        x=845+shift-text_width/2
        for c in gate:
            g=glyphs[c]
            gatepen.addComponent(g,(.24,0,0,.24,x,-130))
            x+=f["hmtx"][g][0]*.24
        gname=name+".body"
        positioned(gname,gatepen.glyph(),adv)

        def signal(label,val,x0,x1,y,num_x):
            pen=TTGlyphPen(f.getGlyphSet())
            # Low signal is broken; the number and line style also survive
            # monochrome fallback. High signal runs continuously.
            if val:
                rect_pen(pen,x0+shift,y-17,x1+shift,y+17)
            else:
                for start in range(int(x0),int(x1),66):
                    rect_pen(pen,start+shift,y-16,min(start+43,x1)+shift,y+16)
            digit=glyphs[str(val)]
            pen.addComponent(digit,(.38,0,0,.38,num_x+shift,y-134))
            lname=name+"."+label
            positioned(lname,pen.glyph(),adv)
            return lname,val

        # A two-input gate reads from the upper and lower pins; when chained,
        # upper pin is the previous stage output, lower is the entered value.
        inputs=[("inputA",a,270,rear,535 if b is not None else 390,48)]
        if b is not None: inputs.append(("inputB",b,270,rear,245,48))
        output_start=tip+100 if negated else tip
        pins=[signal(*v) for v in inputs]
        pins.append(signal("output",result,output_start,1450,390,1480))
        component_names=[gname]+[g for g,_ in pins]
        composite(f,name,[(g,0,0) for g in component_names],adv)
        # FreeType uses the hmtx sidebearing to position every COLR layer.
        # Keep each layer's real ink origin, and the same for fallback.
        variant=f["glyf"][name]
        variant.recalcBounds(f["glyf"])
        f["hmtx"][name]=(adv,variant.xMin)
        # COLR v0: each coloured layer contains the correctly positioned
        # wire and its own numeric label. Overlap on each gate outline is
        # covered by drawing the foreground symbol above the input wires.
        layers[name]=pins+[(gname,FOREGROUND)]
        groups[result].append(name)
        return name

    calls={}; stages={0:{},1:{}}
    for gate in GATES:
        arity=1 if gate=="NOT" else 2
        for values in product((0,1),repeat=arity):
            a=values[0]; b=values[1] if arity==2 else None
            raw=gate+"("+",".join(map(str,values))+")"
            calls[raw]=diagram(gate,a,b)
        for previous in (0,1):
            for explicit in ((None,) if gate=="NOT" else (0,1)):
                raw=">"+gate+"("+("" if explicit is None else str(explicit))+")"
                stages[previous][raw]=diagram(gate,previous,explicit,stage=True)

    # Guard word boundaries for standalone calls. A preceding greater-than
    # character is reserved for a chain stage; full calls after it stay raw.
    # A trailing word/identifier (or extra open paren) invalidates the
    # recognized token. Punctuation such as ')' may delimit prose outside it.
    word=sorted({g for cp,g in cmap(f).items()
                  if chr(cp).isalnum() or chr(cp)=="_"})
    fea=["languagesystem DFLT dflt; languagesystem latn dflt;"]
    fea.append(fea_class("blockedLeft",word+[glyphs[">"]]))
    fea.append(fea_class("blockedRight",word+[glyphs["("]]))
    for val in (0,1): fea.append(fea_class("out"+str(val),groups[val]))
    def ligatures(lookup,mapping):
        fea.append(f"lookup {lookup} {{")
        for raw,g in mapping.items(): fea.append(f"sub {token(raw)} by {g};")
        fea.append(f"}} {lookup};")
    ligatures("Call",calls)
    for val in (0,1): ligatures("Stage"+str(val),stages[val])
    fea.append("lookup Standalone {")
    for raw in calls:
        seq=token(raw).split(" ")
        marked=seq[0]+"'"
        suffix=" ".join(seq[1:])
        fea.append(f"ignore sub @blockedLeft {marked} {suffix};")
        fea.append(f"ignore sub {marked} {suffix} @blockedRight;")
        fea.append(f"sub {marked} lookup Call {suffix};")
    fea.append("} Standalone;")
    fea.append("lookup Chain {")
    for val in (0,1):
        for raw in stages[val]:
            seq=token(raw).split(" ")
            marked=seq[0]+"'"
            suffix=" ".join(seq[1:])
            fea.append(f"ignore sub @out{val} {marked} {suffix} @blockedRight;")
            fea.append(f"sub @out{val} {marked} lookup Stage{val} {suffix};")
    fea.append("} Chain;")
    fea.append("feature calt { lookup Standalone; lookup Chain; } calt;")
    addOpenTypeFeaturesFromString(f,"\n".join(fea),tables={"GSUB"})
    set_colr(f,layers,PALETTE)
    rename(f,family)
    f.save(out_path)
    return out_path

def proof(font,path):
    from PIL import Image,ImageDraw,ImageFont
    im=Image.new("RGB",(1280,720),"#f6f5f2")
    d=ImageDraw.Draw(im)
    base=ROOT/"base/SmartOT-Base.ttf"
    title=ImageFont.truetype(str(base),64)
    small=ImageFont.truetype(str(base),24)
    tiny=ImageFont.truetype(str(base),19)
    gate=ImageFont.truetype(str(font),106)
    d.text((62,38),"Circuit",font=title,fill="#192327")
    d.text((62,121),"A circuit evaluated inside the font.",font=small,fill="#465454")
    cases=["AND(1,0)","OR(0,1)","XOR(1,1)","NAND(1,1)","NOR(0,0)","XNOR(1,1)"]
    for i,raw in enumerate(cases):
        x=62+i*202; y=188
        d.text((x,y),raw,font=tiny,fill="#465454")
        d.text((x,y+40),raw,font=gate,fill="#192327",embedded_color=True)
    d.line([(62,396),(1217,396)],fill="#d1d2cd",width=1)
    d.text((62,417),"CHAIN • output becomes the next input",font=small,fill="#465454")
    raw="AND(1,0)>NOT()>OR(1)"
    d.text((62,455),raw,font=tiny,fill="#465454")
    chain=ImageFont.truetype(str(font),130)
    d.text((62,486),raw,font=chain,fill="#192327",embedded_color=True)
    d.text((62,675),"0  BROKEN GREY WIRE   /   1  SOLID TEAL WIRE",font=tiny,fill="#465454")
    im.save(path)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",default=ROOT/"base/SmartOT-Base.ttf")
    p.add_argument("--out",default=Path(__file__).with_name("SmartOT-Circuit.ttf"))
    p.add_argument("--family",default="SmartOT Circuit")
    p.add_argument("--proof")
    a=p.parse_args()
    print(build(a.base,a.out,a.family))
    if a.proof: proof(a.out,a.proof)
