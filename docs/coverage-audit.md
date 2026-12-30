# Smart Fonts: comprehensive coverage audit

The 166 published experiments were audited by their purpose and actual OpenType mechanics. The audit expanded coverage where it materially improves normal use, preserved deliberate bounded demos, and recorded unsupported input forms rather than inventing support. This is not a claim that arbitrary input is recognized or that a font replaces a general computation engine.

## All 166 entries

| Scope | Entries | Detailed report |
| --- | ---: | --- |
| Numbers, conversions, math, data/graphics, identifiers and science | 61 | [Numeric and science audit](../tests/NUMERIC_SUPPORT_AUDIT.md) |
| Games & puzzles, time & place, typography & font technology | 42 | [Games, time and typography audit](audit-games-time-type.md) |
| Reading & languages (excluding LanguageID), writing & proofing, code & markup | 40 | [Language, writing and code audit](audits/language-writing-code-audit.md) |
| Expressive type | 22 | [Expressive repertoire audit](audit-expressive-type.md) |
| LanguageID | 1 | [Vocabulary, source provenance and evaluation](../experiments/language-id/VOCABULARY.md) |
| **Total** | **166** | |

## Main improvements

- LanguageID: 72,000 screened words, nine languages, native test of 144,000 spelling/case forms. First discriminative evidence is a heuristic; ambiguous forms are deliberately excluded.
- Broadened language and editorial dictionaries (e.g. 627 translation glosses, 335 stress spans, 139 rough Czech-style pronunciation cues, 148 phrases, 120 number-word spellings in twelve languages); these are curated entries with stated limits, not comprehensive linguistic models.
- Style repair: source-instance Inter positioning and corrected sidebearings/monospaced cell fitting for 19 fonts; 15 letter repertoire extensions use actual available encoded Latin, and where applicable Greek/Cyrillic, glyphs.
- Expanded native numeric and scientific input ranges, all 118 elements, exact proportional chart geometry, and protected boundaries; date/airport sources are pinned and credited. Wordle generalized to arbitrary matching five-letter strings with duplicate-aware scoring; Kern now visualizes 3,775 original Inter pair adjustments, Maze 121 seed forms, Calendar 192 months, AirportCodes 1,154 airports.
- Exact user-facing categories retained with original styling and single-select filters. English preview strings used where compatible with the feature; multilingual examples retained where the language is itself essential.

Each substantive change has source builder, TTF and WOFF2 assets, native tests and documented limits. See [browser QA](../tests/BROWSER_QA.md) for engine-specific verification; a simulator infrastructure failure is not a native iOS pass. Do not equate finite native coverage with unbounded semantics, browser verification with every host app, or visual masking with secure redaction.
