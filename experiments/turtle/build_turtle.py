#!/usr/bin/env python3
"""A bounded turtle interpreter made of OpenType contextual substitutions.

A closed expression, turtle[FFLFRF] or turtle[F F L F R F], activates
196 position/heading states on a 7×7 lattice. Commands have zero advance,
and their path segments are overlaid at the origin. The final glyph
draws the heading marker and advances by one board. No runtime program.
"""
import argparse
import math
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import add_glyph, cmap, glyph_for, load, rename

N = 7
MAX_COMMANDS = 24
START = (3, 3, 0)
DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))
PITCH = 140
X0, Y0 = 112, 55
ADVANCE = 1064
STROKE = 25
STATES = [(x, y, d) for x in range(N) for y in range(N) for d in range(4)]
COMMANDS = "FLR"


def next_state(state, cmd):
    x, y, d = state
    if cmd == "L":
        return (x, y, (d + 1) % 4)
    if cmd == "R":
        return (x, y, (d - 1) % 4)
    dx, dy = DIRECTIONS[d]
    if 0 <= x + dx < N and 0 <= y + dy < N:
        return (x + dx, y + dy, d)
    return state


def step_name(state, cmd):
    return "turtle.%d%d%d.%s" % (*state, cmd)


def end_name(state):
    return "turtle.end.%d%d%d" % state


def pos(x, y):
    return (X0 + PITCH * x, Y0 + PITCH * y)


def polygon(pen, points):
    pts = [(round(x), round(y)) for x, y in points]
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def circle(pen, x, y, r):
    polygon(pen, [(x + r * math.cos(2 * math.pi * i / 24),
                   y + r * math.sin(2 * math.pi * i / 24)) for i in range(24)])


def segment(pen, a, b, t):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * t / 2, dx / length * t / 2
    polygon(pen, [(a[0]+nx,a[1]+ny), (a[0]-nx,a[1]-ny),
                  (b[0]-nx,b[1]-ny), (b[0]+nx,b[1]+ny)])


def grid(pen):
    for x in range(N):
        for y in range(N):
            circle(pen, *pos(x,y), 7)
    circle(pen, *pos(*START[:2]), 28)


def render_step(pen, state, cmd):
    dest = next_state(state, cmd)
    if cmd != "F":
        return
    a = pos(*state[:2])
    if dest != state:
        b = pos(*dest[:2])
        segment(pen, a, b, STROKE)
        circle(pen, *a, STROKE / 2)
        circle(pen, *b, STROKE / 2)
    else:
        # A cross in the board's margin at the attempted outbound edge.
        # It is separate from the node so a later valid move is still visible.
        dx, dy = DIRECTIONS[state[2]]
        cx, cy = a[0] + dx * 42, a[1] + dy * 42
        segment(pen, (cx-15,cy-15), (cx+15,cy+15), 14)
        segment(pen, (cx-15,cy+15), (cx+15,cy-15), 14)


def endpoint(pen, state):
    x, y = pos(*state[:2])
    dx, dy = DIRECTIONS[state[2]]
    nx, ny = -dy, dx
    # Heading marker has its tip beyond the final node.
    polygon(pen, [(x+dx*49,y+dy*49),
                  (x-dx*12+nx*34,y-dy*12+ny*34),
                  (x-dx*12-nx*34,y-dy*12-ny*34)])


def build_turtle(base_path, out_path, family):
    f = load(base_path)
    assert f["head"].unitsPerEm == 1000
    glyf = f["glyf"]

    def add(name, adv, draw):
        pen = TTGlyphPen(None)
        draw(pen)
        glyph = pen.glyph()
        glyph.recalcBounds(glyf)
        add_glyph(f, name, glyph, adv, getattr(glyph, "xMin", 0))

    add("turtle.start", 0, grid)
    add("turtle.space", 0, lambda pen: None)
    states = {s: [] for s in STATES}
    states[START].append("turtle.start")
    steps = []
    for s in STATES:
        for cmd in COMMANDS:
            name = step_name(s, cmd)
            add(name, 0, lambda pen, s=s, cmd=cmd: render_step(pen, s, cmd))
            states[next_state(s,cmd)].append(name)
            steps.append(name)
        add(end_name(s), ADVANCE, lambda pen,s=s: endpoint(pen,s))

    def klass(name, glyphs):
        return f"@{name} = [{' '.join(dict.fromkeys(glyphs))}];\n"

    def state_class(s):
        return "turtleState%d%d%d" % s

    def out_class(s):
        return "turtleOut%d%d%d" % s

    prefix = [glyph_for(f,c) for c in "turtle["]
    rb, space = (glyph_for(f,c) for c in "] ")
    word = [g for cp,g in sorted(cmap(f).items())
            if unicodedata.category(chr(cp))[0] in "LMN" or chr(cp) == "_"]
    fea = klass("turtleWord", word)
    fea += klass("turtleCmd", [glyph_for(f,c) for c in COMMANDS])
    fea += klass("turtleStep", steps)
    fea += klass("turtleAllState", steps + ["turtle.start"])
    for s in STATES:
        fea += klass(state_class(s), states[s])
        fea += klass(out_class(s), [step_name(s,c) for c in COMMANDS])
    fea += f"lookup TurtlePrefix {{ sub {' '.join(prefix)} by turtle.start; }} TurtlePrefix;\n"
    fea += "lookup TurtleActivate {\n"
    marked = " ".join(x+"'" for x in prefix)
    fea += f" ignore sub @turtleWord {marked};\n"
    tails = []
    for n in range(1, MAX_COMMANDS+1):
        tails.append(" ".join(["@turtleCmd"]*n))
        if n>1:
            tails.append((" "+space+" ").join(["@turtleCmd"]*n))
    for tail in tails:
        fea += f" ignore sub {marked} {tail} {rb} @turtleWord;\n"
    seq = " ".join([prefix[0]+"' lookup TurtlePrefix"] + [x+"'" for x in prefix[1:]])
    for tail in tails:
        fea += f" sub {seq} {tail} {rb};\n"
    fea += "} TurtleActivate;\n"
    fea += "lookup TurtleSteps useExtension {\n"
    for s in STATES:
        for sep in ("", " "+space):
            fea += f" sub @{state_class(s)}{sep} @turtleCmd' by @{out_class(s)};\n"
    fea += "} TurtleSteps;\n"
    fea += "lookup TurtleFinish useExtension {\n"
    for s in STATES:
        fea += f" sub @{state_class(s)} {rb}' by {end_name(s)};\n"
    fea += f" sub @turtleAllState {space}' @turtleStep by turtle.space;\n"
    fea += "} TurtleFinish;\n"
    fea += "feature calt { lookup TurtleActivate; lookup TurtleSteps; lookup TurtleFinish; } calt;\n"
    addOpenTypeFeaturesFromString(f, fea, tables={"GSUB"})
    rename(f, family)
    f.save(out_path)
    return out_path


def make_proof(font_path, out_path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1280,720), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 42)
    labels = ImageFont.truetype(font_path, 22)
    caption = ImageFont.truetype(font_path, 19)
    chart = ImageFont.truetype(font_path, 250)
    draw.text((64,45), "SmartOT Turtle", font=title, fill="#161616")
    draw.text((65,103), "A finite-state drawing machine inside a typeface.", font=labels, fill="#5b5b5b")
    draw.line((64,155,1216,155), fill="#d7d7d7")
    samples = [
        ("turtle[F F L F R F]", "01   Step and turn"),
        ("turtle[FFLFFLFFLFF]", "02   Return to the origin"),
        ("turtle[FFRFFLFLFF]", "03   Draw a stepped path"),
        ("turtle[FFFFLFF]", "04   Blocked at the edge"),
    ]
    for i, (text,label) in enumerate(samples):
        x = 64 + i*296
        draw.text((x,191), label, font=labels, fill="#222222")
        draw.text((x,252), text, font=chart, fill="#191919")
        draw.text((x,538), text, font=caption, fill="#666666", features=["-calt"])
    draw.line((64,600,1216,600), fill="#d7d7d7")
    draw.text((64,625), "F  Forward one point     L  Left 90°     R  Right 90°", font=labels, fill="#252525")
    draw.text((64,662), "7 × 7 grid · 1–24 commands · begin at the centre, facing right", font=caption, fill="#666666")
    img.save(out_path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build SmartOT Turtle")
    ap.add_argument("--base", default=str(HERE.parent.parent/"base"/"SmartOT-Base.ttf"))
    ap.add_argument("--out", default=str(HERE/"SmartOT-Turtle.ttf"))
    ap.add_argument("--family", default="SmartOT Turtle")
    ap.add_argument("--proof", action="store_true")
    args = ap.parse_args()
    print(build_turtle(args.base,args.out,args.family))
    if args.proof:
        make_proof(args.out,HERE/"proof.png")
