#!/usr/bin/env python3
"""Runner: a/d change lane, w jumps, s runs; obstacles scroll each key. Deterministic finite state."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

# state lane 0-2, air 0-2, tick mod 12, score, over; obstacle lane by tick
INIT=(1,0,0,0,0)
OBS={3:1,6:0,9:2,11:1}
def step(s,inp):
    lane,air,tick,score,over=s
    if over: return s
    lane=max(0,min(2,lane+(-1 if inp=='a' else 1 if inp=='d' else 0)))
    if inp=='w' and air==0: air=2
    tick=(tick+1)%12
    if tick in OBS and OBS[tick]==lane and air==0: over=1
    elif tick in OBS: score=min(9,score+1)
    if score>=9: over=2
    air=max(0,air-1)
    return (lane,air,tick,score,over)
def draw(s):
    lane,air,tick,score,over=s; cells={}
    for dt in range(6):
        t=(tick+dt)%12
        if t in OBS: cells[(dt,OBS[t])]=(220,70,50,255)
    cells[(0,lane)]=(40,120,230,255) if not over else (217,43,43,255)
    if air: cells[(0,lane)]=(250,200,40,255)
    label='CRASH' if over==1 else 'WIN' if over==2 else 'SCORE'
    return board_art(cells,6,3,score,label,cell=110,bg=(235,240,230,255))
def build(base,out,family):
    return game_font(base,out,family,INIT,step,'adws',draw,lambda s:s[3],lambda s:s[4]==1)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Runner.ttf")); ap.add_argument("--family",default="SmartOT Runner")
    a=ap.parse_args(); build(a.base,a.out,a.family)
