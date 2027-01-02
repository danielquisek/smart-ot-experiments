#!/usr/bin/env python3
"""LieDetector: hedging phrases shift, pale and sweat. Fixed phrase list, a joke not a detector."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

SWEAT=(0,140,200,255)
ST={'hedge':{'color':(150,90,180,255),'shear':-0.14,'dy':-25,
  'decor':[('circle',(420,760),42,SWEAT),('poly',[(390,790),(420,900),(450,790)],SWEAT)]},
 'strong':{'color':(190,40,90,255),'shear':0.18,'dy':35,'weight':700,
  'decor':[('circle',(420,820),52,SWEAT),('circle',(-30,760),38,SWEAT)]}}
WORDS=['maybe','probably','perhaps','honestly','actually','basically','literally','obviously','clearly','simply','just','really','very','quite','somehow','apparently','supposedly']
PHRASES=['trust me','believe me','to be honest','in my opinion','as far as i know','i swear','no offence','with respect','at the end of the day']
PATTERNS=[(w,'hedge') for w in WORDS]+[(w.capitalize(),'hedge') for w in WORDS]+[(p,'strong') for p in PHRASES]+[(p.capitalize(),'strong') for p in PHRASES]
def build(base,out,family): return pattern_font(base,out,family,PATTERNS,ST)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-LieDetector.ttf")); ap.add_argument("--family",default="SmartOT LieDetector")
    a=ap.parse_args(); build(a.base,a.out,a.family)
