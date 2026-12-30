#!/usr/bin/env python3
"""Nested: real bounded bracket stack via GSUB.

A forward context pass carries stack state (three bracket types, depth <= 3).
A reverse pass propagates the minimum subsequent stack depth; an opener at
depth d is matched iff that minimum drops below d. No string dictionary or
host-side parsing. Unsupported characters and shaping runs are boundaries.
"""
from pathlib import Path
import sys
import argparse
from itertools import product
from collections import defaultdict
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from smartot_helpers import (load, cmap, add_glyph, composite, rect_glyph,
                             set_colr, rename, fea_class)

PALETTE = [(0, 110, 108, 255), (34, 86, 180, 255),
           (134, 62, 163, 255), (205, 40, 43, 255)]
OPEN, CLOSE = "([{", ")]}"
CHARS = "".join(chr(i) for i in range(32, 127)) + (
    "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
    "äöüÄÖÜßàâçèêëîïôùûÿÀÂÇÈÊËÎÏÔÙÛŸ"
    "×÷−≤≥≠±–—‘’“”…")
LIMIT = 3
POISON = ("overflow",)
STATES = [()] + [s for n in range(1, LIMIT+1)
                  for s in product(range(3), repeat=n)] + [POISON]
def transition(stack, ch):
    if stack == POISON:
        return POISON, "error" if ch in OPEN+CLOSE else "plain"
    if ch in OPEN:
        if len(stack) == LIMIT:
            return POISON, "error"
        after = stack + (OPEN.index(ch),)
        return after, "open"+str(len(after))
    if ch in CLOSE:
        if not stack or stack[-1] != CLOSE.index(ch):
            return stack, "error"
        return stack[:-1], "close"+str(len(stack))
    return stack, "plain"

def depth(stack):
    return LIMIT if stack == POISON else len(stack)

def build(base_path, out_path, family):
    f = load(base_path)
    glyph_to_char = {cmap(f)[ord(ch)]: ch for ch in CHARS if ord(ch) in cmap(f)}
    raw = list(glyph_to_char)
    brackets = [g for g in raw if glyph_to_char[g] in OPEN+CLOSE]
    blank = TTGlyphPen(None)
    layers = {}
    for g in brackets:
        adv, lsb = f["hmtx"][g]
        for d in range(1, LIMIT+1):
            name = g + ".nest"+str(d)
            composite(f, name, [(g, 0, 0)], adv)
            layers[name] = [(g, d-1)]
        bar = g+".nestErrorBar"
        rect_glyph(f, bar, max(0, lsb), -240, max(lsb+28, adv-lsb), -205, adv)
        name = g+".nestError"
        composite(f, name, [(g, 0, 0), (bar, 0, 0)], adv)
        # Shared layout helper preserves LSB for neutral one-component twins;
        # explicitly preserve original position for decorated error glyphs.
        f["hmtx"][name] = (adv, min(lsb, max(0, lsb)))
        layers[name] = [(g, 3), (bar, 3)]

    forward, by_state, outputs = {}, defaultdict(list), {}
    def carrier(record):
        if record not in forward:
            name = "nest.f"+str(len(forward))
            forward[record] = add_glyph(f, name, blank.glyph(), 0)
            by_state[record[2]].append(name)
        return forward[record]

    for stack in STATES:
        outputs[stack] = []
        sources = brackets if not stack else raw
        for g in sources:
            after, ev = transition(stack, glyph_to_char[g])
            outputs[stack].append(carrier((g, ev, after)))
    # Reverse-state carriers encode only depth, event and suffix minimum.
    reverse, by_min = {}, defaultdict(list)
    def back(g, ev, d, m):
        key = (g, ev, d, m)
        if key not in reverse:
            name = "nest.r"+str(len(reverse))
            reverse[key] = add_glyph(f, name, blank.glyph(), 0)
            by_min[m].append(name)
        return reverse[key]

    collapsed = []
    initials = []
    for g, ev, stack in forward:
        d = depth(stack)
        collapsed.append(back(g, ev, d, d))
        if (g, ev, d) not in initials:
            initials.append((g, ev, d))
    for g, ev, d in initials:
        for m in range(d):
            back(g, ev, d, m)

    fea = []
    def cls(name, glyphs):
        fea.append(fea_class(name, glyphs))
    cls("raw", raw); cls("brackets", brackets)
    for i, stack in enumerate(STATES[1:], 1):
        cls("state"+str(i), by_state[stack])
        cls("advance"+str(i), outputs[stack])
    cls("start", outputs[()])
    fea.append("lookup Forward useExtension {")
    for i in range(1, len(STATES)):
        fea.append(f"sub @state{i} @raw' by @advance{i};")
    fea.append("sub @brackets' by @start;")
    fea.append("} Forward;")
    cls("forward", list(forward.values())); cls("collapsed", collapsed)
    fea.append("lookup Collapse { sub @forward by @collapsed; } Collapse;")

    # Single reverse lookup executed right to left. Use one identity group
    # per target minimum; a previously processed neighbor carries suffix min.
    for k in range(LIMIT):
        cls("min"+str(k), by_min[k])
        records = [(g, e, d) for g, e, d in initials if d > k]
        cls("above"+str(k), [reverse[g,e,d,d] for g,e,d in records])
        cls("lower"+str(k), [reverse[g,e,d,k] for g,e,d in records])
    fea.append("lookup Backward useExtension {")
    for k in range(LIMIT):
        fea.append(f"rsub @above{k}' @min{k} by @lower{k};")
    fea.append("} Backward;")

    def finish(g, e, d, m):
        if e == "plain": return g
        if e == "error": return g+".nestError"
        if e.startswith("close"): return g+".nest"+e[-1]
        return g+".nest"+e[-1] if m < d else g+".nestError"

    cls("reverse", list(reverse.values()))
    cls("final", [finish(*record) for record in reverse])
    fea.append("lookup Cleanup { sub @reverse by @final; } Cleanup;")
    fea.append("languagesystem DFLT dflt; languagesystem latn dflt;")
    fea.append("feature calt { lookup Forward; lookup Collapse; lookup Backward; lookup Cleanup; } calt;")
    addOpenTypeFeaturesFromString(f, "\n".join(fea), tables={"GSUB"})
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path

SAMPLES = ["x = ([a + (b × c)])", "x = ([a + (b × c)]", "x = ([a + b})]", "x = ((((a))))"]

def proof(font, path):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (1280,720), "#f6f5f2")
    d = ImageDraw.Draw(im)
    base = ROOT / "base/SmartOT-Base.ttf"
    title = ImageFont.truetype(str(base), 68)
    small = ImageFont.truetype(str(base), 25)
    specimen = ImageFont.truetype(str(font), 64)
    d.text((70, 42), "Nested", font=title, fill="#192327")
    d.text((70, 135), "A bracket stack, wholly inside the font.", font=small, fill="#485254")
    labels = ["MATCHING • THREE DEPTHS", "UNCLOSED OUTER OPENER",
              "WRONG CLOSER", "DEPTH LIMIT • OVERFLOW"]
    for i,(sample,label) in enumerate(zip(SAMPLES,labels)):
        x = 70 + (i%2)*620
        y = 235 + (i//2)*220
        d.text((x,y), label, font=small, fill="#485254")
        d.text((x,y+40),sample,font=specimen, fill="#182229",embedded_color=True)
    d.text((70,666),"TEAL 1   /   BLUE 2   /   VIOLET 3   •   RED + UNDERLINE = ERROR",
           font=small,fill="#485254")
    im.save(path)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",default=ROOT/"base/SmartOT-Base.ttf")
    p.add_argument("--out",default=Path(__file__).with_name("SmartOT-Nested.ttf"))
    p.add_argument("--family",default="SmartOT Nested")
    p.add_argument("--proof")
    a=p.parse_args()
    print(build(a.base,a.out,a.family))
    if a.proof: proof(a.out,a.proof)
