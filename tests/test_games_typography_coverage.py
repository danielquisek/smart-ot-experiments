"""Audit expanded maze seeds and actual Inter kerning visualization."""
from pathlib import Path
import importlib.util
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
class GamesTypographyCoverage(unittest.TestCase):
    def test_maze_seeds(self):
        m=builder("maze");self.assertEqual(len(m.SEEDS),121)
        with tempfile.TemporaryDirectory() as tmp:
            web=Path(tmp)/"maze.ttf"
            with TTFont(ROOT/"fonts/SmartOT-Maze.woff2") as f:f.flavor=None;f.save(web)
            for path in (ROOT/"fonts-ttf/SmartOT-Maze.ttf",web):
                with Shaper(path) as s:
                    for seed in m.SEEDS:
                        passages,a,b,steps=m.generate(seed)
                        self.assertEqual(len(passages),80,seed)
                        self.assertGreaterEqual(steps,20,seed)
                        self.assertTrue(any(".maze" in g for g in s.glyphs(seed+" ")),seed)
                    for text in ("maze:00","maze:100","maze:07","xmaze:7","maze:7x","_maze:7",
                                 "21","7:30","7.30","1,000","maze:7.5"):
                        self.assertFalse(any(".maze" in g for g in s.glyphs(text)),text)
        for n in range(1,21):self.assertEqual(m.generate(str(n)),m.generate(f"maze:{n}"))
    def test_kern_real_pairs_and_preserved_positions(self):
        m=builder("kern")
        with TTFont(ROOT/"base/SmartOT-Base.ttf") as base:
            pairs=m.source_pairs(base)
            chars={g:chr(cp) for cp,g in base.getBestCmap().items()}
        self.assertEqual(len(pairs),3775)
        with tempfile.TemporaryDirectory() as tmp:
            web=Path(tmp)/"kern.ttf"
            with TTFont(ROOT/"fonts/SmartOT-Kern.woff2") as f:f.flavor=None;f.save(web)
            for path in (ROOT/"fonts-ttf/SmartOT-Kern.ttf",web):
                with Shaper(path) as s:
                    for a,b in pairs:
                        text=chars[a]+chars[b]
                        shaped=s.run(text);raw=s.run(text,False)
                        self.assertEqual([x[0] for x in shaped],[a+".kernL",b+".kernR"],text)
                        self.assertEqual([x[1:] for x in shaped],[x[1:] for x in raw],text)
                    for text in ("AVAVA","WAVE","TeToTa"):
                        raw=s.run(text,False);shaped=s.run(text)
                        self.assertEqual([x[1:] for x in shaped],[x[1:] for x in raw],text)
        print(f"Verified all {len(pairs)} real/classic kern pairs and {121} maze forms on both assets.")
if __name__=="__main__":unittest.main()
