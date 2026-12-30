#!/usr/bin/env python3
"""Kern: highlight meaningful actual Inter pair adjustments.

The original classic pairs are retained, and Latin-1 / Latin Extended-A
letters plus common punctuation are inspected against the base Inter GPOS
kern feature. Pairs with an absolute XAdvance adjustment of at least 35
units (3.5% of the em) are highlighted, including positive spacing pairs.
This is a visualization of the font's kerning, not optical analysis or
an automatic spacing remedy; the existing GPOS kerning stays intact.
"""
import os as _os, sys as _sys
import unicodedata
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, rect_glyph, set_colr, rename, fea_class

ORANGE = (0xE8, 0x6A, 0x00, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)

PAIRS = (
    "AV VA AW WA AY YA "
    "To Ta Te Ty Tr Tu "
    "Pa Pe Po Pu "
    "Va Ve Vo Vu "
    "Wa We Wo "
    "Ya Ye Yo "
    "Ly Lv "
    "Fa Fe Fo "
    "r. r, v. w. y."
).split()


MIN_KERN=35


def source_pairs(f):
    """Glyph pairs with meaningful source XAdvance kerning, plus classics."""
    cmap=f.getBestCmap()
    glyphs=sorted({g for cp,g in cmap.items()
                   if (cp <= 0x017f and unicodedata.category(chr(cp)).startswith("L")
                       and "LATIN" in unicodedata.name(chr(cp),""))
                   or chr(cp) in ".,:;!?\"’‘“”()/-"})
    table=f["GPOS"].table
    ids=list(dict.fromkeys(i for rec in table.FeatureList.FeatureRecord
                          if rec.FeatureTag=="kern" for i in rec.Feature.LookupListIndex))
    lookups=[]
    for idx in ids:
        lookup=[]
        for sub in table.LookupList.Lookup[idx].SubTable:
            sub=getattr(sub,"ExtSubTable",sub)
            if getattr(sub,"ValueFormat1",None)!=4 or getattr(sub,"ValueFormat2",None)!=0:
                continue
            if sub.Format==1:
                lookup.append((1,{g:{r.SecondGlyph:r.Value1.XAdvance for r in ps.PairValueRecord}
                                  for g,ps in zip(sub.Coverage.glyphs,sub.PairSet)}))
            elif sub.Format==2:
                lookup.append((2,set(sub.Coverage.glyphs),sub.ClassDef1.classDefs,
                    sub.ClassDef2.classDefs,[[rec.Value1.XAdvance for rec in row.Class2Record]
                                            for row in sub.Class1Record]))
        lookups.append(lookup)
    pairs={}
    for left in glyphs:
        for right in glyphs:
            value=0
            for lookup in lookups:
                for sub in lookup:
                    if sub[0]==1:
                        row=sub[1].get(left,{})
                        if right not in row:continue
                        value+=row[right];break
                    if left not in sub[1]:continue
                    value+=sub[4][sub[2].get(left,0)][sub[3].get(right,0)];break
            if abs(value)>=MIN_KERN:
                pairs[left,right]=value
    for pair in PAIRS:
        a,b=(glyph_for(f,c) for c in pair)
        pairs.setdefault((a,b),0)
    return pairs


def build_kern(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    bar_y, bar_t = -int(0.11 * upm), int(0.028 * upm)
    pairs=source_pairs(f)
    glyphs=sorted({g for pair in pairs for g in pair})
    print(len(pairs),"actual/source classic kern pairs,",len(glyphs),"glyphs")
    layers = {}
    # three roles per character: L = left of a pair (bar runs to the
    # right edge), R = right of a pair (bar from the left edge, red
    # tick at the join), B = both (shared letter in a run like AVA).
    for g in glyphs:
        adv, lsb = f["hmtx"][g]
        right = max(adv - lsb, lsb + 1)
        bars = {}
        for role, (x0, x1) in {"L": (lsb, adv), "R": (0, right),
                               "B": (0, adv)}.items():
            bar = f"{g}.kernbar{role}"
            rect_glyph(f, bar, x0, bar_y, x1, bar_y + bar_t, adv)
            bars[role] = bar
        tick = f"{g}.kerntick"
        rect_glyph(f, tick, 0, bar_y - int(0.05 * upm),
                   int(0.022 * upm), bar_y + bar_t + int(0.05 * upm), adv)
        for role in "LRB":
            twin = f"{g}.kern{role}"
            comps = [(g, 0, 0), (bars[role], 0, 0)]
            lay = [(g, 0), (bars[role], 0)]
            if role in "RB":
                comps.append((tick, 0, 0))
                lay.append((tick, 1))
            composite(f, twin, comps, adv)
            layers[twin] = lay

    fea = ""
    for role in "LRB":
        fea += f"lookup kern{role} {{\n"
        for g in glyphs:
            # a plain glyph, or an already-marked one, becomes role
            fea += f"  sub {g} by {g}.kern{role};\n"
            for prev in "LRB":
                if prev != role:
                    fea += f"  sub {g}.kern{prev} by {g}.kern{role};\n"
        fea += f"}} kern{role};\n"

    # Group equal right-side repertoires into classes, avoiding a separate
    # context rule for every glyph pair. Stages connect overlapping pairs.
    by_left={}
    for left,right in sorted(pairs):by_left.setdefault(left,[]).append(right)
    right_groups={}
    for rights in by_left.values():
        key=tuple(rights)
        if key not in right_groups:right_groups[key]=len(right_groups)
    for rights,i in right_groups.items():
        for role in ("","L","B"):
            fea+=fea_class(f"K{i}{role or 'Raw'}",
                           [g+(f".kern{role}" if role else "") for g in rights])
    fea+="lookup kernPairs1 useExtension {\n"
    for a,rights in by_left.items():
        i=right_groups[tuple(rights)]
        fea+=f"  sub {a}' lookup kernL @K{i}Raw' lookup kernR;\n"
    fea+="} kernPairs1;\nlookup kernPairs2 useExtension {\n"
    for a,rights in by_left.items():
        i=right_groups[tuple(rights)]
        for leftrole,rightrole,lout,rout in (("R","Raw","B","R"),("B","Raw","B","R"),
            ("","L","L","B"),("","B","L","B"),("R","L","B","B"),
            ("R","B","B","B"),("B","L","B","B")):
            left=a+(f".kern{leftrole}" if leftrole else "")
            fea+=f"  sub {left}' lookup kern{lout} @K{i}{rightrole}' lookup kern{rout};\n"
    fea+="} kernPairs2;\n"
    fea += ("feature calt {\n"
            "  lookup kernPairs1;\n"
            "  lookup kernPairs2;\n"
            "  lookup kernPairs2;\n"
            "  lookup kernPairs2;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [ORANGE, RED])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Kern")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Kern.ttf"))
    ap.add_argument("--family", default="SmartOT Kern")
    args = ap.parse_args()
    print(build_kern(args.base, args.out, args.family))
