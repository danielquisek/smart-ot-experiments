"""Native shaping regression coverage for expanded numeric and scientific forms."""
from pathlib import Path
from fractions import Fraction
import random
import unittest
from fontTools.ttLib import TTFont
from test_targeted_experiments import Shaper
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
def font(name):return ROOT/"fonts-ttf"/f"SmartOT-{name}.ttf"
def builder(slug):
    p=ROOT/"experiments"/slug/f"build_{slug}.py"
    spec=importlib.util.spec_from_file_location(slug,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def annotation(tt,sh,text):
    names=sh.shape(text)
    name=next((n for n in names if ".ann" in n),None)
    if name is None:return None
    reverse={g:chr(c) for c,g in tt.getBestCmap().items()}
    return "".join(reverse[c.glyphName.split(".")[0]] for c in tt["glyf"][name].components[1:])

class NumericExpansions(unittest.TestCase):
    def test_autogroup_all_lengths(self):
        with Shaper(font("Autogroup")) as f, TTFont(font("Autogroup")) as tt:
            for n in range(1,41):
                s=("1234567890"*4)[:n];g=f.shape(s)
                gaps=[i for i,x in enumerate(g) if x.endswith(".gap")]
                self.assertEqual(gaps,[i for i in range(1,n) if (n-i)%3==0] if 5<=n<=30 else [])
                self.assertFalse(any(".gap" in x for x in f.shape("1."+s)))
                self.assertFalse(any(".gap" in x for x in f.shape(s,False)))
            for d,g in tt.getBestCmap().items():
                if chr(d) in "0123456789":
                    self.assertEqual(tt["hmtx"][g+".gap"][0],tt["hmtx"][g][0]+160)
                    self.assertEqual(tt["hmtx"][g+".gap"][1],tt["hmtx"][g][1]+160)
    def test_fraction_truthful_all_pairs_and_reverse(self):
        with Shaper(font("FracDec")) as f,TTFont(font("FracDec")) as tt:
            for d in range(2,33):
                for n in range(1,d):
                    text=f"{n}/{d} ";ans=annotation(tt,f,text)
                    self.assertIsNotNone(ans,text)
                    fraction=Fraction(n,d);den=fraction.denominator
                    while den%2==0:den//=2
                    while den%5==0:den//=5
                    if den==1:
                        self.assertEqual(Fraction(ans),fraction,text)
                        for sep in (".",","):
                            reverse=annotation(tt,f,ans.replace(".",sep)+" ")
                            self.assertEqual(Fraction(reverse),fraction)
                    else:
                        self.assertEqual(ans,f"0.{(n*1000000//d):06d}…",text)
            for x in ["0.50000 ","0,50000 "]: self.assertEqual(annotation(tt,f,x),"1/2")
            for x in ["1/33 ","0.333333 ","1/2.5 ","1/2:5 ","abc1/2 ","1/2_"]:self.assertIsNone(annotation(tt,f,x),x)
            self.assertTrue(any(".neg" in x for x in f.shape("-1/7 ")))
    def test_luhn_formats(self):
        mod=builder("checksum");rng=random.Random(920)
        with Shaper(font("Checksum")) as f:
            for length in range(13,20):
                for _ in range(20):
                    prefix="".join(str(rng.randrange(10)) for _ in range(length-1))
                    last=next(str(d) for d in range(10) if mod.luhn_ok(prefix+str(d)))
                    valid=prefix+last;invalid=prefix+str((int(last)+1)%10)
                    for raw,suffix in ((valid,".green"),(invalid,".red")):
                        self.assertTrue(f.shape(raw)[-1].endswith(suffix))
                        for grouping in mod.GROUPINGS[length]:
                            for sep in (" ","\u00a0","\u202f","-","\u2011"):
                                i=0;chunks=[]
                                for size in grouping:chunks.append(raw[i:i+size]);i+=size
                                text=sep.join(chunks);self.assertTrue(f.shape(text)[-1].endswith(suffix),text)
            for s in ["a4242424242424242","4242424242424242é","ω4242424242424242","4242424242424242_","4242--4242-4242-4242","42424242424242424242"]:
                self.assertFalse(any(x.endswith((".green",".red")) for x in f.shape(s)),s)
    def test_elements_all_118_and_periodic_positions(self):
        el=builder("elements");pe=builder("periodic")
        self.assertEqual(len(el.ELEMENTS),118)
        self.assertEqual(set(el.ELEMENTS),set(pe.ELEMENTS))
        self.assertEqual({e[0] for e in el.ELEMENTS.values()},set(range(1,119)))
        with Shaper(font("Elements")) as f, Shaper(font("Periodic")) as g:
            self.assertEqual(len({(v[2],v[3]) for v in pe.ELEMENTS.values()}),118)
            for symbol in el.ELEMENTS:
                self.assertTrue(f.shape(symbol)[0].endswith(".el"+symbol),symbol)
                self.assertTrue(g.shape(symbol+" ")[0].endswith(".per"+symbol),symbol)
            for text in ["La2O3","Og2","XeF2"]:
                self.assertTrue(any(n.endswith(".elNum") for n in f.shape(text)),text)
            self.assertFalse(any(".per" in n for n in g.shape("Fe2O3 ")))
    def test_csvchart_all_values_geometry(self):
        with Shaper(font("CSVChart")) as f, TTFont(font("CSVChart")) as tt:
            for v in range(101):
                for gap,suffix in (("",""),(" ","s")):
                    s=f"Jan,{gap}{v} "
                    self.assertIn(f"comma.csv{v}{suffix}",f.shape(s),s)
                    g=tt["glyf"][f"bar.col.csv{v}{suffix}"]
                    self.assertEqual(g.yMax-g.yMin,max(26,round(v/100*620)),s)
            for x in ["Jan,101 ","Jan, 101 ","Jan,2.5 ","Jan, 2.5 "]:
                self.assertFalse(any(".csv" in n for n in f.shape(x)),x)
    def test_paper_all_names(self):
        mod=builder("paper")
        with Shaper(font("Paper")) as f,TTFont(font("Paper")) as tt:
            for key,(w,h) in mod.SIZES.items():
                for text in (key,key.lower()):
                    self.assertEqual(annotation(tt,f,text+" "),f"{w}×{h} mm",text)
            for text in ("A11 ","C11 ","fooA4 ","A4x "):self.assertIsNone(annotation(tt,f,text),text)

    def test_expanded_annotation_tables(self):
        for slug,name in (("tempo","Tempo"),("pace","Pace"),("aspect","Aspect")):
            mod=builder(slug)
            with Shaper(font(name)) as f,TTFont(font(name)) as tt:
                for raw,expected,*_ in mod.patterns():
                    self.assertEqual(annotation(tt,f,raw+" "),expected,(slug,raw))
                invalid={"Tempo":["19 BPM ","301 BPM ","120.5 BPM "],
                         "Pace":["1:55/km ","15:05/km ","221 BPM "],
                         "Aspect":["1234x777 ","1920x10801 ","1920 x1080 "]}[name]
                for raw in invalid:self.assertIsNone(annotation(tt,f,raw),(slug,raw))

if __name__=="__main__":unittest.main()
