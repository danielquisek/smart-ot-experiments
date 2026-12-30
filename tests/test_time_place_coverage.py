"""Exhaustive newly supported time/place tokens in TTF and WOFF2."""
from pathlib import Path
import importlib.util
import re
import sys
import tempfile
import unittest
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper

def builder(slug):
    spec=importlib.util.spec_from_file_location(slug,ROOT/"experiments"/slug/f"build_{slug}.py")
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

class TimePlaceCoverage(unittest.TestCase):
    def test_expanded_tokens_and_invalids(self):
        calendar=[(f"{y}-{m:02d} ",rf"\.cal{y}{m:02d}$") for y in range(2020,2036) for m in range(1,13)]
        moon=[(d+" ",rf"\.moon{d.replace('-','')}$") for d,p in builder("moon").phase_dates()]
        compass=[(t,rf"\.cmp{round(d*2)}x") for t,d in builder("compass").TOKENS.items()]
        timeline=[(f"{y} ",rf"\.tl{str(y)[0]}_{y}$") for y in range(1900,2051)]
        airports=[(c,rf"\.ac_{c}$") for c in builder("airport-codes").CODES]
        self.assertEqual(len(calendar),192);self.assertEqual(len(moon),792)
        self.assertEqual(len(compass),486);self.assertEqual(len(timeline),151)
        self.assertEqual(len(airports),1154)
        checks={
         "Calendar":(calendar,("2019-12 ","2036-01 ","2028-13 ","2028-02-01 ","é2028-02 ","_2028-02 ")),
         "Moon":(moon,("2026-01-25 ","2026-01-11 ","2026-01-26-01 ","é2026-01-26 ","_2026-01-26 ")),
         "Compass":(compass,("360°","073.5°","7.0°","_73°","73°_", "x73°")),
         "Timeline":(timeline,("1899 ","2051 ","1969.5 ","x1969 ","_1969 ")),
         "AirportCodes":(airports,("BRQX","éBRQ","BRQ_","_BRQ","brq","0BRQ"))}
        with tempfile.TemporaryDirectory() as tmp:
            total=0
            for name,(positive,negative) in checks.items():
                web=Path(tmp)/f"{name}.ttf"
                with TTFont(ROOT/"fonts"/f"SmartOT-{name}.woff2") as f:f.flavor=None;f.save(web)
                for path in (ROOT/"fonts-ttf"/f"SmartOT-{name}.ttf",web):
                    with Shaper(path) as s:
                        for value,pattern in positive:
                            self.assertTrue(any(re.search(pattern,g) for g in s.glyphs(value)),(name,value,pattern))
                            total+=1
                        marker={"Calendar":r"\.cal","Moon":r"\.moon","Compass":r"\.cmp","Timeline":r"\.tl","AirportCodes":r"\.ac_"}[name]
                        for text in negative:
                            self.assertFalse(any(re.search(marker,g) for g in s.glyphs(text)),(name,text))
                        if name=="AirportCodes":
                            self.assertTrue(any(g.endswith(".ac_PRG") for g in s.glyphs("PRG-LHR")))
                            self.assertTrue(any(g.endswith(".ac_LHR") for g in s.glyphs("PRG-LHR")))
        print(f"Verified {total} expanded time/place tokens across both assets.")

if __name__=="__main__":unittest.main()
