# Browser rendering QA

This suite uses the published static project locally over HTTP. It doesn't
change production files, contact customers, sign into accounts, or deploy.

## Reproduce

```sh
python -m pip install playwright==1.66.1 Pillow==12.1.1
python -m playwright install --with-deps chromium firefox webkit
python tests/playwright_browser_qa.py --browser chromium --out /tmp/qa-chromium
python tests/playwright_browser_qa.py --browser firefox --out /tmp/qa-firefox
python tests/playwright_browser_qa.py --browser webkit --out /tmp/qa-webkit
```

All registry specimens are opened via their actual URL. For each, the test
waits for the actual FontFace, toggles calt, compares rendered PNG pixels,
simulates a space and backspace, verifies the exact underlying text, and
checks the expected WOFF2 variant and palette metadata. Screenshots temporarily
hide just the overlaid calt switch; the entire specimen area stays visible.
Edge cases compare rapid native character insertion, paced native insertion
(with a painted frame between keystrokes), and a batch input in a freshly
loaded page. Both calt states are compared independently, so a change of
the toggle itself is not mistaken for changed glyphs. Native Safari compares
keyboard input with a fresh-page single-edit reference. Representative tests
exercise incomplete/out-of-range input, native font chart widths, palette
recolour and fallback TTF downloads, native clipboard where supported, a
mobile-sized viewport, home editor, navigation sheet and theme switch.
A visual finding is reported with images; it may be a genuine bug, an
unsupported colour technology, or a sample whose trigger hasn't fired.
Do not interpret a pixel change alone as semantic correctness. The
existing native shaping tests independently check semantic fixtures.

### Expanded editing audit

```sh
# Whole registry: enter each published specimen character by character.
python tests/playwright_browser_qa.py --browser chromium --out /tmp/qa-all-live --all-live
# Focused exact positive/negative cases in Home cards and new detail editors.
python tests/playwright_browser_qa.py --browser chromium --out /tmp/qa-focused --smoke --home-edges --new-edges
```

`--all-live` runs the full registry loop, compares the complete raw text,
both calt states against the original batch-rendered specimen, and the
render restored after switching calt off/on. True animated SVG frames are
excluded from equality, not silently counted as static passes. The report
stores per-specimen keyboard-entry wall time as a rough runner diagnostic,
not an isolated shaping benchmark or user latency measurement.

A stale Blink run is supported by a mismatch of live calt-on versus fresh
calt-on while calt-off remains identical and the ordinary off/on toggle
restores the original shape. In the 166-experiment audit there were 77
newly reproduced cases with this exact signature (32 of them had no
visible contextual substitution at all during typing). The existing
native CSS feature refresh is scoped to the 94 demonstrated experiments,
only while calt is on in Blink, and skips active composition; it does not
rewrite raw text, change selection, or synthesize glyphs. The same
refresh is used in the Home editable card and detail textarea.

Focused tests compare malformed inputs at the same font size in the four
size-switch examples (PixelCanvas, Turtle, Nonogram, WordSearch), so CSS
presentation changes aren't mistaken for GSUB effects. A positive or
negative case is not certified solely by a pixel delta: compare native
semantic tests and verify raw input round trips independently. Rerun the
whole-registry lane after adding or changing experiments.

Linux Playwright WebKit is a surrogate and the 390×844 viewport is only
responsive-layout testing, not native Safari or an iPhone.

For a separate native Safari smoke run on macOS, use the preinstalled
SafariDriver on a disposable test host. The harness enables it with
non-interactive sudo; it does not use a normal user's Safari session.

```sh
python -m pip install selenium==4.38.0 Pillow==12.1.1
python tests/safari_browser_qa.py --platform desktop --out /tmp/qa-safari
python tests/safari_browser_qa.py --platform ios-simulator --out /tmp/qa-sim
```

The simulator run selects and boots an available iPhone simulator on the
host; discovery and boot have bounded 180s/90s/300s timeouts. If native
SafariDriver or the simulator cannot start, the report
marks that lane unavailable. Native SafariDriver checks real rendering,
typing, badges and palette output bytes; its file-download payload is not
automated. A simulator is not physical iPhone certification.

The workflow runs by manual dispatch. It uses read-only repository permissions and uploads
JSON reports/failure images as short-lived artifacts, not git commits.

The final expanded-vocabulary build reproduced the same exact live/fresh and toggle-restoration mismatch in Cognates, FalseFriends, Minimal and Verbs. Their four demonstrated slugs extend the scoped native refresh to 94; the final matrix rechecks the complete registry.
