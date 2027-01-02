#!/usr/bin/env python3
"""Platformer: a/d move, w jump. Coins, pits, patrolling enemy, flag.
Original plumber-inspired mechanics; no Nintendo assets or names.
State: x, y, vy, coin mask, enemy alive, patrol phase, lives, over."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

PITS={4,7}
PLAT_X={2,3,5,6,8}
COINS=[(3,1),(8,1)]
INIT=(0,0,0,0,1,0,1,0)
def sup(x,y):
    if y==0: return x not in PITS
    if y==1: return x in PLAT_X
    return False
def step(s,inp):
    x,y,vy,coins,ea,ph,lives,over=s
    if over: return s
    py=y
    if inp=='a': x=max(0,x-1)
    elif inp=='d': x=min(9,x+1)
    elif inp=='w' and sup(x,y) and vy==0: vy=2
    if vy==2: y=min(2,y+1); vy=1
    elif vy==1: vy=0
    elif not sup(x,y): y=max(-1,y-1)
    ex=6
    for i,(cx,cy) in enumerate(COINS):
        if (x,y)==(cx,cy): coins|=1<<i
    if ea and x==ex and y==0:
        if py>0:
            ea=0
        else:
            lives-=1
            if lives<=0: over=1
            else: x,y,vy=0,0,0
    if y<0 and not over:
        lives-=1
        if lives<=0: over=1
        else: x,y,vy=0,0,0
    if x==9 and y==0: over=2
    return (x,y,vy,coins,ea,ph,lives,over)
def score(s):
    return bin(s[3]).count('1')+(0 if s[4] else 1)
def draw(s):
    x,y,vy,coins,ea,ph,lives,over=s
    cells={}
    for cx in range(10):
        if cx not in PITS: cells[(cx,0)]=(150,95,55,255)
    for cx in PLAT_X: cells[(cx,1)]=(190,120,70,255)
    for i,(cx,cy) in enumerate(COINS):
        if not coins>>i&1: cells[(cx,cy)]=(250,200,40,255)
    if ea: cells[(6,1)]=(120,70,180,255)
    cells[(9,1)]=(40,180,90,255)
    cells[(9,2)]=(40,180,90,255)
    cells[(x,y+1)]=(217,43,43,255) if over==1 else (35,90,220,255)
    label='OVER' if over==1 else 'WIN' if over==2 else 'SCORE'
    art=board_art(cells,10,4,score(s),label,cell=105,bg=(190,225,245,255))
    return art
def build(base,out,family):
    return game_font(base,out,family,INIT,step,'adw',draw,score,lambda s:s[7]==1)
if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Platformer.ttf")); ap.add_argument("--family",default="SmartOT Platformer")
    a=ap.parse_args(); build(a.base,a.out,a.family)
