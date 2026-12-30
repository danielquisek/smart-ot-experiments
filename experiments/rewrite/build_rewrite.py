#!/usr/bin/env python3
"""A user-selected, single-pass string rewrite encoded entirely in GSUB.

rewrite[a>b|banana] draws bbnbnb in place of banana. The exact syntax gate
starts two independent finite-state passes: one marks occurrences of the
selected source, the next draws the selected target at those marks.
"""
import argparse
import copy
from pathlib import Path
import string
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (addOpenTypeFeaturesFromString, add_glyph, BLUE,
                             composite, fea_class, glyph_for, load, rename,
                             set_colr)

# The four syntax delimiters [ ] > | are deliberately excluded.
ALPHABET = string.ascii_letters + string.digits + " .,-_/:@?!"
MAX_BODY = 32


def build_rewrite(base_path, out_path, family="SmartOT Rewrite"):
    f = load(base_path)
    glyphs = {c: glyph_for(f, c) for c in set(ALPHABET + "rewrite[>]|")}
    prefix = " ".join(glyphs[c] for c in "rewrite[")
    bar, greater, close = (glyphs[c] for c in "|>]")
    labels = {c: f"u{ord(c):02X}" for c in ALPHABET}
    domain = [glyphs[c] for c in ALPHABET]
    layers = {}
    glyphset = f.getGlyphSet()
    simple = {}
    # Transient state glyphs have explicit outlines, not composites. They
    # never reach final rendering: the final cleanup restores the raw glyph
    # or selects one visible target twin. This avoids massively extending
    # GPOS coverage for state glyphs that will never be positioned.
    for g in domain + [bar]:
        rec = DecomposingRecordingPen(glyphset)
        glyphset[g].draw(rec)
        pen = TTGlyphPen(None)
        rec.replay(pen)
        simple[g] = pen.glyph()
        simple[g].recalcBounds(f["glyf"])

    def transient(name, src):
        add_glyph(f, name, copy.deepcopy(simple[src]), *f["hmtx"][src])
        return name

    gate = transient("rewrite.gate", bar)
    source_gates = {}
    target_gates = {}
    matches = {}
    results = {}
    for c in ALPHABET:
        lab = labels[c]
        source_gates[c] = transient(f"rewrite.source.gate.{lab}", bar)
        target_gates[c] = transient(f"rewrite.target.gate.{lab}", bar)
        matches[c] = transient(f"rewrite.match.{lab}", glyphs[c])
        target_glyph = glyphs[c]
        shown = f"rewrite.result.{lab}"
        composite(f, shown, [(target_glyph, 0, 0)], f["hmtx"][target_glyph][0])
        results[c] = shown
        if c != " ":
            layers[shown] = [(target_glyph, 0)]

    source_states, target_states, target_match = {}, {}, {}
    for c in ALPHABET:
        lab = labels[c]
        source_states[c] = []
        target_states[c] = []
        target_match[c] = transient(f"rewrite.target.match.{lab}", glyphs[c])
        for x in ALPHABET:
            xl = labels[x]
            # In the source pass a match has a distinct glyph identity, but
            # carries the same source state as all other source twins.
            source_states[c].append(transient(f"rewrite.source.{lab}.{xl}", glyphs[x]))
            target_states[c].append(transient(f"rewrite.target.{lab}.{xl}", glyphs[x]))

    word = sorted({g for cp, g in f.getBestCmap().items()
                   if unicodedata.category(chr(cp))[0] in "LMN"
                   or unicodedata.category(chr(cp)) == "Pc"})
    fea = "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
    fea += fea_class("Body", domain) + fea_class("Word", word)
    fea += fea_class("Matched", list(matches.values()))
    fea += fea_class("SourceGate", list(source_gates.values()))
    fea += fea_class("TargetGate", list(target_gates.values()))
    for c in ALPHABET:
        lab = labels[c]
        fea += fea_class(f"Source{lab}", [source_gates[c]] + source_states[c])
        fea += fea_class(f"Target{lab}", [target_gates[c], target_match[c]] + target_states[c])

    # Exact syntax must be present in one shaping run before any visual
    # rewrite starts. Adjacent words/marks/numbers block activation.
    fea += "feature calt {\n  lookup Gate {\n"
    fea += f"    ignore sub @Word {prefix} @Body {greater} @Body {bar}';\n"
    for width in range(1, MAX_BODY + 1):
        field = " ".join(["@Body"] * width)
        fea += f"    ignore sub {prefix} @Body {greater} @Body {bar}' {field} {close} @Word;\n"
    for width in range(1, MAX_BODY + 1):
        field = " ".join(["@Body"] * width)
        fea += f"    sub {prefix} @Body {greater} @Body {bar}' {field} {close} by {gate};\n"
    fea += "  } Gate;\n  lookup SeedSource {\n"
    for c in ALPHABET:
        fea += f"    sub {glyphs[c]} {greater} @Body {gate}' by {source_gates[c]};\n"
    fea += "  } SeedSource;\n  lookup MarkSource {\n"
    for c in ALPHABET:
        lab = labels[c]
        fea += f"    sub @Source{lab} @Body' by [{' '.join(source_states[c])}];\n"
    fea += "  } MarkSource;\n  lookup ClearSource {\n"
    # Preserve the match marks, but restore ordinary body glyphs.
    for i, x in enumerate(ALPHABET):
        others = [source_states[c][i] for c in ALPHABET if c != x]
        fea += f"    sub [{' '.join(others)}] by {glyphs[x]};\n"
        fea += f"    sub {source_states[x][i]} by {matches[x]};\n"
    fea += "  } ClearSource;\n  lookup SeedTarget {\n"
    for c in ALPHABET:
        fea += f"    sub {glyphs[c]} @SourceGate' by {target_gates[c]};\n"
    fea += "  } SeedTarget;\n  lookup ApplyTarget {\n"
    for c in ALPHABET:
        lab = labels[c]
        fea += f"    sub @Target{lab} @Body' by [{' '.join(target_states[c])}];\n"
        fea += f"    sub @Target{lab} @Matched' by {target_match[c]};\n"
    fea += "  } ApplyTarget;\n  lookup Restore {\n"
    # All invisible state is removed before positioning. Only replaced
    # letters become colored twins, which have the target's own metrics.
    for i, x in enumerate(ALPHABET):
        previous = [target_states[c][i] for c in ALPHABET]
        fea += f"    sub [{' '.join(previous)}] by {glyphs[x]};\n"
        fea += f"    sub {target_match[x]} by {results[x]};\n"
    fea += f"    sub @TargetGate by {bar};\n"
    fea += "  } Restore;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea, tables={"GSUB"})
    set_colr(f, layers, [BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", default=ROOT / "base/SmartOT-Base.ttf")
    p.add_argument("--out", default=HERE / "SmartOT-Rewrite.ttf")
    p.add_argument("--family", default="SmartOT Rewrite")
    args = p.parse_args()
    print(build_rewrite(args.base, args.out, args.family))
