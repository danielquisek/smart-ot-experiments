# Numeric, data, encoding and science support audit

Reviewed the 61 registry entries across Math & computation, Data & graphics,
Numbers & conversions, Identifiers & encodings and Science & reference
against their builder grammars and native font assets at be90705. This is
a bounded font-native capability audit, not a claim that arbitrary input is
supported. Entries explicitly based on a tiny grammar remain educational
experiments; numeric expansion is not a reason to silently replace them
with JavaScript. Style experiments and newer dedicated interpreter work
were not altered here.

**Verification:** native HarfBuzz tests in `test_numeric_expansions.py`,
including actual annotation text (composite glyph identities), every
bounded input table where applicable, malformed inputs, randomized
Luhn checks, and exact geometry. Corrected annotation glyph origins were
also inspected in actual FreeType/Pillow rasters. All rebuilt fonts have
TTF and WOFF2 outputs; no actual browser validation is implied by these
tests. Sources for element symbols/names/numbers: [IUPAC periodic
table](https://iupac.org/what-we-do/periodic-table-of-elements/).

## Math & computation

| Experiment | Reviewed grammar and finding | Disposition |
|---|---|---|
| Circuit | Uppercase binary gates over 0/1; linear chaining only, no branch/feedback or nested circuits. | Retain dedicated native interpreter; expanding gate syntax belongs to separate interpreter work. |
| Math | Facts +/− 0–20, × 0–12, exact ÷ divisor/quotient 1–12/0–12; larger column verifier 2–5 digits × single digit and 1–5-digit ± single digit, spaced only. | Keep verified bounded arithmetic, but larger unspaced forms, multi-digit multipliers and arbitrary divisors need actual new state grammar, not permissive coloring. Red is not proof of mathematical error outside the checked grammar. |
| Carry | Explicit lowercase add[...] with equal 1–5-digit ASCII operands, zero-padding retained. | Dedicated real carry machine; preserve its existing scope. |
| Equation | Native GSUB/GPOS scripts, fractions 1–8 atoms, roots 1–8 atoms, one-token scripts. | Preserve the new typesetter's scoped, non-TeX grammar. |
| FracDec | Old six denominators and rounded short decimals; 1/3 approximation appeared as if exact. | Expanded every denominator 2–32, 496 proper fractions, exact terminating representations and reverse forms (914 patterns total); ellipsis for truncated repeating decimals; rejects numeric continuations. |
| Ratio | Old 400 pairs, parts 1–20. | Expanded 900 pairs 1–30; exact simplification and matching color, malformed numeric continuations blocked, Unicode word guards. Higher 1–40 trial exceeded practical build cost. |
| BaseConv | Exact enumerated 8-bit hex and binary, required trailing boundary, suffix/embedded-literal concerns. | Expanded exact octal 0o0–0o377 while retaining hex/binary 0–255. Case classes compress the table, protected zero and numeric punctuation prevent embedded/partial annotation. All 9,600 signed/case/payload combinations including out-of-range octal checked against exact rendered annotation components. |
| Variables | 13 named Latin/Greek letters in recognized formula context. | Intentional palette demonstration. More letters would increase ambiguous word matches and remove useful color identity. |
| Spreadsheet | Two cells A1/B1, single digits, sum/product, exact syntax and assignment permutations. | Expression interpreter would need more cell-state memory; avoid pretending table output supports arbitrary spreadsheets. |
| Life | Row of exactly ten cells, three generations, visible center row only. | Intentional finite local-neighborhood computation; wider/taller grids would need a different grammar and vertical geometry. |
| Brainfuck | Two wrapping decimal cells, five commands, max 32, no loops/input, pointer clamps. | Scope is explicit and meaningful finite-state demonstration; no unsupported loop claims. |
| Sort | All 24 permutations of 1–4, bubble-sort stack with up to 6 swaps. | Existing full domain; 5+ items increase permutations and stack height sharply, not a practical font. |
| Quine | Baked source excerpt triggered by quine/Quine, not true self-reading. | Retain as intentionally self-referential specimen; no false program execution claim. |

## Data & graphics

| Experiment | Reviewed grammar and finding | Disposition |
|---|---|---|
| PercentBar | Integer percent, 0–100 bar; over-100 overflow and negative/decimal limitations. | Keep clear integer grammar; real decimals need additional fractional state/render geometry rather than a misleading tail bar. |
| Chart | One glyph per raw digit 0–9; minus/tick as graphic separators. | Intentional digit visualizer, no implied multi-digit data; use DataPlot for richer input. |
| Spark | Each 0–9 digit is a point; 100 pairs, punctuation breaks line. | Keep pedagogic primitive; DataPlot covers integer values. |
| Area | Each digit 0–9, pairwise trapezoids; punctuation breaks fill. | Keep primitive and avoid false normalization. |
| Data | Listed currency/unit forms and ~16-glyph backward walk, signs/decimal/group spaces. | Existing scoped heuristic; arbitrary long propagation and mixed currency require separate parse rules. |
| Colour | 216 web-safe values, 42 named colors; exact RGB/CMYK/hex forms. | Full RGB domain is 16.7 million colors; cannot reasonably enumerate in COLR v0. More names/steps would not make arbitrary conversion truthful. |
| Contrast | 32 foregrounds against black/white; 64 real precomputed WCAG pairs. | Preserve bounded table, not a general contrast checker or accessibility certification; arbitrary 24-bit pair computation would exceed practical state and glyph counts. |
| CSVChart | Fixed 0–100 integers formerly rounded down to ten-point heights; compact pair only. | Expanded exact proportional column heights (tiny visibility stub for low values), optional single space after comma; color ramp stays in ten-point buckets. All 101 values tested in both forms. |
| DataPlot | Explicit bars/line 1–12 values 0–100, ring one integer, line nearest 5; static. | Preserve larger, closed syntax and no variation axes per prior direction. |
| PixelCanvas | 8×8 rows, four values, explicit grammar. | Dedicated finite pixel interpreter. Larger raster syntax is separate work. |
| Turtle | 7×7 bounded lattice, 1–24 F/L/R, homogeneous spacing. | Keep dedicated interpreter; additional commands need new state geometry. |
| HashIdenticon | 8-bit FNV state, 256 combinations, scoped lowercase ASCII and punctuation; collisions common. | Educational hash, not security identity. Arbitrary Unicode and stronger hash would grow state table steeply. |

## Numbers & conversions

| Experiment | Reviewed grammar and finding | Disposition |
|---|---|---|
| Rounder | Decimal point/comma, two-place rounding, overflow handled; at least one integer digit. | Keep actual validated engine. Grouped digits and ambiguous multiple separators need separate parsing. |
| Magnitude | 4–6/7–9/10+ digits buckets; grouped spaces heuristically inherit. | Explicit ambiguity with independent neighboring numbers. More bucket sizes are low priority vs correctness. |
| Autogroup | Former 5–12-digit length cap. | Expanded 5–30 inclusive, all lengths tested, gap geometry corrected; 31+ and fractions stay raw. |
| SigFigs | First three significant digits, leading/trailing zeros faded; dot/comma interpreted as decimal; bounded lookbehind. | Educational fixed-three view, not a general scientific parser. Trailing zero significance is conventional and context-dependent. |
| Scientific | Old 757 one/two significant-digit patterns, exponents −3…−6 and +5…+8; numeric prefix could annotate inside decimal. | Expanded 2485 source patterns, one/two significant-digit decimals exponents −9…−2 with both comma/point, round integers exponents +3…+12. Numeric-continuation guard rejects 4200000.5 and similar. Every shaped annotation checked against source. |
| Prefix | Six SI conversions for round values plus k/M/G; exact spaces and table shapes. | A general SI converter needs decimal arithmetic and unit-aware grammar; bare numeric fallback can annotate independently. Retain scoped examples rather than claim arbitrary support. |
| Dimensions | 16 unit forms and five dimensions; compound units color first unit; numbers up to six digits. | Existing visual category demonstration, not dimensional-analysis parser. |
| Temp | Glued 1–2 digit value, °C/F; coarse buckets. | Retain as small color demo; arbitrary temperature input already addressed by separate style experiment and expanded Units conversion. |
| Units | Former 28 conversion entries. | Expanded 525 entries: integers 0–60 ft/in/mi/lb and −40…200°F, four spacing forms, true minus/hyphen, robust Unicode boundaries. All exact annotation strings tested. |
| Shoes | Generic EU 36–48, half sizes, men's interpolation; EU prefix only. | A larger range/formula can mislead because actual brand conversions differ, and men's/women's sizing not interchangeable. Keep approximate warning. |
| Aspect | Named common resolutions and exact selected multiples; lowercase x only for generic inputs. | Expanded 1272 forms including x/X/×, optional paired spaces, more scale factors/ratios. Exact table identity checked. Arbitrary WxH not computed. |
| Paper | Old 14 named sizes. | Expanded all A/B/C 0–10, DL plus five US forms, exact/lowercase, 78 entries; checked actual annotation values. |
| Pace | Former 3:30–7:00 per km at 30s increments, 80–200 heart rates. | Expanded 2:00–15:00 every 5s, 50–220 bpm/BPM fixed demo zones. Not individualized training advice. 1155 forms exact checked. |
| Tempo | Former 40–208 integer BPM. | Expanded 20–300, upper/lowercase glued/spaced, exact milliseconds rounded as before, 1124 forms. |
| Recipe | Enumerated cup/spoon/oz/lb, quarter/third/half fractions, Fahrenheit 250–500 every 25; bare fraction double. | Keep distinct cooking-specific approximations; general mixed fractions/metric inputs need separate grammar and volume/mass context. |
| MagnitudeWeight | Styles pre-instanced by digit count; decimals only integer. | Owned by style audit, not altered here. |
| PriceWeight | Scoped currency symbols and magnitude. | Owned by style audit, not altered here. |
| TemperatureWeight | Bucketed integer portion, °F conversion. | Owned by style audit, not altered here. |
| PricePerUnit | 17 quantity forms, 38 Kč prices or enumerated whole-euro prices; exact spaced grammar. | Generic division across arbitrary inputs entails a new computed arithmetic engine. Retain explicit table limitations. |
| ScaleBar | Six scales, whole/half cm or 5 mm increments, exact spaced grammar. | Scoped physical drawing tool; arbitrary scale and decimal length behavior not claimed. |

## Identifiers & encodings

| Experiment | Reviewed grammar and finding | Disposition |
|---|---|---|
| Checksum | Real Luhn state propagation across 13–19 digits and usual grouping, previously ordinary spaces only. | Expanded NBSP, narrow NBSP, hyphens/nonbreaking hyphens, Unicode word guards; randomized tested across all lengths/group layouts. Luhn does not establish card existence. |
| IBAN | Visual grouping and Czech digit-body heuristic, no mod-97 validation, valid non-Czech letters can flag. | Keep explicit limits; never claim it verifies international IBANs. Full mod-97 requires separate length/rotation-aware state machine; not made up via colors. |
| PWStrength | Character categories, three-plus repeats and six common sequences. | No strength/entropy score; do not broaden into a misleading security checker. |
| IPGuard | IPv4 octets, MAC and UUID, no IPv6; leading zeros pass. | IPv6 requires compression and group-count state; keep regex-like educational guard scoped, not network validation. |
| Morse | A–Z, digits, limited punctuation and select diacritics. | All digits already supported; more punctuation possible as future table expansion. Preserve international code variants and avoid undocumented accent assumptions. |
| Braille | A–Z/a–z same cell, no capital or numeric indicators. | An isolated digit-cell substitution would misrepresent braille; number/capital indicators and contextual mode should be implemented as distinct grammar if expanded. |
| QR | Twelve exact lower-case payload aliases with real baked QR modules, boundary required. | Cannot generate QR for arbitrary text by enumerating; preserve example payload scope. |
| Barcode | Real EAN-13 digits and checksum, exact 13 digits boundaries. | EAN-8/UPC would require distinct guard/parity/module geometry. Preserve exact EAN-13; no false broader promise. |
| Stego | Fixed HELLO bit pattern over scoped lowercase; reveal on question mark not actual decoded user message. | Intentional demonstration, not encryption or real variable hidden payload. |

## Science & reference

| Experiment | Reviewed grammar and finding | Disposition |
|---|---|---|
| Medical | Fixed four illustrative analytes, labeled glucose/cholesterol and unit-inferred haemoglobin/CRP, two decimal places. | Do not expand clinical classification without medical context and validated references; no diagnostic use, no claim of general lab interpretation. |
| Elements | Old 39 chemical symbols and state chain. | Expanded all 118 symbols/numbers, lanthanide/actinide categories, uncertain superheavy group neutral; formulas remain typographic, not chemical validation. |
| DNA | Runs ≥4 A/C/G/T, codon frames at any occurrence, not RNA. | Keep DNA-specific grammar. RNA is a separate biological alphabet and frame cannot be inferred. |
| Allergen | EU14 scoped exact spellings in Czech/English. | Never infer ingredient safety from an incomplete wordlist; expand only with validated sources and language review. |
| Chords | A–G roots, 11 suffixes, bare capitals match. | Glyph-based symbolic shorthand, bounded. Additional chord voicings require design/education scope; no melody or real music reproduction. |
| ABCMusic | Natural notes in two octaves, no accidentals/rhythm/rests, pairs of space-separated tokens. | Not a full ABC notation renderer; preserve existing scoped visual example only. |
| Periodic | 32 element symbols, no f-block in old grid. | Expanded all 118, detached lanthanide/actinide rows, correct highlighted positions, source IUPAC. All symbols matched and unique cell positions; actual raster inspected. |


## Final verification and summary

14 experiments expanded: Autogroup, FracDec, Ratio, BaseConv, Checksum, CSVChart, Elements, Periodic, Paper, Aspect, Pace, Tempo, Units and Scientific. The native regression suite `test_numeric_expansions.py` has 11 groups. Existing semantic fixtures were updated only where the newly supported inputs were previously classified as invalid. The project-wide native semantic run reached **67,155 assertions across 169 TTF assets with zero failures**, plus 7,000 Luhn, 4,000 EAN-13, 4,000 IPGuard, 4,464 Expiry and 7,402 Math numeric probes. Three fallback TTFs account for the difference between 169 files and 166 experiments. The 9,600 BaseConv-specific combinations were also checked separately after the larger suite.

Actual raster checks discovered and fixed a shared older annotation issue in the expanded builders: translated COLR components require sidebearings equal to their actual outline xMin. New helper applies this only to newly constructed glyphs, preserving existing base metrics/positioning. All generated proofs are 1280×720. The remaining explicitly bounded grammars are not silently expanded beyond the verified font-only scope.
