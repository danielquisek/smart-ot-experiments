"""Regression coverage for authored multilingual/dictionary expansions.

Actual native HarfBuzz, with source-table coverage rather than counting only
entries in Python. Includes whole-token guards, case forms, and raw fallback.
"""
from pathlib import Path
import importlib.util
import sys
import unittest
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper

def module(slug):
    p=ROOT/"experiments"/slug/f"build_{slug}.py"
    spec=importlib.util.spec_from_file_location("test_"+slug,p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def font(name):return Shaper(ROOT/"fonts-ttf"/f"SmartOT-{name}.ttf")
def names(s,t,calt=True):return [g[0] for g in s.run(t,calt)]
def forms(w):return tuple(dict.fromkeys((w,w.capitalize(),w.upper())))

class LanguageExpansionTests(unittest.TestCase):
    def test_dictionary_colours(self):
        for slug,name,suffix in [
                ("cognates","Cognates",".green"),("falsefriends","FalseFriends",".flag")]:
            with font(name) as s:
                for word in module(slug).WORDS:
                    for case in forms(word):
                        glyphs=names(s,case)
                        self.assertTrue(all(g.endswith(suffix) for g in glyphs),(slug,case,glyphs))
                    for invalid in ("é"+word,word+"_"):
                        self.assertFalse(any(g.endswith(suffix) for g in names(s,invalid)),(slug,invalid))
        m=module("gender")
        with font("Gender") as s:
            for word,gender in m.ARTICLES.items():
                for case in forms(word):
                    self.assertTrue(all(g.endswith("."+gender) for g in names(s,case)),case)
            self.assertFalse(any(g.endswith((".masc",".fem",".neut")) for g in names(s,"tátočka")))

    def test_targeted_verb_vowel_and_stress_colours(self):
        for slug,name in (("verbs","Verbs"),("minimal","Minimal"),("stress","Stress")):
            m=module(slug)
            entries=m.ENTRIES if slug!="stress" else [(w,[(i,"blue") for i in range(st,st+sz)]) for w,(st,sz) in m.WORDS.items()]
            with font(name) as s:
                for word,targets in entries:
                    want=dict(targets)
                    for case in forms(word):
                        glyphs=names(s,case)
                        actual={i:g.rsplit(".",1)[-1] for i,g in enumerate(glyphs) if g.endswith((".orange",".blue",".green",".purple"))}
                        self.assertEqual(actual,want,(slug,case,glyphs))
                    for invalid in ("é"+word,word+"_"):
                        self.assertFalse(any(g.endswith((".orange",".blue",".green",".purple")) for g in names(s,invalid)),(slug,invalid))

    def test_annotation_dictionary_forms(self):
        for slug,name,signature in (("translate","Translate",".tr"),("pronounce","Pronounce",".pr")):
            with font(name) as s:
                for word in module(slug).DICT:
                    for case in forms(word):
                        glyphs=names(s,case)
                        self.assertIn(signature,glyphs[0],(slug,case,glyphs))
                        self.assertEqual(len([g for g in glyphs if signature in g]),1,(slug,case))
                    for invalid in ("é"+word,word+"_"):
                        self.assertFalse(any(signature in g for g in names(s,invalid)),(slug,invalid))
        m=module("homophones")
        with font("Homophones") as s:
            for idx,(_,words) in enumerate(m.SETS):
                for word,_ in words:
                    for case in m.forms(word):
                        glyphs=names(s,case+" ")
                        self.assertIn(".hpnote",glyphs[0],case)
                        self.assertTrue(all(g.endswith(f".hp{idx}") for g in glyphs[1:-1]),(case,glyphs))

    def test_haiku_and_phrasebook(self):
        with font("Haiku") as s:
            for word in module("haiku").WORDS:
                for case in (word,word.capitalize()):
                    self.assertIn(".annS",names(s,case)[0],case)
            self.assertEqual(names(s,"the bark and the bee.")[-1],"period.t5")
            self.assertFalse(any(".ann" in g for g in names(s,"xyzzy ")))
        with font("Phrasebook") as s:
            for sentence,_ in module("phrasebook").SENTENCES:
                glyphs=names(s,sentence+".")
                self.assertEqual(sum(g.startswith("pb.t") for g in glyphs),
                                 len(sentence.split()),sentence)

    def test_script_and_spelling_coverage(self):
        with font("Vowels") as s:
            for text in ("āăǎȧǟắềữ","αήω","аеёия"):
                self.assertTrue(all(g.endswith(".blue") for g in names(s,text)),text)
            self.assertFalse(any(g.endswith(".blue") for g in names(s,"βγйўб")))
        with font("Pinyin") as s:
            for i,letters in enumerate(module("pinyin").TONES):
                suffix=f".tone{i+1}" if i<4 else ".neutral"
                for ch in letters:
                    self.assertTrue(names(s,ch)[0].endswith(suffix),ch)
        with font("Phonics") as s:
            for team in module("phonics").BASE_TEAMS:
                glyphs=names(s,team+" ")
                self.assertRegex(glyphs[0],r"\.f[123]$")
                self.assertRegex(glyphs[1],r"\.t[123]$")
        with font("Rhyme") as s:
            for ending in module("rhyme").ENDINGS:
                glyphs=names(s,"x"+ending)
                self.assertTrue(all(g.endswith(".rhyme") for g in glyphs[-len(ending):]),ending)
        with font("Cases") as s:
            for text,prep,ending in (("kvůli dětem ",".blue",".blue"),
                                      ("z domu ",".orange",".orange"),
                                      ("PODLE PLÁNŮ ",".orange",".orange")):
                glyphs=names(s,text)
                self.assertTrue(glyphs[0].endswith(prep),text)
                self.assertTrue(glyphs[-2].endswith(ending),text)
            self.assertFalse(names(s,"éz domu ")[1].endswith(".orange"))

    def test_proofing_number_words(self):
        with font("Legal") as s:
            for word,n in module("legal").NUMBERS:
                for case in forms(word):
                    for value,suffix in ((n,".green"),((n+1)%11,".red")):
                        glyphs=names(s,f"{case} ({value})")
                        self.assertTrue(all(g.endswith(suffix) for g in glyphs),(case,value,glyphs))
        with font("Proof") as s:
            for w in module("proof").WORDS:
                glyphs=names(s,w+" "+w+" ")
                # At least the second word must be flagged; the two words
                # are literal duplicates, not repeated substrings.
                self.assertTrue(all(g.endswith(".err") for g in glyphs[-len(w)-1:-1]),(w,glyphs))

    def test_code_and_markup(self):
        with font("Syntax") as s:
            for w in module("syntax").KEYWORDS:
                self.assertTrue(all(g.endswith(".kw") for g in names(s,w+" ")[:-1]),w)
            self.assertFalse(any(g.endswith(".kw") for g in names(s,"éawait ")))
            self.assertTrue(any("scaron.str" in g for g in names(s,'const x = "naše";')))
        with font("Log") as s:
            for w,kind in module("log").LEVELS:
                self.assertTrue(all(g.endswith("."+kind) for g in names(s,w+" ")[:-1]),w)
            self.assertFalse(any(g.endswith(".err") for g in names(s,"éCRITICAL ")))
        for name,text,needle in (
            ("Markdown","**Zażółć** ","cacute.bd"),
            ("Diff","+Zażółć ","cacute.add"),
            ("Highlighter","==Zażółć gęślą jaźń== ","cacute.hl"),
            ("CodeMono","`ąęłńŚŹŻć` ","cacute.mono")):
            with font(name) as s:
                self.assertTrue(any(needle in g for g in names(s,text)),(name,text,names(s,text)))

    def test_tables_and_raw_text_fallback(self):
        entries={
          "Cognates":"TYPOGRAPHY","FalseFriends":"GIFT","Gender":"táto","Minimal":"stála",
          "Stress":"communication","Verbs":"called","Translate":"keyboard","Pronounce":"cliché",
          "Homophones":"weather whether ","Haiku":"the bark and the bee.","Phrasebook":"we have a reservation.",
          "Vowels":"āήя","Pinyin":"ń ế","Phonics":"dź","Rhyme":"rain","Cases":"z domu ",
          "Proof":"że że ","Legal":"pięć (5)","Syntax":"async ","Log":"TRACE ",
          "Markdown":"**Zażółć**","Diff":"+Zażółć ","Highlighter":"==Zażółć==","CodeMono":"`ć`"}
        for name,text in entries.items():
            fpath=ROOT/"fonts-ttf"/f"SmartOT-{name}.ttf"
            with TTFont(fpath) as tt:
                self.assertIn("GPOS",tt,name);self.assertIn("GDEF",tt,name)
            with font(name) as s, Shaper(ROOT/"base/SmartOT-Base.ttf") as base:
                self.assertEqual(names(s,text,False),names(base,text,False),name)

if __name__=="__main__":unittest.main()
