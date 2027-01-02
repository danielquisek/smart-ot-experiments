#!/usr/bin/env python3
"""MarbleRun: a/d tilt, s drop/nudge. Marble rolls a drawn track with
ramps, a loop, a funnel and a lift; collect stars, reach the cup.
State: position along track, velocity, star mask, over."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

# track cells (col,row from bottom), left to right, down, loop, lift, cup
PATH=[(0,5),(1,5),(2,4),(3,4),(4,3),(5,3),(6,3),(7,2),(8,2),(9,2),
      (9,1),(8,1),(7,1),(6,1),(5,1),(4,1),(3,1),(2,1),(2,2),(3,2),
      (4,2),(5,2),(6,2),(7,2),(8,2),(9,1),(9,0)]
# note revisits are the loop crossing; position index is the state
SLOPE=[0,1,1,0,1,0,0,1,0,0, 1,0,0,0,0,0,0,0,-1,0, 0,0,0,0,0,1,0]
STARS={4:0,12:1,20:2}
INIT=(0,0,0,0)
def step(s,inp):
    pos,vel,stars,over=s
    if over: return s
    if inp=='a': vel=max(0,vel-1)
    elif inp=='d': vel=min(2,vel+1)
    elif inp=='s': vel=max(vel,1)
    vel=max(0,min(2,vel+SLOPE[pos]))
    pos=min(len(PATH)-1,pos+1+vel)
    for p,i in STARS.items():
        if pos>=p: stars|=1<<i
    if pos>=len(PATH)-1: over=2
    return (pos,vel,stars,over)
def score(s): return bin(s[2]).count('1')
def draw(s):
    pos,vel,stars,over=s
    cells={}
    for (cx,cy) in PATH: cells[(cx,cy)]=(170,120,70,255)
    # funnel + lift markers
    cells[(9,3)]=(120,130,150,255); cells[(2,3)]=(90,170,90,255)
    for p,i in STARS.items():
        if not stars>>i&1: cells[PATH[p]]=(250,200,40,255)
    cells[PATH[-1]]=(40,180,90,255)
    cells[PATH[pos]]=(217,43,43,255)
    label='WIN' if over else 'SCORE'
    return board_art(cells,10,6,score(s),label,cell=115,bg=(245,240,225,255))
def build(base,out,family):
    return game_font(base,out,family,INIT,step,'ads',draw,score,lambda s:False)
if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-MarbleRun.ttf")); ap.add_argument("--family",default="SmartOT MarbleRun")
    a=ap.parse_args(); build(a.base,a.out,a.family)
