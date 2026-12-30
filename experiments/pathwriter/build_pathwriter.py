#!/usr/bin/env python3
"""PathWriter: steer an upright text baseline with directional arrows.

Closed path[Hello↗world↘again] expressions become a continuous rail
with readable letters. Contextual GSUB tracks one of 39 direction/height
states; GPOS CursivePos entry/exit anchors actually attach consecutive
glyphs and set their offsets/advances. No pre-shifted letter outlines
or runtime rendering code. Other text stays at the base font's metrics.
"""
import argparse
import math
import string
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent/"src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.otlLib.maxContextCalc import maxCtxFont
from smartot_helpers import add_glyph, cmap, composite, glyph_for, load, rename

# The small, fixed alphabet makes all state transitions practical;
# fully composed Latin accents are not part of this demonstration.
CONTENT = string.ascii_letters+string.digits
CHARS = CONTENT+" "
ARROWS = {"↗":1,"→":0,"↘":-1}
LIMIT = 6
STEP = 65
MAX_TOKENS = 24
RAIL_Y = -272
RAIL_STROKE = 22
RAIL_OVERLAP = 16
GAP = 60
NOMINAL_EXTRA = 50
STATES = [(z,d) for z in range(-LIMIT,LIMIT+1) for d in (-1,0,1)]


def state_id(state):
    z,d=state
    return f"{z+LIMIT:02}{d+1}"


def level_after(z,d):
    return min(LIMIT,max(-LIMIT,z+d))


def twin(state,g):
    return f"pw.{state_id(state)}.{g}"


def switch(z,d):
    return "pw.turn."+state_id((z,d))


def polygon(pen, points):
    pts=[(round(x),round(y)) for x,y in points]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def circle(pen,x,y,r):
    polygon(pen,[(x+r*math.cos(2*math.pi*i/24),y+r*math.sin(2*math.pi*i/24))
                 for i in range(24)])


def rail(pen,width,rise):
    # Small horizontal overlap at the join removes rasterisation seams.
    y=RAIL_Y
    t=RAIL_STROKE/2
    polygon(pen,[(-RAIL_OVERLAP,y-t),(0,y-t),(width,y+rise-t),(width+RAIL_OVERLAP,y+rise-t),
                 (width+RAIL_OVERLAP,y+rise+t),(width,y+rise+t),(0,y+t),(-RAIL_OVERLAP,y+t)])


def append_cursive(f, old, new):
    """Append just the new CursivePos lookup, remapping feature indices.

    The base's kerning, mark and language tables remain untouched. Only
    the newly created path glyphs appear in the new GPOS coverage.
    """
    base=old.table
    custom=new.table
    assert len(custom.LookupList.Lookup)==1
    assert custom.LookupList.Lookup[0].LookupType==3
    lookup_index=len(base.LookupList.Lookup)
    base.LookupList.Lookup.extend(custom.LookupList.Lookup)
    base.LookupList.LookupCount=len(base.LookupList.Lookup)
    records=base.FeatureList.FeatureRecord
    assert not any(r.FeatureTag=="curs" for r in records)
    addition=custom.FeatureList.FeatureRecord[0]
    assert addition.FeatureTag=="curs"
    addition.Feature.LookupListIndex=[lookup_index]
    addition.Feature.LookupCount=1
    # OpenType requires records to be sorted by tag. Existing duplicate
    # feature tags stay in their original relative order.
    old_records=list(records)
    records.append(addition)
    records.sort(key=lambda r:r.FeatureTag)
    mapping={i:records.index(r) for i,r in enumerate(old_records)}
    index=records.index(addition)
    base.FeatureList.FeatureCount=len(records)
    for rec in base.ScriptList.ScriptRecord:
        script=rec.Script
        langs=([script.DefaultLangSys] if script.DefaultLangSys is not None else [])
        langs.extend(r.LangSys for r in script.LangSysRecord)
        for lang in langs:
            lang.FeatureIndex=sorted([mapping[i] for i in lang.FeatureIndex]+[index])
            lang.FeatureCount=len(lang.FeatureIndex)
            if lang.ReqFeatureIndex!=0xFFFF:
                lang.ReqFeatureIndex=mapping[lang.ReqFeatureIndex]
    f["GPOS"]=old
    f["OS/2"].usMaxContext=maxCtxFont(f)


def build_pathwriter(base_path,out_path,family):
    f=load(base_path)
    assert f["head"].unitsPerEm==1000
    glyf=f["glyf"]
    metrics=f["hmtx"].metrics
    anchors={}

    def add(name,adv,draw):
        pen=TTGlyphPen(None); draw(pen)
        g=pen.glyph()
        g.recalcBounds(glyf)
        add_glyph(f,name,g,adv,getattr(g,"xMin",0))

    # End caps mark the start and end of the rail. Direction controls
    # are entirely invisible, including when a turn occurs at a boundary.
    def start_draw(pen):
        circle(pen,27,RAIL_Y,23)
        polygon(pen,[(27,RAIL_Y-RAIL_STROKE/2),(85+RAIL_OVERLAP,RAIL_Y-RAIL_STROKE/2),(85+RAIL_OVERLAP,RAIL_Y+RAIL_STROKE/2),(27,RAIL_Y+RAIL_STROKE/2)])
    def end_draw(pen):
        polygon(pen,[(-RAIL_OVERLAP,RAIL_Y-RAIL_STROKE/2),(61,RAIL_Y-RAIL_STROKE/2),(61,RAIL_Y+RAIL_STROKE/2),(-RAIL_OVERLAP,RAIL_Y+RAIL_STROKE/2)])
        circle(pen,61,RAIL_Y,23)
    add("pw.start",85+NOMINAL_EXTRA,start_draw)
    add("pw.end",90,end_draw)
    anchors["pw.start"]=(None,(85,0))
    anchors["pw.end"]=((0,0),None)
    states={s:[] for s in STATES}
    states[(0,0)].append("pw.start")
    for s in STATES:
        name=switch(*s)
        add(name,0,lambda p:None)
        anchors[name]=((0,0),(0,0))
        states[s].append(name)
    source=[glyph_for(f,ch) for ch in CHARS]
    assert len(source)==len(set(source)) and None not in source
    rails={}
    for s in STATES:
        z,d=s
        dest=level_after(z,d)
        rise=(dest-z)*STEP
        for g in source:
            width=metrics[g][0]+GAP
            key=(width,rise)
            if key not in rails:
                layer=f"pw.rail.{width}.{rise+STEP}"
                add(layer,width,lambda p,w=width,r=rise:rail(p,w,r))
                rails[key]=layer
            name=twin(s,g)
            # Original glyph + rail, not a pre-positioned vertical twin.
            composite(f,name,[(g,GAP//2,0),(rails[key],0,0)],width+NOMINAL_EXTRA)
            glyph=glyf[name]
            glyph.recalcBounds(glyf)
            metrics[name]=(width+NOMINAL_EXTRA,glyph.xMin)
            anchors[name]=((0,0),(width,rise))
            states[(dest,d)].append(name)

    word=[g for cp,g in sorted(cmap(f).items())
          if unicodedata.category(chr(cp))[0] in "LMN" or chr(cp)=="_"]
    arrow_glyphs=[glyph_for(f,c) for c in ARROWS]
    assert all(arrow_glyphs)
    prefix=[glyph_for(f,c) for c in "path["]
    rb=glyph_for(f,"]")
    def klass(name,gs):
        return f"@{name} = [{' '.join(dict.fromkeys(gs))}];\n"
    def key(s): return "pwState"+state_id(s)
    def out(s): return "pwOut"+state_id(s)
    fea=klass("pwWord",word)
    fea+=klass("pwContent",source[:-1])
    fea+=klass("pwHead",source[:-1]+arrow_glyphs)
    fea+=klass("pwBody",source+arrow_glyphs)
    all_states=[]
    for s in STATES:
        fea+=klass(key(s),states[s])
        fea+=klass(out(s),[twin(s,g) for g in source]+[switch(s[0],d) for d in ARROWS.values()])
        all_states.extend(states[s])
    fea+=klass("pwAllState",all_states)
    fea+=f"lookup PathPrefix {{ sub {' '.join(prefix)} by pw.start; }} PathPrefix;\n"
    fea+="lookup PathActivate {\n"
    marked=" ".join(g+"'" for g in prefix)
    fea+=f" ignore sub @pwWord {marked};\n"
    tails=["@pwContent"]+[" ".join(["@pwHead"]+["@pwBody"]*(n-2)+["@pwContent"])
                          for n in range(2,MAX_TOKENS+1)]
    for tail in tails:
        fea+=f" ignore sub {marked} {tail} {rb} @pwWord;\n"
    seq=" ".join([prefix[0]+"' lookup PathPrefix"]+[g+"'" for g in prefix[1:]])
    for tail in tails:
        fea+=f" sub {seq} {tail} {rb};\n"
    fea+="} PathActivate;\nlookup PathFlow useExtension {\n"
    for s in STATES:
        fea+=f" sub @{key(s)} @pwBody' by @{out(s)};\n"
    fea+=f" sub @pwAllState {rb}' by pw.end;\n"
    fea+="} PathFlow;\nfeature calt { lookup PathActivate; lookup PathFlow; } calt;\n"
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})
    rename(f,family)
    # Compile a separate one-lookup GPOS table, then merge into the saved
    # base table. Do NOT overwrite or recompile the base mark/kern rules.
    old_gpos=f["GPOS"]
    old_gdef=f["GDEF"]
    def fmt(a):
        return "<anchor NULL>" if a is None else f"<anchor {a[0]} {a[1]}>"
    posfea="languagesystem DFLT dflt; languagesystem latn dflt;\nfeature curs {\n"
    for name,(entry,exit) in anchors.items():
        posfea+=f" pos cursive {name} {fmt(entry)} {fmt(exit)};\n"
    posfea+="} curs;\n"
    addOpenTypeFeaturesFromString(f,posfea,tables={"GPOS"})
    append_cursive(f,old_gpos,f["GPOS"])
    f["GDEF"]=old_gdef
    f.save(out_path)
    return out_path


def make_proof(font_path,out_path):
    from PIL import Image,ImageDraw,ImageFont
    img=Image.new("RGB",(1280,720),"white")
    d=ImageDraw.Draw(img)
    title=ImageFont.truetype(font_path,42)
    label=ImageFont.truetype(font_path,20)
    text=ImageFont.truetype(font_path,66)
    d.text((64,45),"SmartOT PathWriter",font=title,fill="#161616")
    d.text((65,103),"Write the path, let GPOS attach the letters.",font=label,fill="#666666")
    d.line((64,153,1216,153),fill="#d7d7d7")
    samples=[
        ("path[Hello ↗world ↘again]","01   Up, then down"),
        ("path[↘follow ↗the →rail]","02   Begin with a direction"),
        ("path[↗ABCDEFGH→IJK]","03   Stop climbing at the bound"),
    ]
    for i,(sample,caption) in enumerate(samples):
        y=177+i*155
        d.text((64,y),caption,font=label,fill="#202020")
        d.text((64,y+28),sample,font=label,fill="#777777",features=["-calt"])
        d.text((445,y+92),sample,font=text,fill="#191919",anchor="ls")
        d.line((64,y+140,1216,y+140),fill="#d7d7d7")
    d.text((64,657),"↗  Rise     →  Level     ↘  Fall      ·      ±6 steps from the starting height",font=label,fill="#404040")
    img.save(out_path)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description="Build SmartOT PathWriter")
    ap.add_argument("--base",default=str(HERE.parent.parent/"base"/"SmartOT-Base.ttf"))
    ap.add_argument("--out",default=str(HERE/"SmartOT-PathWriter.ttf"))
    ap.add_argument("--family",default="SmartOT PathWriter")
    ap.add_argument("--proof",action="store_true")
    args=ap.parse_args()
    print(build_pathwriter(args.base,args.out,args.family))
    if args.proof: make_proof(args.out,HERE/"proof.png")
