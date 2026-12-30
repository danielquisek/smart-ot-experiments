#!/usr/bin/env python3
"""Quarter-hour timezone conversions with fixed offsets and day shifts.

Type H:MM or HH:MM and one supported explicit timezone abbreviation.
Three corresponding clock times are drawn above it, including previous/
next day markers. Standard and summer abbreviations use fixed offsets;
this is not date-sensitive daylight-saving or scheduling advice.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, letters_of, fea_class, word_guard

BLUE = (0x00, 0x57, 0xB8, 0xFF)
SCALE = 0.28
# Fixed offsets in minutes. Daylight-saving names are explicit (not
# inferred from the current date). IST specifically denotes India here.
OFFSETS={"CET":60,"CEST":120,"UTC":0,"GMT":0,"BST":60,
         "EST":-300,"EDT":-240,"PST":-480,"PDT":-420,
         "JST":540,"IST":330,"NPT":345,"AEST":600,"AEDT":660}
ZONES={
 "CET":("EST","PST","JST"), "CEST":("EDT","PDT","JST"),
 "UTC":("CET","EST","IST"), "GMT":("CET","EST","IST"),
 "IST":("UTC","CET","JST"), "NPT":("UTC","CET","JST"),
}
MINUTES=(0,15,30,45)


def annotation(hour, zone, minute=0):
    out=[]
    for name in ZONES[zone]:
        day,clock=divmod(hour*60+minute-OFFSETS[zone]+OFFSETS[name],1440)
        h,m=divmod(clock,60)
        out.append(f"{h:02d}:{m:02d} {name}"+(" +1d" if day>0 else " -1d" if day<0 else ""))
    return " · ".join(out)


def scaled_twin(f, gname):
    name = f"{gname}.small"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    # decompose first: a composite glyph (i, colon, periodcentered)
    # drawn through TransformPen keeps unscaled components
    rec = DecomposingRecordingPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(rec)
    rec.replay(TransformPen(pen, (SCALE, 0, 0, SCALE, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * SCALE))
    return name


def build_timezone(base_path, out_path, family):
    f = load(base_path)
    original_order=set(f.getGlyphOrder())
    upm = f["head"].unitsPerEm
    # quoteright/quotedblright sit in letters_of (via U+02BC/U+02DD);
    # they must stay plain or curly-apostrophe/boundary forms break
    quotes = {glyph_for(f, c) for c in "’”"}
    letters = [glyph_for(f,c) for c in sorted(set("".join(ZONES))) if glyph_for(f,c) not in quotes]
    digits = [glyph_for(f, str(d)) for d in range(10)]
    # protect twins for every letter/digit
    for g in letters + digits:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])

    layers = {}
    variants = {}   # trigger text -> annotated first-digit glyph
    counter = 0
    for zone in ZONES:
        for hour in range(24):
            for minute in MINUTES:
                for form in sorted({f"{hour}:{minute:02d} {zone}", f"{hour:02d}:{minute:02d} {zone}"}):
                    note = annotation(hour, zone, minute)
                    first = glyph_for(f, form[0])
                    name = f"{first}.tz{counter}"
                    counter += 1
                    trig_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in form)
                    note_w = sum(int(f["hmtx"][glyph_for(f, ch)][0] * SCALE)
                                 for ch in note)
                    x=(trig_w-note_w)//2
                    y=int(.77*upm)
                    comps=[]
                    for ch in note:
                        g=glyph_for(f,ch);small=scaled_twin(f,g)
                        comps.append((small,x,y))
                        x+=int(f["hmtx"][g][0]*SCALE)
                    # One compound annotation layer per trigger, not a
                    # separate layer glyph per character. Font remains bounded.
                    note_g=composite(f,f"{name}.note",comps,0)
                    composite(f,name,[(first,0,0),(note_g,0,0)],f["hmtx"][first][0])
                    layers[name]=[(first,0xFFFF),(note_g,0)]
                    variants[form]=name

    def seq(form):
        """Glyph sequence as it looks after the protect stage: a
        letter/digit preceded by a letter/digit is its .safe twin."""
        out, prev_alnum = [], False
        for ch in form:
            g = glyph_for(f, ch)
            out.append(f"{g}.safe" if prev_alnum and ch.isalnum() else g)
            prev_alnum = ch.isalnum()
        return out

    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"-–/”’"]
    boundary = [b for b in boundary if b]
    fea = fea_class("letters", letters)
    fea += fea_class("safeLetters", [f"{g}.safe" for g in letters])
    fea += fea_class("digits", digits)
    fea += fea_class("safeDigits", [f"{g}.safe" for g in digits])
    fea += fea_class("bnd", boundary)
    fea += fea_class("word",word_guard(f))
    fea += "lookup protect {\n" + "".join(
        f"  sub [@word @safeLetters @safeDigits] {g}' by {g}.safe;\n"
        for g in letters + digits) + "} protect;\n"
    # An explicit trailing boundary rejects glued zones. The initial protect
    # pass and these punctuation guards reject partial longer-clock matches.
    guard=[glyph_for(f,c) for c in ":.,"]
    fea+=fea_class("guard",sorted(set(g for g in guard if g)))
    lookups=[]
    items=sorted(variants,key=len,reverse=True)
    for start in range(0,len(items),70):
        lname=f"annotate{start//70}";lookups.append(lname)
        fea+=f"lookup {lname} useExtension {{\n"
        for form in items[start:start+70]:
            seqs=seq(form);rest=" ".join(seqs[1:])
            fea+=f"    ignore sub @guard {seqs[0]}' {rest};\n"
            fea+=f"    sub {seqs[0]}' {rest} @bnd by {variants[form]};\n"
        fea+=f"}} {lname};\n"
    fea+="feature calt {\n  lookup protect;\n"+"".join(f"  lookup {n};\n" for n in lookups)+"} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    for name in set(f.getGlyphOrder())-original_order:
        gl=f["glyf"][name];gl.recalcBounds(f["glyf"]);adv,_=f["hmtx"][name];f["hmtx"][name]=(adv,getattr(gl,"xMin",0))
    rename(f, family)
    f.save(out_path)
    print(out_path, len(variants), "triggers")
    return out_path


LINES = ["Call at 14:00 CET sharp.",
         "Standup 9:00 CET, deploy 23:00 CET.",
         "Flight lands 13:00 UTC / 0:00 GMT."]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Timezone")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Timezone.ttf"))
    ap.add_argument("--family", default="SmartOT Timezone")
    args = ap.parse_args()
    print(build_timezone(args.base, args.out, args.family))
