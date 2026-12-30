#!/usr/bin/env python3
"""WordSearch: chosen A–Z terms in a 4×4 grid, inside GSUB.

1. Validate and label a complete find[AB(C)]:ABCD/EFGH/IJKL/MNOP block.
2. Compare each cell with the actual term glyphs using contextual lookback.
   Each cell now carries a bitmask of which letters of the term it equals.
3. Scan horizontal/vertical runs in both directions. Match classes depend
   only on bitmasks, not particular letters; mark one cell at a time so
   overlapping matches remain available for other cells.
4. Replace state carriers with positioned letter and highlight artwork.
"""
from pathlib import Path
import argparse
import sys
from itertools import product
from collections import defaultdict
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"))
from smartot_helpers import (load,glyph_for,cmap,add_glyph,composite,rename,
                             set_colr,rect_glyph,frame_glyph,fea_class)

ABC="ABCDEFGHIJKLMNOPQRSTUVWXYZ"; SIDE=4; CELLS=16; CELL=260; ADV=1060
PALETTE=[(188,226,217,255),(11,111,97,255),
         (249,222,179,255),(164,91,16,255),
         (218,201,240,255),(114,68,155,255),(23,31,34,255)]
FOREGROUND=0xFFFF

def build(base_path,out_path,family):
    f=load(base_path)
    raw=[glyph_for(f,x) for x in ABC]
    by_char={ch:glyph_for(f,ch) for ch in "find[]:/"}
    blank=TTGlyphPen(None)
    layers={}
    def empty(name,adv=0): return add_glyph(f,name,blank.glyph(),adv)
    def placed(name,glyph,adv):
        glyph.recalcBounds(f["glyf"])
        return add_glyph(f,name,glyph,adv,glyph.xMin)
    def comp(name,parts,adv):
        composite(f,name,[(g,0,0) for g in parts],adv)
        glyph=f["glyf"][name];glyph.recalcBounds(f["glyf"])
        f["hmtx"][name]=(adv,glyph.xMin)
        return name

    # Final grid artwork: every cell has zero advance except the very last.
    # Ink positions supply column + row, rather than inserting real line breaks.
    final={}
    for pos in range(CELLS):
        x=20+(pos%SIDE)*CELL; y=540-(pos//SIDE)*CELL
        fill=rect_glyph(f,f"ws.bg{pos}",x,y-32,x+242,y+211,0)
        frame=frame_glyph(f,f"ws.frame{pos}",x,y-32,x+242,y+211,13,0)
        for k,ch in enumerate(ABC):
            g=raw[k]; glyph=f["glyf"][g]
            glyph.recalcBounds(f["glyf"])
            width=(glyph.xMax-glyph.xMin)*.245
            pen=TTGlyphPen(f.getGlyphSet())
            pen.addComponent(g,(.245,0,0,.245,
                          x+(242-width)/2-glyph.xMin*.245,y))
            ink=placed(f"ws.ink{pos}.{ch}",pen.glyph(),0)
            for highlight in range(4):
                name=f"ws.cell{pos}.{ch}.h{highlight}"
                final[pos,ch,highlight]=comp(name,[ink]+([frame] if highlight else []),
                                              ADV if pos==CELLS-1 else 0)
                if highlight:
                    palette=(highlight-1)*2
                    layers[name]=[(fill,palette),(frame,palette+1),(ink,6)]

    # Term markers are temporary; grid carriers store arbitrary character,
    # term length, cell position, compare bitmask and two direction bits.
    term={}; state={}
    for n in (2,3):
        for j in range(n):
            for ch in ABC:term[n,j,ch]=empty(f"ws.t{n}.{j}.{ch}")
        for pos,ch,mask,hl in product(range(CELLS),ABC,range(1<<n),range(4)):
            state[n,pos,ch,mask,hl]=empty(f"ws.s{n}.{pos}.{ch}.{mask}.{hl}")
    sep=empty("ws.sep"); sep_final=empty("ws.separator")
    hidden=empty("ws.hidden"); gap=empty("ws.gap",180)
    term_final={}
    for ch in ABC:
        g=glyph_for(f,ch); pen=TTGlyphPen(f.getGlyphSet())
        pen.addComponent(g,(.45,0,0,.45,0,85))
        term_final[ch]=placed("ws.term."+ch,pen.glyph(),round(f["hmtx"][g][0]*.45))
    pen=TTGlyphPen(f.getGlyphSet()); x=0
    for ch in "FIND":
        g=glyph_for(f,ch);pen.addComponent(g,(.20,0,0,.20,x,530))
        x+=f["hmtx"][g][0]*.20
    find_label=placed("ws.find",pen.glyph(),0)
    name_prefix=" ".join(by_char[c] for c in "find[")
    term_end=" ".join(by_char[c] for c in "]:")
    fea=["languagesystem DFLT dflt; languagesystem latn dflt;"]
    def cls(name,items):
        fea.append(fea_class(name,list(items)));return "@"+name
    def map_lookup(name,pairs):
        pairs=list(pairs)
        a=cls(name+"Input",(src for src,_ in pairs))
        b=cls(name+"Output",(dst for _,dst in pairs))
        fea.append(f"lookup {name} {{ sub {a} by {b}; }} {name};")
    letters=cls("letters",raw)
    word=cls("blocked",[g for cp,g in sorted(cmap(f).items())
                       if chr(cp).isalnum() or chr(cp) in "_/["])
    for n in (2,3):
        for j in range(n):
            map_lookup(f"Term{n}x{j}",zip(raw,(term[n,j,ch] for ch in ABC)))
        for pos in range(CELLS):
            map_lookup(f"Cell{n}x{pos}",zip(raw,(state[n,pos,ch,0,0] for ch in ABC)))
    map_lookup("Separator",[(by_char["/"],sep)])
    map_lookup("FindLabel",[(by_char["f"],find_label)])
    map_lookup("HidePrefix",[(by_char[c],hidden) for c in "ind[]"])
    map_lookup("Gap",[(by_char[":"],gap)])

    fea.append("lookup Validate useExtension {")
    for n in (2,3):
        grid_tokens=[]
        for i in range(CELLS):
            if i and i%SIDE==0: grid_tokens.append(by_char["/"])
            grid_tokens.append(letters)
        sequence=name_prefix+" "+(" ".join([letters]*n))+" "+term_end+" "+" ".join(grid_tokens)
        tokens=sequence.split()
        fea.append("ignore sub "+word+" "+tokens[0]+"' "+" ".join(tokens[1:])+";")
        fea.append("ignore sub "+tokens[0]+"' "+" ".join(tokens[1:])+" "+word+";")
        # A single context verifies the whole syntax before making any change.
        marked=[x+"' lookup "+("FindLabel" if i==0 else "HidePrefix") for i,x in enumerate(name_prefix.split())]
        marked += [f"{letters}' lookup Term{n}x{j}" for j in range(n)]
        marked += [by_char["]"]+"' lookup HidePrefix",by_char[":"]+"' lookup Gap"]
        for pos in range(CELLS):
            if pos and pos%SIDE==0:marked.append(by_char["/"]+"' lookup Separator")
            marked.append(f"{letters}' lookup Cell{n}x{pos}")
        fea.append("sub "+" ".join(marked)+";")
    fea.append("} Validate;")
    for n in (2,3):
        for j in range(n):
            cls(f"term{n}x{j}",[term[n,j,ch] for ch in ABC])
        for pos in range(CELLS):
            cls(f"cmp{n}x{pos}",[state[n,pos,ch,m,0] for ch in ABC for m in range(1<<n)])
            cls(f"any{n}x{pos}",[state[n,pos,ch,m,h] for ch in ABC for m in range(1<<n) for h in range(4)])

    # The comparison lookup maps a matching letter to a state with that
    # position's bit set. Context is a single known term glyph plus a bounded
    # distance. The 26-way alphabet is independent of every other term letter.
    for n in (2,3):
        for pos in range(CELLS):
            for ch in ABC:
                cls(f"c{n}x{pos}{ch}",
                    (state[n,pos,ch,m,0] for m in range(1<<n)))
        for j in range(n):
            map_lookup(f"Set{n}x{j}",((s,state[n,p,c,m|(1<<j),h])
                  for (N,p,c,m,h),s in state.items() if N==n and h==0 and not m&(1<<j)))
            fea.append(f"lookup Compare{n}x{j} useExtension {{")
            for pos in range(CELLS):
                # Characters between term[j] and cell include remaining
                # term letters, ]:, prior grid cells and row separators.
                before=[f"@term{n}x{k}" for k in range(j+1,n)]+[hidden,gap]
                for k in range(pos+1):
                    if k and k%SIDE==0: before.append(sep)
                    if k<pos: before.append(f"@cmp{n}x{k}")
                context=" ".join(before)+" "
                for ch in ABC:
                    fea.append(f"sub {term[n,j,ch]} {context}@c{n}x{pos}{ch}' lookup Set{n}x{j};")
            fea.append(f"}} Compare{n}x{j};")

    # Retain compare bits when adding horizontal or vertical marks. Each
    # target is marked independently; this handles intersecting/overlapping
    # matches and repeated term letters without a multi-input skip.
    for n in (2,3):
        for pos,j in product(range(CELLS),range(n)):
            cls(f"bit{n}x{pos}x{j}",(state[n,pos,ch,m,h] for ch in ABC
                        for m in range(1<<n) if m&(1<<j) for h in range(4)))
        for direction,delta,highlight in (("H",1,1),("V",SIDE,2)):
            mark=f"Mark{n}{direction}"
            map_lookup(mark,((s,state[N,p,c,m,h|highlight]) for (N,p,c,m,h),s in state.items()
                                     if N==n and not h&highlight))
            fea.append(f"lookup Scan{n}{direction} useExtension {{")
            for row,col in product(range(SIDE),repeat=2):
                if (col if delta==1 else row)+n>SIDE:continue
                positions=[row*SIDE+col+i*delta for i in range(n)]
                for reversed_order in (False,True):
                    bits=list(range(n))[::-1] if reversed_order else list(range(n))
                    for target in range(n):
                        seq=[]
                        for i,(p,j) in enumerate(zip(positions,bits)):
                            if i:
                                previous=positions[i-1]
                                for k in range(previous+1,p+1):
                                    if k%SIDE==0:seq.append(sep)
                                    if k<p:seq.append(f"@any{n}x{k}")
                            token=f"@bit{n}x{p}x{j}"
                            if i==target:token+=f"' lookup {mark}"
                            seq.append(token)
                        fea.append("sub "+" ".join(seq)+";")
            fea.append(f"}} Scan{n}{direction};")
    map_lookup("Cleanup",[(s,final[p,c,h]) for (N,p,c,m,h),s in state.items()]
                         +[(s,term_final[c]) for (n,j,c),s in term.items()]
                         +[(sep,sep_final)])
    fea.append("feature calt { lookup Validate;")
    for n in (2,3):
        for j in range(n):fea.append(f"lookup Compare{n}x{j};")
        fea.append(f"lookup Scan{n}H; lookup Scan{n}V;")
    fea.append("lookup Cleanup; } calt;")
    addOpenTypeFeaturesFromString(f,"\n".join(fea),tables={"GSUB"})
    set_colr(f,layers,PALETTE)
    rename(f,family)
    f["hhea"].descent=min(f["hhea"].descent,-300)
    f["OS/2"].usWinDescent=max(f["OS/2"].usWinDescent,300)
    f.save(out_path)
    return out_path

def proof(font,path):
    from PIL import Image,ImageDraw,ImageFont
    im=Image.new("RGB",(1280,720),"#f6f5f2")
    d=ImageDraw.Draw(im);base=ROOT/"base/SmartOT-Base.ttf"
    title=ImageFont.truetype(str(base),64);small=ImageFont.truetype(str(base),25)
    label=ImageFont.truetype(str(base),20);specimen=ImageFont.truetype(str(font),106)
    d.text((62,38),"WordSearch",font=title,fill="#192327")
    d.text((62,121),"Find your own word in a 4 × 4 puzzle, directly in the font.",font=small,fill="#465454")
    cases=[("find[CAT]:CATX/ABCT/TAXA/XCAT","THREE LETTERS / CROSSINGS"),
           ("find[DOG]:GODX/OOXX/DXXX/ABCD","REVERSE MATCHES"),
           ("find[IT]:ITTI/ABCD/TITI/XYZT","TWO LETTERS / OVERLAPS")]
    for i,(raw,desc) in enumerate(cases):
        x=65+405*i;y=225
        d.text((x,y),desc,font=label,fill="#465454")
        rawfont=ImageFont.truetype(str(base),16)
        d.text((x,y+35),raw,font=rawfont,fill="#465454")
        # Actual rendered font, no fabricated grid or post-render magnification.
        specimen=ImageFont.truetype(str(font),165)
        d.text((x,y+295),raw,font=specimen,fill="#192327",
               embedded_color=True,anchor="ls")
    d.text((62,673),"TEAL  HORIZONTAL   /   AMBER  VERTICAL   /   VIOLET  BOTH",font=small,fill="#465454")
    im.save(path)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",default=ROOT/"base/SmartOT-Base.ttf")
    p.add_argument("--out",default=Path(__file__).with_name("SmartOT-WordSearch.ttf"))
    p.add_argument("--family",default="SmartOT WordSearch")
    p.add_argument("--proof")
    a=p.parse_args()
    print(build(a.base,a.out,a.family))
    if a.proof:proof(a.out,a.proof)
