# Expressive type coverage audit

The 22 expressive experiments were reviewed against the actual encoded Inter base repertoire, existing native mechanisms and visual intent. A larger vocabulary or alphabet is useful only when the feature remains legible and native shaping works; fixed demonstrations are retained where extending them would exceed the finite-state or OpenType table budget.

| Experiment | Outcome | Deliberate limit |
| --- | --- | --- |
| Emphasis | 792 mapped Latin style letters, actual Inter 800 positioning | Star spans ≤24 characters; uppercase detector needs ≥3 capitals. |
| HeadingOptical | 792 mapped Latin style letters, Inter source kerning with deliberate expanded width | Existing heading syntax and style semantics. |
| QuoteSlant | 161 specifically supported Latin letters, source pair positioning and corrected shear origins | Quote syntax and length 1–32; larger repertoires failed real HarfBuzz sanitizer, not shipped. |
| WhisperShout | 792 mapped Latin letters and source-instance kerning | Mixed case stays regular; intentional case/word-boundary mechanics. |
| Urgency | Source-instance styled kerning restored | Keyword-specific effect; language word list is explicitly bounded. |
| Volume | 341 mapped common European and Vietnamese Latin letters, source-instance pair positioning | Four style instances constrain table growth; higher counts not shipped. |
| Era | Source styled positioning restored | Defined year buckets 0000–2099; no invented historical classification. |
| QuestionDoubt | Inter Light source pair kerning and slanted sidebearings repaired | Dictionary-based cue, not semantic analysis. |
| Formality | Source styled pair positioning restored | Explicit vocabulary, not a language classifier. |
| ReadingLevel | 792 mapped Latin letters; source light kerning; fixed mono cells fit wide shapes | Word length heuristic, not validated reading difficulty. |
| Gravity | 1,347 mapped Latin, Greek and Cyrillic cased glyphs | Intentional baseline/geometry displacement. |
| PathWriter | Retained bounded, tested ASCII route commands | 39 state glyphs per supported letter and attachment complexity constrain larger alphabets. |
| Wave | 1,347 mapped Latin, Greek and Cyrillic cased glyphs | Intentional vertical motion; original origin preserved. |
| Erosion | Retained wear sequence and geometry | Deliberate five-stage time/čas demonstration, not general aging simulation. |
| Melt | 792 mapped Latin letters incl. canonical accented vowels | Vowel-dependent mechanic intentionally Latin, not phonetic Greek/Cyrillic classification. |
| Freeze | 1,347 mapped Latin, Greek and Cyrillic cased glyphs; corrected original spacing aliases | Existing frost sequence. |
| Burn | 1,347 mapped Latin, Greek and Cyrillic cased glyphs; corrected original spacing aliases | Existing flame/ash stages. |
| Sprout | Exact base kerning for graphic overlay carriers | Keyword-driven botanical effect, not arbitrary vocabulary. |
| Wind | 1,347 mapped Latin, Greek and Cyrillic cased glyphs | Rotation/shear intentionally change silhouette. |
| Echo | 1,347 mapped Latin, Greek and Cyrillic cased glyphs; base pair spacing restored | Deliberate echo graphics. |
| Buoyancy | 1,347 mapped Latin, Greek and Cyrillic cased glyphs | Existing floating/sinking mechanics. |
| Bounce | 1,347 mapped Latin, Greek and Cyrillic cased glyphs, 44,682 state glyphs within OpenType limit | Existing state horizon; bounded contextual extension subtables. |

Tests: `tests/test_expressive_spacing.py`, `tests/test_styled_spacing.py`, `tests/test_expressive_repertoire.py`, `tests/test_styled_repertoire.py`. Real native HarfBuzz tests include 61 source pair comparisons, 11,568 character/state probes, and 4,462 styled-letter probes over shipped TTF and decoded WOFF2. Before/after proofs: `proofs/styled-spacing.png` and `proofs/expressive-alphabets.png`. Repertoires count unique encoded base glyphs; unsupported scripts and decomposed sequences are not silently claimed as covered. Deliberate transformed graphics are not indiscriminately assigned default kerning.
