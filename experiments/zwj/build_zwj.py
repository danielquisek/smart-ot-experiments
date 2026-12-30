#!/usr/bin/env python3
"""SmartOT ZWJ: components joined by U+200D compose single glyphs.

The zero-width joiner trick behind emoji sequences, rebuilt as a
scoped pattern table. Type a person, a ZWJ (U+200D, invisible) and a
tool -- man + ZWJ + wrench -- and the three codepoints shape as one
mechanic glyph. Without the joiner the same components stay separate
glyphs, side by side. The text layer keeps the full sequence, so
copy/paste carries the joiner with it.

Scoped set (real emoji sequences, redrawn as flat geometric artwork
in COLR/CPAL layers; no emoji font is involved):
  man+ZWJ+wrench, woman+ZWJ+laptop, person+ZWJ+palette,
  person+ZWJ+rocket, man+ZWJ+cooking, woman+ZWJ+graduation cap,
  white flag+VS16+ZWJ+rainbow (rainbow flag),
  black flag+ZWJ+skull+VS16 (pirate flag),
  man+ZWJ+woman+ZWJ+girl (family),
  and letter+ZWJ+star / letter+ZWJ+heart for a-zA-Z (badge letters).
Component codepoints (people, tools, flags, rainbow, skull) get
their own drawn glyphs via added cmap entries, as do U+200D and
U+FE0F (empty, zero advance), so the sequences shape in this font
instead of falling back to a system emoji font.

Technique: one calt ligature lookup, longest sequences first
(family and the flags before the pairs), substituting each exact
component+ZWJ+component run with a single composite glyph whose
COLR layers are the transformed part outlines (person parts at full
size, tool parts scaled into a badge at the lower right; rainbow /
skull scaled into the flag; family figures overlapped). COLR v0
layers carry no offset, so transformed copies of the part outlines
are baked into the font. Monochrome fallback is the composite
outline without colour.

Honest limits: only the listed sequences compose -- any other
ZWJ combination (other professions, skin-tone modifiers, other
families, regional-indicator flags) stays as separate components or
.notdef, because the components themselves are only drawn for this
set. One skin tone, badge-style tools rather than held props, and
the joiner is invisible while typing, so a sequence can look broken
until the final component lands. Some platforms may still route
emoji codepoints to a colour emoji font before this font sees them.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import Glyph

from smartot_helpers import add_glyph, composite, glyph_for, load, rename, set_colr

HERE = os.path.dirname(os.path.abspath(__file__))
ZWJ = "\u200d"
VS16 = "\ufe0f"

# palette indices
SKIN, HAIR, BLUE, RED, GREEN, GREY, DARK, YELLOW, ORANGE, WHITE, FRAME, \
    PINK, SKY, PURPLE, TAN, INK = range(16)
PALETTE = [
    (0xF2, 0xC4, 0x9B, 0xFF), (0x5B, 0x3A, 0x29, 0xFF),
    (0x00, 0x57, 0xB8, 0xFF), (0xD9, 0x2B, 0x2B, 0xFF),
    (0x0E, 0x7A, 0x3D, 0xFF), (0x8A, 0x8F, 0x98, 0xFF),
    (0x1B, 0x1B, 0x2F, 0xFF), (0xF5, 0xB9, 0x21, 0xFF),
    (0xE8, 0x6A, 0x17, 0xFF), (0xFF, 0xFF, 0xFF, 0xFF),
    (0xC9, 0xCD, 0xD6, 0xFF), (0xE5, 0x48, 0x7C, 0xFF),
    (0x7F, 0xC4, 0xE8, 0xFF), (0x7B, 0x4F, 0xA6, 0xFF),
    (0xC9, 0x8F, 0x4E, 0xFF), (0x1B, 0x1B, 0x2F, 0xFF),
]

# ---- shape primitives: a part is (name, colour, [contour, ...]),
# ---- a contour is a polygon of (x, y) points in a 760-wide box.


def poly(*pts):
    return [list(pts)]


def circle(cx, cy, r, n=36):
    return [[(cx + r * math.cos(2 * math.pi * i / n),
              cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]]


def ellipse(cx, cy, rx, ry, n=40):
    return [[(cx + rx * math.cos(2 * math.pi * i / n),
              cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]]


def rect(x0, y0, x1, y1):
    return poly((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def arc_band(cx, cy, r_out, r_in, a0, a1, n=28):
    """Annulus sector, angles in degrees."""
    outer = [(cx + r_out * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
              cy + r_out * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
             for i in range(n + 1)]
    inner = [(cx + r_in * math.cos(math.radians(a1 - (a1 - a0) * i / n)),
              cy + r_in * math.sin(math.radians(a1 - (a1 - a0) * i / n)))
             for i in range(n + 1)]
    return [outer + inner]


def quad(p0, p1, p2, n=14):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1])
            for t in (i / n for i in range(n + 1))]


def path(*segments):
    """Join quad() segments / point lists into one contour."""
    pts = []
    for seg in segments:
        pts += seg[1:] if pts else seg
    return [pts]


def rotated_rect(p, q, w):
    dx, dy = q[0] - p[0], q[1] - p[1]
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    return poly((p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny),
                (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny))


def hair_cap(cx, cy, r):
    """Crescent over the top of a head centred (cx, cy)."""
    outer = [(cx + r * math.cos(math.radians(195 - 210 * i / 24)),
              cy + r * math.sin(math.radians(195 - 210 * i / 24)))
             for i in range(25)]
    inner = [(cx + (r - 34) * math.cos(math.radians(-15 + 210 * i / 24)),
              cy - 26 + (r - 34) * math.sin(math.radians(-15 + 210 * i / 24)))
             for i in range(25)]
    return [outer + inner]


def face(cx, cy, spread=52):
    return [("eyes", DARK, circle(cx - spread, cy, 14) + circle(cx + spread, cy, 14)),
            ("smile", DARK, arc_band(cx, cy - 8, 62, 48, 205, 335, n=16))]


def person(kind):
    if kind == "man":
        return ([("neck", SKIN, rect(335, 315, 425, 445)),
                 ("body", BLUE, poly((120, 0), (640, 0), (632, 185), (598, 302),
                                     (498, 358), (262, 358), (162, 302), (128, 185))),
                 ("head", SKIN, circle(380, 545, 148)),
                 ("hair", HAIR, hair_cap(380, 548, 158))]
                + face(380, 540))
    if kind == "woman":
        return ([("backhair", HAIR, circle(380, 498, 192)),
                 ("neck", SKIN, rect(338, 315, 422, 445)),
                 ("body", RED, poly((92, 0), (668, 0), (612, 332), (500, 368),
                                    (260, 368), (148, 332))),
                 ("head", SKIN, circle(380, 552, 138)),
                 ("hair", HAIR, hair_cap(380, 556, 148))]
                + face(380, 548, 48))
    if kind == "person":
        return ([("neck", SKIN, rect(335, 315, 425, 445)),
                 ("body", GREEN, poly((120, 0), (640, 0), (632, 185), (598, 302),
                                      (498, 358), (262, 358), (162, 302), (128, 185))),
                 ("head", SKIN, circle(380, 545, 148)),
                 ("hair", DARK, hair_cap(380, 552, 156))]
                + face(380, 540))
    if kind == "girl":
        return ([("pigtails", HAIR, circle(202, 545, 74) + circle(558, 545, 74)),
                 ("neck", SKIN, rect(345, 295, 415, 395)),
                 ("body", PURPLE, poly((150, 0), (610, 0), (562, 288), (472, 322),
                                       (288, 322), (198, 288))),
                 ("head", SKIN, circle(380, 508, 126)),
                 ("hair", HAIR, hair_cap(380, 512, 136))]
                + face(380, 502, 44))
    raise ValueError(kind)


TOOLS = {
    "wrench": [("handle", GREY, rotated_rect((268, 92), (482, 442), 96)
                + circle(268, 92, 60)),
               ("jaw", GREY, arc_band(548, 548, 152, 88, 58, 392))],
    "laptop": [("screenframe", DARK, rect(138, 258, 622, 642)),
               ("screen", SKY, rect(174, 294, 586, 606)),
               ("codelines", WHITE, rect(215, 520, 470, 552) + rect(215, 455, 545, 487)
                + rect(215, 390, 410, 422)),
               ("base", GREY, poly((98, 178), (662, 178), (620, 258), (140, 258)))],
    "palette": [("board", TAN, ellipse(380, 372, 306, 276)),
                ("hole", WHITE, circle(252, 252, 56)),
                ("blobR", RED, circle(252, 522, 58)),
                ("blobY", YELLOW, circle(438, 562, 58)),
                ("blobB", BLUE, circle(592, 448, 58)),
                ("blobG", GREEN, circle(556, 262, 58)),
                ("blobP", PURPLE, circle(382, 188, 54))],
    "rocket": [("fins", RED, poly((272, 338), (148, 148), (278, 168))
               + poly((488, 338), (612, 148), (482, 168))),
               ("flame", ORANGE, path(quad((318, 238), (330, 110), (380, 18)),
                                      quad((380, 18), (430, 110), (442, 238)))),
               ("flameIn", YELLOW, path(quad((348, 232), (356, 140), (380, 84)),
                                        quad((380, 84), (404, 140), (412, 232)))),
               ("bodyFrame", FRAME, path(quad((380, 732), (512, 540), (496, 238)),
                                         [(264, 238)], quad((264, 238), (248, 540), (380, 732)))),
               ("body", WHITE, path(quad((380, 700), (488, 528), (474, 262)),
                                    [(286, 262)], quad((286, 262), (272, 528), (380, 700)))),
               ("windowRing", DARK, circle(380, 498, 76)),
               ("window", SKY, circle(380, 498, 60))],
    "cooking": [("handle", DARK, rect(515, 298, 742, 366) + circle(742, 332, 34)),
                ("pan", DARK, circle(332, 335, 236)),
                ("panIn", GREY, circle(332, 335, 190)),
                ("egg", WHITE, ellipse(322, 332, 128, 102)),
                ("yolk", YELLOW, circle(348, 348, 58))],
    "cap": [("band", DARK, path([(252, 368), (508, 368), (508, 250)],
                                quad((508, 250), (380, 168), (252, 250)))),
            ("board", DARK, poly((380, 566), (724, 432), (380, 298), (36, 432))),
            ("tassel", YELLOW, rect(664, 252, 692, 434) + circle(678, 226, 34))],
}

RAINBOW = [("bandR", RED, arc_band(380, 92, 332, 274, 0, 180)),
           ("bandO", ORANGE, arc_band(380, 92, 274, 216, 0, 180)),
           ("bandY", YELLOW, arc_band(380, 92, 216, 158, 0, 180)),
           ("bandG", GREEN, arc_band(380, 92, 158, 100, 0, 180)),
           ("bandB", BLUE, arc_band(380, 92, 100, 46, 0, 180)),
           ("cloudFrame", FRAME, circle(88, 108, 74) + circle(672, 108, 74)),
           ("clouds", WHITE, circle(88, 108, 60) + circle(672, 108, 60))]


def flag_parts(colour):
    return [("pole", DARK, rect(148, 0, 188, 712)),
            ("finial", YELLOW, circle(168, 728, 27)),
            ("flagFrame", FRAME, rect(188, 422, 648, 698)),
            ("flag", colour, rect(204, 438, 632, 682))]


SKULL = [("bones", FRAME, rotated_rect((150, 70), (610, 310), 60)
          + rotated_rect((610, 70), (150, 310), 60)
          + circle(150, 70, 50) + circle(610, 310, 50)
          + circle(610, 70, 50) + circle(150, 310, 50)),
         ("craniumFrame", FRAME, ellipse(380, 462, 216, 224)
          + poly((292, 312), (468, 312), (452, 168), (308, 168))),
         ("cranium", WHITE, ellipse(380, 462, 200, 208)
          + poly((306, 306), (454, 306), (440, 184), (320, 184))),
         ("eyes", DARK, circle(304, 458, 53) + circle(456, 458, 53)),
         ("nose", DARK, poly((380, 398), (348, 328), (412, 328))),
         ("teeth", DARK, rect(338, 196, 350, 262) + rect(374, 196, 386, 262)
          + rect(410, 196, 422, 262))]

# component codepoints -> (glyph name, parts, advance)
COMPONENTS = {
    0x1F468: ("uni1F468", person("man"), 760),      # man
    0x1F469: ("uni1F469", person("woman"), 760),    # woman
    0x1F9D1: ("uni1F9D1", person("person"), 760),   # person
    0x1F467: ("uni1F467", person("girl"), 760),     # girl
    0x1F527: ("uni1F527", TOOLS["wrench"], 760),    # wrench
    0x1F4BB: ("uni1F4BB", TOOLS["laptop"], 760),    # laptop
    0x1F3A8: ("uni1F3A8", TOOLS["palette"], 760),   # artist palette
    0x1F680: ("uni1F680", TOOLS["rocket"], 760),    # rocket
    0x1F373: ("uni1F373", TOOLS["cooking"], 760),   # cooking
    0x1F393: ("uni1F393", TOOLS["cap"], 760),       # graduation cap
    0x1F3F3: ("uni1F3F3", flag_parts(WHITE), 700),  # white flag
    0x1F3F4: ("uni1F3F4", flag_parts(DARK), 700),   # black flag
    0x1F308: ("uni1F308", RAINBOW, 760),            # rainbow
    0x2620: ("uni2620", SKULL, 760),                # skull and crossbones
}
NAME = {cp: v[0] for cp, v in COMPONENTS.items()}


def transform(parts, scale=1.0, dx=0.0, dy=0.0, prefix=""):
    return [(prefix + name, colour,
             [[(x * scale + dx, y * scale + dy) for x, y in contour]
              for contour in contours])
            for name, colour, contours in parts]


def badge(tool):
    """Tool parts scaled into a badge at the person's lower right."""
    return transform(TOOLS[tool], scale=0.58, dx=362, dy=-28, prefix="badge.")


# (sequence of glyph names, composite glyph, parts, advance)
SEQUENCES = [
    # longest first: family, flags, then person+tool pairs
    (["uni1F468", "zwj", "uni1F469", "zwj", "uni1F467"], "zwj.family",
     transform(person("man"), 0.82, -42, 0, "man.")
     + transform(person("woman"), 0.82, 428, 0, "woman.")
     + transform(person("girl"), 0.72, 302, -8, "girl."), 1080),
    (["uni1F3F3", "vs16", "zwj", "uni1F308"], "zwj.rainbowflag",
     flag_parts(WHITE) + transform(RAINBOW, 0.52, 188, 402, "rainbow."), 700),
    (["uni1F3F4", "zwj", "uni2620", "vs16"], "zwj.pirateflag",
     flag_parts(DARK)
     + transform([p for p in SKULL if p[0] != "bones"], 0.40, 252, 322, "skull."),
     700),
    (["uni1F468", "zwj", "uni1F527"], "zwj.mechanic",
     person("man") + badge("wrench"), 850),
    (["uni1F469", "zwj", "uni1F4BB"], "zwj.technologist",
     person("woman") + badge("laptop"), 850),
    (["uni1F9D1", "zwj", "uni1F3A8"], "zwj.artist",
     person("person") + badge("palette"), 850),
    (["uni1F9D1", "zwj", "uni1F680"], "zwj.astronaut",
     person("person") + badge("rocket"), 850),
    (["uni1F468", "zwj", "uni1F373"], "zwj.cook",
     person("man") + badge("cooking"), 850),
    (["uni1F469", "zwj", "uni1F393"], "zwj.graduate",
     person("woman") + badge("cap"), 850),
]


def star_contours(cx, cy, r_out=108, r_in=46):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(90 - 36 * i)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return [pts]


def heart_contours(cx, cy, s=1.0):
    pts = []
    for seg in (quad((0, -98), (-108, -8), (-96, 52)),
                quad((-96, 52), (-84, 104), (-38, 104)),
                quad((-38, 104), (-8, 104), (0, 62)),
                quad((0, 62), (8, 104), (38, 104)),
                quad((38, 104), (84, 104), (96, 52)),
                quad((96, 52), (108, -8), (0, -98))):
        pts += seg[1:] if pts else seg
    return [[(cx + x * s, cy + y * s) for x, y in pts]]


def _emit_contours(f, glyph, contours, advance):
    """Polygon glyph with CW contours (no accidental counters where
    same-colour shapes overlap) and lsb = xMin: COLR renderers
    position a layer by its left side bearing, so lsb 0 would shift
    every layer left by its xMin."""
    pen = TTGlyphPen(None)
    for contour in contours:
        area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2)
                   in zip(contour, contour[1:] + contour[:1]))
        if area > 0:
            contour = contour[::-1]
        pen.moveTo(contour[0])
        for pt in contour[1:]:
            pen.lineTo(pt)
        pen.closePath()
    x_min = round(min(x for contour in contours for x, _y in contour))
    add_glyph(f, glyph, pen.glyph(), advance, lsb=x_min)
    return x_min


def emit_icon(f, glyph, parts, advance, layers):
    """Part glyphs + composite base glyph + COLR layers for one icon."""
    part_glyphs = []
    x_mins = []
    for name, colour, contours in parts:
        pg = f"{glyph}.{name}"
        x_mins.append(_emit_contours(f, pg, contours, advance))
        part_glyphs.append((pg, colour))
    composite(f, glyph, [(pg, 0, 0) for pg, _c in part_glyphs], advance)
    f["hmtx"][glyph] = (advance, min(x_mins))
    layers[glyph] = part_glyphs
    return glyph


def build_zwj(base_path, out_path, family):
    f = load(base_path)
    layers = {}

    # components, plus empty zero-advance joiner / variation selector
    for _cp, (glyph, parts, advance) in COMPONENTS.items():
        emit_icon(f, glyph, parts, advance, layers)
    for glyph in ("zwj", "vs16"):
        add_glyph(f, glyph, Glyph(), 0)
    for table in f["cmap"].tables:
        if table.format == 12:
            for cp, (glyph, _p, _a) in COMPONENTS.items():
                table.cmap[cp] = glyph
            table.cmap[0x200D] = "zwj"
            table.cmap[0xFE0F] = "vs16"
        elif table.format == 4:
            for cp, (glyph, _p, _a) in COMPONENTS.items():
                if cp <= 0xFFFF:
                    table.cmap[cp] = glyph
            table.cmap[0x200D] = "zwj"
            table.cmap[0xFE0F] = "vs16"

    # composed sequences
    rules = []
    for seq, glyph, parts, advance in SEQUENCES:
        emit_icon(f, glyph, parts, advance, layers)
        rules.append(f"    sub {' '.join(seq)} by {glyph};\n")

    # letter + ZWJ + star/heart badge letters
    star = glyph_for(f, "★")
    heart = glyph_for(f, "♥")
    assert star and heart
    for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ":
        g = glyph_for(f, ch)
        adv = f["hmtx"][g][0]
        for suffix, marker, contours, colour in (
                ("star", star, star_contours(adv - 6, 578), YELLOW),
                ("heart", heart, heart_contours(adv - 6, 572, 0.92), PINK)):
            glyph = f"{g}.zwj{suffix}"
            badge_glyph = f"{glyph}.badge"
            _emit_contours(f, badge_glyph, contours, adv + 72)
            composite(f, glyph, [(g, 0, 0), (badge_glyph, 0, 0)], adv + 72)
            f["hmtx"][glyph] = (adv + 72, f["hmtx"][g][1])
            layers[glyph] = [(g, INK), (badge_glyph, colour)]
            rules.append(f"    sub {g} zwj {marker} by {glyph};\n")

    fea = "feature calt {\n  lookup ZWJCompose {\n" + "".join(rules)
    fea += "  } ZWJCompose;\n} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "\U0001F468\u200d\U0001F527 \U0001F469\u200d\U0001F4BB "
    "\U0001F9D1\u200d\U0001F3A8 \U0001F9D1\u200d\U0001F680",
    "\U0001F468\u200d\U0001F373 \U0001F469\u200d\U0001F393 "
    "\U0001F3F3\ufe0f\u200d\U0001F308 \U0001F3F4\u200d\u2620\ufe0f "
    "\U0001F468\u200d\U0001F469\u200d\U0001F467",
    "a\u200d★ e\u200d♥ Z\u200d★  vs  a★ e♥",
    "no joiner: \U0001F468\U0001F527 \U0001F469\U0001F4BB",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT ZWJ")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-ZWJ.ttf"))
    ap.add_argument("--family", default="SmartOT ZWJ")
    args = ap.parse_args()
    print(build_zwj(args.base, args.out, args.family))
