"""Regression tests for the shipped Turtle font: HarfBuzz and FreeType.

Run with python -m unittest discover -s tests -p test_turtle.py.
Requires system HarfBuzz, fonttools, and Pillow with RAQM for raster tests.
"""
from collections import deque
import ctypes.util
from pathlib import Path
import random
import sys
import tempfile
import unittest

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
TTF = ROOT / "fonts-ttf" / "SmartOT-Turtle.ttf"
WOFF2 = ROOT / "fonts" / "SmartOT-Turtle.woff2"
BASE = ROOT / "base" / "SmartOT-Base.ttf"
sys.path.insert(0, str(ROOT / "src"))
if ctypes.util.find_library("harfbuzz"):
    from test_layout_assets import Shaper
else:
    Shaper = None


def move(state, command):
    # Independent reference, with heading represented by coordinate vectors.
    x, y, dx, dy = state
    if command == "L":
        return x, y, -dy, dx
    if command == "R":
        return x, y, dy, -dx
    if 0 <= x + dx <= 6 and 0 <= y + dy <= 6:
        return x+dx, y+dy, dx, dy
    return state


START = (3,3,1,0)


def code(state):
    x,y,dx,dy = state
    d = {(1,0):0,(0,1):1,(-1,0):2,(0,-1):3}[dx,dy]
    return f"{x}{y}{d}"


def expected(commands, spaced=False):
    state = START
    names = ["turtle.start"]
    for i, cmd in enumerate(commands):
        if i and spaced:
            names.append("turtle.space")
        names.append(f"turtle.{code(state)}.{cmd}")
        state = move(state, cmd)
    names.append(f"turtle.end.{code(state)}")
    return names


@unittest.skipUnless(Shaper, "native HarfBuzz library not installed")
class TurtleShaping(unittest.TestCase):
    def assert_program(self, font, commands, spaced):
        value = "turtle[" + (" " if spaced else "").join(commands) + "]"
        shaped = font.run(value)
        self.assertEqual([r[0] for r in shaped], expected(commands, spaced), value)
        self.assertEqual([r[2] for r in shaped], [0]*(len(shaped)-1)+[1064], value)
        self.assertTrue(all(r[3:] == (0,0,0) for r in shaped), value)
        self.assertFalse(any(r[0].startswith("turtle.") for r in font.run(value, False)), value)

    def test_every_state_and_transition(self):
        # Shortest command sequence to each state, then exercise all three
        # outgoing transitions, including each blocked boundary.
        paths = {START:""}
        queue = deque([START])
        while queue:
            s = queue.popleft()
            for c in "FLR":
                dest = move(s, c)
                if dest not in paths:
                    paths[dest] = paths[s]+c
                    queue.append(dest)
        self.assertEqual(len(paths), 196)
        with Shaper(TTF) as font:
            for path in paths.values():
                for c in "FLR":
                    for spaced in (False,True):
                        self.assert_program(font, path+c, spaced)

    def test_random_and_long_sequences(self):
        rng = random.Random(1791)
        with Shaper(TTF) as font:
            for n in range(1,25):
                for _ in range(12):
                    self.assert_program(font, [rng.choice("FLR") for _ in range(n)], rng.choice([False,True]))
            self.assert_program(font, "F"*24, False)
            self.assert_program(font, "F"*24, True)
            self.assert_program(font, "LLLLRRRR", False)

    def test_invalid_is_literal_and_runs_reset(self):
        invalid = ("turtle[]","turtle[F","turtle[f]","Turtle[F]","turtle[X]",
                   "turtle[ F]","turtle[F ]","turtle[FL R]","turtle[F  R]",
                   "turtle[F\tR]","turtle[F\nR]","turtle["+24*"F"+"R]",
                   "turtle["+" ".join(25*"F")+"]","prefix_turtle[F]",
                   "xturtle[F]","éturtle[F]","1turtle[F]","turtle[F]x",
                   "turtle[F]2","turtle[F]_","turtle[F]é","F L R")
        with Shaper(TTF) as font, Shaper(BASE) as base:
            for value in invalid:
                self.assertEqual(font.run(value), font.run(value, False), value)
            for value in ("AV To Wa office", "A\u0301\u0308", "i\u0327", "turtle[F F L]"):
                self.assertEqual(font.run(value, False), base.run(value, False), value)
            self.assertEqual(font.run("AV To Wa office"),base.run("AV To Wa office",False))
            names=font.glyphs("(turtle[F], turtle[L])")
            self.assertEqual([g for g in names if g.startswith("turtle.")],expected("F")+expected("L"))

    def test_woff2_matches_ttf(self):
        try:
            with TTFont(WOFF2) as web, TTFont(TTF) as raw:
                self.assertEqual(web.getGlyphOrder(), raw.getGlyphOrder())
                for tag in ("GSUB","GPOS","GDEF"):
                    self.assertEqual(web.reader[tag],raw.reader[tag])
                with tempfile.TemporaryDirectory() as td:
                    decoded = Path(td)/"web.ttf"
                    web.flavor = None
                    web.save(decoded)
                    with Shaper(decoded) as font:
                        self.assert_program(font, "FFLFRF", True)
        except ImportError:
            self.skipTest("WOFF2 Brotli decoder not installed")


class TurtleRaster(unittest.TestCase):
    def test_pillow_uses_overlaid_path(self):
        try:
            from PIL import features, Image, ImageDraw, ImageFont
        except ImportError:
            self.skipTest("Pillow not installed")
        if not features.check("raqm"):
            self.skipTest("Pillow lacks RAQM shaping")
        # At 1000 px/em each design-unit x maps directly to one pixel.
        font = ImageFont.truetype(str(TTF), 1000)
        def raster(value, feature="calt"):
            img=Image.new("L",(1100,1100),255)
            ImageDraw.Draw(img).text((0,1000),value,font=font,fill=0,anchor="ls",
                                     features=[feature])
            return img
        # Between centre and next point along right is a real ink stroke;
        # one point up from centre remains only part of the sparse grid.
        one=raster("turtle[F]")
        self.assertLess(one.getpixel((602,525)),50)
        self.assertGreater(one.getpixel((532,455)),240)
        corner=raster("turtle[FLF]")
        self.assertLess(corner.getpixel((672,455)),50)
        self.assertEqual(raster("turtle[F L F]").tobytes(), corner.tobytes())
        blocked=raster("turtle[FFFFLFF]")
        self.assertLess(blocked.getpixel((994,525)),50)
        self.assertGreater(raster("turtle[FFFLFF]").getpixel((994,525)),240)
        self.assertNotEqual(corner.tobytes(),raster("turtle[FLF]","-calt").tobytes())


if __name__ == "__main__":
    unittest.main()
