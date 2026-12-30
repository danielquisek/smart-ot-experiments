#!/usr/bin/env python3
"""Native HarfBuzz semantic regressions and broad specimen stress tests.

Run after building the tested fonts:
  python src/test_semantics.py
  python src/test_semantics.py --games --numeric --woff2
Requires libharfbuzz, fontTools, Brotli (for --woff2), and segno from the
normal builder requirements (QR table import). These tests check shaped
glyph identities/state codes, not semantic comprehension or browser pixels.
"""
import argparse
from collections import Counter
import importlib.util
from itertools import permutations, product
import json
from pathlib import Path
import random
import re
import sys
from fontTools.ttLib import TTFont
from test_layout_assets import ROOT, Shaper, path_for, semantic_qa

sys.dont_write_bytecode = True


def builder(slug):
    p = ROOT / "experiments" / slug / f"build_{slug}.py"
    spec = importlib.util.spec_from_file_location("semantics_" + slug, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Checks:
    def __init__(self):
        self.fonts = {}
        self.counts = Counter()
        self.failures = []

    def font(self, name):
        if name not in self.fonts:
            self.fonts[name] = Shaper(path_for(ROOT, name))
        return self.fonts[name]

    def count(self, name, condition, detail):
        self.counts[name] += 1
        if not condition:
            self.failures.append((name, detail))

    def marker(self, name, value, pattern, expected=True):
        f = self.font(name)
        gs = f.glyphs(value)
        actual = any(re.search(pattern, g) for g in gs)
        self.count(name, actual == expected, (value, pattern, expected, gs))
        off = f.run(value, False)
        self.count(name, not any(re.search(pattern, r[0]) for r in off),
                   ("calt off", value, pattern, off))

    def exact(self, name, value, wanted):
        gs = self.font(name).glyphs(value)
        self.count(name, gs == wanted, (value, wanted, gs))

    def close(self):
        for f in self.fonts.values():
            f.close()

    def report(self):
        print(f"Semantic checks: {sum(self.counts.values())} assertions across "
              f"{len(self.counts)} font assets; {len(self.failures)} failures.")
        for name, count in sorted(self.counts.items()):
            print(f"  {name}: {count}")
        for failure in self.failures[:40]:
            print("FAIL:", failure)
        if self.failures:
            raise SystemExit(1)


def specimen_stress(checks, woff2):
    entries = json.loads((ROOT / "experiments.json").read_text())
    samples = {e["name"]: e["sample"] for e in entries}
    n_fonts = n_cases = 0
    for p in sorted((ROOT / "fonts-ttf").glob("SmartOT-*.ttf")):
        name = p.stem.removeprefix("SmartOT-")
        f = checks.font(name)
        n_fonts += 1
        with TTFont(p, lazy=True) as tt:
            checks.count(name, {"GPOS", "GDEF"}.issubset(tt.keys()), "layout tables")
            if woff2:
                with TTFont(ROOT / "fonts" / (p.stem + ".woff2"), lazy=True) as web:
                    checks.count(name, web.getGlyphOrder() == tt.getGlyphOrder()
                                 and web.reader["GSUB"] == tt.reader["GSUB"]
                                 and {"GPOS","GDEF"}.issubset(web.keys()),
                                 "TTF/WOFF2 glyph order, GSUB, layout")
        for line in samples[name.removesuffix("-fallback")].splitlines():
            if not line.strip():
                continue
            # Deliberately test word-boundary changes, partial input,
            # appended punctuation/accented text, and repeated long runs.
            # ZWJ can lose unsupported components when deliberately cut.
            cases = [line, "é("+line+")! ", line+"; Ω Ž", line[:max(1,len(line)//2)],
                     (" "+line.strip()+".")*max(2, 256//max(1,len(line)))]
            for value in cases:
                n_cases += 1
                for flag in (False, True):
                    g = f.run(value, flag)
                    checks.count(name, bool(g) and all(0 <= r[1] < len(value.encode()) for r in g),
                                 (value[:80], flag, "valid clusters"))
                    if value == line and flag:
                        checks.count(name, all(r[0] != ".notdef" for r in g),
                                     (value, "published sample .notdef"))
            # Repeated shape of same input should be deterministic.
            checks.count(name, f.run(line) == f.run(line), (line, "stable reshaping"))
    print(f"Specimen stress: {n_fonts} TTFs, {n_cases} input scenarios "
          f"(each calt on/off), plus layout checks.", flush=True)


def table_contracts(c):
    # Compare exact table-entry identity, not merely that any glyph changed.
    for slug,name in (("fracdec","FracDec"),("ratio","Ratio"),("prefix","Prefix"),
                      ("scientific","Scientific"),("tempo","Tempo"),("aspect","Aspect"),
                      ("recipe","Recipe"),("scale-bar","ScaleBar"),("price-per-unit","PricePerUnit")):
        words = sorted(dict.fromkeys(e[0] for e in builder(slug).patterns()), key=len, reverse=True)
        for i,value in enumerate(words):
            c.marker(name, value+" ", rf"\.ann{i}$")
    for slug,name,func,marker in (("colourconv","Colour","entries","cc"),
                                  ("contrast","Contrast","typed_forms","ct")):
        for i,e in enumerate(getattr(builder(slug),func)()):
            c.marker(name,e[0]+" ",rf"\.{marker}{i}$")

    for slug,name,field,marker in (("falsefriends","FalseFriends","WORDS",r"\.flag$"),
          ("cognates","Cognates","WORDS",r"\.green$"),
          ("allergen","Allergen","WORDS",r"\.flag$")):
        m = builder(slug)
        for word in getattr(m,field):
            forms = m.forms(word) if hasattr(m,"forms") else (word,word.capitalize())
            for form in dict.fromkeys(forms):
                c.marker(name," "+form+" ",marker)
        if slug == "falsefriends":
            for value in ("unactually ","actuallys ","éactually ","actuallyé "):
                c.marker(name,value,marker,False)
        elif slug == "cognates":
            c.marker(name,"HOTEL ",marker)
            for value in ("hotels ","xhotel ","éhotel ","hotelé "):
                c.marker(name,value,marker,False)
        else:
            for value in ("milks ","xmilk ","émilk ","milkа "):
                c.marker(name,value,marker,False)
    m=builder("gender")
    for word,kind in m.ARTICLES.items():
        for form in m.forms(word):
            c.marker("Gender"," "+form+" ",rf"\.{kind}$")

    for slug,name in (("verbs","Verbs"),("minimal","Minimal")):
        for word,positions in builder(slug).ENTRIES:
            for form in (word,word.capitalize()):
                # Every expected colored position is checked by cluster,
                # also ruling out surplus colored positions.
                run=c.font(name).run(" "+form+" ")
                byte_offsets=[len((" "+form[:i]).encode()) for i in range(len(form))]
                expected={byte_offsets[i]:colour for i,colour in positions}
                actual={r[1]:r[0].rsplit(".",1)[-1] for r in run
                        if re.search(r"\.(orange|blue|green|purple)$",r[0])}
                c.count(name,actual==expected,(form,expected,actual))
                c.count(name,not any(re.search(r"\.(orange|blue|green|purple)$",r[0])
                                     for r in c.font(name).run(" "+form+" ",False)),form)

    for slug,name,prefix in (("translate","Translate","tr"),("pronounce","Pronounce","pr")):
        for word in builder(slug).DICT:
            key = "".join(ch if ch.isascii() else f"u{ord(ch):04X}" for ch in word)
            marker=rf"\.{prefix}{re.escape(key)}$"
            for value in (" "+word+" ",word.capitalize()+" "):
                c.marker(name,value,marker)
            # Guard true token boundaries with Unicode letters, digits
            # and connectors. For multi-word entries, test only glued
            # outer prefix: internal subwords may independently match.
            c.marker(name,"é"+word.capitalize()+" ",marker,False)
            c.marker(name,"_"+word.capitalize()+" ",marker,False)
            c.marker(name,"’"+word.capitalize()+" ",marker)
    for word,(start,length) in builder("stress").WORDS.items():
        for form,prefix in ((word," "),(word.capitalize(),"")):
            value=prefix+form+" "
            byte_offsets=[len((prefix+form[:i]).encode()) for i in range(start,start+length)]
            actual=[r[1] for r in c.font("Stress").run(value) if r[0].endswith(".blue")]
            c.count("Stress",actual==byte_offsets,(value,byte_offsets,actual))
        for p in ("x","é","_","1"):
            c.marker("Stress",p+word.capitalize()+" ",r"\.blue$",False)
        c.marker("Stress","’"+word.capitalize()+" ",r"\.blue$")
    # Expanded word matchers support either shaping-run boundary.
    for suffix in ("", " "):
        c.marker("Stress","photograph"+suffix,r"\.blue$")
        c.marker("Pronounce","though"+suffix,r"\.pr")
    c.marker("Translate","hello",r"\.tr")

    for value in builder("qr").PAYLOADS:
        marker=r"\.qr"+re.escape(value.split(":")[1])+r"$"
        for p in ("","é ","-","’","("):
            c.marker("QR",p+value+" ",marker)
        for p in ("é","_","x","1"):
            c.marker("QR",p+value+" ",marker,False)
    for y,m in product((2026,2027),range(1,13)):
        value=f"{y}-{m:02}"
        marker=rf"\.cal{y}{m:02}$"
        for p in ("","-","’","é "): c.marker("Calendar",p+value+" ",marker)
        for p in ("é","_","x","1"): c.marker("Calendar",p+value+" ",marker,False)
    for eu,_,_ in builder("shoes").table():
        raw=f"{eu:g}"
        for value in ("EU"+raw,"EU "+raw):
            for p in ("","-","’","é "):c.marker("Shoes",p+value+" ",r"\.sh")
            for p in ("é","_","x","1"):c.marker("Shoes",p+value+" ",r"\.sh",False)
    m=builder("fen")
    for key,board in m.POSITIONS.items():
        marker=rf"\.fen{key}$"
        for value in ("fen:"+key,board):
            for p in ("","-","’","é "):c.marker("FEN",p+value+" ",marker)
            for p in ("é","_","x","1"):c.marker("FEN",p+value+" ",marker,False)
    for value,unit,metric in builder("units").TABLE:
        for sep in (""," "):
            token=value+sep+unit
            for p in ("","(","’","é "):c.marker("Units",p+token+" ",r"\.conv$")
            for p in ("é","_","x"):c.marker("Units",p+token+" ",r"\.conv$",False)
            for p in ("é","_","x","1"):c.marker("Units",token+p+" ",r"\.conv$",False)
    # Borders that should stay literal, not silently select a shorter table row.
    for name,value,marker in (("Tempo","120.5 BPM ",r"\.ann"),("Aspect","1920x10801 ",r"\.ann"),
           ("Shoes","EU 42.6 ",r"\.sh"),("Calendar","2026-01-03 ",r"\.cal"),
           ("Periodic","Fe2O3 ",r"\.per"),("FEN","fen:startx ",r"\.fen"),
           ("QR","qr:displaay",r"\.qr")):
        c.marker(name,value,marker,False)

    for key,phase in builder("moon").phase_dates():
        c.marker("Moon",key+" ",rf"\.moon{key.replace('-','')}$")
    for symbol in builder("periodic").ELEMENTS:
        c.marker("Periodic",symbol+" ",rf"\.per{re.escape(symbol)}$")
    for code in builder("airport-codes").CODES:
        for value in (code,code+" "):
            c.marker("AirportCodes",value,rf"\.ac_{code}$")
        c.marker("AirportCodes","é"+code+" ",r"\.ac_",False)
    m=builder("flag-quiz")
    for country,code,ratio,shapes,aliases in m.FLAGS:
        slug=re.sub(r"[^a-z0-9]","",country.lower())
        for i,value in enumerate(m.forms_of(country,code,aliases)):
            c.marker("FlagQuiz",value+" ",rf"\.flag{slug}{i}$")
    m=builder("worldmap")
    for i,city in enumerate(m.CITIES):
        c.marker("WorldMap",city+" ",rf"\.wm{i}$")
    m=builder("distance")
    for a,b in permutations(m.CITIES,2):
        c.marker("Distance",a+"-"+b+" ",r"\.dist_")
        c.marker("Distance",a.lower()+"-"+b.lower()+" ",r"\.dist_")
    for value,deg in builder("compass").TOKENS.items():
        c.marker("Compass",value+" ",rf"\.cmp{round(deg*2)}x")
    for sentence,gloss in builder("phrasebook").SENTENCES:
        for text in (sentence,sentence[0].upper()+sentence[1:]):
            c.marker("Phrasebook",text+".",r"^pb\.t")
    for country,capital in builder("capital-quiz").PAIRS:
        c.marker("CapitalQuiz",country+" = "+capital+" ",r"\.green$")
        c.marker("CapitalQuiz",country+" = Qzxqzx ",r"\.red$")
    m=builder("chords")
    for suffix,quality in m.SUFFIXES:
        for root in m.ROOTS:
            for acc in ("","#","b"):
                if acc=="#" and root not in m.SHARP_ROOTS: continue
                if acc=="b" and root not in m.FLAT_ROOTS: continue
                c.marker("Chords",root+acc+suffix+" ",rf"\.q{quality}$")
    for unit,idx in builder("dimensions").UNITS:
        c.marker("Dimensions","5 "+unit+" ",rf"\.(n|u){idx}$")
    for var in builder("variables").VARS:
        c.marker("Variables",var+" + 1",r"\.var$")


def targeted_contracts(c):
    # Positive/negative probes across additional design families. Markers
    # refer to visible variant classes, never invisible state twins.
    rows=[
      ("Vowels","ayé ",r"\.blue$",True),("Vowels","yY ",r"\.blue$",False),
      ("Phonics","sheep ",r"\.[ft]\d",True),("Phonics","cat ",r"\.[ft]\d",False),
      ("Capitals","Ahoj. pak!",r"\.flag$",True),("Capitals","hello",r"\.flag$",False),
      ("Tracing","abc ",r"\.trace$",True),("Tracing","123 ",r"\.trace$",False),
      ("WordShape","bag ",r"\.(blue|orange)$",True),("WordShape","ace ",r"\.(blue|orange)$",False),
      ("Rhyme","night ",r"\.rhyme$",True),("Rhyme","nightly ",r"\.rhyme$",False),
      ("Spacing","go. next",r"\.wide$",True),("Spacing","1.2",r"\.wide$",False),
      ("Autogroup","12345",r"\.gap$",True),("Autogroup","1234",r"\.gap$",False),
      ("Autogroup","1234567890123456789012345678901",r"\.gap$",False),
      ("Magnitude","12500",r"\.magB$",True),("Magnitude","42",r"\.mag",False),
      ("SigFigs","0.0042",r"\.s[12]$",True),
      ("Rounder","99.999",r"\.overflow$",True),("Rounder","2.71",r"\.hide",False),
      ("Chart","123",r"^chart\.bar",True),("Chart","abc",r"^chart\.bar",False),
      ("Spark","123",r"^spark\.1\.2$",True),("Spark","1.2",r"^spark\.1\.2$",False),
      ("Area","123",r"^area\.1\.2$",True),("Area","1-2",r"^area\.1\.2$",False),
      ("Temp","-5°C",r"\.t0$",True),("Temp","5",r"\.t\d$",False),
      ("Lint","V Praze",r"\.warn$",True),("Lint","Praha",r"\.warn$",False),
      ("Proof","the the cat",r"\.err$",True),("Proof","the cat",r"\.err$",False),
      ("Mask","abc",r"^mask\.dot",True),
      ("Data","-12,5 %",r"\.neg$",True),("Data","400 Kč",r"\.pos$",True),
      ("Redact","jan.novak@example.cz",r"^barE\.",True),
      ("Legal","five (6) ",r"\.red$",True),("Legal","five (5) ",r"\.green$",True),
      ("LocQA","{name}",r"\.blue",True),("LocQA","name",r"\.blue",False),
      ("IBAN","CZ6508000000192000145399",r"\.b1$",True),("IBAN","cz6508000000192000145399",r"\.b1$",False),
      ("Medical","Glucose 4.8 mmol/l",r"\.in$",True),("Medical","Glucose 8.0 mmol/l",r"\.out$",True),
      ("Chess","Nf3",r"^chess\.knight$",True),("Chess","d5",r"^chess\.",False),
      ("DateTime","25:70",r"\.bad$",True),("DateTime","9:30",r"\.sun$",True),
      ("Typing","asdf",r"\.type$",True),("PWStrength","aaa",r"\.bad$",True),
      ("Syntax","def greet(x):",r"\.kw$",True),("Syntax","define",r"\.kw$",False),
      ("Markdown","**bold**",r"\.bd\d",True),("Markdown","*bold*",r"\.bd\d",False),
      ("Log","ERROR ",r"\.err$",True),("Log","error",r"\.err$",False),
      ("Diff","+new line",r"\.addmark$",True),("Diff","new line",r"\.addmark$",False),
      ("SemVer","v1.4.2",r"\.maj$",True),
      ("Elements","Fe",r"\.elFe",True),("DNA","ATGACG",r"\.start1$",True),
      ("DNA","ACG",r"\.dna$",False),("Morse","sos",r"\.morse$",True),
      ("Braille","abc",r"\.braille$",True),("Braille","123",r"\.braille$",False),
      ("Kern","AV",r"\.kern[LRB]$",True),("Kern","av",r"\.kern[LRB]$",False),
      ("Ligature","office",r"\.lig[LMR]$",True),("Ligature","O F F",r"\.lig[LMR]$",False),
      ("Guides","abc",r"\.guide$",True),
      ("Emphasis","*word*",r"\.w800$",True),("HeadingOptical","# Heading",r"\.head$",True),
      ("QuoteSlant","\"hello\"",r"\.slant$",True),("QuoteSlant","hello",r"\.slant$",False),
      ("WhisperShout","POZOR",r"\.w900$",True),("CodeMono","`abc`",r"\.mono$",True),
      ("CodeMono","abc",r"\.mono$",False),("Urgency","urgent ",r"\.urg$",True),
      ("Volume","yes!!!",r"\.v900$",True),("Era","2026",r"\.y800$",True),
      ("Era","2100",r"\.y800$",False),("PriceWeight","50 Kč",r"\.p300$",True),
      ("PriceWeight","50",r"\.p300$",False),("QuestionDoubt","maybe ?",r"\.doubt$",True),
      ("Formality","therefore ",r"\.formal$",True),("ReadingLevel","cat",r"\.light$",True),
      ("TemperatureWeight","-5°C",r"\.tfreeze$",True),
      ("Spreadsheet","A1=5 B1=3 SUM(A1:B1) ",r"\.sheetSUM53$",True),
      ("Spreadsheet","A1=50 B1=3 SUM(A1:B1) ",r"\.sheet",False),
      ("Sudoku"," 112233445 ",r"\.dup",True),("Sudoku"," 123456789 ",r"\.dup",False),
      ("Wordle","CRANE/SLATE ",r"\.green$",True),("Wordle","XCRANE/SLATE ",r"\.green$",False),
      ("CSVChart","Jan,10 ",r"\.csv10$",True),("CSVChart","Jan, 10 ",r"\.csv10s$",True),("CSVChart","Jan, 10",r"\.csv10s$",False),
      ("SelfSpecimen","ligature ",r"\.ssk",True),("SelfSpecimen","xligature ",r"\.ssk",False),
      ("Life","...###.... ",r"\.life",True),("Life","...###... ",r"\.life",False),
      ("Brainfuck","++++. ",r"\.bf",True),("Haiku","mist on the river,",r"\.t5$",True),
      ("Stego","the forest sleeps?",r"\.reveal$",True),
      ("Gravity","aaaaaaaaaa",r"\.g7$",True),("Wave","calm!",r"\.w",True),
      ("Erosion","time time",r"\.e2p",True),("Erosion","times ",r"\.e\d+p",False),
      ("Maze","maze ",r"\.maze",True),("Maze","mazes ",r"\.maze",False),
      ("Sort","4321 ",r"\.sort4321$",True),("Sort","4322 ",r"\.sort",False),
      ("Melt","aaaaaaaaaa",r"\.m7$",True),("Freeze","aaaaaaaaaa",r"\.f7$",True),
      ("Burn","Fire catches dry timber, flames climb",r"\.b5",True),
      ("Sprout","spring ",r"\.spr",True),("Sprout","spring2 ",r"\.spr",False),
      ("Wind","a breeze, then gusts bend the trees",r"\.w7$",True),
      ("Echo","Hello",r"\.echo$",True),("Echo","2026",r"\.echo$",False),
      ("Buoyancy","abc",r"\.buoy$",True),("Bounce","Boing",r"\.b1$",True),
      ("Highlighter","==this==",r"\.hlY\d",True),
      ("Entities","anna@mail.com",r"\.entMail$",True),("Icons","jane@mail.com",r"^icon\.mail$",True),
      ("Gradients","chrome ",r"\.gradC$",True),("Gradients","chromes ",r"\.gradC$",False),
      ("Anatomy","a ",r"\.anatomy$",True),("Anatomy","age ",r"\.anatomy$",False),
      ("FeatureExplorer","liga office",r"\.fxtagliga$",True),
      ("AxisDemo","wght=100 Thin",r"\.w100$",True),("AxisDemo","wght=750 Thin",r"\.w100$",False),
      ("ZWJ","👨‍🔧",r"^zwj\.mechanic$",True),
      ("AnimatedSVG","wave ",r"\.wave\d$",True),("AnimatedSVG","waves ",r"\.wave\d$",False),
      ("AnimatedSVG-fallback","wave ",r"\.wave\d$",True),
      ("Quine","quine ",r"\.quine",True),("Quine","quinex ",r"\.quine",False),
      ("Rarity","serendipity ",r"\.rare3",True),("LanguageID","Bonjour, merci beaucoup.",r"\.lidFR",True),
      ("Mastermind","3RGBY",r"^mmS3_RGBY$",True),
      ("Battleship","3b5c5d5d4e4",r"^bsVerdictWin3$",True),
      ("LightsOut","3c3a1e5",r"^loVerdict$",True),
      ("Minesweeper","3c3a1e5",r"^msVerdict3$",True),
      ("Hangman","9etaoin",r"^hmBs9",True),
    ]
    for row in rows:c.marker(*row)
    # Verify a bounded style span exactly, including overflow and closing markers.
    value="=="+("a"*40)+"=="
    gs=c.font("Highlighter").glyphs(value)
    c.count("Highlighter",sum(bool(re.search(r"\.hlY\d+",g)) for g in gs)==32,(value,gs))

    rng=random.Random(44)
    for v in range(101):
        c.exact("DataPlot",f"ring[{v}]",["plot.start.ring",f"plot.ring{v:03}","plot.end"])
        c.exact("DataPlot",f"bars[{v}]",["plot.start.bar",f"plot.bar{v:03}","plot.end"])
    for _ in range(500):
        vals=[rng.randrange(101) for _ in range(rng.randint(1,12))]
        src=",".join(map(str,vals))
        bar=["plot.start.bar"]
        line=["plot.start.line"]
        quant=[min(100,((v+2)//5)*5) for v in vals]
        for i,v in enumerate(vals):
            if i:bar.append("plot.separator");line.append("plot.separator")
            bar.append(f"plot.bar{v:03}")
            line.append(f"plot.seg{quant[i]:03}_{quant[i+1]:03}" if i+1<len(vals)
                        else f"plot.point{quant[i]:03}")
        c.exact("DataPlot","bars["+src+"]",bar+["plot.end"])
        c.exact("DataPlot","line["+src+"]",line+["plot.end"])
    for value in ("bars[01]","bars[101]","bars[-1]","bars[1,]","bars[1","bars[1.2]",
                  "bars[1, 2]","ring[1,2]","xbars[1]","ébars[1]","bars["+",".join(["1"]*13)+"]"):
        c.marker("DataPlot",value,r"^plot\.",False)

    m=builder("hash-identicon")
    for _ in range(512):
        value="".join(rng.choice(m.CHARSET) for _ in range(rng.randint(1,32)))
        c.marker("HashIdenticon",value+" ",rf"\.fin{m.hash_token(value)}$")


def layout_contracts(c):
    # feaLib emits tuple-valued MultipleSubst mappings in memory and
    # list-valued mappings after reopening the font. Both must expose the
    # same neutral output glyphs to layout restoration.
    from types import SimpleNamespace as NS
    from smartot_layout import _substitution_outputs
    for sequence in (("t.conv", "equal.small"), ["t.conv", "equal.small"]):
        st = NS(mapping={"t": sequence})
        table = NS(LookupList=NS(Lookup=[NS(SubTable=[st])]))
        c.count("Units", _substitution_outputs({"GSUB": NS(table=table)}) ==
                {"t.conv", "equal.small"}, ("MultipleSubst outputs", sequence))
    with TTFont(path_for(ROOT, "Units")) as font:
        c.count("Units", font["hmtx"]["t.conv"] == font["hmtx"]["t"],
                "neutral alias same metrics")
        classes = font["GDEF"].table.GlyphClassDef.classDefs
        c.count("Units", classes.get("t.conv") == classes["t"],
                "neutral alias same GDEF class")
    f = c.font("Units")
    on = f.run("6 ft")
    off = f.run("6 ft", False)
    c.count("Units", on[:3] == off[:3] and on[3][0] == "t.conv" and
            on[3][1:] == off[3][1:], ("conversion preserves typed token layout", on, off))


def game_contracts(c):
    rng=random.Random(23)
    m=builder("tic-tac-toe")
    seqs=["".join(map(str,s)) for n in range(1,5) for s in permutations(range(1,10),n)]
    seqs+=["".join(rng.choice("0123456789") for _ in range(rng.randint(1,9))) for _ in range(3000)]
    for value in seqs:
        board,status,flagged=m.simulate(value)
        gs=c.font("TicTacToe").glyphs(value+" ")
        expected="tttB"+str(m.board_code(board))+"_"+str(status)
        c.count("TicTacToe",any(g.endswith(expected) for g in gs)
                and sum(g.endswith(".tttFlag") for g in gs)==len(flagged),(value,expected,flagged,gs))
    m=builder("snake")
    for value in ["".join(rng.choice("wasd") for _ in range(rng.randint(1,18))) for _ in range(4000)]+["ddwwaass","dddd","a","d","ddssaa"]:
        expected=[]
        for ch,st in zip(value,m.simulate(value)):
            if st[0]=="alive":s=ch+".snk"+m.body_code(st[1])
            elif st[0]=="dead":s=ch+".snkD"+m.body_code(st[1])+"_"+str(st[2][0]+1)+"_"+str(st[2][1]+1)
            else:s=ch+".snkFlag"
            expected.append(s)
        c.exact("Snake",value,expected)
    m=builder("connect-four")
    for value in ["".join(rng.choice("1234567") for _ in range(rng.randint(1,7))) for _ in range(2500)]:
        gs=c.font("ConnectFour").glyphs(value); expected=[]
        for ch,(kind,board) in zip(value,m.simulate([int(x)-1 for x in value])):
            if kind=="flag":
                expected.append("flag");continue
            p1=sum(1<<j for j,v in enumerate(board) if v==1)
            p2=sum(1<<j for j,v in enumerate(board) if v==2)
            expected.append(f"c4B{p1}_{p2}"+("" if kind in ("alive","full") else "_"+kind))
        c.count("ConnectFour",len(gs)==len(expected) and all(
            ("flag" in a.lower()) if b=="flag" else a==b for a,b in zip(gs,expected)),(value,expected,gs))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games",action="store_true")
    parser.add_argument("--numeric",action="store_true")
    parser.add_argument("--woff2",action="store_true")
    args=parser.parse_args()
    checks=Checks()
    try:
        specimen_stress(checks,args.woff2)
        table_contracts(checks)
        targeted_contracts(checks)
        layout_contracts(checks)
        if args.games:game_contracts(checks)
        checks.report()
    finally:
        checks.close()
    if args.numeric:semantic_qa(ROOT,set())


if __name__=="__main__":
    main()
