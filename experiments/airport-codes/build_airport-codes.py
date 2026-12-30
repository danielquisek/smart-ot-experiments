#!/usr/bin/env python3
"""SmartOT AirportCodes: type an IATA code, its city and country
appear above it (calt + COLR). Text untouched.

  PRG   LHR   JFK   CDG   DXB
  (Prague / Czechia, London / United Kingdom, New York / United
  States, Paris / France, Dubai / UAE, stacked in small type.)

Mechanism: Public-domain airport-code snapshot entries are pattern-matched by calt. Each
code's first letter has a twin glyph carrying the annotation as
scaled glyph composites (city in blue over country in slate),
centred over the three-letter code. The annotation shows once the
code is complete -- at end of text, or when a boundary follows it
(space, punctuation, hyphen, slash) -- so "PRG-LHR" annotates both
ends of the route. The base glyph carries the annotation too, so
non-COLR renderers show it in ink. A protect lookup
first twins any letter that follows a letter or digit, so codes
glued inside longer words never fire: "XPRG ", "PRGX " and "PRG1 "
stay plain, as do lowercase "prg " and unknown codes.

Limits: only the airport codes in the bundled 2026-12-30 snapshot and curated table, uppercase exact --
lowercase or mixed case never triggers, and there is no way to
extend the table from the keyboard. End of text annotates too;
a newline alone is not a boundary. The stacked
annotation rises well above cap height and long city names
("San Francisco", "Johannesburg") are wider than the code, so use
a generous line-height (about 1.75) and expect neighbouring codes
to crowd each other at tight spacing. City/country are the place
the airport serves, which is not always where it physically sits.
"""
import os as _os, sys as _sys
import json
from pathlib import Path
from fontTools.pens.recordingPen import DecomposingRecordingPen
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, word_guard

# IATA code -> (city, country) the airport serves.
CODES = {
    "PRG": ("Prague", "Czechia"),
    "VIE": ("Vienna", "Austria"),
    "BTS": ("Bratislava", "Slovakia"),
    "BUD": ("Budapest", "Hungary"),
    "WAW": ("Warsaw", "Poland"),
    "KRK": ("Kraków", "Poland"),
    "BER": ("Berlin", "Germany"),
    "MUC": ("Munich", "Germany"),
    "FRA": ("Frankfurt", "Germany"),
    "HAM": ("Hamburg", "Germany"),
    "ZRH": ("Zurich", "Switzerland"),
    "AMS": ("Amsterdam", "Netherlands"),
    "BRU": ("Brussels", "Belgium"),
    "LHR": ("London", "United Kingdom"),
    "CDG": ("Paris", "France"),
    "MAD": ("Madrid", "Spain"),
    "BCN": ("Barcelona", "Spain"),
    "LIS": ("Lisbon", "Portugal"),
    "FCO": ("Rome", "Italy"),
    "MXP": ("Milan", "Italy"),
    "ATH": ("Athens", "Greece"),
    "IST": ("Istanbul", "Türkiye"),
    "CPH": ("Copenhagen", "Denmark"),
    "ARN": ("Stockholm", "Sweden"),
    "OSL": ("Oslo", "Norway"),
    "HEL": ("Helsinki", "Finland"),
    "DUB": ("Dublin", "Ireland"),
    "KEF": ("Reykjavík", "Iceland"),
    "OTP": ("Bucharest", "Romania"),
    "SOF": ("Sofia", "Bulgaria"),
    "ZAG": ("Zagreb", "Croatia"),
    "LJU": ("Ljubljana", "Slovenia"),
    "BEG": ("Belgrade", "Serbia"),
    "RIX": ("Riga", "Latvia"),
    "TLL": ("Tallinn", "Estonia"),
    "VNO": ("Vilnius", "Lithuania"),
    "LUX": ("Luxembourg", "Luxembourg"),
    "JFK": ("New York", "United States"),
    "LAX": ("Los Angeles", "United States"),
    "ORD": ("Chicago", "United States"),
    "MIA": ("Miami", "United States"),
    "SFO": ("San Francisco", "United States"),
    "YYZ": ("Toronto", "Canada"),
    "YVR": ("Vancouver", "Canada"),
    "MEX": ("Mexico City", "Mexico"),
    "GRU": ("São Paulo", "Brazil"),
    "EZE": ("Buenos Aires", "Argentina"),
    "DXB": ("Dubai", "UAE"),
    "SIN": ("Singapore", "Singapore"),
    "HKG": ("Hong Kong", "China"),
    "NRT": ("Tokyo", "Japan"),
    "ICN": ("Seoul", "South Korea"),
    "PEK": ("Beijing", "China"),
    "DEL": ("Delhi", "India"),
    "BKK": ("Bangkok", "Thailand"),
    "SYD": ("Sydney", "Australia"),
    "AKL": ("Auckland", "New Zealand"),
    "JNB": ("Johannesburg", "South Africa"),
    "CPT": ("Cape Town", "South Africa"),
    "CAI": ("Cairo", "Egypt"),
}

# Offline public-domain OurAirports snapshot; curated forms above win.
_snapshot=json.loads((Path(__file__).parent/"airports-open-data.json").read_text())
for _code,_labels in _snapshot["airports"].items():
    CODES.setdefault(_code,tuple(_labels))

BLUE = (0x00, 0x57, 0xB8, 0xFF)     # city line
SLATE = (0x5B, 0x6B, 0x82, 0xFF)    # country line
PALETTE = [BLUE, SLATE]
CITY_SCALE, CITY_Y = 0.42, 1240     # baseline of the city line
COUNTRY_SCALE, COUNTRY_Y = 0.27, 880

ALNUM_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "0123456789áčďéěíňóřšťúůýžäöüàâçèêëîïôùûÿñøåæœã"
               "ÁČĎÉĚÍŇÓŘŠŤÚŮÝŽÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ")


def fix_component_flags(f):
    for g in f["glyf"].glyphs.values():
        for c in getattr(g, "components", []):
            c.flags |= 0x0001 | 0x0002 | 0x0004


def fix_lsbs(f, original_order):
    """COLR layer glyphs are positioned by their lsb; it must equal
    xMin or renderers (FreeType) shift the layer."""
    glyf = f["glyf"]
    for name in f.getGlyphOrder():
        if name in original_order:
            continue
        g = glyf[name]
        g.recalcBounds(glyf)
        adv, _ = f["hmtx"][name]
        f["hmtx"][name] = (adv, getattr(g, "xMin", 0))


def build_airport_codes(base_path, out_path, family):
    f = load(base_path)
    original_order = set(f.getGlyphOrder())
    adv = lambda g: f["hmtx"][g][0]

    small_cache = {}

    def scaled_twin(gname, scale):
        key = (gname, scale)
        if key not in small_cache:
            pen = TTGlyphPen(None)
            rec=DecomposingRecordingPen(f.getGlyphSet())
            f.getGlyphSet()[gname].draw(rec)
            rec.replay(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
            name = f"{gname}.s{round(scale * 100)}"
            add_glyph(f, name, pen.glyph(), round(adv(gname) * scale))
            small_cache[key] = name
        return small_cache[key]

    layer_cache = {}

    def layer_at(gname, x, y):
        """Baked COLR layer: glyph composited at (x, y), advance 0.
        Cached and x quantised so twins share layer glyphs."""
        x = round(x / 25) * 25
        key = (gname, x, y)
        if key not in layer_cache:
            tag = f"n{-x}" if x < 0 else str(x)
            name = f"{gname}.at{tag}_{y}"
            composite(f, name, [(gname, x, y)], 0)
            layer_cache[key] = name
        return layer_cache[key]

    def text_layers(text, centre_x, y, scale, colour_idx):
        glyphs = [glyph_for(f, ch) for ch in text]
        assert all(glyphs), text
        width = sum(round(adv(g) * scale) for g in glyphs)
        x = centre_x - width // 2
        out = []
        for g in glyphs:
            if g != "space":
                out.append((layer_at(scaled_twin(g, scale), x, y),
                            colour_idx))
            x += round(adv(g) * scale)
        return out

    # protect twins for every uppercase letter (code letters in
    # positions 2-3, and any glued-on capital, become .safe)
    capitals = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    for ch in capitals:
        g = glyph_for(f, ch)
        composite(f, f"{g}.safe", [(g, 0, 0)], adv(g))

    layers = {}
    variants = {}
    for code, (city, country) in CODES.items():
        first = glyph_for(f, code[0])
        code_w = sum(adv(glyph_for(f, ch)) for ch in code)
        twin = f"{first}.ac_{code}"
        twin_layers = ([(first, 0xFFFF)]
                       + text_layers(city, code_w // 2, CITY_Y,
                                     CITY_SCALE, 0)
                       + text_layers(country, code_w // 2, COUNTRY_Y,
                                     COUNTRY_SCALE, 1))
        # layer glyphs are baked at final position, so the base
        # composite can include them as the mono fallback
        composite(f, twin, [(g, 0, 0) for g, _ in twin_layers],
                  adv(first))
        layers[twin] = twin_layers
        variants[code] = twin

    alnum = word_guard(f)
    safe = [f"{glyph_for(f, c)}.safe" for c in capitals]
    boundary = [glyph_for(f, c) for c in " \u00a0.,!?;:)]}\"-–—/”’"]
    boundary = [b for b in boundary if b]
    fea = "@acAlnum = [" + " ".join(alnum) + "];\n"
    fea += "@acSafe = [" + " ".join(safe) + "];\n"
    fea += "@acBnd = [" + " ".join(boundary) + "];\n"
    fea += "lookup acProtect {\n" + "".join(
        f"  sub [@acAlnum @acSafe] {glyph_for(f, c)}' "
        f"by {glyph_for(f, c)}.safe;\n" for c in capitals) + "} acProtect;\n"
    lookups=[]
    codes=sorted(variants)
    for start in range(0,len(codes),80):
        lname=f"acAnnotate{start//80}"
        lookups.append(lname)
        fea+=f"lookup {lname} useExtension {{\n"
        for code in codes[start:start+80]:
            rest=" ".join(f"{glyph_for(f,ch)}.safe" for ch in code[1:])
            fea+=f"  ignore sub {glyph_for(f,code[0])}' {rest} [@acAlnum @acSafe];\n"
            fea+=f"  sub {glyph_for(f,code[0])}' {rest} by {variants[code]};\n"
        fea+=f"}} {lname};\n"
    fea+="feature calt {\n  lookup acProtect;\n"+"".join(f"  lookup {n};\n" for n in lookups)+"} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    fix_component_flags(f)
    fix_lsbs(f, original_order)
    rename(f, family)
    f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1600)
    f.save(out_path)
    print(out_path, len(CODES), "airport codes")
    return out_path


SAMPLE = "PRG LHR JFK "

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT AirportCodes")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-AirportCodes.ttf"))
    ap.add_argument("--family", default="SmartOT AirportCodes")
    args = ap.parse_args()
    print(build_airport_codes(args.base, args.out, args.family))
