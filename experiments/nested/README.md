# Nested

A small stack machine encoded entirely in OpenType GSUB; type an expression such as `x = ([a + (b × c)])` using the regular font with contextual alternates enabled.

| Display | Meaning |
| --- | --- |
| Teal | Matching depth 1 |
| Blue | Matching depth 2 |
| Violet | Matching depth 3 |
| Red, underlined | Stray/mismatched closer, unclosed opener, or overflow |

The first forward lookup carries a stack of three possible bracket types through ordinary supported glyphs. A matching closer pops one level, while a wrong closer does not modify the stack. A fourth opener enters a poison state, so unresolved openers and subsequent brackets in that segment are flagged. The second pass collapses the stack to its depth; a right-to-left GSUB reverse chaining lookup computes the minimum depth of the remaining suffix. An opener at depth *d* has a valid closer exactly when the suffix dips below *d*. The final lookup hides all state carriers by restoring ordinary glyphs and substituting coloured bracket twins. The original characters and text selection remain intact.

The parser covers printable ASCII, selected accented Latin letters and common punctuation/maths. Unsupported glyphs reset it. Shapers may split runs by script, styles, bidi direction and line breaks. The font cannot see across such boundaries. For predictable testing of adjacent brackets, use a leading strong Latin letter (e.g. `x =`); some script itemisers otherwise separate bare leading/trailing brackets from Latin text. The experiment is not a language-specific code parser: all brackets count, even in comments and quotation marks. Monochrome rendering retains the underline warning; colour rendering is needed for depth distinctions.

![Nested proof (1280 × 720)](proof.png)

## Build and test

```bash
python src/build_all.py --only nested
python -m unittest discover -s tests -p test_nested.py
python experiments/nested/build_nested.py --out fonts-ttf/SmartOT-Nested.ttf --proof experiments/nested/proof.png
```

The tests compare actual native HarfBuzz shaping with an independent explicit-stack oracle, verify cluster and base-advance preservation, check that `calt=0` displays ordinary glyphs, round-trip the WOFF2 with Brotli, and inspect actual FreeType COLR output with RAQM.
