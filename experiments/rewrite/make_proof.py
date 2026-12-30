#!/usr/bin/env python3
"""Regenerate a 16:9 Rewrite proof using the actual font via RAQM."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
assert features.check_feature("raqm")
canvas = Image.new("RGB",(1280,720),"#F5F4F1")
d = ImageDraw.Draw(canvas)
base = ROOT/"base/SmartOT-Base.ttf"
rewrite = ROOT/"fonts-ttf/SmartOT-Rewrite.ttf"

def font(path, size):
    return ImageFont.truetype(str(path),size,layout_engine=ImageFont.Layout.RAQM)

def label(xy,value,size,fill="#191919"):
    d.text(xy,value,font=font(base,size),fill=fill)

label((64,34),"SMART OT  /  REWRITE",20)
label((64,69),"Find and replace, without editing the text",44)
label((64,130),"Choose one character to replace with another. The rule lives inside the font.",22,"#4D4D4D")
for i,(heading,detail,expression) in enumerate((
        ("Normalise dates","Slash → hyphen","rewrite[/>-|2026/12/30]"),
        ("Create visual slugs","Space → hyphen","rewrite[ >-|First Last]"),
        ("Mark reference digits","0 → X  (visual only)","rewrite[0>X|Ref 000 123]"))):
    y=188+i*150
    d.line((64,y,1216,y),fill="#D2D1CD")
    label((64,y+30),heading,24)
    label((64,y+62),detail,18,"#666666")
    d.text((370,y+14),expression,font=font(rewrite,60),fill="#191919",embedded_color=True)
    label((370,y+91),"Underlying text: "+expression,17,"#5E5E5E")
d.line((64,638,1216,638),fill="#D2D1CD")
label((64,662),"Blue = substituted glyphs     /     Copy returns the original text     /     Not redaction",20)
canvas.save(HERE/"proof.png",optimize=True)
