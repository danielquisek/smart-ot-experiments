#!/usr/bin/env python3
"""Fireworks: every typed character launches a COLR burst above it.
Colour/shape cycle by character; ! is a grand finale."""
import os as _os, sys as _sys, math
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

COLORS=[(227,6,19,255),(250,180,30,255),(40,160,220,255),(150,80,220,255),
        (40,190,110,255),(240,110,170,255)]
def burst(seed,finale=False):
    shapes=[]; cx,cy=260,1500 if finale else 1250
    R=620 if finale else 380
    n=16 if finale else 10
    for ring,rr in enumerate([R,R*0.62] if finale else [R]):
        for i in range(n):
            a=2*math.pi*i/n+seed*0.35+ring*0.2
            x1,y1=cx+rr*0.35*math.cos(a),cy+rr*0.35*math.sin(a)
            x2,y2=cx+rr*math.cos(a),cy+rr*math.sin(a)
            shapes.append(('line',(round(x1),round(y1),round(x2),round(y2),26 if finale else 20),
                           COLORS[(seed+i+ring)%len(COLORS)]))
            shapes.append(('circle',(round(x2),round(y2)),34 if finale else 26,
                           COLORS[(seed+i+2)%len(COLORS)]))
    shapes.append(('line',(cx,780,cx,cy-R*0.4,14),(250,210,90,255)))
    return {'shapes':shapes}
def build(base,out,family):
    b=Builder(base,family); f=b.f
    charset='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,?\'-'
    variants={}
    for ch in charset:
        variants[ch]=b.styled_twin(ch,'fw',{'art':burst(ord(ch)%6)})
    variants['!']=b.styled_twin('!','fwfinale',{'color':(227,6,19,255),'art':burst(1,True)})
    fea="feature calt {\n lookup Fireworks {\n"
    for ch,v in variants.items():
        fea+=f"  sub {glyph_for(f,ch)}' by {v};\n"
    fea+=" } Fireworks;\n} calt;\n"
    return b.finish(out,fea)
if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Fireworks.ttf")); ap.add_argument("--family",default="SmartOT Fireworks")
    a=ap.parse_args(); build(a.base,a.out,a.family)
