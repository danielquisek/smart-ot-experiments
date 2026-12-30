# WordSearch

Type `find[CAT]:CATX/ABCT/TAXA/XCAT`. The font turns the compact text into a four-row word search, with the search term listed alongside. Change the term or the grid to play a new puzzle.

- Teal: found horizontally (left-to-right or right-to-left).
- Amber: found vertically (top-to-bottom or bottom-to-top).
- Violet: the cell belongs to a horizontal **and** vertical match.

Every matching cell is marked, including overlaps and repeated letters. The term can be any two or three A–Z letters, not just built-in words. A single contextual rule validates exact input syntax before substitution. Each grid cell then carries a temporary bitmask of which letters of the chosen term it equals. Comparisons refer to the real marked term glyph in the input, rather than a fixed term dictionary. A second contextual pass checks the bitmask patterns at known horizontal and vertical offsets in either direction. A match marks each cell independently while keeping its comparison bits for overlapping matches. Finally, all temporary glyphs are replaced with actual positioned letters, colour highlights and frames. The original source remains copyable and editable; disabling contextual alternates restores it verbatim.

The grid is exactly 4×4, with rows separated by slashes. No spaces or punctuation within the block except the prescribed syntax. The term is uppercase ASCII and two or three letters. There are no diagonal or wraparound matches, and the font cannot inspect across shaping-run boundaries. Valid puzzles with no matches still render a plain grid. Malformed puzzles remain literal; the colour-independent monochrome frames retain which cells match, but not the directional colours.

![WordSearch proof (1280 × 720)](proof.png)

## Build/test

```bash
python src/build_all.py --only word-search
python -m unittest discover -s tests -p test_word_search.py
python experiments/word-search/build_word-search.py --out fonts-ttf/SmartOT-WordSearch.ttf --proof experiments/word-search/proof.png
```

Native HarfBuzz tests compare the font with a simple independent word-search oracle for both term lengths, every possible matching position, all four directions, random grids, repeated letters, overlaps and malformed input. WOFF2 is round-tripped, and native FreeType/RAQM tests independently inspect the actual cell regions for all three directional highlight colours.
