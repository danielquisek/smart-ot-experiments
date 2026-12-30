"""One-set tennis score QA against independent integer scorekeeping."""
from collections import deque
from pathlib import Path
import random
import sys
import tempfile
import unittest

from fontTools.ttLib import TTFont
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"),str(ROOT/"experiments/tennis")]
from test_layout_assets import Shaper
from build_tennis import initial,state_graph,display

TTF=ROOT/"fonts-ttf/SmartOT-Tennis.ttf"
WEB=ROOT/"fonts/SmartOT-Tennis.woff2"

def independent_score(log,limit):
    games=[0,0]; points=[0,0]; tb=False; winner=None; extended=False
    for p in log:
        if winner is not None:break
        i="AB".index(p);j=1-i
        points[i]+=1
        if tb:
            if points[i]>=7 and points[i]-points[j]>=2:
                games[i]+=1;winner=i
            if min(points)>=16:extended=True
        elif points[i]>=4 and points[i]-points[j]>=2:
            games[i]+=1;points=[0,0]
            if games[i]>=limit and games[i]-games[j]>=2:
                winner=i
            elif games==[limit,limit]:tb=True
    ga,gb=map(str,games)
    if winner is not None:
        return "SET",ga,gb,"WINS" if winner==0 else "—","WINS" if winner==1 else "—"
    if tb:
        if extended:
            pa,pb=points
            return "TB+",ga,gb,"AD" if pa>pb else "—" if pa<pb else "=","AD" if pb>pa else "—" if pb<pa else "="
        return "TB",ga,gb,*map(str,points)
    if min(points)>=3:
        if points[0]==points[1]:return "DEUCE",ga,gb,"40","40"
        return "PTS",ga,gb,"AD" if points[0]>points[1] else "40","AD" if points[1]>points[0] else "40"
    return "PTS",ga,gb,*("0 15 30 40".split()[p] for p in points)

def cases():
    states,transitions=state_graph()
    paths={initial(6):"",initial(4):""}; queue=deque(paths)
    while queue:
        s=queue.popleft()
        for p in "AB":
            ns=transitions[s,p]
            if ns not in paths:
                paths[ns]=paths[s]+p;queue.append(ns)
    # Every state and both outgoing edges, in both game formats.
    out=[(s[0], log+p) for s,log in paths.items() for p in "AB"]
    rng=random.Random(20261230)
    for _ in range(500):
        out.append((rng.choice((6,4)),"".join(rng.choices("AB",k=rng.randrange(0,200)))))
    for limit in (6,4):
        tie="AAAABBBB"*limit
        out.extend((limit,log) for log in ["","AAABBB"+("AB"*300),
                  "A"*(limit*4)+"BBBB",tie+"AB"*15+"A",tie+"AB"*16,
                  tie+"AB"*50+"AA",tie+"B"*7,tie+"A"*7])
    panels={}
    for s in states:
        score=display(s)
        if score not in panels:panels[score]="tennis.score."+str(len(panels))
    return out,panels

class TennisTests(unittest.TestCase):
    def test_all_states_transitions_random_and_long_logs(self):
        probes,panels=cases()
        with tempfile.TemporaryDirectory() as tmp:
            web=Path(tmp)/"web.ttf"
            with TTFont(WEB) as w:w.flavor=None;w.save(web)
            for path in (TTF,web):
                with Shaper(path) as s:
                    for limit,log in probes:
                        text=("tennis" if limit==6 else "tennis4")+"["+log+"]"
                        expect=independent_score(log,limit)
                        shaped=s.run(text);raw=s.run(text,False)
                        self.assertEqual(len(shaped),len(raw),text)
                        self.assertEqual([r[1] for r in shaped],[r[1] for r in raw],text)
                        self.assertEqual([r[0] for r in shaped[:-1]],[r[0] for r in raw[:-1]],text)
                        self.assertEqual(shaped[-1][0],panels[expect],(text,expect))
                        self.assertGreater(shaped[-1][2],raw[-1][2],text)
                    for text in ("tennis[AB", "tennis[ABxAB]", "tennis[AB AB]",
                                 "tennis[ab]", "tennis[ABBéAB]", "tennis[AB?AB]",
                                 "tennis[AB]x", "xtennis[AB]", "_tennis[AB]",
                                 "tennis[AB]_", "tennis5[AB]", "Tennis[AB]",
                                 "AB]", "[AB]", "[]", "étennis[AB]"):
                        self.assertEqual(s.run(text),s.run(text,False),text)
                    many=s.glyphs("(tennis[AAAA]) tennis4[BBBB].")
                    self.assertIn(panels[("PTS","1","0","0","0")],many)
                    self.assertIn(panels[("PTS","0","1","0","0")],many)
        print(f"Tennis verified {len(probes)} score and transition cases per asset, including all reachable edges, random and long logs.")

    def test_native_layout_and_raster(self):
        with TTFont(TTF) as f:
            self.assertTrue({"GSUB","GPOS","GDEF","COLR","CPAL"}.issubset(f.keys()))
            self.assertEqual(sum(g.startswith("tennis.score.") for g in f.getGlyphOrder()),len(cases()[1]))
        with Shaper(TTF) as s, Shaper(ROOT/"base/SmartOT-Base.ttf") as base:
            for probe in ("AV", "To", "Ta","r.","office","A\u0301\u0308","i\u0327"):
                self.assertEqual([r[1:] for r in s.run(probe,False)],
                                 [r[1:] for r in base.run(probe,False)])
        try:from PIL import features,ImageFont,Image,ImageDraw
        except ImportError:self.skipTest("Pillow unavailable; native shaping verified separately")
        if not features.check_feature("raqm"):self.skipTest("RAQM unavailable")
        ft=ImageFont.truetype(str(TTF),80,layout_engine=ImageFont.Layout.RAQM)
        im=Image.new("RGBA",(1400,150),"white")
        ImageDraw.Draw(im).text((12,12),"tennis[AAAABBBBAB]",font=ft,
                                 fill="black",embedded_color=True)
        colors={c for n,c in im.getcolors(100000) if n>4}
        self.assertIn((0,0x57,0xB8,255),colors)
        self.assertIn((0x0E,0x7A,0x3D,255),colors)

if __name__=="__main__":
    unittest.main()
