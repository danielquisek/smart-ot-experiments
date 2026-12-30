"""Opt-in positioning for deliberately transformed Inter outline variants.

Neutral glyph aliases use the existing GPOS expansion. Proportional styled
outlines instead use kern pairs from their actual instanced Inter source.
Two distinct styles interpolate the two source pair values; there is no
single original Inter instance for a mixed-style pair. Mono variants retain
their fixed cells. This lookup never adjusts original-original pairs.
"""
from collections import defaultdict
from fontTools.otlLib.builder import buildLookup,buildPairPosGlyphs,buildValue
from fontTools.ttLib.tables import otTables as ot


class PairKern:
    """Read glyph/class XAdvance-only kern pairs from a static GPOS table."""
    def __init__(self, gpos):
        self.lookups=[]
        if gpos is None or not gpos.table.FeatureList:
            return
        table=gpos.table
        ids=list(dict.fromkeys(i for r in table.FeatureList.FeatureRecord
                               if r.FeatureTag=="kern" for i in r.Feature.LookupListIndex))
        for i in ids:
            lookup=table.LookupList.Lookup[i]
            subtables=[]
            for st in lookup.SubTable:
                st=getattr(st,"ExtSubTable",st)
                if getattr(st,"ValueFormat1",None)!=4 or getattr(st,"ValueFormat2",None)!=0:
                    continue
                if st.Format==1:
                    pairs={g:{rec.SecondGlyph:rec.Value1.XAdvance for rec in ps.PairValueRecord}
                           for g,ps in zip(st.Coverage.glyphs,st.PairSet)}
                    subtables.append((1,pairs))
                elif st.Format==2:
                    values=[[rec.Value1.XAdvance for rec in row.Class2Record] for row in st.Class1Record]
                    subtables.append((2,set(st.Coverage.glyphs),st.ClassDef1.classDefs,
                                      st.ClassDef2.classDefs,values))
            self.lookups.append(subtables)

    def value(self,left,right):
        amount=0
        for lookup in self.lookups:
            for st in lookup:
                if st[0]==1:
                    pairs=st[1].get(left)
                    if pairs is None or right not in pairs:continue
                    amount+=pairs[right]
                    break
                if left not in st[1]:continue
                amount+=st[4][st[2].get(left,0)][st[3].get(right,0)]
                break
        return amount


def register_styled_variants(font,twins,instance,xscale,mono=False):
    """Register char→twin mappings and the static Inter instance used to draw them."""
    if not hasattr(font,"_smartot_style_spacing"):
        font._smartot_style_spacing={"base":dict(font._smartot_base_metrics),
            "styles":[],"variants":{}}
    data=font._smartot_style_spacing
    cmap=font.getBestCmap(); srcmap=instance.getBestCmap()
    source={cmap[cp]:g for cp,g in srcmap.items() if cp in cmap}
    style=(PairKern(instance.get("GPOS")),source,xscale,mono,instance["head"].unitsPerEm)
    idx=len(data["styles"]);data["styles"].append(style)
    for c,twin in twins.items():
        data["variants"][twin]=(cmap[ord(c)],idx)


def register_styled_derivative(font,derived_name,source_variant):
    """Opt in a visually compatible derivative of one registered style twin."""
    data=getattr(font,"_smartot_style_spacing",None)
    if data is None or source_variant not in data["variants"]:
        raise ValueError(f"No registered style source {source_variant}")
    data["variants"][derived_name]=data["variants"][source_variant]


def apply_styled_spacing(font):
    data=getattr(font,"_smartot_style_spacing",None)
    if not data:return
    del font._smartot_style_spacing
    from smartot_layout import _substitution_outputs
    base=data["base"]; variants=data["variants"]; styles=data["styles"]
    # Base GPOS is already restored, and neutral composites have inherited
    # their original pair positions. Add those composites to the candidate
    # group for cross-style pairs, without altering base/base behavior.
    candidates={g:(g,None) for g in base}
    outputs=_substitution_outputs(font)
    for name in outputs-base.keys()-variants.keys():
        if name not in font["glyf"]:continue
        glyph=font["glyf"][name]
        if not glyph.isComposite() or len(glyph.components)!=1:continue
        c=glyph.components[0]
        if c.glyphName in base and getattr(c,"x",None)==0 and getattr(c,"y",None)==0 and not hasattr(c,"transform") and font["hmtx"][name]==font["hmtx"][c.glyphName]:
            candidates[name]=(c.glyphName,None)
    candidates.update({g:info for g,info in variants.items() if g in outputs})
    active={g:info for g,info in variants.items() if g in candidates}
    base_kern=PairKern(font.get("GPOS"))
    cache={}
    def kern(left,right,li,ri):
        key=(left,right,li,ri)
        if key in cache:return cache[key]
        if (li is not None and styles[li][3]) or (ri is not None and styles[ri][3]):
            # True fixed-cell spacing, including at the boundary.
            return 0
        def value(idx):
            if idx is None:return base_kern.value(left,right)
            table,source,sx,_,upm=styles[idx]
            if left not in source or right not in source:
                return base_kern.value(left,right)*sx*upm/font["head"].unitsPerEm
            return table.value(source[left],source[right])*sx
        v=round(value(li)) if li==ri else round((value(li)+value(ri))/2)
        cache[key]=v
        return v
    # One explicit pair lookup, distributed into bounded subtables. A styled
    # glyph is never present in the base GPOS pair coverage, so this does not
    # duplicate kerning. Neutral alias pairs remain in the restored base.
    pairs={}
    for lg,(ls,li) in active.items():
        for rg,(rs,ri) in candidates.items():
            val=kern(ls,rs,li,ri)
            if val:pairs[lg,rg]=val
            if ri is None:
                val=kern(rs,ls,ri,li)
                if val:pairs[rg,lg]=val
    if not pairs:return
    gid=font.getReverseGlyphMap()
    ordered=sorted(pairs.items(),key=lambda item:(gid[item[0][0]],gid[item[0][1]]))
    subtables=[]
    for start in range(0,len(ordered),8000):
        chunk={pair:(buildValue({"XAdvance":v}),None) for pair,v in ordered[start:start+8000]}
        subtables.extend(buildPairPosGlyphs(chunk,gid))
    wrapped=[]
    for subtable in subtables:
        ext=ot.ExtensionPos(); ext.Format=1; ext.ExtensionLookupType=2; ext.ExtSubTable=subtable
        wrapped.append(ext)
    lookup=buildLookup(wrapped,flags=0)
    table=font["GPOS"].table
    idx=len(table.LookupList.Lookup)
    table.LookupList.Lookup.append(lookup);table.LookupList.LookupCount+=1
    for rec in table.FeatureList.FeatureRecord:
        if rec.FeatureTag=="kern":
            rec.Feature.LookupListIndex.append(idx)
            rec.Feature.LookupCount=len(rec.Feature.LookupListIndex)
