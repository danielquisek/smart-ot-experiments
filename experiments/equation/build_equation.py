#!/usr/bin/env python3
"""SmartOT Equation — a small font-native mathematical typesetter.

Type x^2, a_1, sqrt(x^2+y^2) or frac(a+b,c+d). The original text remains
intact. Contextual substitutions recognise closed and bounded expressions,
create script glyphs, and choose radical/sizing glyphs; actual GPOS
mark-to-base anchors place fraction numerators and denominators on separate
centred rows, over a single fraction-bar glyph with a positive advance.
There is no JavaScript parser, Unicode rewriting or algebra evaluation.

Scope: ASCII letters/digits, + - = * / . and × − · in formula groups.
A single digit or i/j/k/n can follow ^ or _, after a letter or digit.
No combined scripts, braces, spaces within groups or nested functions.
Radicands have 1–8 visible symbols/script tokens, fraction rows 1–8 plain
symbols each. Function names are lowercase and need a word boundary.
Malformed or unfinished functions remain literal within the bounded guard
(64 glyph tokens from an unmatched function opener). Standalone script
syntax works independently outside those raw functions. The full formula
must shape in one run and use default mark positioning. Display fractions
need generous leading; disable calt to edit plain source unambiguously.
"""
import argparse
import itertools
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent/"src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.otlLib import builder as otbuilder
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, letters_of, add_glyph, rect_glyph, rename

BASE_CHARS="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
MATH_CHARS=BASE_CHARS+"+-=*/.×−·"
SCRIPT_CHARS="0123456789ijkn"
MAX_ATOMS=8
# Prevent subexpression styling inside invalid or unfinished raw functions.
# Beyond the intentionally bounded guard independent scripts can still
# render; the unsupported outer function is never transformed.
RAW_GUARD=64
CELL=480
PAD=70
NUM_Y=555
DEN_Y=-130
BAR_Y=350
ROOT_CELL=600
ROOT_SCRIPT_CELL=330
HOOK_ADV=450
ROOT_END=50


def polygon(pen, points):
    pts=[(round(x),round(y)) for x,y in points]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def stroke(pen, points, width):
    """Miter-joined polygon around a short radical polyline."""
    normals=[]
    half=width/2
    for (x,y),(xx,yy) in zip(points,points[1:]):
        dx,dy=xx-x,yy-y
        d=math.hypot(dx,dy)
        normals.append((-dy/d,dx/d))
    left=[];right=[]
    for i,(x,y) in enumerate(points):
        if i==0: nx,ny=normals[0]; scale=half
        elif i==len(points)-1: nx,ny=normals[-1]; scale=half
        else:
            a,b=normals[i-1],normals[i]
            nx,ny=a[0]+b[0],a[1]+b[1]
            den=math.hypot(nx,ny)
            nx,ny=nx/den,ny/den
            scale=min(half*2.7,half/max(0.35,nx*b[0]+ny*b[1]))
        left.append((x+nx*scale,y+ny*scale))
        right.append((x-nx*scale,y-ny*scale))
    polygon(pen,left+right[::-1])


def name_temp(kind,src):return f"eq.tmp.{kind}.{src}"
def name_inline(kind,src):return f"eq.inline.{kind}.{src}"
def name_root_script(kind,src):return f"eq.root.{kind}.{src}"
def name_root(src):return f"eq.root.body.{src}"
def name_root_start(n,s):return f"eq.root.start.{n}.{s}"
def name_frac_start(n,d):return f"eq.frac.start.{n}.{d}"
def name_frac_mark(kind,i,src):return f"eq.frac.{kind}{i}.{src}"


def build_equation(base_path,out_path,family):
    f=load(base_path)
    assert f["head"].unitsPerEm==1000
    glyphset=f.getGlyphSet()
    originals=list(f.getGlyphOrder())
    glyf=f["glyf"]

    def finish(name,glyph,adv):
        glyph.recalcBounds(glyf)
        return add_glyph(f,name,glyph,adv,getattr(glyph,"xMin",0))

    def blank(name,adv=0):
        return finish(name,TTGlyphPen(None).glyph(),adv)

    def resized(src,name,size,cell=None,y=0,adv=None):
        """Scaled Inter shapes, optically centred in their math cell."""
        w=f["hmtx"][src][0]
        if cell is None:
            cell=round(w*size)+26
        sx=min(size,(cell-36)/max(1,w))
        dx=(cell-w*sx)/2
        rec=DecomposingRecordingPen(glyphset)
        glyphset[src].draw(rec)
        pen=TTGlyphPen(None)
        rec.replay(TransformPen(pen,(sx,0,0,size,dx,y)))
        return finish(name,pen.glyph(),cell if adv is None else adv)

    def g(c):
        name=glyph_for(f,c)
        assert name,c
        return name

    math_g=list(dict.fromkeys(g(c) for c in MATH_CHARS))
    base_g=list(dict.fromkeys(g(c) for c in BASE_CHARS))
    script_g=list(dict.fromkeys(g(c) for c in SCRIPT_CHARS))
    sup,sub,gcomma,lpar,rpar=[g(c) for c in "^_,()"]
    root_prefix=[g(c) for c in "sqrt("]
    frac_prefix=[g(c) for c in "frac("]
    kinds=("sup","sub")

    # Temporary script ligatures never remain in final output. Valid
    # roots consume them; independent inline scripts use raised/lowered
    # outlines; invalid raw functions restore each source marker/letter.
    for kind in kinds:
        for src in script_g:
            blank(name_temp(kind,src))
            resized(src,name_inline(kind,src),.59,y=445 if kind=="sup" else -170)
            resized(src,name_root_script(kind,src),.50,ROOT_SCRIPT_CELL,
                    425 if kind=="sup" else -155)
    for src in math_g:
        resized(src,name_root(src),.82,ROOT_CELL)

    # Root starters carry a drawn radical and its rule, while the
    # contextual body consumes the matching fixed-width cells.
    sequences=[]
    for total in range(1,MAX_ATOMS+1):
        for seq in itertools.product("PS",repeat=total):
            if seq[0]=="S" or "SS" in "".join(seq):continue
            sequences.append(seq)
    root_sizes=sorted({(seq.count("P"),seq.count("S")) for seq in sequences})
    for n,s in root_sizes:
        end=HOOK_ADV+n*ROOT_CELL+s*ROOT_SCRIPT_CELL+ROOT_END-8
        top=900 if s else 785
        pen=TTGlyphPen(None)
        stroke(pen,[(28,300),(103,340),(184,40),(400,top),(end,top)],42)
        finish(name_root_start(n,s),pen.glyph(),HOOK_ADV)
    blank("eq.root.end",ROOT_END)

    # Numerator/denominator marks have zero advance. GPOS attaches them
    # to the fraction bar's real slot anchors; different row lengths are
    # centred over the same carrier, regardless of textual order.
    marks={}
    bases={}
    for kind,row in (("num",0),("den",1)):
        for slot in range(1,MAX_ATOMS+1):
            for src in math_g:
                name=name_frac_mark(kind,slot,src)
                resized(src,name,.58,CELL,adv=0)
                marks[name]=(row*MAX_ATOMS+slot-1,otbuilder.buildAnchor(0,0))
    blank("eq.frac.bridge")
    blank("eq.frac.end")
    for n in range(1,MAX_ATOMS+1):
        for d in range(1,MAX_ATOMS+1):
            width=max(n,d)*CELL+2*PAD
            name=name_frac_start(n,d)
            rect_glyph(f,name,12,BAR_Y-18,width-12,BAR_Y+18,width)
            anchors={}
            for count,row,baseline in ((n,0,NUM_Y),(d,1,DEN_Y)):
                start=PAD+(max(n,d)-count)*CELL//2
                for i in range(count):
                    anchors[row*MAX_ATOMS+i]=otbuilder.buildAnchor(start+i*CELL,baseline)
            bases[name]=anchors

    def klass(name,glyphs):
        names=list(dict.fromkeys(glyphs))
        return f"@{name} = [{' '.join(names)}];\n"
    temp={k:[name_temp(k,g) for g in script_g] for k in kinds}
    inline={k:[name_inline(k,g) for g in script_g] for k in kinds}
    root_scripts={k:[name_root_script(k,g) for g in script_g] for k in kinds}
    root_starts=[name_root_start(n,s) for n,s in root_sizes]
    frac_starts=[name_frac_start(n,d) for n in range(1,MAX_ATOMS+1) for d in range(1,MAX_ATOMS+1)]
    frac_marks={(k,i):[name_frac_mark(k,i,g) for g in math_g] for k in ("num","den") for i in range(1,MAX_ATOMS+1)}
    word=list(dict.fromkeys(letters_of(f)+[g(c) for c in "0123456789_^"]))
    fea=klass("EqPlain",math_g)+klass("EqBase",base_g)+klass("EqScript",script_g)+klass("EqWord",word)
    fea+=klass("EqMarkers",[sup,sub])+klass("EqTemp",temp["sup"]+temp["sub"])
    fea+=klass("EqNoClose",[q for q in originals if q != rpar]+temp["sup"]+temp["sub"])
    fea+=klass("EqRootStart",root_starts)+klass("EqFracStart",frac_starts)
    root_body=[name_root(g) for g in math_g]
    fea+=klass("EqRootBody",root_body)+klass("EqRootOut",root_body+root_scripts["sup"]+root_scripts["sub"])
    for kind in kinds:
        fea+=klass("EqTemp"+kind,temp[kind])+klass("EqInline"+kind,inline[kind])+klass("EqRoot"+kind,root_scripts[kind])
    for (kind,i),names in frac_marks.items():
        fea+=klass("EqFrac"+kind+str(i),names)
    fea+=klass("EqFracNumAll",sum((frac_marks["num",i] for i in range(1,MAX_ATOMS+1)),[]))
    fea+=klass("EqFracDenAll",sum((frac_marks["den",i] for i in range(1,MAX_ATOMS+1)),[]))

    for kind,marker in (("sup",sup),("sub",sub)):
        fea+=f"lookup EqToken{kind} {{\n"
        for src in script_g:
            fea+=f" sub {marker} {src} by {name_temp(kind,src)};\n"
        fea+=f"}} EqToken{kind};\n"
    fea+="lookup EqTokenize {\n"
    for marker in (sup,sub):
        fea+=f" ignore sub @EqMarkers @EqBase {marker}' @EqScript';\n"
        fea+=f" ignore sub @EqBase {marker}' @EqScript' @EqWord;\n"
    for kind,marker in (("sup",sup),("sub",sub)):
        fea+=f" sub @EqBase {marker}' lookup EqToken{kind} @EqScript';\n"
    fea+="} EqTokenize;\n"

    def define_prefix_lookup(tag,seq,out):
        return f"lookup {tag} {{ sub {' '.join(seq)} by {out}; }} {tag};\n"

    def nested_guards(marked):
        # Do not silently compose a valid inner root/fraction in an invalid
        # outer raw function. Also keep valid scripts literal while typing
        # an incomplete outer expression, until the closing bracket arrives.
        rules=[]
        for raw in (root_prefix,frac_prefix):
            for count in range(RAW_GUARD+1):
                left=" ".join(raw+["@EqNoClose"]*count)
                rules.append(f" ignore sub {left} {marked};\n")
        return "".join(rules)

    for n,s in root_sizes:
        fea+=define_prefix_lookup(f"EqRootP{n}S{s}",root_prefix,name_root_start(n,s))
    fea+="lookup EqRootActivate {\n"
    marked=" ".join(x+"'" for x in root_prefix)
    fea+=f" ignore sub @EqWord {marked};\n"+nested_guards(marked)
    for seq in sequences:
        n,s=seq.count("P"),seq.count("S")
        lhs=" ".join([root_prefix[0]+f"' lookup EqRootP{n}S{s}"]+[x+"'" for x in root_prefix[1:]])
        rhs=" ".join("@EqPlain" if t=="P" else "@EqTemp" for t in seq)
        fea+=f" sub {lhs} {rhs} {rpar};\n"
    fea+="} EqRootActivate;\nlookup EqRootGlyphs {\n"
    for prior in ("@EqRootStart","@EqRootOut"):
        fea+=f" sub {prior} @EqPlain' by @EqRootBody;\n"
        for kind in kinds:
            fea+=f" sub {prior} @EqTemp{kind}' by @EqRoot{kind};\n"
    fea+="} EqRootGlyphs;\n"
    fea+=f"lookup EqRootEnd {{ sub @EqRootOut {rpar}' by eq.root.end; }} EqRootEnd;\n"

    for n in range(1,MAX_ATOMS+1):
        for d in range(1,MAX_ATOMS+1):
            fea+=define_prefix_lookup(f"EqFracN{n}D{d}",frac_prefix,name_frac_start(n,d))
    fea+="lookup EqFracActivate {\n"
    marked=" ".join(x+"'" for x in frac_prefix)
    fea+=f" ignore sub @EqWord {marked};\n"+nested_guards(marked)
    for n in range(1,MAX_ATOMS+1):
        for d in range(1,MAX_ATOMS+1):
            lhs=" ".join([frac_prefix[0]+f"' lookup EqFracN{n}D{d}"]+[x+"'" for x in frac_prefix[1:]])
            rhs=" ".join(["@EqPlain"]*n+[gcomma]+["@EqPlain"]*d+[rpar])
            fea+=f" sub {lhs} {rhs};\n"
    fea+="} EqFracActivate;\nlookup EqFracNumerator {\n"
    for i in range(1,MAX_ATOMS+1):
        prior="@EqFracStart" if i==1 else f"@EqFracnum{i-1}"
        fea+=f" sub {prior} @EqPlain' by @EqFracnum{i};\n"
    fea+="} EqFracNumerator;\n"
    fea+=f"lookup EqFracBridge {{ sub @EqFracNumAll {gcomma}' by eq.frac.bridge; }} EqFracBridge;\n"
    fea+="lookup EqFracDenominator {\n"
    for i in range(1,MAX_ATOMS+1):
        prior="eq.frac.bridge" if i==1 else f"@EqFracden{i-1}"
        fea+=f" sub {prior} @EqPlain' by @EqFracden{i};\n"
    fea+="} EqFracDenominator;\n"
    fea+=f"lookup EqFracEnd {{ sub @EqFracDenAll {rpar}' by eq.frac.end; }} EqFracEnd;\n"

    fea+="lookup EqStandaloneScripts {\n"+nested_guards("@EqTemp'")
    for kind in kinds:
        fea+=f" sub @EqTemp{kind}' by @EqInline{kind};\n"
    fea+="} EqStandaloneScripts;\nlookup EqRestore {\n"
    for kind,marker in (("sup",sup),("sub",sub)):
        for src in script_g:
            fea+=f" sub {name_temp(kind,src)} by {marker} {src};\n"
    fea+="} EqRestore;\n"
    fea+="feature calt {\n"
    for lookup in ("EqTokenize","EqRootActivate","EqRootGlyphs","EqRootEnd",
                   "EqFracActivate","EqFracNumerator","EqFracBridge","EqFracDenominator","EqFracEnd",
                   "EqStandaloneScripts","EqRestore"):
        fea+=f" lookup {lookup};\n"
    fea+="} calt;\n"
    # Preserve the shared layout tables instead of recompiling them.
    addOpenTypeFeaturesFromString(f,fea,tables={"GSUB"})

    # Append native mark-to-base positioning to the existing Inter GPOS
    # mark feature, preserving its original lookup/feature ordering and
    # GDEF classes. Formula marks are actual zero-advance marks.
    gid=f.getReverseGlyphMap()
    if hasattr(otbuilder,"buildMarkBasePosSubtable"):
        markbase=otbuilder.buildMarkBasePosSubtable(marks,bases,gid)
    else:
        markbase=otbuilder.buildMarkBasePos(marks,bases,gid)[0]
    lookup=otbuilder.buildLookup([markbase])
    gpos=f["GPOS"].table
    index=len(gpos.LookupList.Lookup)
    gpos.LookupList.Lookup.append(lookup)
    gpos.LookupList.LookupCount=len(gpos.LookupList.Lookup)
    features=[record.Feature for record in gpos.FeatureList.FeatureRecord if record.FeatureTag=="mark"]
    assert features, "base needs default mark feature"
    for feature in features:
        feature.LookupListIndex.append(index)
        feature.LookupCount=len(feature.LookupListIndex)
    glyph_classes=f["GDEF"].table.GlyphClassDef.classDefs
    glyph_classes.update({name:3 for name in marks})
    glyph_classes.update({"eq.frac.bridge":3,"eq.frac.end":3})
    glyph_classes.update({name:1 for name in bases})
    # feaLib emits tuple-valued MultipleSubst mappings in some versions.
    # The shared layout helper expects lists; normalize without changing
    # the lookup semantics so invalid script tokens can restore both glyphs.
    for lookup in f["GSUB"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            st=getattr(st,"ExtSubTable",st)
            if lookup.LookupType==2 and hasattr(st,"mapping"):
                st.mapping={k:list(v) if isinstance(v,tuple) else v
                            for k,v in st.mapping.items()}
    rename(f,family)
    f["OS/2"].usWinAscent=max(f["OS/2"].usWinAscent,1100)
    f["OS/2"].usWinDescent=max(f["OS/2"].usWinDescent,390)
    f.save(out_path)
    print(f"{out_path}: {len(root_sizes)} radical lengths, {len(bases)} fraction carriers, {len(marks)} anchored row glyphs")
    return out_path


def make_proof(font_path,proof_path):
    """16:9 proof drawn with the actual shipping font through FreeType/RAQM."""
    from PIL import Image,ImageDraw,ImageFont
    img=Image.new("RGB",(1280,720),"white")
    draw=ImageDraw.Draw(img)
    title=ImageFont.truetype(font_path,34)
    labels=ImageFont.truetype(font_path,23)
    specimen=ImageFont.truetype(font_path,85)
    draw.text((64,45),"SmartOT Equation",font=title,fill=(30,30,30),features=["-calt"])
    draw.text((64,102),"Type the expression. OpenType positions the mathematics.",font=labels,fill=(100,100,100),features=["-calt"])
    draw.text((64,166),"Source (smart layer off)",font=labels,fill=(100,100,100),features=["-calt"])
    draw.text((745,166),"Composed (smart layer on)",font=labels,fill=(100,100,100),features=["-calt"])
    examples=("x^2 + a_1","sqrt(x^2+y^2)","frac(a+b,c+d)","frac(x,a+b+c)")
    for i,text in enumerate(examples):
        y=215+i*120
        draw.line((64,y-19,1216,y-19),fill=(234,234,234))
        draw.text((64,y+12),text,font=ImageFont.truetype(font_path,47),fill=(30,30,30),features=["-calt"])
        # Baseline anchor keeps the centred fraction bar consistent across rows.
        draw.text((745,y+74),text,font=specimen,fill=(22,22,22),anchor="ls")
    img.save(proof_path)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description="Build SmartOT Equation")
    ap.add_argument("--base",default=str(HERE.parent.parent/"base"/"SmartOT-Base.ttf"))
    ap.add_argument("--out",default=str(HERE/"SmartOT-Equation.ttf"))
    ap.add_argument("--family",default="SmartOT Equation")
    ap.add_argument("--proof",action="store_true")
    args=ap.parse_args()
    build_equation(args.base,args.out,args.family)
    if args.proof:make_proof(args.out,HERE/"proof.png")
