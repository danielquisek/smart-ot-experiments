#!/usr/bin/env python3
"""SmartOT Wordle: guess/answer pairs colour like the game (calt + COLR).

Type GUESS/ANSWER from the table -- "CRANE/SLATE" -- followed by a
space or punctuation, and the guess letters sit on Wordle tiles:
green for the right letter in the right place, yellow for a letter
that is in the answer elsewhere, grey for a letter that is not (or
whose copies are already accounted for -- duplicate letters are scored
with the real game rules, computed in this builder). The answer stays
plain ink. Uppercase and lowercase pairs both work. Text untouched.

Limits: a font cannot score arbitrary pairs, so only the 20 table
pairs colour; any other GUESS/ANSWER does nothing. The guess must come
first, with no preceding letter/digit/underscore/slash attached and a
trailing boundary after the answer. Tiles are square-ish blocks behind the letters, not the game's
exact grid, and there is no keyboard, share grid or hard mode.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, letters_of

PAIRS = [  # (guess, answer)
    ("CRANE", "SLATE"), ("AUDIO", "ADIEU"), ("SPEED", "ERASE"),
    ("EERIE", "EXPEL"), ("APPLE", "PAPAL"), ("ROBOT", "BOOTH"),
    ("LIGHT", "NIGHT"), ("TRAIN", "BRAIN"), ("PLANT", "PLANE"),
    ("STONE", "NOTES"), ("BRAVE", "GRAVY"), ("CLOUD", "COULD"),
    ("HEART", "EARTH"), ("SNAKE", "SHAKE"), ("GRAPE", "PEARL"),
    ("MOUSE", "HOUSE"), ("PIANO", "OPERA"), ("QUEST", "QUITE"),
    ("WATER", "WASTE"), ("FROST", "STORM"),
]
GREEN = (0x53, 0x8D, 0x4E, 0xFF)
YELLOW = (0xB5, 0x9F, 0x3B, 0xFF)
GREY = (0x78, 0x7C, 0x7E, 0xFF)
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
COLOUR_IDX = {"green": 0, "yellow": 1, "grey": 2}


def score(guess, answer):
    """Real Wordle scoring, duplicate letters included."""
    result = ["grey"] * 5
    remaining = {}
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            result[i] = "green"
        else:
            remaining[a] = remaining.get(a, 0) + 1
    for i, g in enumerate(guess):
        if result[i] != "green" and remaining.get(g, 0):
            result[i] = "yellow"
            remaining[g] -= 1
    return result


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def tile_glyph(f, name, adv):
    """Chamfered tile behind the letter."""
    x0, x1, y0, y1, c = 6, adv - 6, -150, 870, 70
    pts = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
           (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
    pen = TTGlyphPen(None)
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), 0)

def fix_lsbs(f):
    """COLR layer glyphs are positioned by their lsb; it must equal xMin
    or renderers (FreeType) shift the layer left by xMin."""
    for name in list(f.getGlyphOrder()):
        if "." not in name:
            continue
        g = f["glyf"][name]
        g.recalcBounds(f["glyf"])
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def build_wordle(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    twins = {}                    # (char, colour) -> twin name

    def twin(ch, colour):
        if (ch, colour) not in twins:
            g = glyph_for(f, ch)
            adv = f["hmtx"][g][0]
            tile = tile_glyph(f, f"{g}.tile", adv) \
                if f"{g}.tile" not in f.getGlyphOrder() else f"{g}.tile"
            name = f"{g}.{colour}"
            composite(f, name, [(tile, 0, 0), (g, 0, 0)], adv)
            layers[name] = [(tile, COLOUR_IDX[colour]), (g, 3)]
            twins[(ch, colour)] = name
        return twins[(ch, colour)]

    letters = sorted({c for pair in PAIRS for w in pair for c in w})
    for ch in letters:
        for form in (ch, ch.lower()):
            for colour in COLOUR_IDX:
                twin(form, colour)

    boundary = " ".join(g for g in (glyph_for(f, c) for c in " .,;:!?)]") if g)
    slash = glyph_for(f, "/")
    fea = ""
    for ch in letters:            # a letter in any state (orig or tiled)
        for form in (ch, ch.lower()):
            g = glyph_for(f, form)
            any_state = " ".join([g] + [twin(form, c) for c in COLOUR_IDX])
            fea += f"@any{g} = [{any_state}];\n"
    # All letter states and digits count as a glued prefix. Guard each
    # position, not just the first tile, so a partially uncoloured invalid
    # guess cannot begin scoring at its second or later letter.
    left_guard=list(dict.fromkeys(letters_of(f)
                                 +[glyph_for(f,c) for c in "0123456789_/"]
                                 +list(twins.values())))
    fea += "@wordleLeft = [" + " ".join(left_guard) + "];\n"
    fea += "feature calt {\n  lookup WordleTiles {\n"
    scoring=[]
    guards=[]
    for guess, answer in PAIRS:
        colours = score(guess, answer)
        for form_guess, form_answer in ((guess, answer),
                                        (guess.lower(), answer.lower())):
            for i in range(5):
                before = " ".join(f"@any{glyph_for(f, c)}"
                                  for c in form_guess[:i])
                after = " ".join([glyph_for(f, c) for c in form_guess[i + 1:]]
                                 + [slash]
                                 + [glyph_for(f, c) for c in form_answer]
                                 + [f"[{boundary}]"])
                target = glyph_for(f, form_guess[i])
                ctx = f"{before} " if before else ""
                guards.append(f"    ignore sub @wordleLeft {ctx}{target}' {after};\n")
                scoring.append(f"    sub {ctx}{target}' {after} by {twin(form_guess[i], colours[i])};\n")
    fea += "".join(guards+scoring)
    fea += "  } WordleTiles;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea, tables={"GSUB"})
    set_colr(f, layers, [GREEN, YELLOW, GREY, WHITE])
    fix_component_flags(f)
    fix_lsbs(f)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = ["CRANE/SLATE ", "SPEED/ERASE ", "AUDIO/ADIEU ",
           "eerie/expel "]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Wordle")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Wordle.ttf"))
    ap.add_argument("--family", default="SmartOT Wordle")
    args = ap.parse_args()
    print(build_wordle(args.base, args.out, args.family))
