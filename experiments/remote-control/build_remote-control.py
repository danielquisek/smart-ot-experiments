#!/usr/bin/env python3
"""RemoteControl: type remote buttons, a TV remote draws above the text.
Tokens: power vol+ vol- ch+ ch- mute ok menu 0-9, space separated.
State: power, volume 0-4 (shown x2), channel 0-9, mute, menu, last button.
Deterministic calt state machine; board carried by each token's last glyph."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *
from collections import deque, defaultdict

TOKENS=['power','vol+','vol-','ch+','ch-','mute','ok','menu']+[str(d) for d in range(10)]
def cat(tok):
    if tok=='power': return 'power'
    if tok.startswith('vol'): return 'vol'
    if tok.startswith('ch'): return 'ch'
    if tok.isdigit(): return 'num'
    return tok
INIT=(0,1,1,0,0,'power')
def step(s,tok):
    power,vol,ch,mute,menu,last=s
    last=cat(tok)
    if tok=='power':
        power=1-power; menu=0
        return (power,vol,ch,mute,menu,last)
    if not power:
        return (power,vol,ch,mute,0,last)
    if tok=='vol+': vol=min(2,vol+1); mute=0
    elif tok=='vol-': vol=max(0,vol-1)
    elif tok=='ch+': ch=ch%9+1
    elif tok=='ch-': ch=(ch-2)%9+1
    elif tok=='mute': mute=1-mute
    elif tok=='menu': menu=1-menu
    elif tok=='ok': menu=0
    elif tok.isdigit() and tok!='0': ch=int(tok)
    return (power,vol,ch,mute,menu,last)

INKC=(27,27,47,255); BODY=(35,35,45,255); BTN=(70,70,85,255)
HI=(227,6,19,255); SCREEN=(170,220,245,255); DARK=(20,25,35,255)
def art(s):
    power,vol,ch,mute,menu,last=s
    shapes=[('rect',(-90,800,650,2450),INKC),('rect',(-60,830,620,2420),BODY),
            ('rect',(-20,2050,580,2380),SCREEN if power else DARK)]
    texts=[]
    if not power: disp='OFF'
    elif menu: disp='MENU'
    elif mute: disp=f'CH{ch} MUTE'
    else: disp=f'CH{ch} VOL{vol*4}'
    texts.append((disp,10,2180,0.30,INKC if power else (150,150,160,255)))
    if power and not menu:
        for i in range(vol):
            shapes.append(('rect',(30+i*90,2090,100+i*90,2140),(40,160,80,255)))
    buttons=[('PWR','power'),('VOL+','vol'),('VOL-','vol'),('CH+','ch'),('CH-','ch'),
             ('MUTE','mute'),('1','num'),('2','num'),('3','num'),('4','num'),
             ('5','num'),('6','num'),('7','num'),('8','num'),('9','num'),('0','num'),
             ('OK','ok'),('MENU','menu')]
    for i,(label,c) in enumerate(buttons):
        col,row=i%3,i//3
        x0=-20+col*210; y1=1980-row*185; y0=y1-145
        shapes.append(('rect',(x0,y0,x0+180,y1),HI if (c==last and (c!='num' or label==str(ch))) else BTN))
    return {'shapes':shapes,'texts':texts}

def build(base,out,family):
    seen={INIT:0}; q=deque([INIT]); trans={}
    while q:
        s=q.popleft()
        for tok in TOKENS:
            ns=step(s,tok); trans[(s,tok)]=ns
            if ns not in seen: seen[ns]=len(seen); q.append(ns)
    print(family,'states',len(seen))
    b=Builder(base,family); f=b.f
    # shared shape glyphs by geometry
    cache={}
    orig=b.decor_layers
    def shared(prefix,decor,adv):
        outl=[]
        for item in decor or []:
            key=str(item)
            if key not in cache:
                cache[key]=orig(f"sh{len(cache)}",[item],adv)[0]
            outl.append(cache[key])
        return outl
    b.decor_layers=shared
    # protected twins for token interiors
    prot={}
    for ch in 'abcdefghijklmnopqrstuvwxyz0123456789':
        g=glyph_for(f,ch); prot[ch]=composite(f,g+'.prot',[(g,0,0)],b.adv(g)) or g+'.prot'
    def seq(tok):
        return [glyph_for(f,c) if i==0 or not c.isalnum() or not tok[i-1].isalnum() else glyph_for(f,c)+'.prot'
                for i,c in enumerate(tok)]
    # carrier variant per state per final char
    finals=sorted({t[-1] for t in TOKENS})
    cat_finals={'power':'r','vol':'+-','ch':'+-','mute':'e','num':'0123456789','ok':'k','menu':'u'}
    variants={}
    for s,sid in seen.items():
        a=art(s)
        for ch in (str(s[2])+'0' if s[5]=='num' and s[0] else '0123456789' if s[5]=='num' else cat_finals[s[5]]):
            variants[(s,ch)]=b.styled_twin(ch,f"rc{sid}",{'art':a})
    boundary=[glyph_for(f,c) for c in ' .,!?;:' if glyph_for(f,c)]
    fea=cls('bnd',boundary)
    letters=[glyph_for(f,c) for c in 'abcdefghijklmnopqrstuvwxyz0123456789']
    fea+=cls('alnum',letters+[g+'.prot' for g in letters])
    fea+="feature calt {\n lookup Protect {\n"
    for ch in 'abcdefghijklmnopqrstuvwxyz0123456789':
        g=glyph_for(f,ch); fea+=f"  sub @alnum {g}' by {g}.prot;\n"
    fea+=" } Protect;\n"
    space=glyph_for(f,' ')
    # group prev carriers by (token,next state)
    groups=defaultdict(list)
    for (s,tok),ns in trans.items():
        for ch in (str(s[2])+'0' if s[5]=='num' and s[0] else '0123456789' if s[5]=='num' else cat_finals[s[5]]):
            groups[(tok,ns)].append(variants[(s,ch)])
    for (tok,ns),prevs in groups.items():
        fea+=cls(f"p{seen[ns]}_{tok.replace('+','p').replace('-','m')}",prevs)
    fea+=" lookup Remote useExtension {\n"
    for tok in sorted(TOKENS,key=lambda t:-len(t)):
        sq=seq(tok); prefix=' '.join(sq[:-1]); lastg=sq[-1]
        tag=tok.replace('+','p').replace('-','m')
        results=sorted({trans[(s,tok)] for s in seen},key=lambda s:seen[s])
        for ns in results:
            fea+=f"  sub @p{seen[ns]}_{tag} {space} {prefix} {lastg}' @bnd by {variants[(ns,tok[-1])]};\n".replace('  ',' ')
        ns=step(INIT,tok)
        fea+=f"  sub {prefix} {lastg}' @bnd by {variants[(ns,tok[-1])]};\n".replace('  ',' ')
    fea+=" } Remote;\n"
    fea+="} calt;\n"
    print('glyphs',len(f.getGlyphOrder()),'variants',len(variants),'layers',len(b.layers))
    return b.finish(out,fea)
if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-RemoteControl.ttf")); ap.add_argument("--family",default="SmartOT RemoteControl")
    a=ap.parse_args(); build(a.base,a.out,a.family)
