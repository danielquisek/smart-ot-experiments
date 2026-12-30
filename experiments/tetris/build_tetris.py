#!/usr/bin/env python3
"""A miniature falling-tetromino game, implemented entirely in GSUB.

A 4×4 board, all seven standard tetromino shapes in a fixed sequence,
simplified clockwise rotation kicks, manual gravity, and a six-line
goal. Enumerate the complete reachable game graph; input commands
substitute to the next state glyph, and the closing bracket draws that
state. No JavaScript game engine, no prebaked command strings.
"""
import argparse
from collections import deque
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent/"src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import add_glyph, cmap, glyph_for, load, rename
import unicodedata

W=4
GOAL=6
MAX_MOVES=48
MOVES="LRTDH"
PIECES="IJLSTZO"
# Coordinates have y increasing upward.
_SHAPES=(
    ((0,0),(1,0),(2,0),(3,0)), # I
    ((0,0),(1,0),(0,1),(1,1)), # O
    ((0,0),(1,0),(2,0),(1,1)), # T
    ((0,0),(1,0),(2,0),(0,1)), # L
    ((0,0),(1,0),(1,1),(2,1)), # S
    ((1,0),(2,0),(0,1),(1,1)), # Z
    ((0,0),(1,0),(2,0),(2,1)), # J
)
BASE_SHAPES=tuple(dict(zip("IOTLSZJ",_SHAPES))[p] for p in PIECES)
KICKS=((0,0),(0,-1),(-1,0),(1,0),(-2,0),(-3,0),
       (0,-2),(0,-3),(-1,-1),(-1,-2),(-1,-3))


def rotations(shape):
    result=[]
    for _ in range(4):
        xmin=min(x for x,y in shape);ymin=min(y for x,y in shape)
        shape=tuple(sorted((x-xmin,y-ymin) for x,y in shape))
        if shape not in result:result.append(shape)
        shape=tuple((y,-x) for x,y in shape)
    return tuple(result)


SHAPES=tuple(rotations(s) for s in BASE_SHAPES)


def mask(piece,rotation,x,y):
    result=0
    for a,b in SHAPES[piece][rotation]:
        xx,yy=x+a,y+b
        if not (0<=xx<W and 0<=yy<W):
            return 0
        result|=1<<(W*yy+xx)
    return result


# state = (settled mask, falling piece index (-1=over,-2=won),
#          rotation, bottom-left x, bottom-left y, total cleared lines)
def spawn(board,piece,score):
    x=(W-1-max(a for a,b in SHAPES[piece][0]))//2
    y=W-1-max(b for a,b in SHAPES[piece][0])
    if not (board&mask(piece,0,x,y)):
        return board,piece,0,x,y,score
    return board,-1,0,0,0,score


START=spawn(0,0,0)


def transition(state,command):
    board,piece,rot,x,y,score=state
    if piece<0:
        return state
    def fits(r,xx,yy):
        m=mask(piece,r,xx,yy)
        return bool(m and not (board&m))
    if command in "LR":
        xx=x+(1 if command=="R" else -1)
        return (board,piece,rot,xx,y,score) if fits(rot,xx,y) else state
    if command=="T":
        rr=(rot+1)%len(SHAPES[piece])
        for dx,dy in KICKS:
            if fits(rr,x+dx,y+dy):
                return board,piece,rr,x+dx,y+dy,score
        return state
    if command=="D" and fits(rot,x,y-1):
        return board,piece,rot,x,y-1,score
    if command not in "DH":
        raise ValueError(command)
    if command=="H":
        while fits(rot,x,y-1):
            y-=1
    board|=mask(piece,rot,x,y)
    rows=[(board>>(W*i))&((1<<W)-1) for i in range(W)]
    remaining=[r for r in rows if r!=(1<<W)-1]
    score+=W-len(remaining)
    board=sum(r<<(W*i) for i,r in enumerate(remaining))
    if score>=GOAL:
        return board,-2,0,0,0,score
    return spawn(board,(piece+1)%len(PIECES),score)


def state_code(state):
    board,piece,rot,x,y,score=state
    p="over" if piece==-1 else "win" if piece==-2 else PIECES[piece]
    return f"{board:04X}.{p}.{rot}.{x}.{y}.{score}"


def state_name(state):
    return "tet.state."+state_code(state)


def frame_name(state):
    return "tet.frame."+state_code(state)


def all_states():
    paths={START:""}
    pending=deque([START])
    while pending:
        s=pending.popleft()
        for cmd in MOVES:
            dest=transition(s,cmd)
            if dest not in paths:
                paths[dest]=paths[s]+cmd
                pending.append(dest)
    assert any(s[1]==-2 for s in paths)
    assert any(s[1]==-1 for s in paths)
    assert {s[1] for s in paths}==set(range(len(PIECES)))|{-1,-2}
    return paths


CELL=180
GRID_X=44
GRID_Y=84
MARGIN=14
ADVANCE=1390


def rect(pen,x0,y0,x1,y1):
    points=[(round(x0),round(y0)),(round(x1),round(y0)),
            (round(x1),round(y1)),(round(x0),round(y1))]
    pen.moveTo(points[0])
    for p in points[1:]:pen.lineTo(p)
    pen.closePath()


def frame(pen,x0,y0,x1,y1,t):
    rect(pen,x0,y0,x1,y0+t)
    rect(pen,x0,y1-t,x1,y1)
    rect(pen,x0,y0+t,x0+t,y1-t)
    rect(pen,x1-t,y0+t,x1,y1-t)


def build_tetris(base_path,out_path,family):
    f=load(base_path)
    assert f["head"].unitsPerEm==1000
    glyf=f["glyf"]
    glyphset=f.getGlyphSet()
    paths=all_states()

    def label(pen,text,x,y,scale):
        for char in text:
            name=glyph_for(f,char)
            if name is None: raise ValueError(char)
            rp=DecomposingRecordingPen(glyphset)
            glyphset[name].draw(rp)
            rp.replay(TransformPen(pen,(scale,0,0,scale,x,y)))
            x+=f["hmtx"][name][0]*scale

    def draw_board(pen,state):
        board,piece,rot,x,y,score=state
        x0,y0=GRID_X,GRID_Y
        # A thin lattice, filled settled blocks, and outline-only falling
        # blocks. Distinction does not depend on a colour palette.
        for n in range(W+1):
            rect(pen,x0+n*CELL-4,y0-4,x0+n*CELL+4,y0+W*CELL+4)
            rect(pen,x0-4,y0+n*CELL-4,x0+W*CELL+4,y0+n*CELL+4)
        active=mask(piece,rot,x,y) if piece>=0 else 0
        for yy in range(W):
            for xx in range(W):
                bit=1<<(W*yy+xx)
                a=x0+xx*CELL+MARGIN;b=y0+yy*CELL+MARGIN
                c=a+CELL-2*MARGIN;d=b+CELL-2*MARGIN
                if board&bit:
                    rect(pen,a,b,c,d)
                elif active&bit:
                    frame(pen,a,b,c,d,22)
        panel=838
        label(pen,"LINES",panel,710,0.12)
        label(pen,f"{score}/{GOAL}",panel,520,0.235)
        if piece>=0:
            label(pen,"NEXT",panel,380,0.12)
            nxt=(piece+1)%len(PIECES)
            for a,b in SHAPES[nxt][0]:
                xx=panel+a*78;yy=190+b*78
                frame(pen,xx,yy,xx+66,yy+66,12)
            label(pen,"PLAY",panel,67,0.14)
        else:
            label(pen,"WIN" if piece==-2 else "OVER",panel,260,0.19)
            label(pen,"GOAL" if piece==-2 else "BLOCKED",panel,166,0.11)

    for s in paths:
        add_glyph(f,state_name(s),TTGlyphPen(None).glyph(),0)
        pen=TTGlyphPen(glyphset)
        draw_board(pen,s)
        g=pen.glyph()
        g.recalcBounds(glyf)
        add_glyph(f,frame_name(s),g,ADVANCE,g.xMin)
    add_glyph(f,"tet.space",TTGlyphPen(None).glyph(),0)

    raw=[glyph_for(f,x) for x in MOVES]
    prefix=[glyph_for(f,x) for x in "tetris["]
    rb,space=[glyph_for(f,x) for x in "] "]
    word=[g for cp,g in sorted(cmap(f).items())
          if unicodedata.category(chr(cp))[0] in "LMN" or chr(cp)=="_"]
    def klass(name,gs):
        return f"@{name} = [{' '.join(dict.fromkeys(gs))}];\n"
    fea=klass("tetWord",word)+klass("tetCmd",raw)
    fea+=klass("tetState",[state_name(s) for s in paths])
    fea+=f"lookup TetPrefix {{ sub {' '.join(prefix)} by {state_name(START)}; }} TetPrefix;\n"
    fea+="lookup TetActivate {\n"
    mark=" ".join(g+"'" for g in prefix)
    fea+=f" ignore sub @tetWord {mark};\n"
    tails=[""]
    for n in range(1,MAX_MOVES+1):
        tails.append(" ".join(["@tetCmd"]*n))
        if n>1:tails.append((" "+space+" ").join(["@tetCmd"]*n))
    for tail in tails:
        fea+=f" ignore sub {mark} {tail} {rb} @tetWord;\n"
    seq=" ".join([prefix[0]+"' lookup TetPrefix"]+[g+"'" for g in prefix[1:]])
    for tail in tails:fea+=f" sub {seq} {tail} {rb};\n"
    fea+="} TetActivate;\nlookup TetMove useExtension {\n"
    for i,s in enumerate(paths):
        if i and i%24==0:fea+=" subtable;\n"
        for c,g in zip(MOVES,raw):
            dest=state_name(transition(s,c))
            for sep in (""," "+space):
                fea+=f" sub {state_name(s)}{sep} {g}' by {dest};\n"
    fea+="} TetMove;\nlookup TetFrame useExtension {\n"
    for i,s in enumerate(paths):
        if i and i%64==0:fea+=" subtable;\n"
        fea+=f" sub {state_name(s)} {rb}' by {frame_name(s)};\n"
    fea+=f" sub @tetState {space}' @tetState by tet.space;\n"
    fea+="} TetFrame;\nfeature calt { lookup TetActivate; lookup TetMove; lookup TetFrame; } calt;\n"
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})
    rename(f,family)
    f.save(out_path)
    return out_path


def make_proof(font_path,out_path):
    from PIL import Image,ImageDraw,ImageFont
    paths=all_states()
    win=min((p for s,p in paths.items() if s[1]==-2),key=len)
    over=min((p for s,p in paths.items() if s[1]==-1),key=len)
    img=Image.new("RGB",(1280,720),"white")
    d=ImageDraw.Draw(img)
    title=ImageFont.truetype(font_path,42)
    label=ImageFont.truetype(font_path,22)
    tiny=ImageFont.truetype(font_path,17)
    large=ImageFont.truetype(font_path,155)
    d.text((64,45),"SmartOT Tetris",font=title,fill="#161616")
    d.text((65,103),"Seven tetrominoes, a 4×4 board, and a six-line goal. All logic inside the font.",font=label,fill="#555555")
    d.line((64,154,1216,154),fill="#d7d7d7")
    samples=(("","01   Spawn"),("T","02   Rotate"),("HH","03   Clear & stack"),(over,"04   Game over"),(win,"05   Goal reached"))
    for i,(moves,caption) in enumerate(samples):
        value="tetris["+moves+"]"
        x=64+i*232
        d.text((x,195),caption,font=label,fill="#222222")
        d.text((x,275),value,font=large,fill="#181818")
        d.text((x,475),value,font=ImageFont.truetype(font_path,15) if i==4 else tiny,fill="#666666",features=["-calt"])
    d.line((64,532,1216,532),fill="#d7d7d7")
    d.text((64,558),"L  Left      R  Right      T  Turn      D  Step down      H  Hard drop",font=label,fill="#222222")
    d.text((64,607),"Solid blocks: settled. Outline blocks: falling. Invalid sideways moves leave the board unchanged.",font=tiny,fill="#555555")
    d.text((64,641),"Manual gravity · fixed piece order · clear six lines to win · edit commands to undo",font=tiny,fill="#555555")
    img.save(out_path)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description="Build SmartOT Tetris")
    ap.add_argument("--base",default=str(HERE.parent.parent/"base"/"SmartOT-Base.ttf"))
    ap.add_argument("--out",default=str(HERE/"SmartOT-Tetris.ttf"))
    ap.add_argument("--family",default="SmartOT Tetris")
    ap.add_argument("--proof",action="store_true")
    args=ap.parse_args()
    states=all_states()
    print("Reachable states:",len(states),"; piece states:",sorted({s[1] for s in states}))
    print("Winning commands:",min((p for s,p in states.items() if s[1]==-2),key=len))
    print(build_tetris(args.base,args.out,args.family))
    if args.proof:make_proof(args.out,HERE/"proof.png")
