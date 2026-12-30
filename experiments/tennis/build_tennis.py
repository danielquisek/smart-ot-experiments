#!/usr/bin/env python3
"""A tennis set scorekeeper entirely inside OpenType GSUB.

Point logs contain A/B (winner of each successive point). A reverse lookup
validates a closed log, then one forward lookup carries the score through the
point glyphs. The final delimiter displays a scoreboard computed by the
state machine; all other source glyphs are restored before positioning.
"""
import argparse
from collections import deque
import copy
from pathlib import Path
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/"src"))
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (addOpenTypeFeaturesFromString,add_glyph,BLUE,GREEN,
                             composite,fea_class,glyph_for,load,rename,set_colr)

LIMITS = (6,4)
TB_CAP = 15
# A state is limit, games A/B, mode, points A/B.
def initial(limit):
    return limit,0,0,"game",0,0


def next_state(state, player):
    limit,ga,gb,mode,pa,pb=state
    if mode.startswith("done"):
        return state
    if mode == "tbx":
        lead = pa-pb + (1 if player=="A" else -1)
        if abs(lead)>=2:
            return (limit, ga+(lead>0), gb+(lead<0),
                    "doneA" if lead>0 else "doneB",0,0)
        return limit,ga,gb,"tbx",max(lead,0),max(-lead,0)
    pa += player=="A"
    pb += player=="B"
    if mode == "tb":
        if max(pa,pb)>=7 and abs(pa-pb)>=2:
            return (limit,ga+(pa>pb),gb+(pb>pa),
                    "doneA" if pa>pb else "doneB",0,0)
        if pa==pb and pa>TB_CAP:
            return limit,ga,gb,"tbx",0,0
        return limit,ga,gb,mode,pa,pb
    if max(pa,pb)>=4 and abs(pa-pb)>=2:
        ga += pa>pb
        gb += pb>pa
        if max(ga,gb)>=limit and abs(ga-gb)>=2:
            return limit,ga,gb,"doneA" if ga>gb else "doneB",0,0
        if ga==gb==limit:
            return limit,ga,gb,"tb",0,0
        return limit,ga,gb,"game",0,0
    if pa==pb and pa>=3:
        pa=pb=3
    return limit,ga,gb,"game",pa,pb


def state_graph():
    # Breadth-first traversal of reachable score states, not point logs.
    states=list(map(initial,LIMITS)); queue=deque(states); seen=set(states)
    transitions={}
    while queue:
        s=queue.popleft()
        for player in "AB":
            ns=next_state(s,player); transitions[s,player]=ns
            if ns not in seen:
                seen.add(ns);states.append(ns);queue.append(ns)
    return states,transitions


def display(s):
    limit,ga,gb,mode,pa,pb=s
    if mode.startswith("done"):
        return "SET",str(ga),str(gb),"WINS" if mode=="doneA" else "—","WINS" if mode=="doneB" else "—"
    if mode=="tb":
        return "TB",str(ga),str(gb),str(pa),str(pb)
    if mode=="tbx":
        return "TB+",str(ga),str(gb),"AD" if pa else "—" if pb else "=","AD" if pb else "—" if pa else "="
    points=("0","15","30","40","AD")
    if pa==pb==3:
        return "DEUCE",str(ga),str(gb),"40","40"
    return "PTS",str(ga),str(gb),points[pa],points[pb]


def build_tennis(base_path,out_path,family="SmartOT Tennis"):
    f=load(base_path)
    glyphs={c:glyph_for(f,c) for c in set("tennis4[]AB")}
    a,b,opening,closing=(glyphs[c] for c in "AB[]")
    glyphset=f.getGlyphSet()
    records={}
    for c in set("ABGAMESPTSDEUCWINS+0123456789—=TB"):
        g=glyph_for(f,c)
        if g is None: raise ValueError(f"No base glyph {c}")
        rec=DecomposingRecordingPen(glyphset);glyphset[g].draw(rec);records[c]=(g,rec)
    simple={}
    for g in (a,b,opening,closing):
        rec=DecomposingRecordingPen(glyphset);glyphset[g].draw(rec)
        pen=TTGlyphPen(None);rec.replay(pen)
        simple[g]=pen.glyph();simple[g].recalcBounds(f["glyf"])
    def transient(name,g):
        return add_glyph(f,name,copy.deepcopy(simple[g]),*f["hmtx"][g])
    marked={p:transient("tennis.mark."+p,g) for p,g in (("A",a),("B",b))}
    validclose=transient("tennis.close",closing)
    seeds={limit:transient(f"tennis.seed.{limit}",opening) for limit in LIMITS}
    states,transitions=state_graph();ids={s:i for i,s in enumerate(states)}
    state_glyphs={(s,p):transient(f"tennis.state.{ids[s]}.{p}",g)
                  for s in states for p,g in (("A",a),("B",b))}

    # Scores are typography, not external content. Compose reusable small
    # outlines into a two-column scoreboard, appended after the delimiter.
    close_width=f["hmtx"][closing][0]
    panel_width=3300
    advance=close_width+panel_width
    outline_cache={}
    def text_layer(value,scale,x,y,align="left"):
        key=(value,scale,x,y,align)
        if key in outline_cache:return outline_cache[key]
        size=sum(f["hmtx"][records[c][0]][0]*scale for c in value)
        xx=x-size/2 if align=="center" else x
        pen=TTGlyphPen(None)
        for c in value:
            g,rec=records[c]
            rec.replay(TransformPen(pen,(scale,0,0,scale,xx,y)))
            xx += f["hmtx"][g][0]*scale
        shape=pen.glyph();shape.recalcBounds(f["glyf"])
        name="tennis.art."+str(len(outline_cache))
        add_glyph(f,name,shape,advance,getattr(shape,"xMin",0))
        outline_cache[key]=name
        return name

    panels={}
    colors={}
    x0=close_width+100
    centerA=x0+1670
    centerB=x0+2700
    for s in states:
        score=display(s)
        if score in panels:continue
        mode,ga,gb,pa,pb=score
        # Header A/B and point/game rows. At full specimen size, values are
        # 0.49× type size; width allows WINS or two-digit extended TB scores.
        neutral=[(closing,0xFFFF),
                 (text_layer(mode,.32,x0,300),0xFFFF),
                 (text_layer("GAMES",.32,x0,-175),0xFFFF)]
        left=[(text_layer("A",.30,centerA,755,"center"),0),
              (text_layer(pa,.49 if pa!="WINS" else .32,centerA,300,"center"),0),
              (text_layer(ga,.49,centerA,-175,"center"),0)]
        right=[(text_layer("B",.30,centerB,755,"center"),1),
               (text_layer(pb,.49 if pb!="WINS" else .32,centerB,300,"center"),1),
               (text_layer(gb,.49,centerB,-175,"center"),1)]
        layers=neutral+left+right
        name="tennis.score."+str(len(panels))
        composite(f,name,[(g,0,0) for g,_ in layers],advance)
        glyph=f["glyf"][name];glyph.recalcBounds(f["glyf"]);f["hmtx"][name]=(advance,glyph.xMin)
        panels[score]=name;colors[name]=layers

    word=sorted({g for cp,g in f.getBestCmap().items()
                 if unicodedata.category(chr(cp))[0] in "LMN" or
                    unicodedata.category(chr(cp))=="Pc"})
    fea="languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
    fea+=fea_class("Point",[a,b])+fea_class("Marked",[marked["A"],marked["B"]])+fea_class("Word",word)
    for s in states:
        members=[state_glyphs[s,"A"],state_glyphs[s,"B"]]
        if s==initial(s[0]):members.append(seeds[s[0]])
        fea+=fea_class("S"+str(ids[s]),members)
    fea+="feature calt {\n  lookup GateClose {\n"
    fea+=f"    ignore sub {closing}' @Word;\n"
    fea+=f"    sub @Point {closing}' by {validclose};\n"
    fea+=f"    sub {opening} {closing}' by {validclose};\n  }} GateClose;\n"
    # This allows any length (within a shaping run); no point strings are
    # enumerated. The closing marker for malformed/non-token text is later
    # restored along with the marked A/B characters.
    fea+="  lookup MarkClosed {\n"
    fea+=f"    rsub @Point' {validclose} by @Marked;\n"
    fea+="    rsub @Point' @Marked by @Marked;\n  } MarkClosed;\n"
    fea+="  lookup Seed {\n"
    for limit in LIMITS:
        prefix=" ".join(glyphs[c] for c in ("tennis" if limit==6 else "tennis4"))
        fea+=f"    ignore sub @Word {prefix} {opening}';\n"
        fea+=f"    sub {prefix} {opening}' [@Marked {validclose}] by {seeds[limit]};\n"
    fea+="  } Seed;\n  lookup Advance useExtension {\n"
    for s in states:
        outs=[state_glyphs[transitions[s,p],p] for p in "AB"]
        fea+=f"    sub @S{ids[s]} @Marked' by [{' '.join(outs)}];\n"
    fea+="  } Advance;\n  lookup Score useExtension {\n"
    for s in states:
        fea+=f"    sub @S{ids[s]} {validclose}' by {panels[display(s)]};\n"
    fea+="  } Score;\n  lookup Restore {\n"
    for p,g in zip("AB",(a,b)):
        names=[marked[p]]+[state_glyphs[s,p] for s in states]
        fea+=f"    sub [{' '.join(names)}] by {g};\n"
    fea+=f"    sub [{' '.join(seeds.values())}] by {opening};\n"
    fea+=f"    sub {validclose} by {closing};\n  }} Restore;\n}} calt;\n"
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})
    set_colr(f,colors,[BLUE,GREEN])
    rename(f,family)
    f.save(out_path)
    print(f"{len(states)} reachable states, {len(panels)} scoreboards")
    return out_path


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",default=ROOT/"base/SmartOT-Base.ttf")
    p.add_argument("--out",default=HERE/"SmartOT-Tennis.ttf")
    p.add_argument("--family",default="SmartOT Tennis")
    args=p.parse_args()
    print(build_tennis(args.base,args.out,args.family))
