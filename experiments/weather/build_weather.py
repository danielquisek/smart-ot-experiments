#!/usr/bin/env python3
"""Weather: rain/snow/wind/sun + colon changes following sentence. Scoped triggers, state carried by calt, resets at full stop."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

BLUE=(0,87,184,255); PALE=(125,180,230,255); GREY=(90,107,130,255); WARM=(217,119,6,255)
STYLES={
 'rain':{'color':BLUE,'dy':-35,'decor':[('line',(80,760,20,620,22),BLUE),('line',(330,760,270,620,22),BLUE)]},
 'snow':{'color':PALE,'decor':[('poly',[(180,720),(230,880),(280,720)],PALE),('poly',[(60,700),(100,820),(140,700)],PALE)]},
 'wind':{'color':GREY,'shear':0.28,'decor':[('line',(-40,760,420,820,16),GREY)]},
 'sun':{'color':WARM,'dy':45,'decor':[('line',(230,760,230,920,20),WARM),('line',(60,730,-40,850,18),WARM),('line',(400,730,500,850,18),WARM)]},
}
TRIG={w:w for w in STYLES}; TRIG.update({'sunny':'sun','storm':'wind','frost':'snow'})
def build(base,out,family): return state_font(base,out,family,TRIG,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Weather.ttf")); ap.add_argument("--family",default="SmartOT Weather")
    a=ap.parse_args(); build(a.base,a.out,a.family)
