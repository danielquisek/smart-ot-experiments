#!/usr/bin/env python3
"""Exact Wordle-style scoring for any two five-letter ASCII strings.

The slash is gated only for a complete upper- or lowercase token; all exact
matches turn green and consume their matching answer letter. Five subsequent
left-to-right stages mark yellow guesses and consume exactly one remaining
copy of that answer letter, using temporary glyph state. Remaining guesses
turn grey and answer/gate state is restored. No word-pair table, dictionary
or JavaScript; all scoring happens in GSUB and original text is untouched.

Use five uppercase or five lowercase ASCII letters on both sides; no mixed
case, spaces inside, adjacent word characters, or chained slash tokens.
End-of-run works. This scores strings, not dictionary membership.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, fea_class
import string
import unicodedata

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

    letters = string.ascii_letters
    raw = {c:glyph_for(f,c) for c in letters}
    for c in letters:
        for colour in COLOUR_IDX:
            twin(c,colour)
    slash=glyph_for(f,"/")
    gates={}
    consumed={}
    fresh={}
    for c in letters:
        g=raw[c];adv=f["hmtx"][g][0]
        consumed[c]=composite(f,f"{g}.wordleConsumed",[(g,0,0)],adv)
        fresh[c]=composite(f,f"{g}.wordleFresh",[(g,0,0)],adv)
    for case in ("U","L"):
        gates[case]=composite(f,f"slash.wordle{case}",[(slash,0,0)],f["hmtx"][slash][0])
    guard=sorted({g for cp,g in f.getBestCmap().items()
                  if unicodedata.category(chr(cp))[0] in "LMN"
                  or unicodedata.category(chr(cp))=="Pc"}|{slash})
    fea=fea_class("Word",guard)
    cases={"U":string.ascii_uppercase,"L":string.ascii_lowercase}
    for case,chars in cases.items():
        fea+=fea_class("Raw"+case,[raw[c] for c in chars])
        fea+=fea_class("Guess"+case,[g for c in chars for g in
                           (raw[c],twin(c,"green"),twin(c,"yellow"),twin(c,"grey"))])
        fea+=fea_class("Ans"+case,[g for c in chars for g in (raw[c],consumed[c],fresh[c])])
        for c in chars:
            # At the current yellow pass, no earlier raw copy of this letter
            # and no fresh marker may precede the answer glyph being consumed.
            before=[raw[x] for x in chars if x!=c]+[consumed[x] for x in chars]
            fea+=fea_class("Before"+c,before)
    fea+="feature calt {\n  lookup Gate {\n"
    for case in cases:
        field=" ".join(["@Raw"+case]*5)
        fea+=f"    ignore sub @Word {field} {slash}';\n"
        fea+=f"    ignore sub {field} {slash}' {field} @Word;\n"
        fea+=f"    sub {field} {slash}' {field} by {gates[case]};\n"
    fea+="  } Gate;\n  lookup MarkGreen {\n"
    def context(case,pos,letter,answer_pos,answer_letter,mark_guess=True):
        # Build a complete 5/slash/5 context with the correct gate.
        guess=["@Guess"+case]*5
        ans=["@Ans"+case]*5
        guess[pos]=letter+("'" if mark_guess else "")
        ans[answer_pos]=answer_letter+("" if mark_guess else "'")
        return " ".join(guess+[gates[case]]+ans)
    for case,chars in cases.items():
        for i in range(5):
            for c in chars:
                fea+=f"    sub {context(case,i,raw[c],i,raw[c])} by {twin(c,'green')};\n"
    fea+="  } MarkGreen;\n  lookup ConsumeGreen {\n"
    for case,chars in cases.items():
        for i in range(5):
            for c in chars:
                fea+=f"    sub {context(case,i,twin(c,'green'),i,raw[c],False)} by {consumed[c]};\n"
    fea+="  } ConsumeGreen;\n"
    for i in range(5):
        fea+=f"  lookup Yellow{i} useExtension {{\n"
        for case,chars in cases.items():
            for c in chars:
                for j in range(5):
                    fea+=f"    sub {context(case,i,raw[c],j,raw[c])} by {twin(c,'yellow')};\n"
        fea+=f"  }} Yellow{i};\n  lookup ConsumeYellow{i} useExtension {{\n"
        for case,chars in cases.items():
            for c in chars:
                for j in range(5):
                    guess=["@Guess"+case]*5;guess[i]=twin(c,"yellow")
                    ans=["@Before"+c]*j+[raw[c]+"'"]+["@Ans"+case]*(4-j)
                    ctx=" ".join(guess+[gates[case]]+ans)
                    fea+=f"    sub {ctx} by {fresh[c]};\n"
        fea+=f"  }} ConsumeYellow{i};\n  lookup FinishYellow{i} {{\n"
        for c in letters:fea+=f"    sub {fresh[c]} by {consumed[c]};\n"
        fea+=f"  }} FinishYellow{i};\n"
    fea+="  lookup MarkGrey {\n"
    for case,chars in cases.items():
        for i in range(5):
            for c in chars:
                guess=["@Guess"+case]*5;guess[i]=raw[c]+"'"
                ctx=" ".join(guess+[gates[case]]+["@Ans"+case]*5)
                fea+=f"    sub {ctx} by {twin(c,'grey')};\n"
    fea+="  } MarkGrey;\n  lookup RestoreAnswer {\n"
    for c in letters:fea+=f"    sub {consumed[c]} by {raw[c]};\n"
    for gate in gates.values():fea+=f"    sub {gate} by {slash};\n"
    fea+="  } RestoreAnswer;\n} calt;\n"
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
