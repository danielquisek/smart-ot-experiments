# Coverage audit: games, time/place, and typography technology

Baseline: main `be90705e82a4b712fdece58fc76911812efe6e41` (30 December 2026).
Scope: all 42 experiments in the three categories below (19 games, 11 time/place, 12 typography/technology). Review consisted of registry descriptions, builder/GSUB mechanisms, the released assets, and native HarfBuzz sample shaping. Every nonempty registry sample line shaped without .notdef; both GPOS and GDEF exist in every TTF. VariableCOLR correctly uses native variation axes rather than calt for its effect. This is coverage/semantic QA, not an exhaustive cross-browser certification for every possible text or viewport. The source and output of each expansion were checked separately.

## Summary of concrete changes

| Experiment | Previous coverage | New coverage and validation |
|---|---|---|
| Wordle | 20 precomputed pairs | Arbitrary two five-letter ASCII strings, uniform uppercase or lowercase, exact duplicate accounting. 4,024 cases per font format including exhaustive binary-letter pairs. |
| Maze | 22 legacy seed forms | 121 forms (99 explicit plus 22 legacy), 101 unique puzzle seeds; all solvable, at least 20 route steps, 99 explicit seeds avoid expanding accidental bare-number triggers. Native guards on both formats. |
| Kern | 36 classic pairs | 3,775 meaningful actual Inter GPOS or preserved classic pairs across 246 Latin-1/Extended-A and punctuation glyphs. Every pair preserves the same positioning with calt on/off in both formats. |
| Calendar | 24 months | 192 months, 2020–2035; calendar module supplies valid month lengths/weekday positions. |
| Moon | 99 approximate mean-lunation phase dates | 792 official US Naval Observatory UTC primary phase dates, 2020–2035. Replaced inaccurate dates, not just larger table. |
| Compass | 15° increments | All 360 integer bearings and 16 winds: 486 textual forms including zero-padding. Exact rotation. |
| Timeline | 1900–2030 with 5-year snapping | 1900–2050 with an exact marker for every year, including monochrome fallback. |
| AirportCodes | 60 curated codes | 1,154 codes from a frozen public-domain OurAirports snapshot and curated originals, including regional European airports. Unicode token guards and decomposed scaled annotation outlines. |
| Timezone | Three fixed zones, whole hours, no rollover | 816 forms: 00/15/30/45 minutes, CET/CEST/UTC/GMT/IST (India)/NPT (Nepal), explicit fixed standard/daylight offsets and previous/next-day markers. |

All expanded assets are native GSUB/COLR, with original text preserved. No JavaScript scoring, external dataset fetches at runtime, server calculation or new app-side shortcuts. Rebuilt TTF and WOFF2 assets and 16:9 specimens are included.

Native test count for the expanded scope: 8,048 Wordle, 5,550 calendar/moon/compass/timeline/airports, 7,550 Kern, 242 Maze, and 1,632 Timezone positive probes across TTF and decoded WOFF2, plus malformed inputs and positioning assertions. The native table-driven score checks run against independent arithmetic/score references where relevant.

## Games & puzzles

| Experiment | Disposition and coverage rationale |
|---|---|
| Chess | Retain. English and Czech piece notation with figurines, castling/captures/checks; it is a typesetting demonstration, not legal-move analysis. Additional language initials need an explicit language mode because the same letters mean different pieces. |
| FEN | Retain explicit limitation: eight known FEN boards or start FEN. Arbitrary board parsing would require a genuine rank-expansion parser (not more handpicked boards) and preserve side-to-move/castling semantics separately. |
| Sudoku | Retain. Native row validation already handles arbitrary nine-digit rows; columns and boxes are not checked. Full-board Sudoku needs an explicit 81-cell/9-row grammar and separate column/box duplicate passes; do not imply solving or whole-grid validation now. |
| Wordle | Expanded: exact arbitrary five-letter duplicate-aware scoring. No vocabulary dictionary needed to score a guess; dictionary validation is out of scope. |
| Maze | Expanded 99 explicit seed forms; legacy triggers remain. All perfect mazes are BFS verified. Explicit seeds are wide enough to reduce overlap of bare one-digit seed artwork; bare numbers outside 1–20 remain plain. |
| TicTacToe | Retain. Nine positions exhaust a 3×3 board, and the font replies optimally; widening the move cap does not add a legitimate move. A larger board is a different game. |
| Snake | Retain. 8×8 known reachable state graph through 18 moves is an explicit bound; unbounded additional moves expand body/food state rapidly. Priority for a future change is an explicit game token rather than starting on arbitrary wasd in normal prose. |
| Mastermind | Retain. Native scorer includes all four-peg guesses in six colors for six fixed secrets, including duplicate-color scoring. More pegs/colors multiply the finite state space; a true user-selected secret rule would be a different mechanism, not additional hard-coded secrets. |
| Minesweeper | Retain with a real usability limitation: six 5×5 layouts and roughly 15 tracked compact digs. Some boards require more. Expansion should demonstrate a complete winning sequence for every board and reliable spaced/compact handling; increasing the distance cap blindly multiplies thousands of contextual rules. |
| ConnectFour | Retain. Seven moves of universally reachable boards, some deeper known states, imperfect opponent. More guaranteed moves generate rapidly growing board states; no claim of an unlimited or optimally playing game. |
| Battleship | Retain with same move-horizon caveat as Minesweeper. Six layouts, two ships; full 25-cell firing sequences would need a verified extended transition horizon, including spaced coordinates. |
| LightsOut | Retain with the 15-press horizon disclosed. All six initial patterns are solvable. A longer sequence should use a verified efficient update scheme or guarantee a solution within the horizon, not just increase a count. |
| CapitalQuiz | Retain 96 pairs. Enlarging to all national capitals needs a vetted source and explicit alternate/multi-capital naming policy (e.g. administrative vs constitutional capitals); avoid falsely judging valid names. |
| FlagQuiz | Retain 41 hand-drawn, simplified flag forms. Extra flags require individually verified geometry and accurate representation of complex symbols; do not treat a larger count as visual correctness. |
| Hangman | Retain nine built-in secret words and all a–z guesses, repeat guesses do not count twice. Arbitrary words would require an input-defined state model; more seed words alone do not add a new mechanism. |
| Nonogram | Retain recent exact 5×5 binary solution clue generator. All supplied rows may vary; it generates clues, not a puzzle solver or larger-grid editor. No duplicate change to the new experiment. |
| Tennis | Retain recent native point log and standard/practice 6/4-game set. Proper deuce/advantage/tiebreak and set winner already supported, extended tiebreak has documented relative score; match sets/services would need separate tracking. No duplicate change. |
| Tetris | Retain recent 4×4/48 command demonstration with all seven tetrominoes. Larger board, longer reachability horizon, randomizer/official rotation system are different gameplay-state complexity; no duplicate change. |
| WordSearch | Retain recent 4×4 exact two/three-letter target and four straight directions. Diagonals and larger targets would be a useful future extension with additional exact directional rules; do not duplicate the just-delivered experiment. |

## Time & place

| Experiment | Disposition and coverage rationale |
|---|---|
| DateTime | Retain current shape-based date/time highlighter. Real calendar validation is a useful next fix: 31 February may currently color as a date, and ISO dates/seconds not supported. Expiry is the existing valid-date mechanism; do not misrepresent DateTime as a full date validator. |
| Moon | Expanded from approximate phase arithmetic to official UTC phase dates. Local date can differ near midnight; only four primary phase days per lunation are annotated. |
| Timezone | Expanded quarter-hours, fixed zone source vocabulary and rollover. Date/location-based DST is still outside the font, and IST explicitly means India rather than ambiguous abbreviation resolution. |
| Expiry | Retain valid standalone ISO and dotted dates, 2025–2028; the reference date is baked at build time and must be rebuilt to move today. The font has no runtime clock; avoid claiming automated reminders or live date updating. |
| Calendar | Expanded full Gregorian 2020–2035. No country-specific holidays, live today highlight or week numbers without explicit additional date/reference data. |
| WorldMap | Retain 21 cities/23 name forms. Use verified city-center coordinates for future expansion; airport locations are not city centers, so the new airport dataset is not an appropriate substitute. |
| Timeline | Expanded exact year markers and range, removed 5-year quantization; also retains a monochrome outline fallback. A standalone number may still be a quantity, not a date. |
| AirportCodes | Expanded using verified public-domain snapshot. Name/country labels reflect served municipality/frozen data, not live schedules or operational navigation. Long labels can crowd at tight spacing. |
| Distance | Retain 20 cities and pairwise great-circle calculations. A larger geographic set needs verified city-center coordinates; pairs grow quadratically. Values are straight-line approximate distance, not route or travel time. |
| Compass | Expanded exact integer directions, retaining 16 winds. Decimal bearings and 360° remain outside scope; no navigation-use accuracy certification based on a font specimen. |
| Timetable | Retain recent 2 ascending half-hour appointments within 08:00–18:00; conflict highlighting correct within its validated grammar. Multi-event scheduling/day rollover are separate features, not duplicate change. |

## Typography & font technology

| Experiment | Disposition and coverage rationale |
|---|---|
| Kern | Expanded from classic examples to meaningful base Inter GPOS XAdvance pairs, including common accented Latin. Actual source positioning preserved, unlike blindly copying a regular spacing model onto other shapes. |
| Ligature | Retain lowercase f-sequence demonstration. It illustrates the five canonical sequences without claiming linguistic compound-boundary detection. Broader ligatures should be sourced from the actual original font feature list. |
| Guides | Retain source baseline/x-height/cap/line metrics overlays. They already follow the glyph's base advance; intentional breaks at word spaces and line ends are disclosed. |
| SelfSpecimen | Retain eight keyword demonstrations. Some fi/AV illustrations are artwork, not activated source-font ligature/kerning; this distinction should remain explicit. |
| Gradients | Retain genuine COLR v1 and dedicated COLR v0 fallback. Extending gradient words without feature novelty adds little; browser compatibility is a separate verified workflow. |
| Anatomy | Retain the standalone glyph educational diagram. More scripts require accurate typographic part labels, not copied Latin annotations onto non-Latin glyph structure. |
| FeatureExplorer | Retain six scoped tags and 16-glyph cap. New tags should use verified original source feature substitutions wherever possible, rather than describing simulated shapes as actual tag activation. |
| ModeSwitch | Retain genuine variable axis with Plain/Construction/Metrics states and exact basic Latin/digit scope, recently delivered; no duplicate changes. Accented precomposed glyphs/ligatures need accurate source metadata for construction and metrics overlays. |
| AxisDemo | Covered by the style/kerning agent. Quantized axis settings demonstrate true instanced original Inter outlines, not per-glyph live axis switching; combined settings remain outside stated bounds. |
| ZWJ | Retain explicit listed sequences and glyph-component coverage. Larger emoji support needs complete valid component and skin-tone/family combinations; unsupported codepoints may become .notdef or use platform fallback. |
| AnimatedSVG | Retain true SVG animation in supporting browsers; alternate static fallback and browser warning already implemented. More animation words do not expand browser capability. |
| VariableCOLR | Retain true native variable gradient and separate v0 fallback. Color motion depends on variation axis; no expectation that ordinary calt gives a difference at default axis. |

## Source data and practical limitations

- [OurAirports public-domain datasets](https://ourairports.com/data/) and [data dictionary](https://ourairports.com/help/data-dictionary.html). The frozen selected rows are bundled in `experiments/airport-codes/airports-open-data.json`. Runtime requires no network; regenerate the snapshot separately if needed.
- [US Naval Observatory primary moon phases](https://aa.usno.navy.mil/data/MoonPhases) and [API documentation](https://aa.usno.navy.mil/data/api). Frozen UTC dates/times for 2020–2035 are bundled in `experiments/moon/moon-phases-usno.json`.

A shaping run must contain the relevant token or point sequence, and browsers may split runs by style, font fallback or wrapping. No browser-only visuals were introduced. Further coverage should prefer native state/algorithmic mechanisms, verified data snapshots and actual original font feature behavior over speculative dictionaries or untested state-count increases.
