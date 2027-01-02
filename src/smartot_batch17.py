#!/usr/bin/env python3
"""Shared engines for the January 2027 Smart Fonts batch.

Mechanisms, all inside the font file:
* pattern_style: exact phrases/words swap to styled twins (transform,
  colour, decorations, optional annotation/window artwork above).
* state_text: a trigger word + colon switches following text into a
  state carried glyph-to-glyph by calt (weather, tide, accent, era).
* game_font: deterministic finite-state games; every input letter
  carries the board after that move, state passed by calt.
Text layer is never changed.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, add_axis_twins
from smartot_numeric_geometry import fix_annotation_lsbs

INK=(27,27,47,255)
BOUNDARY=" .,!?;:)]}%”’-\n"

def shape_glyph(f,name,pts,adv=0):
    if name in f.getGlyphOrder(): return name
    pen=TTGlyphPen(None); pen.moveTo(pts[0])
    for p in pts[1:]: pen.lineTo(p)
    pen.closePath(); g=pen.glyph(); g.recalcBounds(f["glyf"])
    return add_glyph(f,name,g,adv,lsb=g.xMin)
def rect(f,name,x0,y0,x1,y1): return shape_glyph(f,name,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)])
def circle(f,name,cx,cy,r):
    pts=[(cx+r*math.cos(a),cy+r*math.sin(a)) for a in [i*math.pi/8 for i in range(16)]]
    return shape_glyph(f,name,[(round(x),round(y)) for x,y in pts])
def line_shape(f,name,x0,y0,x1,y1,t=18):
    dx,dy=x1-x0,y1-y0; L=max(1,math.hypot(dx,dy)); nx,ny=-dy/L*t/2,dx/L*t/2
    return shape_glyph(f,name,[(round(x0+nx),round(y0+ny)),(round(x1+nx),round(y1+ny)),(round(x1-nx),round(y1-ny)),(round(x0-nx),round(y0-ny))])

class Builder:
    def __init__(self,base,family):
        self.f=load(base); self.base=base; self.family=family
        self.layers={}; self.palette=[]; self.pal={}
        self.small={}; self.baked={}; self.axis={}
    def color(self,c):
        if c is None: return 0xFFFF
        if c not in self.pal:
            self.pal[c]=len(self.palette); self.palette.append(c)
        return self.pal[c]
    def adv(self,g): return self.f["hmtx"][g][0]
    def transformed(self,g,name,dx=0,dy=0,sx=1.0,sy=1.0,shear=0.0,adv=None,src=None):
        if name in self.f.getGlyphOrder(): return name
        src=src or g; gs=self.f.getGlyphSet(); pen=TTGlyphPen(gs)
        gs[src].draw(TransformPen(pen,(sx,0,shear,sy,dx,dy)))
        glyph=pen.glyph()
        if getattr(glyph,'numberOfContours',0): glyph.recalcBounds(self.f["glyf"])
        return add_glyph(self.f,name,glyph,adv if adv is not None else self.adv(g),
                         lsb=getattr(glyph,'xMin',0))
    def decor_layers(self,prefix,decor,adv):
        """decor: list of (kind, coords, colour). Returns COLR layers."""
        out=[]
        for i,item in enumerate(decor or []):
            kind=item[0]; col=item[-1]; co=item[1:-1] if len(item)>3 else item[1]
            if kind=='circle' and len(co)==2 and isinstance(co[0],tuple): co=(*co[0],co[1])
            nm=f"{prefix}.dec{i}"
            if kind=='rect': rect(self.f,nm,*co)
            elif kind=='circle': circle(self.f,nm,*co)
            elif kind=='line': line_shape(self.f,nm,*co)
            elif kind=='poly': shape_glyph(self.f,nm,co)
            out.append((nm,self.color(col)))
        return out
    def styled_twin(self,ch,suffix,style):
        g=glyph_for(self.f,ch); name=f"{g}.{suffix}"
        if name in self.f.getGlyphOrder(): return name
        adv=style.get('adv',round(self.adv(g)*style.get('adv_scale',1)))
        src=g
        if style.get('weight'):
            key=(style['weight'],ch)
            if key not in self.axis:
                self.axis.update({(style['weight'],c):n for c,n in
                    add_axis_twins(self.f,self.base,f"w{style['weight']}",style['weight'],chars=CHARSET).items()})
            src=self.axis[key]
        if style.get('render'):
            src=glyph_for(self.f,style['render']) or g
        base_name=name+".base" if style.get('decor') or style.get('art') else name
        self.transformed(g,base_name,dx=style.get('dx',0),dy=style.get('dy',0),
            sx=style.get('sx',1),sy=style.get('sy',1),shear=style.get('shear',0),adv=adv,src=src)
        layers=[(base_name,self.color(style.get('color')))]
        layers+=self.decor_layers(name,style.get('decor'),adv)
        if style.get('art'):
            layers+=self.art_layers(name,style['art'])
        if base_name!=name:
            composite(self.f,name,[(base_name,0,0)],adv)
        if style.get('color') or style.get('decor') or style.get('art'):
            self.layers[name]=layers
        return name
    def small_twin(self,ch,scale=0.42):
        key=(ch,scale)
        if key in self.small: return self.small[key]
        g=glyph_for(self.f,ch); name=f"{g}.small{int(scale*100)}"
        self.transformed(g,name,sx=scale,sy=scale,adv=int(self.adv(g)*scale))
        self.small[key]=name; return name
    def text_layers(self,prefix,text,x,y,scale,col):
        out=[]; cx=x
        for i,ch in enumerate(text):
            if ch==' ':
                cx+=int(260*scale); continue
            sm=self.small_twin(ch,scale); w=self.adv(sm)
            key=(sm,cx,y)
            if key not in self.baked:
                nm=f"{sm}.at{cx}_{y}"
                if nm not in self.f.getGlyphOrder():
                    # baked outline at final position (COLR ignores offsets)
                    self.transformed(sm,nm,dx=cx,dy=y,adv=0,src=sm)
                self.baked[key]=nm
            out.append((self.baked[key],self.color(col))); cx+=w
        return out,cx-x
    def art_layers(self,prefix,art):
        """art dict: shapes=[(kind,coords,colour)], texts=[(text,x,y,scale,colour)]"""
        out=self.decor_layers(prefix+".art",art.get('shapes'),0)
        for i,(text,x,y,scale,col) in enumerate(art.get('texts',[])):
            ls,_=self.text_layers(f"{prefix}.t{i}",text,x,y,scale,col); out+=ls
        return out
    def finish(self,out,fea):
        addOpenTypeFeaturesFromString(self.f,fea)
        if self.layers: set_colr(self.f,self.layers,self.palette or [INK])
        try: fix_annotation_lsbs(self.f)
        except Exception: pass
        rename(self.f,self.family); self.f.save(out); print(out)
        return out

def cls(name,glyphs):
    glyphs=list(dict.fromkeys(g for g in glyphs if g))
    return f"@{name} = [{' '.join(glyphs)}];\n" if glyphs else ""

# ---------- pattern phrases ----------
def pattern_font(base,out,family,patterns,styles,extra_fea="",extra_setup=None):
    """patterns: [(source, style_id)]; styles: {id: style dict}.
    Style may carry 'annotation': (text, colour) drawn above source,
    or 'art': artwork dict drawn above first glyph."""
    b=Builder(base,family); f=b.f
    seen={}
    for src,sid in patterns: seen.setdefault(src,sid)
    items=sorted(seen.items(),key=lambda kv:-len(kv[0]))
    prot=sorted({c for s,_ in items for c in s if c.isalnum()})
    for ch in prot:
        g=glyph_for(f,ch); composite(f,g+".prot",[(g,0,0)],b.adv(g))
    def seq(src):
        return [glyph_for(f,c)+(".prot" if c.isalnum() and i>0 and (src[i-1].isalnum() or src[i-1] in ".,/:") else "")
                for i,c in enumerate(src)]
    variants={}
    for i,(src,sid) in enumerate(items):
        style=dict(styles[sid]); sq=seq(src)
        names=[]
        for j,ch in enumerate(src):
            st=dict(style); st.update(style.get('pos_styles',[{}]*len(src))[j] if style.get('pos_styles') else {})
            if j>0: st.pop('art',None); st.pop('annotation',None)
            if j==0 and style.get('annotation'):
                text,col=style['annotation']
                word_w=sum(b.adv(glyph_for(f,c)) for c in src)
                raw=sum(b.adv(glyph_for(f,c)) if c!=' ' else 260 for c in text)
                scale=style.get('ann_scale',min(0.34,(word_w*1.5)/raw) if raw else 0.34)
                tw=raw*scale
                st['art']={'texts':[(text,max(-60,(word_w-tw)//2),780,round(scale,3),col)],
                           'shapes':style.get('ann_shapes',[])}
            names.append(b.styled_twin(ch,f"p{i}_{j}",st) if ch!=' ' else
                         b.styled_twin(ch,f"p{i}_{j}",{k:v for k,v in st.items() if k in ('art','annotation')}))
        variants[src]=(names,sq)
    import unicodedata
    letters=[g for cp,g in sorted(f.getBestCmap().items()) if unicodedata.category(chr(cp)).startswith('L')]
    glue=letters+[glyph_for(f,str(d)) for d in range(10)]+[glyph_for(f,c)+".prot" for c in prot]+[glyph_for(f,c) for c in ".,/:"]
    boundary=[glyph_for(f,c) for c in BOUNDARY if glyph_for(f,c)]
    fea=cls("glue",glue)+cls("bnd",boundary)
    fea+="feature calt {\n lookup Protect {\n"
    for ch in prot:
        g=glyph_for(f,ch); fea+=f"  sub @glue {g}' by {g}.prot;\n"
    fea+=" } Protect;\n"
    if extra_setup: extra_setup(b)
    # longest first; chunk lookups
    bylen={}
    for src,sid in items: bylen.setdefault(len(src),[]).append(src)
    for length in sorted(bylen,reverse=True):
        vals=bylen[length]
        for pos in range(length-1,-1,-1):
            for off in range(0,len(vals),60):
                batch=vals[off:off+60]; lk=f"Pat{length}_{pos}_{off}"
                fea+=f" lookup {lk} {{\n"
                for src in batch:
                    if src[pos]==' ': continue
                    names,sq=variants[src]
                    before=' '.join(sq[:pos])
                    after=' '.join(names[k] if src[k]!=' ' else sq[k] for k in range(pos+1,length))
                    fea+=f"  sub {before} {sq[pos]}' {after} @bnd by {names[pos]};\n".replace('  ',' ')
                fea+=f" }} {lk};\n"
    fea+=extra_fea
    fea+="} calt;\n"
    return b.finish(out,fea)

# ---------- trigger-state text ----------
CHARSET="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!?;:'-()/"
def state_font(base,out,family,triggers,state_styles,phase_styles=None,letter_map=None,reset_chars=".!?"):
    """triggers: {word: mode}; state_styles: {mode: style} or
    phase_styles: {mode: [style per phase]}. Trigger typed as word+colon.
    State propagates through CHARSET until reset punctuation."""
    b=Builder(base,family); f=b.f
    modes=list(state_styles or phase_styles)
    variants={}  # (mode,phase,ch)->name
    for mode in modes:
        styles=phase_styles[mode] if phase_styles else [state_styles[mode]]
        for phase,st in enumerate(styles):
            for ch in CHARSET:
                s=dict(st)
                if letter_map and (mode,ch) in letter_map:
                    s.update(letter_map[(mode,ch)])
                variants[(mode,phase,ch)]=b.styled_twin(ch,f"st{mode}_{phase}",s)
    # trigger letter variants (coloured, carry mode)
    trig={}
    for word,mode in triggers.items():
        st=(phase_styles[mode][0] if phase_styles else state_styles[mode])
        for i,ch in enumerate(word):
            trig[(word,i)]=b.styled_twin(ch,f"trig{mode}_{i}",dict(st,weight=700))
        trig[(word,len(word))]=b.styled_twin(':',f"trig{mode}_colon",dict(st,weight=700))
    fea=""
    # trigger marking: last letter first so context stays plain ahead
    fea+="feature calt {\n"
    maxlen=max(len(w) for w in triggers)
    for pos in range(maxlen,-1,-1):
        fea+=f" lookup Trig{pos} {{\n"
        for word,mode in triggers.items():
            if pos>len(word): continue
            full=word+':'
            before=' '.join(glyph_for(f,c) for c in full[:pos])
            after=[]
            for k in range(pos+1,len(full)):
                after.append(trig[(word,k)] if k>pos else glyph_for(f,full[k]))
            after=' '.join(after)
            fea+=f"  sub {before} {glyph_for(f,full[pos])}' {after} by {trig[(word,pos)]};\n".replace('  ',' ')
        fea+=f" }} Trig{pos};\n"
    # propagation
    for mode in modes:
        styles=phase_styles[mode] if phase_styles else [state_styles[mode]]
        for phase in range(len(styles)):
            prev=[variants[(mode,phase,c)] for c in CHARSET if c not in reset_chars]
            if phase==0:
                prev+=[trig[(w,i)] for w,m in triggers.items() if m==mode for i in range(len(w)+1)]
            fea+=cls(f"prev{mode}_{phase}",prev)
    fea+=" lookup Propagate {\n"
    for mode in modes:
        styles=phase_styles[mode] if phase_styles else [state_styles[mode]]
        for phase in range(len(styles)):
            nxt=min(phase+1,len(styles)-1) if phase_styles else phase
            for ch in CHARSET:
                g=glyph_for(f,ch)
                target=variants[(mode,nxt,ch)] if ch not in ' ' else variants[(mode,phase,ch)]
                fea+=f"  sub @prev{mode}_{phase} {g}' by {target};\n"
    fea+=" } Propagate;\n} calt;\n"
    return b.finish(out,fea)

def dream_font(base,out,family,styles):
    """Every sentence drifts through stages letter by letter."""
    b=Builder(base,family); f=b.f
    variants={}
    for phase,st in enumerate(styles):
        for ch in CHARSET:
            variants[(phase,ch)]=b.styled_twin(ch,f"dream{phase}",st)
    fea="feature calt {\n"
    for phase in range(len(styles)):
        fea+=cls(f"dprev{phase}",[variants[(phase,c)] for c in CHARSET if c not in '.!?'])
    # first letter of a sentence: plain letter not preceded by letter/stage
    fea+=" lookup DreamStart {\n"
    for ch in CHARSET:
        if ch.isalpha():
            fea+=f"  sub {glyph_for(f,ch)}' by {variants[(0,ch)]};\n"
    fea+=" } DreamStart;\n lookup DreamProp {\n"
    # NOTE start lookup runs first for all letters; propagation then
    # advances letters after a stage glyph. Rules ordered high phase first
    # is unnecessary: backtrack class identifies the stage.
    for phase in range(len(styles)):
        fea+=f"  sub @dprev{phase} {glyph_for(f,' ')}' by {variants[(phase,' ')]};\n"
        nxt=min(phase+1,len(styles)-1)
        for ch in CHARSET:
            fea+=f"  sub @dprev{phase} {variants[(0,ch)]}' by {variants[(nxt,ch)]};\n"
    fea+=" } DreamProp;\n} calt;\n"
    return b.finish(out,fea)

# ---------- games ----------
def game_font(base,out,family,initial,step,inputs,draw,score_of,over_of):
    """step(state,input)->state; draw(state)->art dict (shapes/texts)
    in board coordinates above the input glyph; score_of(state)->int."""
    from collections import deque
    seen={initial:0}; q=deque([initial]); trans={}
    while q:
        s=q.popleft()
        for inp in inputs:
            ns=step(s,inp); trans[(s,inp)]=ns
            if ns not in seen:
                seen[ns]=len(seen); q.append(ns)
                if len(seen)>6000: raise RuntimeError(f"state explosion {len(seen)}")
    b=Builder(base,family); f=b.f
    variants={}
    for s,sid in seen.items():
        art=draw(s)
        for inp in inputs:
            # variant named by resulting state, drawn on input glyph
            pass
    # one board glyph per state, carried by each input letter
    for s,sid in seen.items():
        art=draw(s)
        for inp in inputs:
            variants[(s,inp)]=b.styled_twin(inp,f"game{sid}",
                {'color':(217,43,43,255) if over_of(s) else None,'art':art,'weight':700})
    fea="feature calt {\n"
    # group previous states by (input, next state)
    from collections import defaultdict
    groups=defaultdict(list)
    for (s,inp),ns in trans.items():
        for pin in inputs:
            groups[(inp,ns)].append(variants[(s,pin)])
    for (inp,ns),prevs in groups.items():
        fea+=cls(f"g{seen[ns]}_{inp}",prevs)
    fea+=" lookup Game {\n"
    for (inp,ns) in groups:
        fea+=f"  sub @g{seen[ns]}_{inp} {glyph_for(f,inp)}' by {variants[(ns,inp)]};\n"
    for inp in inputs:
        ns=step(initial,inp)
        fea+=f"  sub {glyph_for(f,inp)}' by {variants[(ns,inp)]};\n"
    fea+=" } Game;\n} calt;\n"
    print(family,"states",len(seen))
    return b.finish(out,fea)

def board_art(cells,cols,rows,score,label,cell=150,x0=-80,y0=820,bg=(245,245,240,255),frame=(27,27,47,255)):
    """cells: dict (col,row_from_bottom)->colour. Board above glyph."""
    shapes=[('rect',(x0-14,y0-14,x0+cols*cell+14,y0+rows*cell+14),frame),
            ('rect',(x0,y0,x0+cols*cell,y0+rows*cell),bg)]
    for (c,r),col in cells.items():
        shapes.append(('rect',(x0+c*cell+8,y0+r*cell+8,x0+(c+1)*cell-8,y0+(r+1)*cell-8),col))
    texts=[(f"{label} {score}" if label!="SCORE" else str(score),x0,y0+rows*cell+45,0.32,(27,27,47,255))]
    return {'shapes':shapes,'texts':texts}
