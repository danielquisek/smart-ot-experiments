"""Preserve baked annotation offsets in FreeType and other glyf renderers.

For newly constructed glyphs, horizontal sidebearing must equal the actual
outline xMin. Otherwise a translated COLR layer is shifted to its declared
sidebearing, causing all small annotation characters to collapse at the
origin. Do not change any original base glyph metrics.
"""

def fix_annotation_lsbs(font, original_names=None):
    original_names=set(original_names if original_names is not None
                       else font._smartot_base_metrics)
    glyf=font["glyf"]
    for name in set(font.getGlyphOrder())-original_names:
        glyph=glyf[name]
        glyph.recalcBounds(glyf)
        advance,_=font["hmtx"][name]
        font["hmtx"][name]=(advance,getattr(glyph,"xMin",0))
