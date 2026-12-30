#!/usr/bin/env python3
"""Regenerate the 16:9 scorekeeper specimen via FreeType and RAQM."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,features
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
assert features.check_feature("raqm")
im=Image.new("RGB",(1280,720),"#F5F4F1")
d=ImageDraw.Draw(im)
base=ROOT/"base/SmartOT-Base.ttf";tennis=ROOT/"fonts-ttf/SmartOT-Tennis.ttf"
def font(path,size):
    return ImageFont.truetype(str(path),size,layout_engine=ImageFont.Layout.RAQM)
def label(xy,value,size,fill="#191919"):
    d.text(xy,value,font=font(base,size),fill=fill)
label((64,34),"SMART OT  /  TENNIS",20)
label((64,69),"Keep score by typing who wins each point",43)
label((64,128),"A or B is the point winner. The scoreboard is drawn by the font.",22,"#4D4D4D")
for i,(heading,note,expression,size) in enumerate((
        ("Point score","One game each","tennis[AAAABBBBAB]",52),
        ("Advantage","A leads after deuce","tennis[AAABBBA]",57),
        ("Tiebreak","Four-game practice set","tennis4["+"AAAABBBB"*4+"AAB]",30),
        ("Set winner","A wins 4–0","tennis4["+"A"*16+"]",44))):
    y=180+i*116
    d.line((64,y,1216,y),fill="#D2D1CD")
    if heading == "Tiebreak":
        label((64,y+12),heading,23)
        label((220,y+17),note,17,"#666666")
        d.text((64,y+49),expression,font=font(tennis,34),fill="#191919",embedded_color=True)
    else:
        label((64,y+26),heading,23)
        label((64,y+58),note,17,"#666666")
        d.text((345,y+14),expression,font=font(tennis,size),fill="#191919",embedded_color=True)
d.line((64,644,1216,644),fill="#D2D1CD")
label((64,662),"Blue = player A     /     Green = player B     /     Copy returns the original point log",20)
im.save(HERE/"proof.png",optimize=True)
