#!/usr/bin/env python3
"""Verify expanded original-Inter style twins and native Latin shaping."""
import sys
import ast
import unicodedata as ud
from pathlib import Path
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper
from smartot_repertoire import cased_letters, practical_latin

FONTDIR=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"fonts-ttf"
CASES={
    "Emphasis":(lambda ch:"*"+ch+"*", ".w800"),
    "HeadingOptical":(lambda ch:"# "+ch, ".head"),
    "QuoteSlant":(lambda ch:"„"+ch+"“", ".slant"),
    "Volume":(lambda ch:ch+"!", ".v600"),
    "WhisperShout":(lambda ch:ch*3, None),
}

def main():
    count=0
    with TTFont(ROOT/"base/SmartOT-Base.ttf") as base:
        all_letters=cased_letters(base,scripts=("LATIN",))
        print("Actual mapped Latin letter repertoire:",len(all_letters))
        for name,(make_input,suffix) in CASES.items():
            letters=practical_latin(base) if name=="Volume" else all_letters
            if name=="QuoteSlant":
                # Quote matching has a stricter native contextual-table
                # budget: test its declared European repertoire exactly.
                syntax=ast.parse((ROOT/"experiments/quote-slant/build_quote-slant.py").read_text())
                values={target.id:ast.literal_eval(node.value) for node in syntax.body
                        if isinstance(node,ast.Assign) for target in node.targets
                        if isinstance(target,ast.Name) and target.id in ("LOWER","UPPER")}
                letters="".join(dict.fromkeys(values["LOWER"]+values["UPPER"]))
            path=FONTDIR/f"SmartOT-{name}.ttf"
            with TTFont(path) as font,Shaper(path) as shaper:
                cmap=font.getBestCmap();glyphs=set(font.getGlyphOrder())
                for ch in letters:
                    g=cmap[ord(ch)];source=make_input(ch)
                    style=suffix
                    if name=="WhisperShout":
                        style=".w300" if ud.category(ch)=="Ll" else ".w900"
                    variant=g+style
                    assert variant in glyphs,(name,ch,variant)
                    actual=shaper.glyphs(source)
                    raw=[a[0] for a in shaper.run(source,False)]
                    if g in raw:
                        assert variant in actual,(name,ch,source,actual)
                        count+=1
                for text in (["Zażółć","İstanbul","ősz","șară"] if name=="QuoteSlant" else ["Zażółć","İstanbul","Tiếng Việt","SÜß"]):
                    source=make_input(text)
                    raw=shaper.run(source,False)
                    visual=shaper.run(source)
                    assert any(a[0]!=b[0] for a,b in zip(raw,visual)),(name,text)
                assert len(font.getGlyphOrder()) < 65535
                if name=="QuoteSlant":
                    for opening,closing in (('"','"'),('„','“'),('„','”'),('“','”'),('«','»'),('‚','‘')):
                        for length in range(1,33):
                            text=opening+"A"*length+closing
                            actual=shaper.glyphs(text)
                            assert actual.count("A.slant")==length,(text,actual)
                        for text in (opening+"A"*33+closing, opening+"A"*8):
                            assert "A.slant" not in shaper.glyphs(text),text
                    for text in ("« A »","«A »","« A»"):
                        assert "A.slant" in shaper.glyphs(text),text
            print(name,len(letters),"actual encoded Latin style glyphs")
        path=FONTDIR/"SmartOT-ReadingLevel.ttf"
        with TTFont(path) as font,Shaper(path) as shaper:
            glyphs=set(font.getGlyphOrder());cmap=font.getBestCmap()
            for ch in all_letters:
                g=cmap[ord(ch)];short=g+".light";long=g+".mono"
                assert short in glyphs and long in glyphs,(ch,g)
                raw=[x[0] for x in shaper.run(ch*2,False)]
                if g in raw:
                    assert short in shaper.glyphs(ch*2),(ch,"short")
                    assert long in shaper.glyphs(ch*10),(ch,"long")
                    count+=2
                outline=font["glyf"][long]
                assert font["hmtx"][long][0]==680
                assert outline.xMin>=0 and outline.xMax<=680,(ch,outline.xMin,outline.xMax)
            print("ReadingLevel",len(all_letters),"actual encoded Latin style glyphs")
    print("PASS:",count,"directly resolved native Latin style probes")

if __name__=="__main__":
    main()
