#!/usr/bin/env python3
"""TimeTravel: year + colon restyles following text by era. Scoped years, Inter twins only."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

STYLES={
 'medieval':{'sx':0.72,'adv_scale':0.72,'sy':1.25,'shear':-0.08,'weight':800,'color':(60,35,20,255),
   'decor':[('poly',[(200,720),(250,900),(300,720)],(60,35,20,255))]},
 'victorian':{'sx':1.08,'adv_scale':1.08,'sy':1.12,'weight':700,'color':(80,55,35,255)},
 'swiss':{'sx':1.02,'adv_scale':1.02,'weight':600,'color':(227,6,19,255)},
 'terminal':{'adv':620,'weight':500,'color':(20,180,80,255)},
 'future':{'sx':1.25,'adv_scale':1.25,'shear':0.18,'weight':300,'color':(0,150,220,255)}}
TRIG={'1450':'medieval','1600':'medieval','1890':'victorian','1920':'victorian',
 '1960':'swiss','1984':'terminal','2026':'swiss','2050':'future'}
def build(base,out,family): return state_font(base,out,family,TRIG,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-TimeTravel.ttf")); ap.add_argument("--family",default="SmartOT TimeTravel")
    a=ap.parse_args(); build(a.base,a.out,a.family)
