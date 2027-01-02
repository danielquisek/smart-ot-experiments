#!/usr/bin/env python3
"""Dream: each sentence progressively drifts, pales and melts letter by letter; full stop wakes it."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

STYLES=[{'dy':round(-18*i),'shear':round(0.035*i,3),'sy':round(1-0.045*i,3),
 'color':(27+22*i,27+18*i,47+20*i,255)} for i in range(8)]
def build(base,out,family): return dream_font(base,out,family,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Dream.ttf")); ap.add_argument("--family",default="SmartOT Dream")
    a=ap.parse_args(); build(a.base,a.out,a.family)
