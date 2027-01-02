#!/usr/bin/env python3
"""Tide: high/low/rising/falling + colon, following letters ride a sine curve. Scoped trigger words, phase carried by calt."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

import math
def phases(amp,base,col):
    return [{'color':col,'dy':round(base+amp*math.sin(i*math.pi/4))} for i in range(8)]
PHASES={'high':phases(55,150,(0,105,160,255)),'low':phases(55,-170,(90,130,160,255)),
 'rising':[{'color':(0,140,170,255),'dy':round(-160+i*45)} for i in range(8)],
 'falling':[{'color':(70,110,170,255),'dy':round(160-i*45)} for i in range(8)]}
def build(base,out,family): return state_font(base,out,family,{k:k for k in PHASES},None,phase_styles=PHASES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Tide.ttf")); ap.add_argument("--family",default="SmartOT Tide")
    a=ap.parse_args(); build(a.base,a.out,a.family)
