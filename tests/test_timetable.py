"""Timetable's exhaustive native endpoint comparisons and glyph geometry."""
from pathlib import Path
import unittest
from fontTools.ttLib import TTFont
from test_equation import Positions
from test_targeted_experiments import Shaper

ROOT=Path(__file__).resolve().parents[1]
FONT=ROOT/"fonts-ttf/SmartOT-Timetable.ttf"
BASE=ROOT/"base/SmartOT-Base.ttf"
RANGES=[(s,e) for s in range(20) for e in range(s+1,21)]
def stamp(slot):return f"{8+slot//2:02d}:{slot%2*30:02d}"
def time(a):return f"{stamp(a[0])}-{stamp(a[1])}"
def expr(a,b):return f"day[{time(a)},{time(b)}]"

class TimetableTests(unittest.TestCase):
    def test_all_endpoint_pairs(self):
        with Shaper(FONT) as f:
            for a in RANGES:
                for b in RANGES:
                    c=a[0]<b[1] and b[0]<a[1]
                    mark="c" if c else "r"
                    text=expr(a,b)
                    self.assertEqual(f.shape(text),["tt.grid",
                        f"tt.{mark}1.{a[0]:02d}.{a[1]:02d}","tt.gap",
                        f"tt.{mark}2.{b[0]:02d}.{b[1]:02d}","tt.end"],text)
    def test_proportional_geometry(self):
        with TTFont(FONT) as f, Positions(FONT) as hb:
            for s,e in RANGES:
                for row,(y0,y1) in enumerate(((385,590),(65,270)),1):
                    name=f"tt.r{row}.{s:02d}.{e:02d}"
                    glyph=f["glyf"][name]
                    self.assertEqual((glyph.xMin,glyph.yMin,glyph.xMax,glyph.yMax),
                                     (410+160*s,y0,410+160*e,y1))
                    self.assertEqual(f["hmtx"][name],(0,glyph.xMin))
            for a,b in [((0,5),(3,6)),((0,5),(5,6)),((0,20),(19,20))]:
                pos=hb.positioned(expr(a,b))
                self.assertEqual([p[1:] for p in pos[:-1]],[(0,0,0)]*4)
                self.assertEqual(pos[-1][1:],(0,0,3830))
    def test_invalid_is_literal_and_calt_off(self):
        good=expr((0,5),(3,6))
        invalid=[good[:-1],good.replace("08:00","07:30"),good.replace("11:00","18:30"),
            good.replace("08:00","10:30"),good.replace("08:00","10:45"),
            good.replace("08:00","8:00"),good.replace("day","Day"),
            good.replace(",",", "),good.replace("-", "–"),
            "x"+good,good+"x","é"+good,good+"_",good.replace("]",",11:00-12:00]"),
            good.replace(",09:30-11:00",""),"08:00-10:30"]
        with Positions(FONT) as f, Positions(BASE) as base:
            for s in invalid:
                self.assertEqual(f.positioned(s),f.positioned(s,calt=False),s)
            self.assertEqual(f.positioned(good,calt=False),base.positioned(good,calt=False))
            self.assertEqual(f.shape(good+"." )[:5],f.shape(good))
            self.assertEqual(f.shape(good+" "+good).count("tt.grid"),2)

if __name__=="__main__":unittest.main()
