#!/usr/bin/env python3
"""Regenerate the 16:9 raster specimen through FreeType + HarfBuzz/RAQM."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
assert features.check_feature("raqm"), "Pillow with RAQM required"
canvas = Image.new("RGB", (1280, 720), "#F5F4F1")
d = ImageDraw.Draw(canvas)
base = ROOT / "base/SmartOT-Base.ttf"
carry = ROOT / "fonts-ttf/SmartOT-Carry.ttf"


def font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def label(xy, value, size, fill="#191919"):
    d.text(xy, value, font=font(base, size), fill=fill)


label((64, 34), "SMART OT  /  CARRY", 20)
label((64, 69), "Addition without a calculator", 48)
label((64, 134), "Type the expression. The font computes the digits from right to left.", 23, "#4D4D4D")
for i, (heading, detail, expression) in enumerate((
        ("Mixed carries", "Result extends left", "add[7382+4956]"),
        ("Carry chain", "All five columns carry", "add[99999+00001]"),
        ("Units column", "Leading overflow", "add[5+7]"))):
    y = 187 + i * 151
    d.line((64, y, 1216, y), fill="#D2D1CD", width=1)
    label((64, y+31), heading, 24)
    label((64, y+64), detail, 18, "#666666")
    d.text((407, y+14), expression, font=font(carry, 82), fill="#191919",
           embedded_color=True)
d.line((64, 640, 1216, 640), fill="#D2D1CD", width=1)
label((64, 662), "Blue 1 = outgoing carry     /     Green = computed answer     /     calt off = plain text", 20)
canvas.save(HERE / "proof.png", optimize=True)
