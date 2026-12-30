"""Generate the actual-font, 16:9 Timetable proof with Pillow/RAQM."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
im=Image.new("RGB",(1280,720),"#f6f5f0");d=ImageDraw.Draw(im)
def basefont(size):return ImageFont.truetype(str(ROOT/"base/SmartOT-Base.ttf"),size)
def font(size):return ImageFont.truetype(str(ROOT/"fonts-ttf/SmartOT-Timetable.ttf"),size,layout_engine=ImageFont.Layout.RAQM)
ink="#202020";muted="#575754"
d.text((58,35),"TIMETABLE",font=basefont(24),fill=muted)
d.text((58,74),"Compare two appointments in type.",font=basefont(42),fill=ink)
d.text((59,133),"08:00–18:00  /  half-hour slots  /  contextual alternates",font=basefont(18),fill=muted)
samples=[("01 / SEPARATE","day[08:00-10:30,13:00-16:30]","No conflict"),
         ("02 / OVERLAP","day[08:00-10:30,09:30-11:00]","Both appointments flagged"),
         ("03 / TOUCHING","day[08:00-12:00,12:00-18:00]","Shared endpoint only")]
for i,(title,raw,caption) in enumerate(samples):
    y=180+i*169
    d.line((58,y-12,1222,y-12),fill="#c9c8c0",width=1)
    d.text((58,y+19),title,font=basefont(16),fill=muted)
    d.text((58,y+50),raw,font=basefont(20),fill=ink)
    d.text((58,y+82),caption,font=basefont(19),fill=muted)
    d.text((565,y+135),raw,font=font(155),fill=ink,anchor="ls",features=["calt"])
d.text((58,697),"Native GSUB comparison • original source remains editable",font=basefont(15),fill=muted,anchor="ls")
im.save(HERE/"proof.png")
assert abs(font(155).getlength(samples[0][1],features=["calt"])-155*3.83)<1
assert font(155).getlength(samples[0][1],features=["-calt"])>155*3.83*3
