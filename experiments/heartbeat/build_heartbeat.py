#!/usr/bin/env python3
"""Heartbeat: BPM values and resting/running/panic show ECG trace and zone above. Scoped values, no sensor."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

def ecg(col):
    pts=[(-80,1120),(120,1120),(190,1240),(260,980),(330,1120),(520,1120),(590,1240),(660,980),(730,1120)]
    return [('line',(*pts[i],*pts[i+1],26),col) for i in range(len(pts)-1)]
def style(bpm):
    col=(14,122,61,255) if bpm<100 else (217,119,6,255) if bpm<140 else (217,43,43,255)
    zone='resting' if bpm<80 else 'active' if bpm<120 else 'hard' if bpm<160 else 'max'
    return {'color':col,'weight':700,'annotation':(f"{bpm} bpm {zone}",col),'ann_shapes':ecg(col)}
STYLES={}; PATTERNS=[]
for bpm in list(range(40,191,2)):
    STYLES[bpm]=style(bpm)
    for src in (f"{bpm} bpm",f"{bpm} BPM",f"{bpm}bpm"): PATTERNS.append((src,bpm))
for word,bpm in [('resting',62),('walking',96),('running',148),('panic',172),('sleeping',52)]:
    STYLES[word]=style(bpm); PATTERNS += [(word,word),(word.capitalize(),word)]
def build(base,out,family): return pattern_font(base,out,family,PATTERNS,STYLES)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Heartbeat.ttf")); ap.add_argument("--family",default="SmartOT Heartbeat")
    a=ap.parse_args(); build(a.base,a.out,a.family)
