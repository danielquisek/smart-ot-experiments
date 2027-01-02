#!/usr/bin/env python3
"""Flappy: f flaps, s glides; bird, pipes and score advance each key. Deterministic finite state."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

# state bird y 0-5, vel -1..1, pipe x 0-6 (7=off), gap 1-4, score, over
INIT=(3,0,6,2,0,0)
GAPS=[2,3,1,4,2,3]
def step(s,inp):
    y,v,px,gap,score,over=s
    if over: return s
    v=1 if inp=='f' else max(-1,v-1)
    y+=v; px-=1
    if px==1 and abs(y-gap)>0: over=1
    if px<0:
        score=min(9,score+1); px=6; gap=GAPS[score%len(GAPS)]
        if score>=9: over=2
    if y<0 or y>5: over=1; y=max(0,min(5,y))
    return (y,v,px,gap,score,over)
def draw(s):
    y,v,px,gap,score,over=s; cells={}
    if px<=6:
        for r in range(6):
            if r!=gap: cells[(px,r)]=(50,170,80,255)
    cells[(1,y)]=(250,200,40,255) if not over else (217,43,43,255)
    label='OVER' if over==1 else 'WIN' if over==2 else 'SCORE'
    return board_art(cells,7,6,score,label,cell=95,bg=(190,225,245,255))
def build(base,out,family):
    return game_font(base,out,family,INIT,step,'fs',draw,lambda s:s[4],lambda s:s[5]==1)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Flappy.ttf")); ap.add_argument("--family",default="SmartOT Flappy")
    a=ap.parse_args(); build(a.base,a.out,a.family)
