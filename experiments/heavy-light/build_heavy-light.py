#!/usr/bin/env python3
"""HeavyLight: heavy words sink dark and bold, light words float pale. Fixed dictionary."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

HEAVY='lead stone iron debt grief guilt concrete anchor mountain winter silence duty sorrow burden steel grave'.split()
LIGHT='feather hope breeze bubble cloud whisper dawn featherlight helium balloon petal spark feather'.split()
STYLES={'heavy':{'dy':-190,'weight':900,'color':(35,35,45,255)},
 'light':{'dy':190,'weight':300,'color':(120,170,220,255),'shear':0.08}}
PATTERNS=[]
for w in dict.fromkeys(HEAVY): PATTERNS += [(w,'heavy'),(w.capitalize(),'heavy')]
for w in dict.fromkeys(LIGHT): PATTERNS += [(w,'light'),(w.capitalize(),'light')]
def build(base,out,family): return pattern_font(base,out,family,PATTERNS,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-HeavyLight.ttf")); ap.add_argument("--family",default="SmartOT HeavyLight")
    a=ap.parse_args(); build(a.base,a.out,a.family)
