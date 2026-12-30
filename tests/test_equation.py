"""Equation's GSUB grammar and real GPOS geometry via native HarfBuzz."""
import ctypes as C
from pathlib import Path
import unittest

from fontTools.ttLib import TTFont
from test_targeted_experiments import Shaper, _Feature, _Info

ROOT=Path(__file__).resolve().parents[1]
FONT=ROOT/"fonts-ttf"/"SmartOT-Equation.ttf"
BASE=ROOT/"base"/"SmartOT-Base.ttf"


class _Position(C.Structure):
    _fields_=[(name,C.c_int32) for name in ("x_advance","y_advance","x_offset","y_offset","var")]


class Positions(Shaper):
    def positioned(self,text,calt=True,mark=True):
        get=self.lib.hb_buffer_get_glyph_positions
        get.argtypes=[C.c_void_p,C.POINTER(C.c_uint)]
        get.restype=C.POINTER(_Position)
        data=text.encode();buf=self.hb_buffer_create()
        try:
            self.hb_buffer_add_utf8(buf,data,len(data),0,len(data))
            self.hb_buffer_guess_segment_properties(buf)
            features=(_Feature*2)(_Feature(int.from_bytes(b"calt","big"),int(calt),0,0xffffffff),
                                   _Feature(int.from_bytes(b"mark","big"),int(mark),0,0xffffffff))
            self.hb_shape(self.font,buf,features,2)
            count=C.c_uint()
            infos=self.hb_buffer_get_glyph_infos(buf,C.byref(count))
            positions=get(buf,None);x=0;out=[]
            for i in range(count.value):
                p=positions[i]
                out.append((self.glyphs[infos[i].codepoint],x+p.x_offset,p.y_offset,p.x_advance))
                x+=p.x_advance
            return out
        finally:self.hb_buffer_destroy(buf)


class EquationTests(unittest.TestCase):
    def test_fraction_anchor_geometry(self):
        # Exhaust every supported pair of row lengths (including unequal
        # row centering) via the actual GPOS feature, not just glyph names.
        with Positions(FONT) as font:
            for n in range(1,9):
                for d in range(1,9):
                    numerator="a+b-CD12"[:n];denominator="x-y+34ZQ"[:d]
                    expression=f"frac({numerator},{denominator})"
                    p=font.positioned(expression)
                    width=max(n,d)*480+140
                    self.assertEqual(p[0],(f"eq.frac.start.{n}.{d}",0,0,width),expression)
                    nu=[g for g in p if ".num" in g[0]]
                    de=[g for g in p if ".den" in g[0]]
                    self.assertEqual((len(nu),len(de)),(n,d),expression)
                    for i,g in enumerate(nu):
                        self.assertTrue(g[0].startswith(f"eq.frac.num{i+1}."))
                        self.assertEqual(g[1:],(70+(max(n,d)-n)*240+i*480,555,0),expression)
                    for i,g in enumerate(de):
                        self.assertTrue(g[0].startswith(f"eq.frac.den{i+1}."))
                        self.assertEqual(g[1:],(70+(max(n,d)-d)*240+i*480,-130,0),expression)
                    self.assertEqual(sum(g[3] for g in p),width,expression)
                    self.assertFalse(any(g.startswith("eq.") for g in font.shape(expression,False)))
            # Disabling mark removes the special layout, proving the rows
            # depend on native mark anchors rather than pre-drawn offsets.
            unpositioned=font.positioned("frac(x,a+b)",mark=False)
            self.assertTrue(all(g[2]==0 for g in unpositioned),unpositioned)

    def test_radical_width_and_scripts(self):
        with Positions(FONT) as font, TTFont(FONT) as tt:
            for text,n,s in (("sqrt(x)",1,0),("sqrt(x+y)",3,0),
                             ("sqrt(x^2+y^2)",3,2),("sqrt(a_1+b^n)",3,2),
                             ("sqrt(a+b-c+d)",7,0),("sqrt(12345678)",8,0)):
                pos=font.positioned(text)
                self.assertEqual(pos[0][0],f"eq.root.start.{n}.{s}",text)
                self.assertEqual(pos[-1][0],"eq.root.end",text)
                self.assertEqual(sum(g[3] for g in pos),450+n*600+s*330+50,text)
                self.assertEqual(sum(g[0].startswith("eq.root.body.") for g in pos),n)
                self.assertEqual(sum(g[0].startswith(("eq.root.sup.","eq.root.sub.")) for g in pos),s)
                starter=tt["glyf"][pos[0][0]]
                self.assertGreaterEqual(starter.xMax,sum(g[3] for g in pos)-20)
                self.assertFalse(any(g.startswith("eq.") for g in font.shape(text,False)))

    def test_inline_scripts(self):
        with Positions(FONT) as font, TTFont(FONT) as tt:
            for expr,script in (("x^2","eq.inline.sup.two"),("a_1","eq.inline.sub.one"),
                                ("x^n","eq.inline.sup.n"),("A_j","eq.inline.sub.j"),("10^2","eq.inline.sup.two")):
                glyphs=font.shape(expr)
                self.assertIn(script,glyphs,expr)
                self.assertFalse(any(g.startswith("eq.") for g in font.shape(expr,False)))
                bounds=tt["glyf"][script]
                if ".sup." in script:self.assertGreater(bounds.yMin,300)
                else:self.assertLess(bounds.yMin,0)

    def test_literal_invalid_forms(self):
        sources=(
            "x^12","x^2_1","a_12","^2","x^{2}",
            "sqrt(x^2+y^2","sqrt(x^12)","sqrt()","sqrt(x y)","sqrt(123456789)",
            "mysqrt(x)","mysqrt(x^2)","sqrt(frac(a,b))","sqrt(sqrt(x^2))",
            "frac(a+b,c+d","frac(a+b,)","frac(,c+d)","frac(a,b,c)",
            "frac(a^2,b)","frac(a b,c+d)","frac(123456789,x)",
            "frac(sqrt(x),a+b)","foo_frac(a,b)","frac(a,foo^12)"
        )
        with Positions(FONT) as font:
            for text in sources:
                self.assertEqual(font.shape(text),font.shape(text,False),text)
            # Multiple independent formulas in a line must still work.
            glyphs=font.shape("sqrt(x)+frac(a,b) + x^2")
            self.assertIn("eq.root.start.1.0",glyphs)
            self.assertIn("eq.frac.start.1.1",glyphs)
            self.assertIn("eq.inline.sup.two",glyphs)

    def test_base_kerning_and_mark_layout_preserved(self):
        with TTFont(BASE) as base,TTFont(FONT) as f:
            self.assertEqual(len(f["GPOS"].table.LookupList.Lookup),len(base["GPOS"].table.LookupList.Lookup)+1)
            a=base["GDEF"].table.GlyphClassDef.classDefs
            b=f["GDEF"].table.GlyphClassDef.classDefs
            self.assertTrue(all(b[k]==v for k,v in a.items()))
            self.assertEqual(b["eq.frac.num1.a"],3)
            self.assertEqual(b["eq.frac.start.1.1"],1)
        with Positions(BASE) as base, Positions(FONT) as f:
            for text in ("AV","To","Ta","r."):
                self.assertEqual(base.positioned(text),f.positioned(text),text)


if __name__=="__main__":unittest.main()
