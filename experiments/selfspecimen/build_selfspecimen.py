#!/usr/bin/env python3
"""SmartOT SelfSpecimen: a feature list that demonstrates itself
(calt + COLR). Type a keyword, followed by a boundary, and it shows
what it names:

    ligature   a glowing fi ligature appears above the word
    kerning    a tight blue AV pair with inward arrows above
    tabular    1 8 1 8 in equal-width cells above, digits coloured
    fractions  a stacked 1 over 2 above
    smallcaps  the word itself sets in small caps
    colour     the word itself turns rainbow, letter by letter
    smart      the word turns blue under orange sparkles
               (this font, in other words: calt + COLR)

"color" works too. Text is untouched: copy/paste and search still
see the plain keyword.

Limits: only these keywords, lower-case or Capitalised (not
ALL-CAPS), and a boundary (space/punctuation) must follow, so a
keyword at the very end of a text run does not perform until you
type past it. The demonstrations above the word need generous line
spacing (fractions reach ~1.65 em above the baseline). The fi is a
tightened f+i composite, not a drawn ligature glyph, and the AV
pair is pre-kerned artwork rather than live GPOS kerning.
"""
import math
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, frame_glyph, set_colr, rename

ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
PURPLE = (0x7B, 0x2D, 0x8E, 0xFF)
MAGENTA = (0xC2, 0x18, 0x5B, 0xFF)
TEAL = (0x00, 0x7A, 0x7A, 0xFF)
GLOW = (0xFF, 0xD9, 0xA8, 0xFF)
GREY = (0x9F, 0xB4, 0xD0, 0xFF)
PALETTE = [ORANGE, BLUE, RED, GREEN, PURPLE, MAGENTA, TEAL, GLOW, GREY]
I_ORANGE, I_BLUE, I_RED, I_GREEN, I_PURPLE, I_MAGENTA, I_TEAL, I_GLOW, I_GREY = range(9)
RAINBOW = [I_RED, I_ORANGE, I_GREEN, I_TEAL, I_BLUE, I_PURPLE, I_MAGENTA]

DEMO_Y = 790  # demonstrations sit above cap height


def scaled_twin(f, gname, scale):
    name = f"{gname}.ss{int(scale * 100)}"
    if name in f.getGlyphOrder():
        return name
    pen = TTGlyphPen(f.getGlyphSet())
    f.getGlyphSet()[gname].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    add_glyph(f, name, pen.glyph(), int(f["hmtx"][gname][0] * scale))
    return name


def poly_glyph(f, name, pts):
    pen = TTGlyphPen(None)
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0, lsb=int(min(p[0] for p in pts)))


class Demo:
    """Collects (glyph, dx, dy, palette) parts; bakes them into COLR
    layer glyphs hung on the keyword's first letter."""

    def __init__(self, f, layers, word, tag):
        self.f, self.layers, self.tag = f, layers, tag
        self.first = glyph_for(f, word[0])
        self.word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in word)
        self.parts = []

    def add(self, gname, dx, dy, idx):
        self.parts.append((gname, int(dx), int(dy), idx))

    def centred(self, demo_w):
        return (self.word_w - demo_w) // 2

    def finish(self):
        baked = []
        for i, (gname, dx, dy, idx) in enumerate(self.parts):
            lname = f"ss.{self.tag}.{i}"
            composite(self.f, lname, [(gname, dx, dy)], 0)
            baked.append((lname, idx))
        twin = f"{self.first}.ss{self.tag}"
        composite(self.f, twin,
                  [(self.first, 0, 0)] + [(b[0], 0, 0) for b in baked],
                  self.f["hmtx"][self.first][0])
        self.layers[twin] = [(self.first, 0xFFFF)] + baked
        return twin


def demo_ligature(f, layers, word, tag):
    d = Demo(f, layers, word, tag)
    s = 0.95
    fg, ig = glyph_for(f, "f"), glyph_for(f, "i")
    demo_w = int((320 + f["hmtx"][ig][0]) * s)
    x = d.centred(demo_w)
    # glow: pale rounded-corner plaque behind the pair
    pad, cut = 70, 46
    x0, y0, x1, y1 = x - pad, DEMO_Y - 40, x + demo_w + pad, DEMO_Y + int(760 * s) + 40
    glow = poly_glyph(f, f"ss.glow{tag}", [
        (x0 + cut, y0), (x1 - cut, y0), (x1, y0 + cut), (x1, y1 - cut),
        (x1 - cut, y1), (x0 + cut, y1), (x0, y1 - cut), (x0, y0 + cut)])
    d.add(glow, 0, 0, I_GLOW)
    d.add(scaled_twin(f, fg, s), x, DEMO_Y, I_ORANGE)
    d.add(scaled_twin(f, ig, s), x + 320 * s, DEMO_Y, I_ORANGE)
    # bracket under the pair: one glyph, not two letters
    bar = rect_glyph(f, f"ss.bracket{tag}", x, DEMO_Y - 95, x + demo_w, DEMO_Y - 62, 0)
    d.add(bar, 0, 0, I_RED)
    for sx in (x, x + demo_w - 30):
        tick = rect_glyph(f, f"ss.tick{tag}{sx}", sx, DEMO_Y - 95, sx + 30, DEMO_Y - 30, 0)
        d.add(tick, 0, 0, I_RED)
    return d.finish()


def demo_kerning(f, layers, word, tag):
    d = Demo(f, layers, word, tag)
    s = 0.95
    ag, vg = glyph_for(f, "A"), glyph_for(f, "V")
    tight = 465  # V tucked under A's right arm: the kern, drawn
    demo_w = int((tight + f["hmtx"][vg][0]) * s)
    x = d.centred(demo_w)
    d.add(scaled_twin(f, ag, s), x, DEMO_Y, I_BLUE)
    d.add(scaled_twin(f, vg, s), x + tight * s, DEMO_Y, I_BLUE)
    # red inward arrows either side: squeeze together
    cy = DEMO_Y + int(360 * s)
    left = poly_glyph(f, f"ss.arrL{tag}",
                      [(x - 190, cy - 85), (x - 190, cy + 85), (x - 40, cy)])
    right = poly_glyph(f, f"ss.arrR{tag}",
                       [(x + demo_w + 190, cy - 85), (x + demo_w + 190, cy + 85),
                        (x + demo_w + 40, cy)])
    d.add(left, 0, 0, I_RED)
    d.add(right, 0, 0, I_RED)
    return d.finish()


def demo_tabular(f, layers, word, tag):
    d = Demo(f, layers, word, tag)
    s, cell_w, cell_h = 0.52, 360, 470
    demo_w = 4 * cell_w
    x = d.centred(demo_w)
    for i, ch in enumerate("1818"):
        cx = x + i * cell_w
        frame = frame_glyph(f, f"ss.cell{tag}{i}", cx + 8, DEMO_Y,
                            cx + cell_w - 8, DEMO_Y + cell_h, 14, 0)
        d.add(frame, 0, 0, I_GREY)
        g = glyph_for(f, ch)
        digit_w = f["hmtx"][g][0] * s
        d.add(scaled_twin(f, g, s), cx + (cell_w - digit_w) / 2,
              DEMO_Y + 42, I_BLUE if i % 2 == 0 else I_ORANGE)
    return d.finish()


def demo_fractions(f, layers, word, tag):
    d = Demo(f, layers, word, tag)
    s = 0.50
    one, two = glyph_for(f, "1"), glyph_for(f, "2")
    bar_w = 500
    x = d.centred(bar_w)
    digit_h = int(730 * s)
    d.add(scaled_twin(f, two, s), x + (bar_w - f["hmtx"][two][0] * s) / 2,
          DEMO_Y, I_BLUE)
    bar = rect_glyph(f, f"ss.fracbar{tag}", x, DEMO_Y + digit_h + 34,
                     x + bar_w, DEMO_Y + digit_h + 68, 0)
    d.add(bar, 0, 0, I_RED)
    d.add(scaled_twin(f, one, s), x + (bar_w - f["hmtx"][one][0] * s) / 2,
          DEMO_Y + digit_h + 102, I_ORANGE)
    return d.finish()


def star(f, name, cx, cy, r):
    pts = []
    for i in range(8):
        rad = r if i % 2 == 0 else r * 0.28
        ang = 3.14159265 / 2 + i * 3.14159265 / 4
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    return poly_glyph(f, name, pts)


DEMOS = {"ligature": demo_ligature, "kerning": demo_kerning,
         "tabular": demo_tabular, "fractions": demo_fractions}
TRANSFORMS = ["smallcaps", "colour", "color", "smart"]


def letter_twin(f, layers, gname, idx, tag, advance=None, extra=()):
    """Coloured copy of a letter (extra = baked demo parts for smart)."""
    twin = f"{gname}.ss{tag}"
    adv = f["hmtx"][gname][0] if advance is None else advance
    composite(f, twin, [(gname, 0, 0)] + [(e[0], 0, 0) for e in extra], adv)
    layers[twin] = [(gname, idx)] + list(extra)
    return twin


def build(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"'"]
    boundary = [b for b in boundary if b]
    bclass = " ".join(boundary)
    letters = [glyph_for(f, c) for c in
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"]
    lclass = " ".join(sorted({g for g in letters if g}))

    fea, rules = "", []
    keywords = list(DEMOS) + TRANSFORMS
    for ki, keyword in enumerate(keywords):
        for fi, form in enumerate((keyword, keyword.capitalize())):
            tag = f"k{ki}f{fi}"
            plain = [glyph_for(f, ch) for ch in form]
            marked = " ".join([plain[0] + "'"] + plain[1:])
            rules.append(f"  ignore sub [{lclass}] {marked} [{bclass}];\n")
            if keyword in DEMOS:
                twin = DEMOS[keyword](f, layers, form, tag)
                rest = " ".join(glyph_for(f, ch) for ch in form[1:])
                rules.append(f"  sub {glyph_for(f, form[0])}' {rest} "
                             f"[{bclass}] by {twin};\n")
                continue
            # in-place transforms: one lookup per letter, one rule
            seq = []
            word_w = sum(f["hmtx"][glyph_for(f, ch)][0] for ch in form)
            for wi, ch in enumerate(form):
                g = glyph_for(f, ch)
                ltag = f"{tag}w{wi}"
                if keyword == "smallcaps":
                    if wi == 0 and ch.isupper():
                        twin = letter_twin(f, layers, g, 0xFFFF, ltag)
                    else:
                        cap = glyph_for(f, ch.upper())
                        small = scaled_twin(f, cap, 0.72)
                        twin = letter_twin(
                            f, layers, small, 0xFFFF, ltag,
                            advance=int(f["hmtx"][cap][0] * 0.72))
                elif keyword in ("colour", "color"):
                    twin = letter_twin(f, layers, g,
                                       RAINBOW[wi % len(RAINBOW)], ltag)
                else:  # smart: blue letters, sparkles over the word
                    extra = []
                    if wi == 0:
                        for si, (fx, cy, r) in enumerate(
                                [(0.18, 1010, 95), (0.52, 1130, 130),
                                 (0.84, 990, 80)]):
                            sname = star(f, f"ss.spark{tag}{si}",
                                         int(word_w * fx), cy, r)
                            extra.append((sname, I_ORANGE))
                    twin = letter_twin(f, layers, g, I_BLUE, ltag, extra=extra)
                fea += f"lookup ss{ltag} {{ sub {g} by {twin}; }} ss{ltag};\n"
                seq.append(f"{g}' lookup ss{ltag}")
            rules.append(f"  sub {' '.join(seq)} [{bclass}];\n")
    fea += "feature calt {\n" + "".join(rules) + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1650)
    f.save(out_path)
    return out_path


SAMPLES = ["ligature kerning tabular ", "fractions smallcaps colour smart "]
VIDEO = ["ligature kerning ", "colour smart "]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT SelfSpecimen")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-SelfSpecimen.ttf"))
    ap.add_argument("--family", default="SmartOT SelfSpecimen")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
