#!/usr/bin/env python3
"""Verify expanded encoded alphabets using real native HarfBuzz shaping."""
from pathlib import Path
import sys
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from test_layout_assets import Shaper
from smartot_repertoire import cased_letters

FONTDIR=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"fonts-ttf"
CASES={
    "Echo":".echo","Buoyancy":".buoy","Gravity":".g1","Wave":".w1",
    "Wind":".w0","Bounce":".b1","Melt":".m2","Freeze":".f2","Burn":".b0",
}

def main():
    count=0
    with TTFont(ROOT/"base/SmartOT-Base.ttf") as base:
        all_letters=cased_letters(base)
        latin=cased_letters(base,scripts=("LATIN",))
        print("Actual unique encoded base cased letters:",len(all_letters),"; Latin:",len(latin))
        for name,suffix in CASES.items():
            fpath=FONTDIR/f"SmartOT-{name}.ttf"
            letters=latin if name=="Melt" else all_letters
            with Shaper(fpath) as shaper, TTFont(fpath) as font:
                cmap=font.getBestCmap(); names=set(font.getGlyphOrder())
                for ch in letters:
                    g=cmap[ord(ch)]
                    # The complete mapped repertoire has actual output
                    # glyphs, not just a documentation claim.
                    if name=="Burn":
                        assert g+".b0e" in names and g+".b0c" in names,(name,ch)
                    else:
                        assert g+suffix in names,(name,ch)
                    text=ch*2+" "
                    raw=shaper.run(text,False)
                    visual=shaper.run(text)
                    # HarfBuzz may canonicalize input before GSUB; for
                    # directly resolved mapped letters, require the
                    # expected output state in the actual native run.
                    if len(raw)==3 and raw[0][0]==g and raw[1][0]==g:
                        v=visual[1][0]
                        assert v.startswith(g+suffix),(name,ch,raw,visual)
                        count+=1
                for text in ["Zażółć gęślą","İstanbul şehrinde","Tiếng Việt"]:
                    raw=shaper.run(text,False); visual=shaper.run(text)
                    assert any(a[0]!=b[0] for a,b in zip(raw,visual)),(name,text)
                for text in ["Ελλάδα Αθήνα","Привет мир"]:
                    raw=shaper.run(text,False); visual=shaper.run(text)
                    if name=="Melt":
                        assert [a[0] for a in raw]==[a[0] for a in visual],(name,text)
                    else:
                        assert any(a[0]!=b[0] for a,b in zip(raw,visual)),(name,text)
                assert len(font.getGlyphOrder()) < 65535
                if name in ("Wave","Bounce","Buoyancy"):
                    # Vertical-only motion must preserve original x-origin
                    # and advance, irrespective of script.
                    for ch in letters:
                        g=cmap[ord(ch)]
                        assert font["hmtx"][g+suffix]==font["hmtx"][g],(name,ch)
            print(name,len(letters),"encoded glyphs; native multilingual checks passed")
    print("PASS:",count,"directly resolved native character/state probes")

if __name__=="__main__":
    main()
