# Smart OT experiments

Fonts that react to what you type. No app, no parser — just OpenType
contextual alternates (`calt`) and colour layers (COLR/CPAL) inside the font.
The text underneath never changes: copy it, search it, turn `calt` off and it
is plain text again.

**Try them:** open `index.html` (or the GitHub Pages site) — editable sample
per experiment, group navigation, search/filter, a live palette changer that
rewrites the font's CPAL table in your browser, and the builder code for
every experiment.

> Experiments, not products. A font cannot compute, so most of these are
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

## Experiments (53)

### Early readers & writers

| Experiment | What it does | Try typing |
|---|---|---|
| **Phonics** | Grapheme teams (sh, ch, ee, oa, dž, ou) coloured as units; silent e pale. | `Sheep in the shop, cheese on toast.` |
| **Vowels** | Montessori colouring: vowels blue, consonants ink. | `Máma má mísu a táta pije čaj.` |
| **Capitals** | Lowercase sentence start flagged, sentence-end punctuation green, stray capitals pale. | `šel domů. pak spal! Šel do Prahy.` |
| **Tracing** | Grey letters with dotted stroke paths and green start dots for handwriting practice. | `mama, táta, babička` |
| **WordShape** | Ascenders blue, descenders orange, x-height ink — the sky/grass/ground model. | `The quick brown fox jumps over the lazy dog.` |
| **Rhyme** | Rhyme-capable word endings highlighted orange. | `night light bright, day way stay` |
| **Spacing** | Beginner spacing: word space ×2.2, wider sentence punctuation. | `The cat sat. Then it ran.` |
| **Syllable** | Czech syllables alternate ink/blue, incl. diphthongs and syllabic r/l. | `Babička peče buchty, Petr běží do parku.` |
| **BDPQ** | b/d/p/q redrawn as non-mirror shapes, colour-coded. | `b d p q   bd pq db qp` |

### Language learners

| Experiment | What it does | Try typing |
|---|---|---|
| **FalseFriends** | English words that betray Czech speakers flag red. | `Actually, the chef bought fabric.` |
| **Gender** | German articles coloured by gender: der blue, die red, das green. | `Der Mann und die Frau sehen das Kind.` |
| **Cases** | Czech preposition and following word ending coloured by case. | `Jdu s Petrem a s ženou domů.` |
| **Stress** | Stressed syllable of common English words turns blue. | `Photograph, photography, banana.` |
| **Pronounce** | Czech-style respelling above tricky English words. | `Though, through, enough, island.` |
| **Cognates** | English–Czech look-alike words glow green. | `Hotel, radio, telephone, taxi.` |
| **Verbs** | Irregular verb forms orange; regular -ed coloured by sound. | `walked, played, wanted, needed.` |
| **Minimal** | Minimal pairs: short i orange, long ee/ea blue (ship/sheep). | `ship / sheep    sit / seat` |
| **Translate** | Czech translation appears above the English word. | `hello world cat dog house` |

### Numbers & maths

| Experiment | What it does | Try typing |
|---|---|---|
| **Math** | Result after = is red, green when correct. | `7 + 5 = 12    7 + 5 = 13` |
| **Rounder** | Second decimal coloured by rounding direction, later digits pale. | `3.14159  2.71828  1.005` |
| **Magnitude** | Numbers coloured by magnitude: thousands blue, millions purple, billions red. | `42  12500  12500000  3400000000` |
| **Autogroup** | Long digit strings display grouped in threes; text stays raw. | `1234567  123456789012` |
| **SigFigs** | Only three significant figures stay ink; the rest go pale. | `12345  0.0042  1.2300` |
| **Scientific** | Scientific notation appears above small decimals and long round numbers. | `0.00042  4200000  299792458` |
| **Prefix** | SI-scaled value above: 1500 m shows 1.5 km. | `1500 m  500 ml  12000  1500000` |
| **FracDec** | Fraction and decimal shown above each other, both ways. | `1/2  1/3  0.5  0.125` |
| **Ratio** | Simplifiable ratios orange with simplified form above; simplest green. | `6:9 and 10:15 and 2:3` |
| **PercentBar** | Progress bar under integer percents; overflow past 100% taller and red. | `5% 25% 50% 87% 100% 150%` |
| **BaseConv** | Hex and binary literals show their decimal value above. | `0xFF 0x10 0b1010 0b1111` |
| **Checksum** | Scoped demo: known test cards/IBAN validate, altered check digit red. | `4242 4242 4242 4242` |
| **Dimensions** | Number+unit coloured by physical dimension. | `5 kg + 3 m; 90 min; 36,6 °C; 500 ml` |
| **Variables** | Formula variables keep consistent colours; words stay ink. | `x + y = z;  2x + 3y = 10` |
| **Chart** | Digits render as a linear bar chart. | `0123456789 11235813` |
| **Spark** | Digit sequences render as a sparkline. | `1357924680 1123581321` |
| **Area** | Digit sequences render as a filled area chart. | `1357924680 1123581321` |
| **LogChart** | Digits as log-scale bars. | `0123456789 11235813` |
| **Temp** | Temperature values coloured blue→red by heat. | `-5°C 8°C 18°C 27°C 36°C` |

### Writing & proofing

| Experiment | What it does | Try typing |
|---|---|---|
| **Lint** | Czech typographic checks: single-letter prepositions, double spaces, straight quotes and more flag red. | `V Praze a v Brně se to řešilo. Řekl "ahoj" , šel 3-5 km...` |
| **Proof** | Doubled words, mixed decimal separators and spacing slips flag red. | `Se se to to stalo. Cena 1.234,56 Kč.` |
| **Mask** | Every glyph renders as a dot; spaces and text layer survive. Visual only, not security. | `MojeHeslo123!` |
| **Data** | Amounts, currency and units colour with their sign; percents get a bar. | `Tržby -12,5 %, zisk 400 Kč, ztráta -400 Kč.` |
| **Redact** | Emails, phones, long digit runs and titled names render as black bars. Visual only. | `Kontakt: jan.novak@example.cz, tel +420 777 123 456` |
| **Legal** | Defined terms blue, shall/will distinguished, clause numbers marked, word-vs-digit checks. | `1.1 „Supplier“ shall deliver five (6) copies.` |
| **LocQA** | Localisation QA: placeholders blue, unmatched braces red, ALL-CAPS orange. | `Vítejte, {name}! Máte {count} zpráv. ULOŽIT SOUBOR` |
| **IBAN** | Long sequences group in fours; IBAN head and bank code blue, stray letters red. | `CZ6508000000192000145399` |
| **Medical** | Lab values green in range, red out of range (fixed demo ranges). | `Glukóza 4,8 mmol/l, glukóza 7,2 mmol/l, CRP 48 mg/l` |
| **Chess** | Algebraic notation renders as drawn figurines; castling, captures and checks marked. | `Nf3 d5 2. c4 e6 3. Nc3 Nf6 O-O` |
| **DateTime** | Valid times get a sun/moon marker, invalid times red, dates blue. | `Schůzka 9:30, film 20:45, chyba 25:70` |
| **Units** | Imperial values show a raised metric equivalent. | `6 ft, 12 in, 5 mi, 10 lb, 72°F` |
| **Typing** | Touch-typing finger-zone colours, home-row underlines, f/j bump dots. | `a s d f g h j k l ;` |
| **PWStrength** | Password character classes coloured; repeats and common sequences red. | `heslo123  Tr0ub4dor&3  aaaBBB111` |
| **SmartEdition** | Czech lint + data colouring in one feature. | `Cena 400Kč , rozsah 3-5 ks a růst 8 %.` |

### Colour

| Experiment | What it does | Try typing |
|---|---|---|
| **Colour** | Type rgb/#hex/cmyk or a colour name: the value recolours itself, conversions and swatch above. | `rgb(255,0,153) #336699 orange` |

## Building

```sh
pip install fonttools brotli
python3 src/build_all.py            # all experiments -> fonts-ttf/ + fonts/ (WOFF2)
python3 src/build_all.py --only phonics,rounder
python3 experiments/phonics/build_phonics.py --help
```

Builders take `--base`, `--out`, `--family`. The base font
(`base/SmartOT-Base.ttf`) is Inter instanced at weight 400 and scaled to
UPM 1000; builder metrics assume UPM 1000. Shared glyph/COLR helpers live in
`src/smartot_helpers.py`. The experiment registry (slug, name, group,
description, sample, keywords) is `experiments.json`, mirrored into
`index.html` so the specimen also works from `file://` — adding an experiment
means one builder folder, one registry entry, one `build_all.py` line.

Note: the palette changer and code panel use `fetch`, so they need the folder
served over HTTP (GitHub Pages, or `python3 -m http.server`). The specimen
itself works from `file://`.

## Licences

- Code (`src/`, `experiments/`, `index.html`): MIT, see `LICENSE`.
- Fonts (`fonts/`, `fonts-ttf/`, `base/`): modified Inter, SIL Open Font
  License 1.1, see `OFL.txt` and `NOTICE.md`. Recoloured downloads from the
  specimen are yours under the same licence.

Imagine any of these in your own brand font, with your palette and your
rules — that is the custom-edition conversation.
