#!/usr/bin/env python3
"""SmartOT Log: log-line levels and timestamps coloured in the font
(calt + COLR). The text layer is untouched.

- ERROR / FATAL red on a pale red band, WARN / WARNING orange,
  INFO blue, DEBUG grey. Exact uppercase whole words only: word
  characters after the first are pre-marked .safe, so "ERRORS" and
  "xERROR" stay plain, and a level at the very end of a shaping run
  needs a following boundary glyph (space, ], :, ...) to trigger.
  Lowercase levels are not recognised.
- Timestamps HH:MM:SS (with optional .milliseconds) and dates
  YYYY-MM-DD dimmed slate. The pattern is purely shape-based, so a
  ratio like 12:34:56 in prose dims too; digit ranges are not checked
  (99:99:99 dims happily).
- Square brackets dimmed wherever they appear, including in the
  message text -- the font cannot tell a [tag] from a [list].
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, glyph_for, composite, rect_glyph,
                             set_colr, rename, fea_class)

RED = (0xD9, 0x2B, 0x2B, 0xFF)
PINK = (0xFF, 0xD9, 0xD9, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
BLUE = (0x00, 0x57, 0xB8, 0xFF)
GREY = (0x6B, 0x72, 0x80, 0xFF)
SLATE = (0x8A, 0x94, 0xA6, 0xFF)
PALETTE = [RED, PINK, ORANGE, BLUE, GREY, SLATE]
I_ERR, I_PINK, I_WARN, I_INFO, I_DBG, I_DIM = range(6)

LEVELS = [("ERROR", "err"), ("FATAL", "err"),
          ("WARNING", "warn"), ("WARN", "warn"),
          ("INFO", "info"), ("DEBUG", "dbg")]
LEVEL_IDX = {"err": I_ERR, "warn": I_WARN, "info": I_INFO, "dbg": I_DBG}


def build_log(base_path, out_path, family):
    f = load(base_path)
    layers = {}

    def twin(g, suffix, idx=None, bg_idx=None):
        name = f"{g}.{suffix}"
        if name not in f["glyf"]:
            adv = f["hmtx"][g][0]
            if bg_idx is not None:
                bg = f"{name}bg"
                rect_glyph(f, bg, 0, -130, adv, 770, adv)
                composite(f, name, [(bg, 0, 0), (g, 0, 0)], adv)
                layers[name] = [(bg, bg_idx), (g, idx)]
            else:
                composite(f, name, [(g, 0, 0)], adv)
                if idx is not None:
                    layers[name] = [(name, idx)]
        return name

    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_"]
    for g in word_chars:
        twin(g, "safe")
    digits = [glyph_for(f, str(d)) for d in range(10)]
    for g in digits + [glyph_for(f, ":"), glyph_for(f, "-"),
                       glyph_for(f, ".")]:
        twin(g, "time", I_DIM)
    for suffix, idx in LEVEL_IDX.items():
        letters = sorted({glyph_for(f, c) for w, s in LEVELS
                          if s == suffix for c in w})
        for g in letters:
            twin(g, suffix, idx,
                 bg_idx=I_PINK if suffix == "err" else None)
    for c in "[]":
        twin(glyph_for(f, c), "dim", I_DIM)

    fea = ""
    fea += fea_class("wordPlain", word_chars)
    fea += fea_class("wordSafe", [f"{g}.safe" for g in word_chars])
    fea += fea_class("wordAll", word_chars +
                     [f"{g}.safe" for g in word_chars])
    fea += fea_class("digitPlain", digits)
    fea += fea_class("digitSafe", [f"{g}.safe" for g in digits])
    fea += fea_class("digitTime", [f"{g}.time" for g in digits])
    boundary = [glyph_for(f, c) for c in " ]:),.;|"]
    boundary.append(glyph_for(f, "-"))
    fea += fea_class("lvlBoundary", boundary)

    fea += "feature calt {\n"
    fea += "  lookup SafeMark { sub @wordAll @wordPlain' by @wordSafe; } SafeMark;\n"

    # Date YYYY-MM-DD and time HH:MM:SS, position by position. Each
    # element: (input class/glyph, output class/glyph, done context).
    colon, hyphen, period = (glyph_for(f, c) for c in ":-.")
    def pattern_rules(seq):
        """seq: list of (plain_ctx, done_ctx, input, output)."""
        rules = []
        for i, (plain, done, inp, out) in enumerate(seq):
            before = " ".join(s[1] for s in seq[:i])
            after = " ".join(s[0] for s in seq[i + 1:])
            ctx = " ".join(x for x in (before, f"{inp}'", after) if x)
            rules.append(f"    sub {ctx} by {out};\n")
        return "".join(rules)

    D = ("@digitPlain", "@digitTime", "@digitPlain", "@digitTime")
    d = ("@digitSafe", "@digitTime", "@digitSafe", "@digitTime")
    fea += "  lookup DateMark {\n"
    fea += pattern_rules([D, d, d, d,
                          ("hyphen", "hyphen.time", "hyphen", "hyphen.time"),
                          D, d,
                          ("hyphen", "hyphen.time", "hyphen", "hyphen.time"),
                          D, d])
    fea += "  } DateMark;\n"
    fea += "  lookup TimeMark {\n"
    fea += pattern_rules([D, d,
                          ("colon", "colon.time", "colon", "colon.time"),
                          D, d,
                          ("colon", "colon.time", "colon", "colon.time"),
                          D, d])
    fea += "  } TimeMark;\n"
    # optional .milliseconds, then any safe digits trailing a time digit
    fea += "  lookup TimeFrac {\n"
    fea += f"    sub @digitTime {period}' @digitPlain by {period}.time;\n"
    fea += f"    sub {period}.time @digitPlain' by @digitTime;\n"
    fea += "    sub @digitTime @digitSafe' by @digitTime;\n"
    fea += "  } TimeFrac;\n"

    # levels, longest first so WARNING wins over WARN
    fea += "  lookup Levels {\n"
    for w, suffix in sorted(LEVELS, key=lambda t: -len(t[0])):
        gs = [glyph_for(f, c) for c in w]
        for i, g in enumerate(gs):
            before = " ".join(f"{x}.{suffix}" for x in gs[:i])
            cur = g if i == 0 else f"{g}.safe"
            after = " ".join(f"{x}.safe" for x in gs[i + 1:])
            ctx = " ".join(x for x in (before, f"{cur}'", after) if x)
            fea += f"    sub {ctx} @lvlBoundary by {g}.{suffix};\n"
    fea += "  } Levels;\n"

    fea += "  lookup Brackets {\n"
    for c in "[]":
        g = glyph_for(f, c)
        fea += f"    sub {g} by {g}.dim;\n"
    fea += "  } Brackets;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Log")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Log.ttf"))
    ap.add_argument("--family", default="SmartOT Log")
    args = ap.parse_args()
    print(build_log(args.base, args.out, args.family))
