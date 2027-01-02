# Smart OT experiments

Fonts that react to what you type. No app, no parser — just OpenType
contextual alternates (`calt`) and colour layers (COLR/CPAL) inside the font.
The text underneath never changes: copy it, search it, turn `calt` off and it
is plain text again.

**Try them:** open `index.html` (or the GitHub Pages site) — editable sample
per experiment, group navigation, search/filter, a live palette changer that
rewrites the font's CPAL table in your browser, and the builder code for
every experiment.

> Experiments, not products. Fonts are not general-purpose calculators; most are
> pattern tables: dictionaries, enumerated values, fixed ranges. Anything
> outside the table simply does nothing. No support, no promises — but the
> code is here, so fork away.

## How it works

Each experiment is a copy of the base font plus:

1. **Twin glyphs** — recoloured / annotated / substituted copies of glyphs
   (e.g. `e.blue`, or a first letter carrying a small translation above it).
2. **calt rules** — contextual substitutions that swap twins in when the
   surrounding glyphs match a pattern. Multi-stage effects use named lookups
   in application order; state propagates glyph to glyph through invisible
   twins. Many features appear only once a following space or punctuation
   confirms a word/number boundary.
3. **COLR/CPAL** — colour layers over palette entries. Recolouring a font is
   rewriting a handful of RGBA records, which is what the specimen's palette
   changer does live (with checksum fix-up and a FontFace reload).

Where COLR is unsupported, most experiments fall back to monochrome twins —
substitution still happens, colour flagging disappears.

## Experiments (188)

Stretching the technology: interpreters, automata, physics and materials in a font.

### Expressive type

| Experiment | What it does | Try typing |
|---|---|---|
| **Emphasis** | *word* spans and ALL-CAPS words render extra-bold (wght 800 twins); asterisks dim. | `This is *really* important, NEBOJ se!` |
| **HeadingOptical** | # lines become headings: opsz 32 + wght 700 twins, slightly larger; # dims. | `# Chapter heading` |
| **QuoteSlant** | Quoted text slants like italic (shear twins); quote marks dim. | `Řekl „ahoj světe“ nahlas.` |
| **WhisperShout** | Lowercase words whisper light (300), ALL-CAPS shouts black (900), MixedCase regular. | `ticho prosím POZOR MixedCase klid` |
| **Urgency** | Urgent words (EN + CZ) swell wght 800 expanded, calm words shrink wght 300 condensed. | `urgent: send it now, deadline today. relax, later, calm.` |
| **Volume** | Exclamation marks turn up the weight: word! 600, word!! 750, word!!! 900; stretched words (nooo) 800. | `yes! yes!! yes!!! nooo pleeease` |
| **Era** | Years wear their age: before 1900 light and small, 1900s regular, 2000s semibold, 2020s extra-bold. | `1348  1918  1989  2010  2026` |
| **QuestionDoubt** | Doubt words (maybe, perhaps, asi, možná…) and every ? lean light and slanted (wght 300, shear); other words stay upright. | `maybe perhaps possibly? asi možná?` |
| **Formality** | Formal words stand wide and semibold (wght 600, opsz 32, expanded); slang squeezes in light and condensed. | `therefore sincerely vážený / yeah gonna lol jo hele fakt` |
| **ReadingLevel** | Short words (≤3 letters) light, long words (9+) semibold mono-spaced; mid-length regular — length you can see. | `a cat sat, photosynthesis complicated` |
| **Gravity** | Letters of a word fall lower and tip further, accelerating, glued punctuation included; next word restarts on the baseline. | `Everything falls down eventually.` |
| **PathWriter** | User-entered direction arrows steer upright text along a continuous rail with real GPOS cursive attachment and bounded GSUB states. | `path[Hello ↗world ↘again]` |
| **Wave** | Text rides a continuous sine wave; an exclamation mark raises the amplitude, only . and ? calm it. | `Calm sea. Suddenly huge! Ride it home.` |
| **Erosion** | The word time (or Czech čas) wears away each time it returns — lighter, paler, jittering apart — until the fifth is barely there; both share one count. | `time time time time` |
| **Melt** | Words sag, squash, warm to ember orange and grow amber drips as they go, vowels melting first; the next word starts solid. | `Warm sunshine slowly melts frozen butter and honey.` |
| **Freeze** | Words frost over as they go: letters turn paler and bluer and grow crystalline spikes, the next word starting unfrozen. | `Winter frost slowly freezes everything solid and silent.` |
| **Burn** | Words char from the edges in — ember first and last letters, near-black centres — and the fire dies word by word into ash grey. | `Fire catches dry timber, flames climb higher, then only grey ash remains.` |
| **Sprout** | Seventy-four English and Czech spring and nature words turn green and grow shoots and roots; every other word stays plain. | `Spring rain, seeds sprout; jaro, semínko, květ, včela.` |
| **Wind** | A sentence leans further right with every word as the wind picks up, commas gust, and a full stop calms it back upright. | `A breeze, then gusts bend the trees. Calm again, briefly.` |
| **Echo** | Every letter carries two smaller, fainter copies of itself stacked above, so each word echoes twice above itself. | `Hello, hello. The canyon answers softly.` |
| **Buoyancy** | Narrow letters float up, wide letters sink below the baseline — height by letter width, digits included. | `Little fish float, warm mammals sink below.` |
| **Bounce** | Text rides a bouncing-ball baseline that settles flatter with every bounce, then a full stop drops a fresh ball. | `Boing, boing, lower, lower, still. Again, softer, softer.` |
| **Weather** | rain: snow: wind: sun: — the forecast changes the following sentence. | `rain: the street shines.` |
| **Tide** | high: low: rising: falling: — text rides the tide curve. | `high: boats float home.` |
| **Dream** | Each sentence drifts, pales and melts as it lengthens; a full stop wakes it. | `The corridor kept stretching and the doors forgot their names. Awake.` |
| **HeavyLight** | Heavy words sink dark and bold; light words float pale. | `lead stone debt, feather hope breeze` |
| **TimeTravel** | 1450: 1890: 1960: 1984: — following text wears that era. | `1450: old words here.` |
| **Fireworks** | Every typed character launches a colour burst above it; ! is the grand finale. | `Wow! Yay!` |

### Math & computation

| Experiment | What it does | Try typing |
|---|---|---|
| **Circuit** | Live Boolean gate schematics with numbered high/low pins; a chain propagates output state to the next gate in GSUB. | `AND(1,0)>NOT()>OR(1)` |
| **Math** | Guess the result after =: red while wrong, green when correct — including large multiplication by a single digit, checked column by column. Exact division checks divisors 1–12 and quotients 0–12. | `1508 x 9 = 13572` |
| **Carry** | Add two equal-width 1–5 digit operands: answer drawn beneath the second operand, outgoing carry marked above each column. | `add[7382+4956]` |
| **Equation** | Inline scripts, radicals with extending rules and genuinely stacked, GPOS-anchored fractions. | `x^2 + a_1; sqrt(x^2+y^2); frac(a+b,c+d)` |
| **FracDec** | Fraction and decimal shown above each other, both ways, negatives included. | `1/2  -1/3  0.5  -0.125` |
| **Ratio** | Simplifiable ratios orange with simplified form above; simplest green. A leading minus is kept: -6:9 shows -2:3. | `-6:9 and 10:15 and -2:3` |
| **BaseConv** | Hex, binary and octal literals show exact decimal values above. | `-0xFF 0b1010 0o377.` |
| **Variables** | Formula variables keep consistent colours, Greek included; words stay ink. | `α + β = γ;  θ = 2λ` |
| **Spreadsheet** | Two-cell spreadsheet: A1=5 B1=3 SUM(A1:B1) evaluates in a pill above. | `A1=5 B1=3 SUM(A1:B1)` |
| **Life** | A row of 10 Game of Life cells evolves above itself, three generations stacked, green blocks and faint dead frames. Needs a space or punctuation after the row. | `...###....!` |
| **Brainfuck** | Tiny Brainfuck interpreter: + - > < . on a 2-cell tape, output digits above each dot. Needs a space or punctuation after the program. | `++++.>++.;` |
| **Sort** | Digits 1–4 bubble-sort above the numbers, one bar row per swap; sorted 1234 is a single green row. Needs a space or punctuation after. | `3142, 2413.` |
| **Quine** | Type quine and a panel appears above it showing an excerpt of the font's own builder, plus a mini specimen. | `quine ` |

### Data & graphics

| Experiment | What it does | Try typing |
|---|---|---|
| **PercentBar** | Progress bar under integer percents; overflow past 100% taller and red. | `5% 25% 50% 87% 100% 150%` |
| **Chart** | Digits render as a linear bar chart. | `0123456789 11235813` |
| **Spark** | Digit sequences render as a sparkline. | `1357924680 1123581321` |
| **Area** | Digit sequences render as a filled area chart. | `1357924680 1123581321` |
| **Data** | Amounts, currency and units colour with their sign; percents get a bar. | `Tržby -12,5 %, zisk 400 Kč, ztráta -400 Kč.` |
| **Colour** | Web-safe rgb/#hex/cmyk or a lowercase colour name — English or Czech — recolours itself, conversions above. | `#336699  / rgb(255,0,153)  / červená` |
| **Contrast** | Hex colour pairs show their WCAG contrast verdict and ratio above. | `#777777 on #FFFFFF #555/#FFF` |
| **CSVChart** | label,number pairs grow columns above the numbers on a fixed 0–100 scale; proportional heights, colour buckets by tens. | `Jan,10 Feb,40 Mar,70 May,100` |
| **DataPlot** | Closed integer expressions become inline bars, sparklines or percentage rings. Inspired by [Datatype](https://franktisellano.github.io/datatype/), independently built. | `bars[20,55,80] line[10,40,25] ring[73]` |
| **PixelCanvas** | Draw an 8 × 8 image from 64 digits (four colours), with contextual glyphs rather than a pre-drawn image. | `pix[00033000/00333300/00333300/11033110/21111112/22211222/00233000/00033000]` |
| **Turtle** | F/L/R commands propagate position and heading on a 7×7 grid, drawing one continuous path entirely in glyphs. | `turtle[FFLFRF]` |
| **HashIdenticon** | Type a username and its deterministic 5×5 mirrored identicon appears above it, GitHub-avatar style. | `daniel daniek alice bob` |
| **Apps** | Type word, excel, figma or .docx and that app window draws above. | `word excel figma terminal` |
| **RemoteControl** | Type remote buttons and a TV remote draws above, tracking power, volume and channel. | `power ch+ ch+ vol+ vol+ 5 ok` |

### Typography & font technology

| Experiment | What it does | Try typing |
|---|---|---|
| **Kern** | Highlight 3,775 meaningful actual Inter kerning pairs across Latin-1/Extended-A and common punctuation; original positioning remains unchanged. | `AV VA AW WA To Ta Ly Yo r.` |
| **Ligature** | fi, fl, ff, ffi and ffl sequences glow green as units. | `office waffle cliff fluffy` |
| **Guides** | Baseline, x-height, cap, ascender and descender lines through every glyph. | `Hamburgefonstiv Agjpqy 123` |
| **SelfSpecimen** | A feature list that demonstrates itself: ligature, kerning, tabular, fractions, smallcaps, colour, smart. | `ligature kerning tabular fractions smallcaps colour smart` |
| **Gradients** | Real COLR v1 linear-gradient fills: the words chrome, sunset and glass wear their gradients, ==spans== too (==c: ==s: ==g:). | `chrome sunset glass ==c:METAL== ==sunset sky== ==g:ice cold==` |
| **Anatomy** | Any lone letter, digit or symbol — a, R, 8, &, ? — grows a labelled anatomy diagram above itself: stem, bowl, counter, terminal, tail, dot… | `a R 8 & ` |
| **FeatureExplorer** | Type an OpenType feature tag, then a sample, and the sample demonstrates it: liga, frac, smcp, onum, tnum, ss01. | `liga office waffle \| frac 12/34 \| smcp Hello World` |
| **ModeSwitch** | The real MODE variation axis switches between plain type, actual outline points and measured spacing via GSUB FeatureVariations. | `Ag Qy 123` |
| **AxisDemo** | Type an axis setting like wght=700 or opsz=32 and the next word wears it, the spec itself turning blue. | `wght=900 Black / opsz=32 Optical` |
| **ZWJ** | Emoji components joined by a zero-width joiner compose single glyphs: mechanic, artist, rainbow flag, family, badge letters. | `👨‍🔧 👩‍💻 🧑‍🎨 🏳️‍🌈 a‍★` |
| **AnimatedSVG** | Five words whose letters actually move — wave, spin, pulse, bounce, rainbow — animated by SVG inside the font file. | `wave spin pulse bounce rainbow` |
| **VariableCOLR** | A true variable font whose blue-violet-red gradient moves with the weight: the colour band shifts as weight changes. | `Gradient` |

### Games & puzzles

| Experiment | What it does | Try typing |
|---|---|---|
| **Chess** | Algebraic notation renders as drawn figurines; castling, captures and checks marked. | `Nf3 d5 2. c4 e6 3. Nc3 Nf6 O-O` |
| **FEN** | Chess board drawn above a FEN string or fen: code (8 table positions). | `fen:start` |
| **Sudoku** | 9-digit rows in grid cells; duplicate digits in the row flag red. | `530070000 / 112233445` |
| **Wordle** | Any five-letter ASCII GUESS/ANSWER pair scores green/yellow/grey with exact duplicate accounting. | `CRANE/SLATE SPEED/ERASE` |
| **Maze** | 121 seed forms, including maze:1–99 and the original 1–20, maze and labyrinth, generate verified solvable 9×9 mazes. | ` 7  13  maze ` |
| **TicTacToe** | Play tic-tac-toe against the font: type your moves as digits 1–9 and it replies as O with perfect play — it never loses. | `529` |
| **Snake** | A playable Snake game in the font: steer with w a s d, every letter carries the 8×8 board after that move, eat apples, do not crash. | `ddwwaass` |
| **Mastermind** | Crack the font’s secret four-colour code: seed digit 1–6, guess with colour letters R G B Y O P, pegs score every guess. | `3RGBY / 3RRGB` |
| **Minesweeper** | Seed digit 1–6 lays five mines on a 5×5 board above it; type coordinates like c3 to dig, numbers count neighbouring mines. | `3c3a1e5 1a1` |
| **ConnectFour** | Type column digits 1–7 and red discs drop; the font replies in yellow after every move, board above every digit. | `444 / 4235` |
| **Battleship** | Seed digit 1–6 hides two ships on a 5×5 sea above it; type coordinates to fire, red hits, pale misses, sink both to win. | `3b5c5d5d4e4` |
| **LightsOut** | Seed digit 1–6 lights a 5×5 grid above it; press cells by coordinate to toggle them and their neighbours, all off wins. | `3c3a1e5` |
| **CapitalQuiz** | Type France = Paris and the whole line turns green if the capital is right, red if it is any other word (96 country/capital pairs). | `France = Paris / Spain = Lisbon` |
| **FlagQuiz** | Type a country name or code (France, france, FR) and its simplified flag flies above the word (41 flags). | `France Germany Japan` |
| **Hangman** | A playable Hangman game: seed digit picks a secret word, guess letters, gallows draws above. | `9etaoin` |
| **Nonogram** | A 5 × 5 binary grid calculates each row and column’s run clues through contextual substitutions and two-dimensional GPOS. | `nono[01010/11111/10101/11111/01010]` |
| **Tennis** | Log A/B point winners for a standard six-game set or shorter practice set. The font computes the game, deuce/advantage, tiebreak and set winner. | `tennis[AAAABBBBAB]` |
| **Tetris** | Play a 4×4 falling-block game with seven tetrominoes, rotation, collisions, row clears and a six-line goal; entirely native glyph states. | `tetris[HH]` |
| **WordSearch** | Any two- or three-letter term in a 4×4 grid; matches in all four straight directions highlighted using contextual comparisons. | `find[CAT]:CATX/ABCT/TAXA/XCAT` |
| **Breakout** | Play Breakout: a/d move the paddle, s stays, bricks break. | `adasddaaaadsdaas` |
| **Flappy** | Play Flappy: f flaps, s glides, thread the pipes. | `sssffssfffsssfsf` |
| **Runner** | Play Runner: a/d change lane, w jumps, dodge the blocks. | `aaawdwwdadsswswa` |
| **Platformer** | a/d move, w jump: collect coins, stomp the enemy, cross pits and reach the flag. | `dddwdddddd` |
| **MarbleRun** | a/d tilt, s drop: roll the marble through ramps, loop, funnel and lift to the cup. | `ddddddddd` |

### Numbers & conversions

| Experiment | What it does | Try typing |
|---|---|---|
| **Rounder** | Decimals display rounded to 2 places, including integer overflow; extra digits vanish, copy keeps full precision. | `3.14159  9.996  99.999` |
| **Magnitude** | Numbers coloured by digit count: thousands blue, millions purple, billions red. | `42  12500  12500000  3400000000` |
| **Autogroup** | Long digit strings display grouped in threes; text stays raw. | `1234567  123456789012` |
| **SigFigs** | First three significant figures stay ink; the rest, incl. trailing zeros, go pale. | `12345  0.0042  1.2300` |
| **Scientific** | Scientific notation appears above small decimals and long round numbers, negatives included. | `0.00042  -420000.` |
| **Prefix** | SI-scaled value above: 1500 m shows 1.5 km, -1500 m shows -1.5 km. | `-1500 m  500 ml  12000` |
| **Dimensions** | Number+unit coloured by physical dimension. | `5 kg + 3 m; 90 min; 36,6 °C` |
| **Temp** | Temperature values coloured blue→red by heat. | `-5°C 8°C 18°C 27°C 36°C` |
| **Units** | Imperial values show a raised metric equivalent. | `6 ft, 12 in, 5 mi, 10 lb, 72°F` |
| **Shoes** | EU shoe size (36-48, halves too) shows men's US/UK equivalents above. | `EU 42, EU42.5, EU 45` |
| **Aspect** | Resolution shows its aspect ratio above: 1920x1080 -> 16:9. | `1920x1080 1024x768` |
| **Paper** | Paper size shows millimetres above: A4 -> 210x297 mm. | `A4  A3  Letter  Legal` |
| **Pace** | Pace shows km/h above; heart rate coloured by zone. | `5:30/km 150 bpm 185 bpm` |
| **Tempo** | Tempo shows ms per beat and per eighth note above. | `72 BPM 120 BPM 174 BPM` |
| **Recipe** | US recipe quantities show metric above; bare fractions doubled. | `1 cup 2 tbsp 350°F 3/4` |
| **MagnitudeWeight** | Numbers get bolder by size: thousands wght 600, millions wght 800. | `42  850  12500  12500000` |
| **PriceWeight** | Prices get heavier as they get bigger: under 100 light, hundreds semibold, thousands bold, ten-thousands black. | `50 Kč  500 Kč  5000 Kč  50000 Kč` |
| **TemperatureWeight** | Temperatures step by heat: freezing light-condensed, cool regular, warm semibold, hot black-expanded. No colour. | `-5°C  8°C  21°C  36°C` |
| **PricePerUnit** | Pack quantity and price show the unit price above: 500 g 89 Kč -> 178 Kč/kg. | `500 g 89 Kč, 750 ml 59 Kč` |
| **ScaleBar** | Architectural scale plus a measurement on the drawing shows the real length above: 1:50 4 cm -> 2 m. | `1:50 4 cm, 1:100 7,5 cm` |
| **RecipeScale** | for 8: or for a wedding: rescales a fixed recipe above. | `for 8: 200 g flour, 2 eggs, 1 cup milk` |

### Writing & proofing

| Experiment | What it does | Try typing |
|---|---|---|
| **Rewrite** | User-selected single-character substitution: a two-pass GSUB machine draws replacements on the original text (visual only, not redaction). | `rewrite[/>-\|2026/12/30]` |
| **Lint** | Czech typographic checks: single-letter prepositions, double spaces, straight quotes and more flag red. | `V Praze a v Brně se to řešilo. Řekl "ahoj" , šel 3-5 km...` |
| **Proof** | 155 repeated-word cues across ten languages, mixed decimal separators and spacing slips flag red. | `the the cat, der der Hund` |
| **Mask** | Every glyph renders as a dot; spaces and text layer survive. Visual only, not security. | `MojeHeslo123!` |
| **Redact** | Emails, phones, long digit runs and titled names render as black bars. Visual only. | `Kontakt: jan.novak@example.cz, tel +420 777 123 456` |
| **Legal** | 120 number-word spellings for 0–10 across twelve languages, plus defined-term and modal-verb cues. | `1.1 „Supplier“ shall deliver / fünf (6), cinco (5), quatre (4).` |
| **LocQA** | Localisation QA: placeholders blue, unmatched braces red, ALL-CAPS orange. | `Vítejte, {name}! Máte {count} zpráv. ULOŽIT SOUBOR` |
| **Haiku** | English haiku lines count their syllables, green 5✓/7✓ verdicts, red cross on a miss. End lines with punctuation for the verdict. | `mist on the river,` |
| **Highlighter** | ==marked text== gets a translucent, hand-drawn marker band behind it; ==p: ==g: ==b: pick pink, green or blue. | `Read ==this== first, ==p:check date==, ==g:tick it off==.` |
| **Entities** | Dates, times, money, e-mails, URLs, phone numbers, percentages and capitalised names each get their own highlight band. | `Tuesday 15 January 2027, 9:30, Anna Novak, €1,250, 12.5%` |
| **Icons** | A small drawn icon appears before recognised entities: envelope for e-mail, handset for phone, pin for an address, person for a name. | `Jane Smith · jane@mail.com · +420 777 123 456` |
| **Rarity** | Illustrative English word-commonness bands: listed common words pale, unknown words magenta. | `the people of the city have a good house and time, serendipity, zephyr!` |
| **LieDetector** | Hedging words shift, pale and sweat: maybe, honestly, trust me. | `Maybe honestly, trust me, it was probably fine.` |
| **Memory** | Listed words repeated in a row grow bolder each return: home home home. | `home home home home` |
| **ApologyMeter** | sorry scales with sincerity: sorry not sorry is tiny, truly sorry is huge. | `sorry not sorry` |

### Code & markup

| Experiment | What it does | Try typing |
|---|---|---|
| **Nested** | Bounded three-level bracket matching in GSUB; unclosed and mismatched brackets turn red and underline. | `x = ([a + (b × c)])` |
| **Syntax** | 99 selected programming keywords, string/number/comment cues, selected Latin accents in strings/comments. | `def greet(name): return "hi " + name  # say hi` |
| **Markdown** | Markdown source restyled in place: headings bigger, **bold** faux-bold, `code` banded, list markers orange. | `` **Bold**, `code`, - item, # heading `` |
| **Log** | 16 uppercase log severity aliases coloured, timestamps dimmed. | `08:52:43 ERROR connection failed, 08:52:44 INFO retrying` |
| **Diff** | Diff colouring: +/− lines green/red (spaced or real +added/−removed at line start), @@ hunks purple, file headers bold. | `@@ -1,2 +1,2 @@ -old line +new line` |
| **SemVer** | Version segments coloured major/minor/patch; prerelease orange, build metadata grey. | `v1.4.2 2.0.0-rc.1+build.5` |
| **CodeMono** | `backtick spans` render monospaced (uniform advance, wght 500); backticks dim. | `` Run `npm install` then `x = 42`. `` |

### Identifiers & encodings

| Experiment | What it does | Try typing |
|---|---|---|
| **Checksum** | Real Luhn check for any 13–19 digit card number: final digit green if the checksum passes, red if it fails. | `4242 4242 4242 4242` |
| **IBAN** | Czech IBANs group in fours with the country head blue; no checksum validation. | `CZ6508000000192000145399` |
| **PWStrength** | Password character classes coloured; repeats and common sequences red. | `heslo123  Tr0ub4dor&3  aaaBBB111` |
| **IPGuard** | IPv4 octets, MAC pairs and UUID groups coloured; invalid octet over 255 red. | `192.168.0.1 10.0.0.256` |
| **Morse** | Morse dot/dash pattern in blue above every letter, digit, . , ? and ä ö ü ß ñ, always on. | `sos 123 help radio` |
| **Braille** | Braille 2x3 cell above every letter: raised dots ink, empty pale. | `braille reads` |
| **QR** | Real scannable QR codes above twelve typed payload words (qr:displaay, qr:wifi...). | `qr:displaay` |
| **Barcode** | Any EAN-13 renders its real barcode above; check digit green when valid, red when not. | `EAN 5901234123457` |
| **Stego** | Typed text secretly carries HELLO in near-identical variants; a question mark makes the font confess its bits. | `the forest sleeps?` |

### Time & place

| Experiment | What it does | Try typing |
|---|---|---|
| **DateTime** | Valid times get a sun/moon marker, invalid times red, dates blue. | `Schůzka 9:30, film 20:45, chyba 25:70` |
| **Moon** | 792 official primary lunar-phase UTC dates from USNO, 2020–2035, draw the phase disc. | `2026-01-03, 2026-01-18, 2026-01-26` |
| **Timezone** | Quarter-hour clock conversions from six explicit fixed-offset source zones, including India/Nepal, with ±1-day rollover markers. | `Call at 14:00 CET sharp.` |
| **Expiry** | Expiry dates colour by distance from 30 Dec 2026 (the baked reference date): past red, within 30 days amber, later green. Rebuild with `--reference YYYY-MM-DD` on the Expiry builder to move the reference. | `Best before 12.11.2026, 15.1.2027, 2027-06-20.` |
| **Calendar** | Mini month grid above exact year-month, 2020–2035 (192 months); weekends tinted. | `2026-01` |
| **WorldMap** | Type a city and a dotted world map appears above it, red dot where the city is. | `Praha, London, New York, Tokyo` |
| **Timeline** | Years plot on the same 1900–2050 axis with exact yearly markers. | `1969 1989 2004 2026` |
| **AirportCodes** | 1,154 listed IATA airport codes show served municipality/country (OurAirports public-domain 2026-12-30 snapshot plus curated forms). | `PRG LHR JFK` |
| **Distance** | Type Prague-Berlin and the distance and bearing appear above it (20 European cities, all pairs). | `Prague-Berlin / Paris-London` |
| **Compass** | Every integer bearing 0–359° or one of 16 uppercase winds draws a compass rose. | `45° SW 135° NE` |
| **Timetable** | Two half-hour appointments on an 08:00–18:00 timeline; conflicting blocks hatch. | `day[08:00-10:30,09:30-11:00]` |
| **PragueMap** | Type Prague place names and a stylised map draws above, routing between them. | `Castle Charles Bridge Old Town` |
| **HistoryYear** | Type a year and the font tells you what happened, from 776 BC to today. | `44 BC 1348 1969 1989` |

### Science & reference

| Experiment | What it does | Try typing |
|---|---|---|
| **Medical** | Lab values green in range, red out of range (fixed demo ranges). | `Glukose 4,8 mmol/l / cholestérol 6,1 mmol/l / Hämoglobin 145 g/l` |
| **Elements** | Element symbols coloured by group with atomic number above; formulas chain. | `H2O NaCl C6H12O6 Fe Au` |
| **DNA** | Base letters coloured in sequence runs; start and stop codons framed. | `ATGACGTACGTAA` |
| **Allergen** | EU 14 allergens in Czech and English ingredient text flag red underlined. | `Ingredients: wheat flour, milk, egg, sugar, sesame, salt.` |
| **Chords** | Chord names coloured by quality: major blue, minor purple, 7th orange, maj7 teal, dim/aug red, sus green. | `C Am F G7 Cmaj7` |
| **ABCMusic** | Typed notes render on a treble staff above the text; rhythm ignored. | `C D E F G A B c` |
| **Periodic** | Element symbol summons a mini periodic table above it, its cell highlighted. | `H He Fe Cu Au` |
| **Heartbeat** | 72 bpm, resting, running, panic — ECG trace and zone above. | `62 bpm resting` |
| **Fossil** | Species sink into strata with era and age above: trilobite, mammoth. | `trilobite stegosaurus mammoth` |

### Reading & languages

| Experiment | What it does | Try typing |
|---|---|---|
| **Phonics** | 41 spelling teams recognised across English, Czech, German, Spanish, Polish, Dutch, Italian and Portuguese; final silent-e cue. | `mein Freund, la llave, el perro.` |
| **Vowels** | 609 supported orthographic vowel glyphs turn blue, including extended Latin, Greek and modern Cyrillic letter families. | `Schön, niña, façade, Łódź` |
| **Capitals** | Lowercase sentence start flagged (incl. after Spanish ¡ ¿), sentence-end punctuation green, stray capitals pale. | `Šel domů. pak spal! Šel do Prahy. ¡hola! ¿qué tal?` |
| **Tracing** | Lowercase a–z dotted stroke paths with green start dots; capitals/diacritics grey. | `mama, táta, babička` |
| **WordShape** | Ascenders blue, descenders orange, x-height ink — the sky/grass/ground model. | `The quick brown fox jumps over the lazy dog.` |
| **Rhyme** | 39 common spelling-based word endings highlighted orange. | `night light bright, day way stay` |
| **Spacing** | Beginner spacing: word space ×2.2, wider sentence punctuation. | `The cat sat. Then it ran.` |
| **Syllable** | English, Spanish and Czech syllables alternate ink/blue, incl. diphthongs and syllabic r/l. | `Banana, syllable, / Mañana, gracias, / Babička, Petr` |
| **FalseFriends** | 77 English false-friend warning cues for Czech, German, Polish, Spanish and French readers. | `Actually, the chef bought fabric.` |
| **Gender** | 44 determiners and articles coloured by a fixed gender cue across nine European languages. | `El hombre y la mujer, le chat et la maison, ten pes a ta kočka.` |
| **Cases** | 26 Czech prepositions and immediately following word-ending cues for four grammatical cases. | `Jdu s Petrem a s ženou domů.` |
| **Stress** | 335 listed English words with orthographic stress spans highlighted blue. | `Photograph, photography, banana.` |
| **Pronounce** | 139 fixed rough Czech-style respellings of tricky English words. | `Though, through, enough, island.` |
| **Cognates** | 144 selected English–Czech or broadly international look-alike word cues glow green. | `Hotel, radio, telephone, taxi.` |
| **Verbs** | 188 listed irregular English past forms and 148 regular -ed forms colour by one pronunciation. | `went, saw, walked, wanted.` |
| **Minimal** | 59 English and Czech listed short/long vowel spelling cues. | `byt / být    dal / dál / pas / pás    ship / sheep` |
| **Translate** | 627 authored English-to-Czech single-word glosses appear above the word. | `hello world cat dog house` |
| **Typing** | Touch-typing finger-zone colours, home-row underlines, f/j bump dots. | `a s d f g h j k l ;` |
| **Homophones** | 38 English confusion sets, 83 lexical entries with colour and short meaning hints. | `Their house is over there; they're home.` |
| **Pinyin** | 74 supported tone-bearing or neutral Mandarin Pinyin letters coloured by tone, including syllabic n/m and ê forms. | `mā má mǎ mà ma — Nǐ hǎo!` |
| **Phrasebook** | 148 exact English travel/conversation phrases receive Czech interlinear glosses. | `where is the station.` |
| **LanguageID** | A flag chip — EN, CZ, DE, FR, ES, PL, IT, PT or NL — marks the first characteristic word from a 72,000-spelling discriminative vocabulary. | `Bonjour, merci beaucoup. Děkuji, dnes jsem velmi rád.` |
| **Accent** | czech: french: texan: — following text respells itself by accent rules. | `czech: we think well.` |

## Building

```sh
pip install fonttools brotli segno
python3 src/build_all.py            # all experiments -> fonts-ttf/ + fonts/ (WOFF2)
python3 src/build_all.py --only phonics,rounder
python3 experiments/phonics/build_phonics.py --help
```

Builders take `--base`, `--out`, `--family`. The base font
(`base/SmartOT-Base.ttf`) is Inter instanced at weight 400 and scaled to
UPM 1000; builder metrics assume UPM 1000. The Variable axes group also needs
`base/Inter-Variable.ttf` (Inter variable, OFL, from google/fonts) — calt
cannot move variation coordinates, so those experiments instance duplicate
glyph sets at axis values and substitute them in context. The QR builder
needs `segno` at build time. Shared glyph/COLR helpers live in
`src/smartot_helpers.py`. The experiment registry (slug, name, group, tech, description, how, limits,
sample, keywords) is `experiments.json`, mirrored into
`index.html` so the specimen also works from `file://` — adding an experiment
means one builder folder, one registry entry, one `build_all.py` line.

Note: the palette changer and code panel use `fetch`, so they need the folder
served over HTTP (GitHub Pages, or `python3 -m http.server`). The specimen
itself works from `file://`.


## Prior art

Several ideas here have well-known predecessors, and they deserve the credit
for getting there first:

- [Chartwell](https://typographica.org/typeface-reviews/chartwell/) by Travis
  Kochel (2011) — charting fonts that turn typed numbers into bar, line and
  pie charts.
- [Libre Barcode](https://github.com/graphicore/librebarcode) — barcode fonts
  for Code 39, Code 128 and EAN-13.
- [qr-font](https://github.com/jimparis/qr-font) by Jim Paris — a QR code
  generator inside a TrueType font.
- [FENwright](https://philatype.github.io/fenwright/) — a FEN-to-chessboard
  font that renders a chess position from its notation.

This collection is a sketchbook exploring the same territory; where an
experiment overlaps with the work above, the earlier project is the reference
implementation.

## More interesting fonts

Related experiments worth exploring, with thanks to Rainer Erich
Scheichelbauer for the pointers:

- [Variable Font Math](https://lorp.github.io/variable-font-math/) — maths
  typeset and computed through variable font axes.
- [Shellvetica](https://eieio.games/shellvetica/) — a tiny operating system
  that runs inside a font.
- [Smart Fonts](https://taylor.fyi/smartfonts/) by Taylor — a separate project with a similar name; fonts that do
  things when you type.
- [TexFont](https://theblazehen.github.io/texfont/) — a font that typesets
  LaTeX.
- [Kol-Ot](https://kol-ot.com/) — a Hebrew font that shows how words sound.
- [Two Ring](https://behdadesfahbod.github.io/2ring/) by Behdad Esfahbod —
  a universal Turing machine inside a font.

## Licences

- Code (`src/`, `experiments/`, `index.html`): MIT, see `LICENSE`.
- Fonts (`fonts/`, `fonts-ttf/`, `base/`): modified Inter, SIL Open Font
  License 1.1, see `OFL.txt` and `NOTICE.md`. Recoloured downloads from the
  specimen are yours under the same licence.

Imagine any of these in your own brand font, with your palette and your
rules — that is the custom-edition conversation.
