#!/usr/bin/env python3
"""SmartOT Typing: kids' touch-typing tutor colouring.

Every letter/digit/punct glyph is substituted (calt, single subs) by a
COLR twin coloured by touch-typing finger zone on a QWERTY keyboard.
Hands are symmetric: index/middle/ring/pinky share one colour per finger
pair (4 colours), thumbs (space) are grey with a grey underline bar.
Home-row keys (a s d f j k l ; and Czech ů, incl. capitals) get an
underline marker layer in their finger colour; f and j also get a centre
dot (the tactile bump keys).

Czech diacritics are mapped to their base letter's zone (č -> c, ř -> r,
ů -> u, ...), via Unicode decomposition, so á/ä/à all follow a.
Layout choice: QWERTY. On a Czech QWERTZ board y/z are swapped and the
diacritics sit on the number row, so y/z colours (and diacritic colours)
would differ there — documented limit, one layout had to win.
Letters with no a-z base (ß, æ, ø, ł...) stay ink-coloured.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, cmap, glyph_for, composite, rect_glyph,
                              set_colr, rename)

# palette indices
INDEX, MIDDLE, RING, PINKY, THUMB = range(5)
PALETTE = [
    (0x00, 0x57, 0xB8, 0xFF),   # index  blue
    (0x0E, 0x7A, 0x3D, 0xFF),   # middle green
    (0xE8, 0x6E, 0x00, 0xFF),   # ring   orange
    (0x7B, 0x2C, 0xBF, 0xFF),   # pinky  purple
    (0x8A, 0x8A, 0x8A, 0xFF),   # thumb  grey
]

# QWERTY finger zones (both hands, symmetric colours)
ZONES = {
    PINKY: "`1qaz" + "0-=p[]\\;'/",
    RING: "2wsx" + "9ol.",
    MIDDLE: "3edc" + "8ik,",
    INDEX: "45rtfgvb" + "67yuhjnm",
}
CHAR_ZONE = {}
for zone, chars in ZONES.items():
    for ch in chars:
        CHAR_ZONE[ch] = zone
        CHAR_ZONE[ch.upper()] = zone
HOME_ROW = set("asdfjkl;ůASDFJKLŮ")
BUMP_KEYS = set("fjFJ")


def zone_for_char(ch):
    """Finger zone for a character, diacritics via their base letter."""
    if ch in CHAR_ZONE:
        return CHAR_ZONE[ch]
    base = unicodedata.normalize("NFD", ch)
    base = "".join(c for c in base if not unicodedata.combining(c))
    if len(base) == 1 and base.lower() in CHAR_ZONE:
        return CHAR_ZONE[base.lower()]
    return None


def build_typing(base_path, out_path, family):
    f = load(base_path)
    upm = f["head"].unitsPerEm
    layers = {}
    subs = []          # (source glyph, twin glyph)
    seen = set()
    marker_by_adv = {}

    def marker(adv, bump=False):
        key = (adv, bump)
        if key not in marker_by_adv:
            name = f"home.marker.{adv}" + (".bump" if bump else "")
            x0 = min(30, adv // 6)
            rect_glyph(f, name, x0, -int(0.10 * upm), adv - x0,
                       -int(0.10 * upm) + int(0.045 * upm), adv)
            if bump:
                # underline + centre dot: composite of plain marker + dot
                base_marker = marker(adv, bump=False)
                dot = f"home.dot.{adv}"
                cx, r = adv // 2, int(0.045 * upm)
                rect_glyph(f, dot, cx - r, -int(0.20 * upm), cx + r,
                           -int(0.20 * upm) + 2 * r, adv)
                composite(f, name, [(base_marker, 0, 0), (dot, 0, 0)], adv)
            marker_by_adv[key] = name
        return marker_by_adv[key]

    for cp, gname in sorted(cmap(f).items()):
        ch = chr(cp)
        if gname in seen or unicodedata.category(ch).startswith("C"):
            continue
        zone = zone_for_char(ch)
        if zone is None:
            continue
        seen.add(gname)
        adv = f["hmtx"][gname][0]
        twin = f"{gname}.type"
        if ch in HOME_ROW:
            mk = marker(adv, bump=ch in BUMP_KEYS)
            composite(f, twin, [(gname, 0, 0), (mk, 0, 0)], adv)
            layers[twin] = [(gname, zone), (mk, zone)]
        else:
            composite(f, twin, [(gname, 0, 0)], adv)
            layers[twin] = [(gname, zone)]
        subs.append((gname, twin))

    # space: thumb zone, grey underline bar so the key is visible
    space = glyph_for(f, " ")
    if space:
        adv = f["hmtx"][space][0]
        bar = "space.thumbbar"
        rect_glyph(f, bar, 6, -int(0.10 * upm), adv - 6,
                   -int(0.10 * upm) + int(0.045 * upm), adv)
        composite(f, "space.type", [(bar, 0, 0)], adv)
        layers["space.type"] = [(bar, THUMB)]
        subs.append((space, "space.type"))

    fea = "feature calt {\n" + "".join(
        f"  sub {src} by {twin};\n" for src, twin in subs) + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "a s d f g h j k l ;",
    "q w e r t y u i o p",
    "z x c v b n m , . /",
    "The quick brown fox jumps over the lazy dog.",
    "Příliš žluťoučký kůň úpěl ďábelské ódy.",
]
VIDEO_LINES = ["asdf jkl; qwerty",
               "Příliš žluťoučký kůň"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Typing")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Typing.ttf"))
    ap.add_argument("--family", default="SmartOT Typing")
    args = ap.parse_args()
    print(build_typing(args.base, args.out, args.family))
