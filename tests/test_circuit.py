"""Circuit tests against native HarfBuzz and actual FreeType COLR rendering."""
from itertools import product
from pathlib import Path
import random
import sys
import tempfile
import unittest
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper
FONT=ROOT/"fonts-ttf/SmartOT-Circuit.ttf"
WOFF=ROOT/"fonts/SmartOT-Circuit.woff2"
BASE=ROOT/"base/SmartOT-Base.ttf"

# Independent truth table for inputs 00, 01, 10, 11 (NOT: 0,1).
TRUTH={"AND":"0001","OR":"0111","XOR":"0110","NAND":"1110",
       "NOR":"1000","XNOR":"1001","NOT":"10"}

def result(gate,a,b=None):
    return int(TRUTH[gate][a if b is None else 2*a+b])

def raw_call(g,a,b=None):
    return g+"("+str(a)+("" if b is None else ","+str(b))+")"

def raw_stage(g,b=None):
    return ">"+g+"("+("" if b is None else str(b))+")"

def name(kind,g,a,b=None):
    return f"circuit.{kind}.{g}.{a}{'' if b is None else b}.out{result(g,a,b)}"

def names(s,text,calt=True):
    return [g[0] for g in s.run(text,calt)]

CASES=[(g,a,b) for g in TRUTH for a in (0,1)
       for b in ((None,) if g=="NOT" else (0,1))]
STAGES=[(g,b) for g in TRUTH for b in ((None,) if g=="NOT" else (0,1))]

class CircuitTests(unittest.TestCase):
    def test_all_truth_tables(self):
        with Shaper(FONT) as s, Shaper(BASE) as base:
            for g,a,b in CASES:
                raw=raw_call(g,a,b)
                self.assertEqual(names(s,raw),[name("call",g,a,b)],raw)
                self.assertEqual(s.run(raw,False),base.run(raw,False),raw)

    def test_every_transition_and_fuzz_chains(self):
        with Shaper(FONT) as s:
            # Every state transition, for every starting gate/operand case.
            cases=[(g,a,b,[(sg,sb)]) for g,a,b in CASES for sg,sb in STAGES]
            rng=random.Random(3017)
            cases.extend((*rng.choice(CASES),rng.choices(STAGES,k=rng.randint(1,36)))
                         for _ in range(500))
            for g,a,b,stages in cases:
                raw=raw_call(g,a,b)
                expected=[name("call",g,a,b)]
                y=result(g,a,b)
                cluster=[0]
                for gate,explicit in stages:
                    cluster.append(len(raw))
                    raw+=raw_stage(gate,explicit)
                    expected.append(name("stage",gate,y,explicit))
                    y=result(gate,y,explicit)
                shaped=s.run(raw)
                self.assertEqual([x[0] for x in shaped],expected,raw)
                self.assertEqual([x[1] for x in shaped],cluster,raw)
                self.assertEqual(len(s.run(raw,False)),len(raw),raw)

    def test_malformed_and_ordinary(self):
        malformed=["AND(1,","AND(1,0","AND(10,0)","AND(1,2)","AND(1,0,1)",
                   "AND (1,0)","AND( 1,0)","AND(1, 0)","AND(1 0)","AND[1,0]",
                   "and(1,0)","xAND(1,0)","AND(1,0)X","AND(1,0)_",
                   "AND(1,0)(","NOT(1,0)","NAND(1,2)","XOR()",
                   "NOT()","OR(1)",">AND(1,1)",">NOT()>OR(1)",
                   "AND(1,0)>OR(1,1)", "AND(1,0)>NOT(1)",
                   "AND(1,0)>XOR(2)", "AND(1,0)>or(1)",
                   "AND(1,0)>OR(1)z", "AND(1,0) >OR(1)"]
        with Shaper(FONT) as s, Shaper(BASE) as base:
            for raw in malformed:
                if raw.startswith("AND(1,0)>") or raw.startswith("AND(1,0) "):
                    tail=raw[len("AND(1,0)"):]
                    self.assertEqual(names(s,raw),
                        ["circuit.call.AND.10.out0"]+names(s,tail,False),raw)
                else:self.assertEqual(s.run(raw),s.run(raw,False),raw)
            for raw in ["AVATAR To", "Vítejte", "La typographie", "ordinary words","x = 0"]:
                self.assertEqual(s.run(raw),base.run(raw),raw)
            self.assertEqual(names(s,"AND(1,0), OR(0,1)"),
                ["circuit.call.AND.10.out0","comma","space","circuit.call.OR.01.out1"])
        with TTFont(FONT) as f:
            self.assertIn("GPOS",f);self.assertIn("GDEF",f)

    def test_woff2_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"circuit.ttf"
            try:f=TTFont(WOFF)
            except ImportError:self.skipTest("WOFF2 requires Brotli")
            with f:
                f.flavor=None;f.save(out)
            with Shaper(out) as s:
                self.assertEqual(names(s,"AND(1,0)>NOT()>OR(1)"),
                    ["circuit.call.AND.10.out0","circuit.stage.NOT.0.out1","circuit.stage.OR.11.out1"])

    def test_actual_wire_colours_and_layers(self):
        try:from PIL import Image,ImageDraw,ImageFont,features
        except ImportError:self.skipTest("Pillow unavailable")
        if not features.check_feature("raqm"):self.skipTest("Pillow lacks RAQM shaping")
        font=ImageFont.truetype(str(FONT),100)
        low,high=(135,136,136),(8,132,112)
        colours={low,high}
        def render(text,colour=True,enabled=True):
            image=Image.new("RGB",(800,170),"white")
            ImageDraw.Draw(image).text((20,0),text,font=font,fill="black",
                         features=["calt" if enabled else "-calt"],embedded_color=colour)
            return image
        # The output wire/label lives in the rightmost third of each gate,
        # not overlapping the shape or the input signals.
        for g,a,b in CASES:
            raw=raw_call(g,a,b)
            image=render(raw)
            output_pixels=set(image.crop((143,0,195,170)).getdata())
            self.assertEqual(output_pixels & colours,{high if result(g,a,b) else low},raw)
            fallback=render(raw,False)
            self.assertIn((0,0,0),set(fallback.crop((143,0,195,170)).getdata()),raw)
        self.assertEqual(set(render("AND(1,0)",enabled=False).getdata())&colours,set())
        chain=render("AND(1,0)>NOT()>OR(1)")
        # Three successive output-pin locations, including stage shifts.
        for x,wanted in [(143,low),(332,high),(521,high)]:
            region=set(chain.crop((x,0,x+52,170)).getdata())
            self.assertIn(wanted,region)

if __name__=="__main__":unittest.main()
