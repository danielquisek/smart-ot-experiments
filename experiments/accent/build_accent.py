#!/usr/bin/env python3
"""Accent: czech/french/texan + colon respells following text by letter rules. Caricature, scoped."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

STYLES={'czech':{'color':(180,30,50,255)},'french':{'color':(40,70,180,255),'shear':0.12},
 'texan':{'color':(190,110,20,255),'sx':1.12,'adv_scale':1.12}}
MAP={}
for a,b in [('w','v'),('W','V'),('j','y'),('J','Y')]: MAP[('czech',a)]={'render':b}
for ch in 'hH': MAP[('french',ch)]={'sx':0.25,'adv_scale':0.35,'color':(170,180,220,255)}
for ch in 'rR': MAP[('french',ch)]={'shear':-0.25}
for ch in 'iI': MAP[('texan',ch)]={'render':'a','sx':1.5,'adv_scale':1.5}
for ch in 'yY': MAP[('texan',ch)]={'render':'a','sx':1.4,'adv_scale':1.4}
def build(base,out,family):
    return state_font(base,out,family,{k:k for k in STYLES},STYLES,letter_map=MAP)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Accent.ttf")); ap.add_argument("--family",default="SmartOT Accent")
    a=ap.parse_args(); build(a.base,a.out,a.family)
