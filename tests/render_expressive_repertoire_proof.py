#!/usr/bin/env python3
"""Render actual multilingual shaping in the expanded shipping fonts."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"proofs/expressive-alphabets.png"

def draw():
    img=Image.new("RGB",(1280,720),(248,247,243))
    d=ImageDraw.Draw(img)
    base=ROOT/"base/SmartOT-Base.ttf"
    title=ImageFont.truetype(str(base),42)
    label=ImageFont.truetype(str(base),20)
    small=ImageFont.truetype(str(base),17)
    ink=(26,39,50);muted=(92,107,114)
    d.text((40,27),"Expressive alphabets",font=title,fill=ink)
    d.text((42,83),"Actual font output: encoded Latin with accents, Greek and Cyrillic.",font=label,fill=muted)
    words=("Zażółć","Ελλάδα","Привет")
    cols=(245,595,945)
    for x,labeltext in zip(cols,("POLISH","GREEK","CYRILLIC")):
        d.text((x,131),labeltext,font=small,fill=muted)
    for i,name in enumerate(("Echo","Gravity","Freeze","Wave")):
        top=164+i*133
        d.line((40,top,1240,top),fill=(209,211,207))
        d.text((42,top+43),name,font=label,fill=ink)
        f=ImageFont.truetype(str(ROOT/"fonts-ttf"/f"SmartOT-{name}.ttf"),61)
        for x,word in zip(cols,words):
            d.text((x,top+94),word,font=f,anchor="ls",fill=ink,
                   embedded_color=True,features=["calt"])
    img.save(OUT)

if __name__=="__main__":
    draw()
