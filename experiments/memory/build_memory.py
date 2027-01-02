#!/usr/bin/env python3
"""Memory: listed words repeated in a row grow bolder each return. Adjacent repetition only, fixed dictionary."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

WORDS='home light love time name face song book door road tree star moon heart hand word day night sun sea'.split()
STAGES=[{},{'weight':600},{'weight':800},{'weight':900,'color':(217,43,43,255)}]
STYLES={}; PATTERNS=[]
for w in WORDS:
    for n in (2,3,4):
        src=' '.join([w]*n); sid=f"{w}{n}"
        pos=[]
        for i,ch in enumerate(src):
            occ=src[:i].count(' ')
            pos.append(STAGES[min(occ,3)] if ch!=' ' else {})
        STYLES[sid]={'pos_styles':pos}; PATTERNS.append((src,sid)); PATTERNS.append((src.capitalize(),sid))
def build(base,out,family): return pattern_font(base,out,family,PATTERNS,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Memory.ttf")); ap.add_argument("--family",default="SmartOT Memory")
    a=ap.parse_args(); build(a.base,a.out,a.family)
