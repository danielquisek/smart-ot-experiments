# LanguageID vocabulary and provenance

The font contains **40,000 recognised spellings** (8,000 each for English,
Czech, German, French and Spanish), with lowercase and title-case matching.
It does not contain a running language model, copied example sentences,
translations or a frequency API.

## Source and licence

Derived from the Android Open Source Project **LatinIME** keyboard
frequency dictionaries, at pinned mirror revision
`a765bfeddb42edd7ded7240e79aa2939f1aef240`:
[LineageOS LatinIME, dictionaries](https://github.com/LineageOS/android_packages_inputmethods_LatinIME/tree/a765bfeddb42edd7ded7240e79aa2939f1aef240/dictionaries).
The [upstream AOSP dictionaries](https://android.googlesource.com/platform/packages/inputmethods/LatinIME/+/master/dictionaries/)
are publicly distributed with the
[Apache License 2.0 NOTICE](https://android.googlesource.com/platform/packages/inputmethods/LatinIME/+/refs/tags/android-12.1.0_r11/NOTICE).
Copyright (c) 2008, The Android Open Source Project. Includes Dictionaries
© Lexiteria LLC. Used by permission. That upstream notice and full
Apache 2.0 licence are reproduced in [AOSP-NOTICE.txt](AOSP-NOTICE.txt).
The font remains an OFL-licensed derivative of Inter; the input-method
vocabulary source's attribution and notice are retained separately and
identified in the font description. The derived list is not a copy of
the original dictionaries or an original frequency table.

The six source files are `en_US_wordlist.combined.gz`,
`en_GB_wordlist.combined.gz`, `cs_wordlist.combined.gz`,
`de_wordlist.combined.gz`, `fr_wordlist.combined.gz`, and
`es_wordlist.combined.gz`; SHA-256 fingerprints of their exact bytes are
in `vocabulary.json`.

## Selection method

- Normalize NFC and lowercase. Preserve accents and ß; do not strip marks
  or synthesize accent-free forms.
- Use the original LatinIME 0–255 frequency ranking (input-method scores,
  not measured corpus token counts); merge US and UK English.
- Exclude non-alphabetic words, unsupported glyphs, abbreviations,
  flagged nonwords/offensive forms, capitalized-only entries outside German
  (German nouns conventionally begin with capitals), selected international
  brand/place spellings, and new words shorter than three or longer than
  24 characters.
- Reject any newly selected spelling attested in any one of the other
  four full input dictionaries, **even at low rank**. Shared forms such as
  die, was, je, ne, tu, es, con, hier, aller, gift, kind, comment, piano,
  hotel and restaurant are not evidence.
- Retain unshared characteristic words from the former SmartOT list.
  A deliberately small reviewed exception retains the familiar greetings
  hello, bonjour, merci, beaucoup, bonsoir, hola and gracias, which are
  occasionally borrowed across languages. This preserves the original
  specimen and does not permit automatic exceptions for overlapping words.
- Take the top 8,000 per language by rank, break ties alphabetically,
  and sort the output spellings to obtain deterministic rules.

The original spelling lists are not shipped. The derived filtered list is
`vocabulary.json`, with the exact source hashes. To regenerate from the
pinned source checkout:

```sh
python experiments/language-id/generate_vocabulary.py /path/to/LatinIME/dictionaries
python src/build_all.py --only language-id
```

The OpenType scanner uses **one contextual lookahead per word**, allowing a
lowercase or uppercase initial followed by lowercase remaining letters.
The matched initial glyph carries the flag; the colour propagates through
the word, and a done state suppresses subsequent evidence until .!?.
This avoids repeating per-letter substitution rules for every word and
avoids baking entire words into ligature glyphs.

Limitations: this is a heuristic, not general language identification.
It requires a complete whole-word match followed by an accepted
punctuation/space boundary, uses exact spelling, does not fire on ALL CAPS
or unlisted inflections, and evaluates the first evidence word rather than
the whole sentence. A borrowed/foreign term, unusual spelling or another
language can produce a false label. Words joined by apostrophes/hyphens
are not matched as prefixes. Multiple shaping runs may reset context.
