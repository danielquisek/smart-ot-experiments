#!/usr/bin/env python3
"""ApologyMeter: sorry scales with sincerity phrases around it. Fixed phrases."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

def st(scale,col,weight=400):
    return {'sx':scale,'sy':scale,'adv_scale':scale,'color':col,'weight':weight}
STYLES={'tiny':st(0.55,(170,170,170,255)),'plain':st(1.0,(90,90,120,255)),
 'warm':st(1.35,(200,110,30,255),700),'huge':st(1.8,(217,43,43,255),900)}
PATTERNS=[('sorry not sorry','tiny'),('sorry','plain'),('Sorry','plain'),
 ('really sorry','warm'),('so sorry','warm'),('I am truly sorry','huge'),
 ('i am truly sorry','huge'),('I am so very sorry','huge'),('please forgive me','huge')]
def build(base,out,family): return pattern_font(base,out,family,PATTERNS,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-ApologyMeter.ttf")); ap.add_argument("--family",default="SmartOT ApologyMeter")
    a=ap.parse_args(); build(a.base,a.out,a.family)
