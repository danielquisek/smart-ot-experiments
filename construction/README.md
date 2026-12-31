# Glyph construction diagrams

These 16:9 SVG inspection sheets are made from the released WOFF2 assets. HarfBuzz shapes the original and smart versions of the example; outlines, glyph advances, and actual COLR/CPAL layers are extracted from that same font. The artwork does not implement the experiment again. For the variable-colour and MODE experiments the real axis coordinates are used; SVG animation is represented by its static colour fallback.

The manifest records the exact font's SHA-256, source text, input/output glyph names, selected stored glyphs, advances, axes and illustrated layer IDs. Some of the related glyphs are chosen directly from the font inventory so that their different values or stages are easy to compare. Glyphs marked as enlarged or independently scaled are not intended to compare absolute sizes.

Regenerate after modifying an experiment or its released font:

```sh
python -m pip install 'fonttools[woff]' uharfbuzz
python src/render_construction_diagrams.py
python tests/test_construction_diagrams.py
```
