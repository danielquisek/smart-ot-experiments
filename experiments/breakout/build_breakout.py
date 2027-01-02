#!/usr/bin/env python3
"""Breakout: a/d move paddle, s stays; ball and bricks advance each key. Deterministic finite state."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

# state: paddle 0-4, ball x 0-6 y 0-5, dx,dy, bricks mask 6, score, over
INIT=(2,3,1,1,1,0b111111,0,0)
def step(s,inp):
    p,x,y,dx,dy,bricks,score,over=s
    if over: return s
    p=max(0,min(4,p+(-1 if inp=='a' else 1 if inp=='d' else 0)))
    x+=dx; y+=dy
    if x<0: x,dx=0,1
    if x>6: x,dx=6,-1
    if y>5:
        y,dy=5,-1
        idx=x if x<6 else 5
        if bricks>>idx & 1:
            bricks&=~(1<<idx); score=min(9,score+1)
            if bricks==0: over=2
    if y==0:
        if p<=x<=p+2: y,dy=1,1
        else: over=1
    return (p,x,y,dx,dy,bricks,score,over)
def draw(s):
    p,x,y,dx,dy,bricks,score,over=s; cells={}
    cols=[(220,60,60,255),(240,150,40,255),(240,210,60,255),(80,190,90,255),(60,140,220,255),(160,90,220,255)]
    for i in range(6):
        if bricks>>i & 1: cells[(i,5)]=cols[i]
    for i in range(3): cells[(p+i,0)]=(27,27,47,255)
    cells[(x,y)]=(255,255,255,255) if not over else (217,43,43,255)
    label='OVER' if over==1 else 'WIN' if over==2 else 'SCORE'
    return board_art(cells,7,6,score,label,cell=95)
def build(base,out,family):
    return game_font(base,out,family,INIT,step,'ads',draw,lambda s:s[6],lambda s:s[7]==1)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Breakout.ttf")); ap.add_argument("--family",default="SmartOT Breakout")
    a=ap.parse_args(); build(a.base,a.out,a.family)
