#!/usr/bin/env python3
"""SmartOT Gradients: real COLR v1 linear-gradient fills (calt + COLRv1).

Every other colour experiment here paints flat COLR v0 layers. This one
builds a genuine COLR version 1 paint graph per gradient glyph:

    PaintGlyph(clip = the letter itself)
      -> PaintLinearGradient(ColorLine with 4-6 stops, p0 top -> p1 bottom)

so the fill is a smooth vertical gradient computed by the renderer
(browser, HarfBuzz, FreeType >= 2.11 with COLRv1 support), not stacked
flat bands. Gradient coordinates live in glyph space (y 780 -> -80 at
UPM 1000), so the bands line up across a word: every cap top is the
same colour, every baseline the same colour.

Syntax:
    chrome  sunset  glass     trigger words wear their own gradient
    ==word==                  scoped span, sunset by default
    ==c:word==                chrome   (metallic band, hard horizon)
    ==s:word==                sunset   (violet -> pink -> orange -> gold)
    ==g:word==                glass    (translucent cyan, pale highlight)

Rules, mirroring Highlighter's span conventions:
- The opener must not follow a word character and must be followed by
  a non-space, so "2 == 2", "a==b" and "== spaced ==" stay plain.
- Spans cap at 20 glyphs (numbered propagation twins count them).
  Past the cap the text, and the closing ==, simply stay plain; an
  unclosed == gradients 20 glyphs and stops.
- Inner glyphs are printable ASCII plus Czech diacritics; "=" inside a
  span ends it, any other glyph breaks the propagation chain.
- Trigger words match lower-case and Capitalised forms as whole words
  (a following space or punctuation is required, so a trigger word at
  the very end of a text run stays plain). Inside a ==span== the span
  style wins, because propagation runs before the trigger lookup.
- The == markers and style codes stay visible, dimmed grey
  (PaintSolid). Safari/WebKit does not render COLR v1 and, as
  Daniel's iPhone showed, also ignores COLR v0 records inside a
  v1 table, so the glyphs vanish. The specimen therefore ships a
  second file (SmartOT-Gradients-fallback) whose COLR table is
  version 0 only -- one flat layer per twin in a representative
  colour of its style (steel / pink / deep cyan, markers dim) --
  and CSS font-tech(color-COLRv1) selects the gradient file only
  where it can actually paint. The v1 file keeps its v0 records
  for renderers that do honour them.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import string

from fontTools.colorLib.builder import buildCOLR, buildCPAL, populateCOLRv0
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib.tables.otTables import PaintFormat as PF

from smartot_helpers import load, glyph_for, composite, rename, fea_class, set_colr

DIM = (0x9A, 0xA3, 0xB2, 0xFF)

# style -> [(stop offset 0=top .. 1=bottom, (r, g, b), alpha), ...]
STYLES = {
    # chrome: pale steel, bright band, hard dark horizon, steel foot
    "C": [(0.00, (0xE8, 0xEE, 0xF5), 1.0),
          (0.30, (0x8F, 0xA3, 0xB8), 1.0),
          (0.47, (0xF4, 0xF7, 0xFB), 1.0),
          (0.53, (0x3F, 0x4C, 0x63), 1.0),
          (0.78, (0xA8, 0xB8, 0xCC), 1.0),
          (1.00, (0x5B, 0x6B, 0x82), 1.0)],
    # sunset: violet sky down to gold
    "S": [(0.00, (0x7C, 0x3A, 0xED), 1.0),
          (0.35, (0xDB, 0x27, 0x77), 1.0),
          (0.68, (0xF9, 0x73, 0x16), 1.0),
          (1.00, (0xFB, 0xBF, 0x24), 1.0)],
    # glass: translucent cyan with a pale highlight band
    "G": [(0.00, (0x38, 0xBD, 0xF8), 0.95),
          (0.42, (0xE0, 0xF2, 0xFE), 0.45),
          (0.58, (0x7D, 0xD3, 0xFC), 0.70),
          (1.00, (0x03, 0x69, 0xA1), 0.95)],
}
CODES = {"c": "C", "s": "S", "g": "G"}
TRIGGERS = {"chrome": "C", "sunset": "S", "glass": "G"}
SPAN_CAP = 20
CZECH = "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
# gradient line in glyph space: p0 (top, stop 0) -> p1 (bottom, stop 1),
# p2 level with p0 so the gradient runs straight down the glyph
GRAD = dict(x0=0, y0=780, x1=0, y1=-80, x2=200, y2=780)


def build_gradients(base_path, out_path, family, fallback=False):
    f = load(base_path)

    # CPAL palette: dim first, then every stop colour (deduplicated)
    palette = [DIM]
    pal_index = {DIM: 0}
    for stops in STYLES.values():
        for _off, rgb, _alpha in stops:
            colour = rgb + (0xFF,)
            if colour not in pal_index:
                pal_index[colour] = len(palette)
                palette.append(colour)

    def gradient_paint(glyph, style):
        return {"Format": PF.PaintGlyph, "Glyph": glyph, "Paint": {
            "Format": PF.PaintLinearGradient,
            "ColorLine": {"Extend": 0, "ColorStop": [
                (off, pal_index[rgb + (0xFF,)], alpha)
                for off, rgb, alpha in STYLES[style]]},
            **GRAD}}

    def solid_paint(glyph, index):
        return {"Format": PF.PaintGlyph, "Glyph": glyph, "Paint": {
            "Format": PF.PaintSolid, "PaletteIndex": index, "Alpha": 1.0}}

    paints = {}
    # Flat fallback layers: each twin gets one layer in a
    # representative colour of its style. Used as v0 records in
    # the v1 file, and as the whole COLR table in the fallback
    # file (Safari ignores v0 records inside a v1 table).
    flat_layers = {}
    FALLBACK_INDEX = {"C": pal_index[(0x5B, 0x6B, 0x82, 0xFF)],
                      "S": pal_index[(0xDB, 0x27, 0x77, 0xFF)],
                      "G": pal_index[(0x03, 0x69, 0xA1, 0xFF)]}

    def grad_twin(g, style, suffix):
        name = f"{g}.grad{suffix}"
        if name not in f["glyf"]:
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            paints[name] = gradient_paint(g, style)
            flat_layers[name] = [(g, FALLBACK_INDEX[style])]
        return name

    def dim_twin(g, suffix):
        name = f"{g}.{suffix}"
        if name not in f["glyf"]:
            composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
            paints[name] = solid_paint(g, 0)
            flat_layers[name] = [(g, 0)]
        return name

    charset = [glyph_for(f, c) for c in string.printable[:95] + CZECH]
    charset = [g for g in dict.fromkeys(charset) if g]
    space = glyph_for(f, " ")
    equal, colon = glyph_for(f, "="), glyph_for(f, ":")
    non_space = [g for g in charset if g != space]
    word_chars = [glyph_for(f, c) for c in
                  string.ascii_letters + string.digits + "_" + CZECH]
    target = [g for g in charset if g != equal]  # "=" ends the span

    # numbered gradient twins per style (span propagation counts them),
    # plus unnumbered twins for the trigger words
    for style in "CSG":
        for g in target:
            for n in range(1, SPAN_CAP + 1):
                grad_twin(g, style, f"{style}{n}")
    trigger_forms = []
    for word, style in TRIGGERS.items():
        for form in (word, word.capitalize()):
            trigger_forms.append((form, style))
            for ch in form:
                grad_twin(glyph_for(f, ch), style, style)
    # marker twins: opener per style, closer shared, code+colon dimmed
    for style in "CSG":
        dim_twin(equal, f"open{style}")
    dim_twin(equal, "close")
    composite(f, f"{equal}.safe", [(equal, 0, 0)], f["hmtx"][equal][0])
    for code, style in CODES.items():
        dim_twin(glyph_for(f, code), "dim")
        dim_twin(colon, f"dim{style}")

    fea = ""
    fea += fea_class("nonSpace", non_space)
    fea += fea_class("wordChars", word_chars)
    fea += fea_class("target", target)
    boundary = [glyph_for(f, c) for c in " .,!?;:)]"]
    fea += fea_class("boundary", [b for b in boundary if b])
    for style in "CSG":
        for n in range(1, SPAN_CAP + 1):
            fea += fea_class(f"gr{style}{n}",
                             [f"{g}.grad{style}{n}" for g in target])
    fea += fea_class("grAll", [f"{g}.grad{s}{n}" for s in "CSG"
                               for n in range(1, SPAN_CAP + 1)
                               for g in target])

    # nested substitution lookups (defined before the chained ones;
    # HarfBuzz applies lookups in definition order)
    for style in "CSG":
        fea += (f"lookup toOpen{style} {{ sub {equal} by {equal}.open{style};"
                f" }} toOpen{style};\n")
    fea += f"lookup toClose {{ sub {equal} by {equal}.close; " \
           f"sub {equal}.safe by {equal}.close; }} toClose;\n"
    fea += "lookup toDim { " + "".join(
        f"sub {glyph_for(f, code)} by {glyph_for(f, code)}.dim; "
        for code in CODES) + "} toDim;\n"
    for style in "CSG":
        fea += (f"lookup toDim{style} {{ sub {colon} by {colon}.dim{style};"
                f" }} toDim{style};\n")

    fea += "feature calt {\n"
    # an = after a word character can never open (a==b, code, equations);
    # it may still close a span, so the close lookup accepts .safe
    fea += (f"  lookup Guard {{ sub @wordChars {equal}' by {equal}.safe;"
            f" }} Guard;\n")
    # style-coded openers first, so ==c: is not read as sunset "c:..."
    fea += "  lookup OpenCode {\n"
    for code, style in CODES.items():
        cg = glyph_for(f, code)
        fea += (f"    sub {equal}' lookup toOpen{style} {equal}' "
                f"lookup toOpen{style} {cg}' lookup toDim {colon}' "
                f"lookup toDim{style} @nonSpace;\n")
    fea += "  } OpenCode;\n"
    fea += ("  lookup OpenSunset {\n"
            f"    sub {equal}' lookup toOpenS {equal}' lookup toOpenS "
            f"@nonSpace;\n  }} OpenSunset;\n")
    # propagation: numbered twins count the span, capping it
    for style in "CSG":
        start = f"{colon}.dim{style}"
        fea += (f"  lookup prop{style}0 {{ sub {start} @target' "
                f"by @gr{style}1; }} prop{style}0;\n")
        fea += (f"  lookup prop{style}0b {{ sub {equal}.open{style} "
                f"@target' by @gr{style}1; }} prop{style}0b;\n")
        for n in range(1, SPAN_CAP):
            fea += (f"  lookup prop{style}{n} {{ sub @gr{style}{n} "
                    f"@target' by @gr{style}{n + 1}; }} prop{style}{n};\n")
    # closing == right after the gradient run (or an empty span)
    fea += "  lookup Close {\n"
    fea += (f"    sub @grAll {equal}' lookup toClose {equal}' "
            f"lookup toClose;\n")
    fea += (f"    sub @grAll {equal}.safe' lookup toClose {equal}' "
            f"lookup toClose;\n")
    for style in "CSG":
        fea += (f"    sub {equal}.open{style} {equal}' lookup toClose "
                f"{equal}' lookup toClose;\n")
    fea += "  } Close;\n"
    # trigger words last: inside a span the letters are already twins,
    # so only plain chrome/sunset/glass as whole words light up
    fea += "  lookup Triggers {\n"
    # letters swap left to right, so each rule's backtrack context is
    # the already-swapped twins; the whole-word guards only need to
    # stop the first letter, the rest then cannot match
    for form, style in trigger_forms:
        glyphs = [glyph_for(f, ch) for ch in form]
        ctx = " ".join([glyphs[0] + "'"] + glyphs[1:])
        fea += f"    ignore sub @wordChars {ctx} @boundary;\n"
        fea += f"    ignore sub {ctx} @wordChars;\n"
    for form, style in trigger_forms:
        glyphs = [glyph_for(f, ch) for ch in form]
        for i, g in enumerate(glyphs):
            ctx = " ".join([f"{p}.grad{style}" for p in glyphs[:i]]
                           + [g + "'"] + glyphs[i + 1:])
            fea += f"    sub {ctx} @boundary by {g}.grad{style};\n"
    fea += "  } Triggers;\n"
    fea += "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    if fallback:
        # COLR version 0 ONLY, no v1 paint at all: the file the
        # specimen serves Safari/iOS. Flat style colours, dim
        # markers, same calt twins.
        set_colr(f, flat_layers, palette)
        print(f"gradients fallback: {len(flat_layers)} flat glyphs, "
              f"COLR v0 only")
    else:
        f["COLR"] = buildCOLR(paints, version=1,
                              glyphMap=f.getReverseGlyphMap())
        # v0 records too, for renderers that honour them.
        populateCOLRv0(f["COLR"].table, flat_layers,
                       glyphMap=f.getReverseGlyphMap())
        f["CPAL"] = buildCPAL([[tuple(v / 255 for v in c)
                                  for c in palette]])
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "chrome sunset glass ",
    "==c:METAL== ==sunset sky== ==g:ice cold== ",
    "plain ==gradient== text, 2 == 2 stays plain. ",
]
VIDEO_LINES = ["chrome sunset glass ", "==c:METAL== ==g:ice=="]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Gradients")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Gradients.ttf"))
    ap.add_argument("--family", default="SmartOT Gradients")
    args = ap.parse_args()
    print(build_gradients(args.base, args.out, args.family))
    # COLRv0-only twin file for Safari/iOS (see docstring);
    # src/build_all.py converts it to WOFF2 alongside the main.
    fallback_out = args.out.replace(".ttf", "-fallback.ttf")
    print(build_gradients(args.base, fallback_out, args.family,
                          fallback=True))
