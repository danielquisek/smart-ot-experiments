"""Registry sample smoke coverage for every audited category entry."""
from pathlib import Path
import json
import sys
import unittest
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper

class CategoryAudit(unittest.TestCase):
    def test_native_samples_retained_layout(self):
        names={"Games & puzzles","Time & place","Typography & font technology"}
        entries=[e for e in json.loads((ROOT/"experiments.json").read_text()) if e["group"] in names]
        self.assertGreaterEqual(len(entries),42)
        lines=0
        for e in entries:
            asset=ROOT/"fonts-ttf"/f"SmartOT-{e['name']}.ttf"
            with TTFont(asset,lazy=True) as f,Shaper(asset) as s:
                self.assertTrue({"GPOS","GDEF"}.issubset(f.keys()),e["name"])
                sample_effect=False
                for text in e["sample"].splitlines():
                    if not text.strip():continue
                    shaped=s.run(text);raw=s.run(text,False)
                    self.assertTrue(all(g[0]!=".notdef" for g in shaped),(e["name"],text))
                    sample_effect |= shaped != raw
                    lines+=1
                if e["name"]=="VariableCOLR":
                    self.assertIn("fvar",f)
                else:self.assertTrue(sample_effect,e["name"])
        print(f"Native sample smoke: {len(entries)} entries, {lines} sample lines; GPOS/GDEF present.")
if __name__=="__main__":unittest.main()
