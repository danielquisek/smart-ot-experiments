#!/usr/bin/env python3
"""Apps: scoped app names/extensions draw desktop window mocks above. Baked mocks, no real app or file."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

def window_art(title,initial,accent,kind='web'):
    W,H,Y=1750,980,820; ink=(27,27,47,255); grey=(210,214,222,255); paper=(250,250,248,255)
    shapes=[('rect',(-90,Y-20,W,H+Y+20),ink),('rect',(-70,Y,W-20,H+Y),paper),
      ('rect',(-70,H+Y-170,W-20,H+Y),grey)]
    for i,col in enumerate([(255,95,86,255),(255,189,46,255),(39,201,63,255)]):
        shapes.append(('circle',(40+i*130,H+Y-85),42,col))
    shapes.append(('rect',(430,H+Y-135,W-180,H+Y-35),(255,255,255,255)))
    if kind=='web':
        shapes += [('rect',(-70,Y+560,650,Y+760),accent),
          ('rect',(760,Y+640,W-180,Y+700),(190,195,205,255)),
          ('rect',(760,Y+500,W-320,Y+545),(210,214,222,255)),
          ('rect',(760,Y+390,W-260,Y+435),(210,214,222,255)),
          ('rect',(-70,Y+180,520,Y+240),(225,228,235,255)),
          ('rect',(620,Y+180,1120,Y+240),(225,228,235,255)),
          ('rect',(1220,Y+180,W-180,Y+240),(225,228,235,255))]
    elif kind=='doc':
        for i in range(6): shapes.append(('rect',(260,Y+650-i*105,W-420,Y+690-i*105),(205,210,220,255)))
        shapes.append(('rect',(260,Y+720,900,Y+780),accent))
    elif kind=='grid':
        for r in range(6):
            for c in range(6):
                col=accent if r==0 else (232,240,232,255) if (r+c)%2 else paper
                shapes.append(('rect',(40+c*270,Y+90+r*105,290+c*270,Y+180+r*105),col))
    elif kind=='slides':
        for i in range(3): shapes.append(('rect',(-30,Y+120+i*230,430,Y+300+i*230),accent if i==0 else grey))
        shapes.append(('rect',(540,Y+300,W-180,Y+760),accent))
    elif kind=='canvas':
        shapes += [('rect',(-70,Y,150,H+Y-170),(55,55,65,255)),
          ('circle',(760,Y+430),230,accent),('rect',(1050,Y+180,1450,Y+620),(250,190,60,255))]
    elif kind=='terminal':
        shapes=[('rect',(-90,Y-20,W,H+Y+20),ink),('rect',(-70,Y,W-20,H+Y),(18,22,20,255)),
          ('rect',(-70,H+Y-170,W-20,H+Y),(45,50,48,255))]
        for i,col in enumerate([(255,95,86,255),(255,189,46,255),(39,201,63,255)]):
            shapes.append(('circle',(40+i*130,H+Y-85),42,col))
    elif kind=='calendar':
        for r in range(4):
            for c in range(7):
                shapes.append(('rect',(20+c*235,Y+80+r*150,230+c*235,Y+210+r*150),accent if (r,c)==(1,3) else (238,240,245,255)))
    elif kind=='photos':
        cols=[accent,(250,190,60,255),(90,180,220,255),(150,210,140,255),(240,130,160,255),(170,150,230,255)]
        for i,col in enumerate(cols):
            r,c=divmod(i,3); shapes.append(('rect',(30+c*560,Y+80+r*330,550+c*560,Y+380+r*330),col))
    texts=[(title,470,H+Y-105,0.24,ink),(initial,80,Y+560,0.85,(255,255,255,255))]
    if kind=='terminal': texts=[(title,470,H+Y-105,0.24,(230,230,230,255)),
        ('$ hello world',40,Y+560,0.34,(80,255,140,255)),('> ready',40,Y+420,0.34,(80,255,140,255))]
    k=1.65
    shapes=[(it[0],tuple(round(v*k) for v in it[1]),it[2]) if it[0]!='circle' else (it[0],(round(it[1][0]*k),round(it[1][1]*k)),round(it[2]*k),it[3]) for it in shapes]
    texts=[(t,round(x*k),round(y*k),sc*k,col) for t,x,y,sc,col in texts]
    return {'shapes':shapes,'texts':texts}

APPS=[('word','Word','W',(35,90,200,255),'doc'),('.docx','Word','W',(35,90,200,255),'doc'),
('excel','Excel','X',(20,140,70,255),'grid'),('.xlsx','Excel','X',(20,140,70,255),'grid'),
('powerpoint','PowerPoint','P',(220,90,40,255),'slides'),('.pptx','PowerPoint','P',(220,90,40,255),'slides'),
('photoshop','Photoshop','Ps',(30,50,120,255),'canvas'),('.psd','Photoshop','Ps',(30,50,120,255),'canvas'),
('figma','Figma','F',(150,80,220,255),'canvas'),('terminal','Terminal','>_',(40,200,100,255),'terminal'),
('mail','Mail','@',(70,140,230,255),'doc'),('calendar','Calendar','31',(220,50,60,255),'calendar'),
('music','Music','M',(220,60,120,255),'photos'),('photos','Photos','*',(240,170,40,255),'photos'),
('.pdf','PDF','PDF',(200,40,40,255),'doc'),('.png','Image','PNG',(90,170,90,255),'photos')]
STYLES={}; PATTERNS=[]
for src,title,initial,accent,kind in APPS:
    sid=src.replace('.','ext')
    STYLES[sid]={'color':accent,'weight':700,'art':window_art(title,initial,accent,kind)}
    PATTERNS.append((src,sid)); PATTERNS.append((src.capitalize(),sid))
def generic(b):
    from smartot_helpers import glyph_for as _g, composite as _c
    for ch in 'abcdefghijklmnopqrstuvwxyz':
        g=_g(b.f,ch)
        if g+'.prot' not in b.f.getGlyphOrder(): _c(b.f,g+'.prot',[(g,0,0)],b.adv(g))
    for ch in 'abcdefghijklmnopqrstuvwxyz0123456789':
        b.styled_twin(ch,'genericapp',{'weight':700,'art':window_art('document','?',(120,130,150,255),'doc')})
def build(base,out,family):
    from smartot_helpers import load as _load, glyph_for as _gf
    f=_load(base); letters=[_gf(f,c) for c in 'abcdefghijklmnopqrstuvwxyz']
    fea="@aletters = ["+' '.join([x for g in letters for x in (g,g+".prot")])+"];\n"
    for n in range(1,9):
        for extlen in (2,3,4):
            fea+=f" lookup GenericExt{n}_{extlen} {{\n"
            for ch in 'abcdefghijklmnopqrstuvwxyz':
                g=_gf(f,ch); mid=' '.join(['@aletters']*n); ext=' '.join(['@aletters']*extlen)
                fea+=f"  sub {g}' {mid} {_gf(f,'.')} {ext} @bnd by {g}.genericapp;\n"
            fea+=f" }} GenericExt{n}_{extlen};\n"
    return pattern_font(base,out,family,PATTERNS,STYLES,extra_fea=fea,extra_setup=generic)

if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-Apps.ttf")); ap.add_argument("--family",default="SmartOT Apps")
    a=ap.parse_args(); build(a.base,a.out,a.family)
