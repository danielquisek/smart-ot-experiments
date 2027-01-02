#!/usr/bin/env python3
"""PragueMap: type Prague place names, a stylised map draws above with
river, bridges, districts and a marker; consecutive places draw the
route segment between them. Stylised, not to scale."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *
from collections import defaultdict

# name, aliases, x, y on 1600x1100 map (y up)
PLACES=[
 ('Vltava',['Vltava','vltava'],760,520),
 ('Charles Bridge',['Charles Bridge','Karlův most','Karluv most'],700,620),
 ('Old Town',['Old Town','Staré Město','Stare Mesto'],820,640),
 ('Castle',['Castle','Hradčany','Hradcany','Prague Castle'],430,760),
 ('Petřín',['Petřín','Petrin'],380,520),
 ('Vyšehrad',['Vyšehrad','Vysehrad'],700,180),
 ('Žižkov',['Žižkov','Zizkov'],1250,560),
 ('Karlín',['Karlín','Karlin'],1180,820),
 ('Smíchov',['Smíchov','Smichov'],430,300),
 ('Vinohrady',['Vinohrady'],1150,380),
 ('Letná',['Letná','Letna'],700,920),
 ('National Theatre',['National Theatre','Národní divadlo'],760,430),
]
Y0=820
def art(idx,prev=None):
    shapes=[('rect',(-90,Y0-20,1550,Y0+1120),(27,27,47,255)),
            ('rect',(-70,Y0,1530,Y0+1100),(242,238,228,255))]
    # districts blobs
    for (x,y,w,h,c) in [(150,650,500,380,(225,215,195,255)),(850,550,620,420,(220,228,205,255)),
                        (850,120,620,380,(235,220,210,255)),(150,100,500,420,(228,222,200,255))]:
        shapes.append(('rect',(x,Y0+y,x+w,Y0+y+h),c))
    # Vltava S-curve as thick segments
    river=[(720,0),(700,250),(760,430),(700,620),(730,800),(660,1100)]
    for (x1,y1),(x2,y2) in zip(river,river[1:]):
        shapes.append(('line',(x1,Y0+y1,x2,Y0+y2,55),(90,170,220,255)))
    # bridges
    for y in (430,620,800):
        shapes.append(('line',(600,Y0+y,860,Y0+y,26),(150,110,70,255)))
    # all place dots
    for name,aliases,x,y in PLACES:
        shapes.append(('circle',(x,Y0+y),22,(120,120,130,255)))
    name,aliases,x,y=PLACES[idx]
    if prev is not None and prev!=idx:
        px,py=PLACES[prev][2],PLACES[prev][3]
        shapes.append(('line',(px,Y0+py,x,Y0+y,30),(227,6,19,255)))
        shapes.append(('circle',(px,Y0+py),34,(227,6,19,255)))
    shapes.append(('circle',(x,Y0+y),52,(227,6,19,255)))
    shapes.append(('circle',(x,Y0+y),24,(255,255,255,255)))
    texts=[(name.upper(),40,Y0+990,0.30,(27,27,47,255))]
    k=1.7
    shapes=[(it[0],tuple(round(v*k) if i else round(v*k)-700 for i,v in enumerate(it[1])),it[2]) if it[0]!='circle' else (it[0],(round(it[1][0]*k)-700,round(it[1][1]*k)),round(it[2]*k),it[3]) for it in shapes]
    texts=[(tx,round(x*k)-700,round(y*k),sc*k,col) for tx,x,y,sc,col in texts]
    return {'shapes':shapes,'texts':texts}

for _n,_als,_x,_y in PLACES:
    for _a in list(_als):
        if _a.lower() not in _als: _als.append(_a.lower())
def build(base,out,family):
    b=Builder(base,family); f=b.f
    cache={}
    orig=b.decor_layers
    def shared(prefix,decor,adv):
        outl=[]
        for item in decor or []:
            key=str(item)
            if key not in cache: cache[key]=orig(f"sh{len(cache)}",[item],adv)[0]
            outl.append(cache[key])
        return outl
    b.decor_layers=shared
    chars=sorted({c for _,aliases,_,_ in PLACES for a in aliases for c in a if c.isalnum()})
    for ch in chars:
        g=glyph_for(f,ch)
        if g and g+'.prot' not in f.getGlyphOrder():
            composite(f,g+'.prot',[(g,0,0)],b.adv(g))
    def seq(alias):
        return [glyph_for(f,c) if i==0 or not c.isalnum() or not alias[i-1].isalnum() else glyph_for(f,c)+'.prot'
                for i,c in enumerate(alias)]
    finals=sorted({a[-1] for _,aliases,_,_ in PLACES for a in aliases})
    variants={}
    for idx in range(len(PLACES)):
        for prev in [None]+list(range(len(PLACES))):
            a=art(idx,prev)
            for ch in finals:
                variants[(prev,idx,ch)]=b.styled_twin(ch,f"pm{prev}_{idx}",{'art':a})
    boundary=[glyph_for(f,c) for c in ' .,!?;:' if glyph_for(f,c)]
    fea=cls('bnd',boundary)
    letters=[glyph_for(f,c) for c in chars]
    fea+=cls('alnum',letters+[g+'.prot' for g in letters if g+'.prot' in f.getGlyphOrder()])
    fea+="feature calt {\n lookup Protect {\n"
    for ch in chars:
        g=glyph_for(f,ch); fea+=f"  sub @alnum {g}' by {g}.prot;\n"
    fea+=" } Protect;\n"
    space=glyph_for(f,' ')
    # prev carrier classes per prev place
    for prev in range(len(PLACES)):
        prevs=[variants[(p,prev,ch)] for p in [None]+list(range(len(PLACES))) for ch in finals]
        fea+=cls(f"prev{prev}",prevs)
    aliases=[(a,idx) for idx,(_,als,_,_) in enumerate(PLACES) for a in als]
    fea+=" lookup PragueMap {\n"
    for alias,idx in sorted(aliases,key=lambda t:-len(t[0])):
        sq=seq(alias); prefix=' '.join(sq[:-1]); lastg=sq[-1]
        for prev in range(len(PLACES)):
            fea+=f"  sub @prev{prev} {space} {prefix} {lastg}' @bnd by {variants[(prev,idx,alias[-1])]};\n".replace('  ',' ')
        fea+=f"  sub {prefix} {lastg}' @bnd by {variants[(None,idx,alias[-1])]};\n".replace('  ',' ')
    fea+=" } PragueMap;\n"
    fea+="} calt;\n"
    return b.finish(out,fea)
if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-PragueMap.ttf")); ap.add_argument("--family",default="SmartOT PragueMap")
    a=ap.parse_args(); build(a.base,a.out,a.family)
