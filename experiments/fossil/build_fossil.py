#!/usr/bin/env python3
"""Fossil: listed species show era and age above, sinking into strata. Fixed table, approximate ages."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

DATA=[('trilobite','Cambrian 521 mya',-260),('ammonite','Devonian 400 mya',-220),
('dunkleosteus','Devonian 380 mya',-210),('dimetrodon','Permian 295 mya',-180),
('ichthyosaur','Triassic 250 mya',-150),('stegosaurus','Jurassic 155 mya',-120),
('archaeopteryx','Jurassic 150 mya',-115),('triceratops','Cretaceous 68 mya',-85),
('tyrannosaurus','Cretaceous 68 mya',-85),('mammoth','Pleistocene 0.4 mya',-40),
('saber-tooth','Pleistocene 2.5 mya',-50),('neanderthal','Pleistocene 0.04 mya',-20)]
STYLES={}; PATTERNS=[]
for name,ann,dy in DATA:
    col=(120,80,40,255)
    shapes=[('line',(-120,dy-60,1500,dy-60,20),(160,120,80,255)),
            ('line',(-120,dy-150,1500,dy-150,20),(110,80,55,255))]
    STYLES[name]={'color':col,'dy':dy,'weight':700,'annotation':(ann,col),'ann_shapes':shapes}
    PATTERNS += [(name,name),(name.capitalize(),name)]
def build(base,out,family): return pattern_font(base,out,family,PATTERNS,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Fossil.ttf")); ap.add_argument("--family",default="SmartOT Fossil")
    a=ap.parse_args(); build(a.base,a.out,a.family)
