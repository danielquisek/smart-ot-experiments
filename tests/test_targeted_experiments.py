"""Regression checks against published font assets using native HarfBuzz.

Run: python -m unittest discover -s tests -p 'test_targeted_experiments.py'
Requires fonttools and a system HarfBuzz shared library (libharfbuzz).
No browser/network access needed. If HarfBuzz is missing these tests skip.
"""
import ctypes as C
import ctypes.util
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
import importlib.util
from pathlib import Path
import random
import tempfile
import unittest

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "fonts-ttf"
DIGITS = dict(zip(("zero","one","two","three","four","five","six","seven","eight","nine"), "0123456789"))
COLOURS = {"green", "yellow", "grey", "amber", "red"}


class _Info(C.Structure):
    _fields_ = [(name,C.c_uint32) for name in ("codepoint","mask","cluster","var1","var2")]


class _Feature(C.Structure):
    _fields_ = [(name,C.c_uint32) for name in ("tag","value","start","end")]


class Shaper:
    """Tiny ctypes binding to the system shaper; use real font glyph IDs."""
    def __init__(self, path):
        library = ctypes.util.find_library("harfbuzz")
        if not library:
            raise unittest.SkipTest("native HarfBuzz library not installed")
        self.lib = C.CDLL(library)
        def bind(name, args, result):
            fn=getattr(self.lib,name)
            fn.argtypes=args
            fn.restype=result
            setattr(self,name,fn)
        ptr=C.c_void_p
        bind("hb_blob_create_from_file",[C.c_char_p],ptr)
        bind("hb_face_create",[ptr,C.c_uint],ptr)
        bind("hb_font_create",[ptr],ptr)
        bind("hb_ot_font_set_funcs",[ptr],None)
        bind("hb_buffer_create",[],ptr)
        bind("hb_buffer_add_utf8",[ptr,C.c_char_p,C.c_int,C.c_uint,C.c_int],None)
        bind("hb_buffer_guess_segment_properties",[ptr],None)
        bind("hb_shape",[ptr,ptr,ptr,C.c_uint],None)
        bind("hb_buffer_get_glyph_infos",[ptr,C.POINTER(C.c_uint)],C.POINTER(_Info))
        for thing in ("blob","face","font","buffer"):
            bind("hb_"+thing+"_destroy",[ptr],None)
        self.blob=self.hb_blob_create_from_file(str(path).encode())
        self.face=self.hb_face_create(self.blob,0)
        self.font=self.hb_font_create(self.face)
        self.hb_ot_font_set_funcs(self.font)
        with TTFont(path) as tt:self.glyphs=tt.getGlyphOrder()

    def __enter__(self):return self

    def __exit__(self,*_):
        self.hb_font_destroy(self.font)
        self.hb_face_destroy(self.face)
        self.hb_blob_destroy(self.blob)

    def shape(self,text,calt=True):
        data=text.encode()
        buf=self.hb_buffer_create()
        try:
            self.hb_buffer_add_utf8(buf,data,len(data),0,len(data))
            self.hb_buffer_guess_segment_properties(buf)
            feature=_Feature(int.from_bytes(b"calt","big"),int(calt),0,0xffffffff)
            self.hb_shape(self.font,buf,C.byref(feature),1)
            count=C.c_uint()
            infos=self.hb_buffer_get_glyph_infos(buf,C.byref(count))
            return [self.glyphs[infos[i].codepoint] for i in range(count.value)]
        finally:
            self.hb_buffer_destroy(buf)


def module(slug):
    path=ROOT/"experiments"/slug/f"build_{slug}.py"
    spec=importlib.util.spec_from_file_location("build_"+slug,str(path))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def visible_rounder(glyphs):
    text=""
    for glyph in glyphs:
        if ".hide" in glyph:continue
        if glyph=="zero.overflow":text+="10";continue
        name=glyph.split(".")[0]
        text+=DIGITS.get(name,{"hyphen":"-","minus":"-","plus":"+","period":".","comma":","}.get(name,"?"))
    return text


def score(guess,answer):
    # Independent reference, respecting duplicate letters.
    result=["grey"]*5
    remainder=Counter(answer)
    for i,(g,a) in enumerate(zip(guess,answer)):
        if g==a:result[i]="green";remainder[g]-=1
    for i,g in enumerate(guess):
        if result[i]!="green" and remainder[g]:
            result[i]="yellow";remainder[g]-=1
    return result


class TargetedFontRegressions(unittest.TestCase):
    def test_rounder_carries(self):
        cases={
            "9.996":"10.00","99.999":"100.00","-9,996":"-10,00",
            "+99.999":"+100.00","1299.9999":"1300.00","0.995":"1.00",
            "1.995":"2.00","3.14159":"3.14","2.71828":"2.72","1.005":"1.01",
            "9"*60+".99999":"1"+"0"*60+".00",
            "1.99"+"9"*80:"2.00",
        }
        with Shaper(FONT_DIR/"SmartOT-Rounder.ttf") as font:
            for source,expected in cases.items():
                with self.subTest(source=source):
                    self.assertEqual(visible_rounder(font.shape(source)),expected)
                    self.assertEqual(visible_rounder(font.shape(source,False)),source)
            for source in (".995","-.995","1.23","0","123"):
                self.assertEqual(font.shape(source),font.shape(source,False))

    def test_rounder_random_integers_and_precision(self):
        rng=random.Random(24680)
        with Shaper(FONT_DIR/"SmartOT-Rounder.ttf") as font, localcontext() as ctx:
            ctx.prec=200
            for _ in range(1200):
                integer=str(rng.randrange(10**rng.randint(1,24)))
                frac="".join(str(rng.randrange(10)) for _ in range(rng.randint(3,60)))
                sign=rng.choice(("","-"))
                source=sign+integer+"."+frac
                expected=format(Decimal(source).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP),"f")
                self.assertEqual(visible_rounder(font.shape(source)),expected,source)

    def assert_expiry_calendar(self, path, reference):
        """Every valid date and all supported spelling variants."""
        end=reference+timedelta(days=30)
        with Shaper(path) as font:
            d=date(2025,1,1)
            while d<date(2029,1,1):
                expected="red" if d<reference else "amber" if d<=end else "green"
                for source in {d.isoformat(),f"{d.day}.{d.month}.{d.year}",d.strftime("%d.%m.%Y")}:
                    self.assertTrue(all(g.endswith("."+expected) for g in font.shape(source)),(reference,source,font.shape(source)))
                d+=timedelta(days=1)
            invalid=("2027-02-29","31.2.2027","2026-04-31","2024-02-29",
                     "2029-01-01","2027-1-5","30. 12. 2026","2026-12-30T10:00",
                     "do30.12.2026","2026-12-30-01","2026-12-30.01",
                     "30.12.2026.1","30.12.2026-1")
            for source in invalid:self.assertEqual(font.shape(source),font.shape(source,False),source)
            for source in ("2026-12-30.","2026-12-30,","(2026-12-30)","2026-12-30- "):
                self.assertTrue(any(g.rsplit(".",1)[-1] in COLOURS for g in font.shape(source)),source)

    def test_expiry_published_font(self):
        self.assert_expiry_calendar(FONT_DIR/"SmartOT-Expiry.ttf",date(2026,12,30))

    def test_expiry_rebuild_moved_reference(self):
        builder=module("expiry")
        ref=date(2028,2,20) # crosses leap day and a month boundary
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"MovedReference.ttf"
            builder.build_expiry(ROOT/"base"/"SmartOT-Base.ttf",out,"Moved Reference",reference=ref)
            self.assert_expiry_calendar(out,ref)

    def test_wordle_exact_pairs_and_boundaries(self):
        builder=module("wordle")
        with Shaper(FONT_DIR/"SmartOT-Wordle.ttf") as font:
            for g,a in builder.PAIRS:
                for guess,answer in ((g,a),(g.lower(),a.lower())):
                    for bound in (" ",".",")"):
                        text=f"{guess}/{answer}{bound}"
                        glyphs=font.shape(text)
                        self.assertEqual([x.rsplit(".",1)[-1] for x in glyphs[:5]],score(guess,answer),text)
                    for prefix in ("X","1","É","_","foo/"):
                        text=f"{prefix}{guess}/{answer} "
                        self.assertEqual(font.shape(text),font.shape(text,False),text)
                    for suffix in ("X ","1 ","/MORE "):
                        text=f"{guess}/{answer}{suffix}"
                        self.assertEqual(font.shape(text),font.shape(text,False),text)
            self.assertTrue(any(g.endswith(".green") for g in font.shape("(CRANE/SLATE)")))

    def test_expiry_reference_outside_range(self):
        builder=module("expiry")
        for reference,expected in ((date(2024,1,1),2),(date(2030,1,1),0),(date.max,0)):
            buckets=builder.cases_for(reference)
            self.assertTrue(all(c==expected for c,year,months,lo,hi in buckets))
            self.assertEqual(sum(len(months)*(hi-lo+1) for c,year,months,lo,hi in buckets),1461)

    def test_math_documented_division_scope(self):
        with Shaper(FONT_DIR/"SmartOT-Math.ttf") as font:
            inside=font.shape("144 / 12 = 12")
            self.assertTrue(all(g.endswith(".green") for g in inside[-2:]),inside)
            for outside in ("13 / 1 = 13","13 / 13 = 1","0 / 13 = 0"):
                glyphs=font.shape(outside)
                self.assertTrue(glyphs[-1].endswith(".red"),(outside,glyphs))

    def test_assets_retain_positioning(self):
        for name in ("Rounder","Expiry","Wordle"):
            with TTFont(FONT_DIR/f"SmartOT-{name}.ttf") as font:
                self.assertIn("GPOS",font)
                self.assertIn("GDEF",font)


if __name__=="__main__":unittest.main()
