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
checks the expected WOFF2 variant and palette metadata. Representative tests
exercise incomplete/out-of-range input, native font chart widths, palette
recolour and fallback TTF downloads, native clipboard where supported, a
mobile-sized viewport, home editor, navigation sheet and theme switch.
A visual finding is reported with images; it may be a genuine bug, an
unsupported colour technology, or a sample whose trigger hasn't fired.
Do not interpret a pixel change alone as semantic correctness. The
existing native shaping tests independently check semantic fixtures.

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
host. If native SafariDriver or the simulator cannot start, the report
marks that lane unavailable. Native SafariDriver checks real rendering,
typing, badges and palette output bytes; its file-download payload is not
automated. A simulator is not physical iPhone certification.

The workflow runs on the isolated `dot/browser-qa-20261230` branch or by
manual dispatch. It uses read-only repository permissions and uploads
JSON reports/failure images as short-lived artifacts, not git commits.
