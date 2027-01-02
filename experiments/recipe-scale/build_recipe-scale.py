#!/usr/bin/env python3
"""RecipeScale: scoped serving phrases rescale a fixed recipe above. Pattern table, not arithmetic."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

BASE=[(200,'g flour'),(2,'eggs'),(1,'cup milk'),(50,'g butter'),(3,'tbsp sugar'),(1,'tsp salt')]
def fmt(v): return str(int(v)) if v==int(v) else str(v)
STYLES={}; PATTERNS=[]
for label,factor in [('for 1',0.5),('for 2',1),('for 4',2),('for 8',4),('for 12',6),('for a wedding',20)]:
    ann=' · '.join(f"{fmt(v*factor)} {u}" for v,u in BASE)
    col=(180,90,20,255)
    STYLES[label]={'color':col,'weight':700,'annotation':(ann,col),'ann_scale':0.20}
    PATTERNS.append((label+': 200 g flour, 2 eggs, 1 cup milk',label))
    PATTERNS.append((label,label))
def build(base,out,family): return pattern_font(base,out,family,PATTERNS,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-RecipeScale.ttf")); ap.add_argument("--family",default="SmartOT RecipeScale")
    a=ap.parse_args(); build(a.base,a.out,a.family)
