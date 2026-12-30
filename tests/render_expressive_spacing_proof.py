#!/usr/bin/env python3
"""Compare original release and repaired style spacing using real font rendering.

Usage: python tests/render_expressive_spacing_proof.py /path/to/old/fonts-ttf
"""
from pathlib import Path
import sys
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
BEFORE=Path(sys.argv[1])
AFTER=ROOT/"fonts-ttf"
OUT=ROOT/"proofs/styled-spacing.png"

def draw():
    bg=(248,247,243);ink=(26,39,50);muted=(92,107,114)
    img=Image.new("RGB",(1280,720),bg)
    d=ImageDraw.Draw(img)
    base=ROOT/"base/SmartOT-Base.ttf"
    title=ImageFont.truetype(str(base),42)
    label=ImageFont.truetype(str(base),20)
    small=ImageFont.truetype(str(base),17)
    cases=[("Emphasis","*AVATAR*"),("HeadingOptical","# AVATAR"),
           ("WhisperShout","AVATAR"),("CodeMono","`WWWMW@`")]
    d.text((40,27),"Styled spacing / Inter restored",font=title,fill=ink)
    d.text((42,83),"Actual shipped TTFs: same text, native shaping; original Inter source kerning.",font=label,fill=muted)
    d.text((290,131),"BEFORE",font=small,fill=muted)
    d.text((765,131),"RESTORED",font=small,fill=muted)
    for i,(name,text) in enumerate(cases):
        top=164+i*133
        d.line((40,top,1240,top),fill=(209,211,207))
        d.text((42,top+43),name,font=label,fill=ink)
        for directory,x in [(BEFORE,290),(AFTER,765)]:
            f=ImageFont.truetype(str(directory/f"SmartOT-{name}.ttf"),78)
            d.text((x,top+91),text,font=f,anchor="ls",fill=ink,
                   embedded_color=True,features=["calt"])
    img.save(OUT)

if __name__=="__main__":
    draw()
