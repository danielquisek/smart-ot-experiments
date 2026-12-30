#!/usr/bin/env python3
"""SmartOT IPGuard: IP / MAC / UUID addresses coloured by group
(calt + COLR).

IPv4: four dot-separated octets, each its own colour (blue, teal,
purple, brown); an octet over 255 turns red. MAC: six hex pairs,
colon- or hyphen-separated, alternating blue/orange. UUID: the
8-4-4-4-12 hex groups each get their own colour. Separators go grey.
Text layer untouched.

How: run-internal alphanumerics are pre-marked .cont (also after a
./:/- that follows an alphanumeric), so only a run-initial character
can start an address. The first character is tagged by lookahead over
the whole address shape plus a suffix check (a fifth dotted group, a
seventh pair, a trailing alphanumeric guard to a dead variant;
boundary and end-of-string accept). One left-to-right calt lookup per
address kind then propagates group state through glyph variants; the
separator before each IPv4 octet re-checks that octet's digits, so
validity is decided octet by octet.

Invalid-octet table: only a 3-digit octet can exceed 255, and it is
invalid exactly for the digit-class patterns [3-9]DD, 2[6-9]D and
25[6-9]; the valid 3-digit patterns are [0-1]DD, 2[0-4]D and 25[0-5].
Those six class patterns are the whole table -- no arithmetic, just
pattern matching, which is all calt can do.

Limits: octets of 4+ digits, or a fifth group, mean the whole address
stays ink (1.2.3.4.5, 1234.1.1.1). Leading zeros are fine (010.0.0.1
colours, no octal warning). A port after an IPv4 address stays ink
(8.8.8.8:53 colours the address only). MAC separators must be
consistent (all colons or all hyphens); mixed separators stay ink.
Six colon-separated number pairs of any kind look like a MAC and
colour as one (12:34:56:78:90:12). UUIDs need the hyphens; a bare
32-hex string stays ink. Addresses glued to a word (x192.168.0.1) do
not start, and a MAC followed by a hyphen and a hex letter
(AA:BB:CC:DD:EE:FF-foo) stays ink, as it reads as a longer address.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import load, glyph_for, composite, set_colr, rename, fea_class

BLUE = (0x00, 0x57, 0xB8, 0xFF)
TEAL = (0x0E, 0x7A, 0x6B, 0xFF)
PURPLE = (0x6D, 0x28, 0xD9, 0xFF)
BROWN = (0xB4, 0x53, 0x09, 0xFF)
ORANGE = (0xE0, 0x6A, 0x00, 0xFF)
GREEN = (0x0E, 0x7A, 0x3D, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
GREY = (0x6B, 0x72, 0x80, 0xFF)
PALETTE = [BLUE, TEAL, PURPLE, BROWN, ORANGE, GREEN, RED, GREY]
# palette indices: 0 blue 1 teal 2 purple 3 brown 4 orange 5 green
#                  6 red (invalid octet) 7 grey (separators)
IP_COLOURS = [0, 1, 2, 3]
MAC_COLOURS = [0, 4, 0, 4, 0, 4]
UUID_COLOURS = [0, 1, 2, 4, 5]
DIGITS = "0123456789"
HEX = "0123456789abcdefABCDEF"
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BOUNDARY = " ,;:!?)]}\"'/([{<>=*&%$#@~`^|\\.-:+"
# valid / invalid 3-digit octet patterns as digit-value classes
VALID3 = [("D01", "Dc", "Dc"), ("D2", "Dc04", "Dc"), ("D2", "Dc5", "Dc05")]
INVALID3 = [("D39", "Dc", "Dc"), ("D2", "Dc69", "Dc"), ("D2", "Dc5", "Dc69")]


def build_ipguard(base_path, out_path, family):
    f = load(base_path)
    glyph = {c: glyph_for(f, c) for c in DIGITS + LETTERS}
    digits = [glyph[c] for c in DIGITS]
    hexes = [glyph[c] for c in HEX]
    alnum = digits + [glyph[c] for c in LETTERS]
    period, colon, hyphen = (glyph_for(f, c) for c in ".:-")

    # ---- variants -------------------------------------------------------
    layers = {}

    def variant(g, suffix, colour_idx=None):
        name = f"{g}.{suffix}"
        composite(f, name, [(g, 0, 0)], f["hmtx"][g][0])
        if colour_idx is not None:
            layers[name] = [(g, colour_idx)]
        return name

    for g in alnum:
        variant(g, "cont")
        variant(g, "dead")
    for k in range(1, 5):
        for g in digits:
            variant(g, f"ip{k}", IP_COLOURS[k - 1])
            variant(g, f"bad{k}", 6)
    for k in range(1, 7):
        for g in hexes:
            variant(g, f"mac{k}", MAC_COLOURS[k - 1])
    for k in range(1, 6):
        for g in hexes:
            variant(g, f"uuid{k}", UUID_COLOURS[k - 1])
    for k in range(2, 5):
        variant(period, f"ipDot{k}ok", 7)
        variant(period, f"ipDot{k}bad", 7)
    for k in range(2, 7):
        variant(colon, f"macSep{k}", 7)
        variant(hyphen, f"macSep{k}", 7)
    for k in range(2, 6):
        variant(hyphen, f"uuidSep{k}", 7)

    # ---- classes --------------------------------------------------------
    fea = fea_class("D", digits)
    fea += fea_class("Dc", [f"{g}.cont" for g in digits])
    fea += fea_class("Hex", hexes)
    fea += fea_class("Hexc", [f"{g}.cont" for g in hexes])
    fea += fea_class("Lc", [f"{glyph[c]}.cont" for c in LETTERS])
    fea += fea_class("Ac", [f"{g}.cont" for g in alnum])
    fea += fea_class("alnum", alnum)
    fea += fea_class("alnumAny", alnum + [f"{g}.cont" for g in alnum])
    bnd = [glyph_for(f, c) for c in BOUNDARY]
    fea += fea_class("BND", [g for g in bnd if g])
    # digit-value classes, plain (first octet) and .cont (later octets)
    for name, chars in (("D01", "01"), ("D2", "2"), ("D39", "3456789")):
        fea += fea_class(name, [glyph[c] for c in chars])
    for name, chars in (("Dc01", "01"), ("Dc2", "2"),
                        ("Dc39", "3456789"), ("Dc04", "01234"),
                        ("Dc5", "5"), ("Dc05", "012345"),
                        ("Dc69", "6789")):
        fea += fea_class(name, [f"{glyph[c]}.cont" for c in chars])
    for k in range(1, 5):
        fea += fea_class(f"prevIp{k}",
                         [f"{g}.ip{k}" for g in digits] +
                         [f"{g}.bad{k}" for g in digits])
    for k in range(1, 7):
        fea += fea_class(f"prevMac{k}", [f"{g}.mac{k}" for g in hexes])
    for k in range(1, 6):
        fea += fea_class(f"prevUuid{k}", [f"{g}.uuid{k}" for g in hexes])

    # ---- simple substitution lookups ------------------------------------
    def simple_lookup(name, pairs):
        out = f"lookup {name} {{\n"
        out += "".join(f"  sub {a} by {b};\n" for a, b in pairs)
        return out + f"}} {name};\n"

    fea += simple_lookup("toCont", [(g, f"{g}.cont") for g in alnum])
    fea += simple_lookup("toDead", [(g, f"{g}.dead") for g in alnum])
    for k in range(1, 5):
        fea += simple_lookup(f"toIp{k}",
                             [(g, f"{g}.ip{k}") for g in digits] +
                             [(f"{g}.cont", f"{g}.ip{k}") for g in digits])
        fea += simple_lookup(f"toBad{k}",
                             [(g, f"{g}.bad{k}") for g in digits] +
                             [(f"{g}.cont", f"{g}.bad{k}") for g in digits])
    for k in range(1, 7):
        fea += simple_lookup(f"toMac{k}",
                             [(g, f"{g}.mac{k}") for g in hexes] +
                             [(f"{g}.cont", f"{g}.mac{k}") for g in hexes])
    for k in range(1, 6):
        fea += simple_lookup(f"toUuid{k}",
                             [(g, f"{g}.uuid{k}") for g in hexes] +
                             [(f"{g}.cont", f"{g}.uuid{k}") for g in hexes])
    for k in range(2, 5):
        fea += simple_lookup(f"toIpDot{k}ok",
                             [(period, f"{period}.ipDot{k}ok")])
        fea += simple_lookup(f"toIpDot{k}bad",
                             [(period, f"{period}.ipDot{k}bad")])
    for k in range(2, 7):
        fea += simple_lookup(f"toMacSep{k}",
                             [(colon, f"{colon}.macSep{k}"),
                              (hyphen, f"{hyphen}.macSep{k}")])
    for k in range(2, 6):
        fea += simple_lookup(f"toUuidSep{k}",
                             [(hyphen, f"{hyphen}.uuidSep{k}")])

    # ---- marking ----------------------------------------------------------
    fea += ("lookup markAlnum { sub @alnumAny @alnum' lookup toCont; } "
            "markAlnum;\n")
    mark_punct = "".join(
        f"  sub @alnumAny {p} @alnum' lookup toCont;\n"
        for p in (period, colon, hyphen))
    fea += f"lookup markAfterPunct {{\n{mark_punct}}} markAfterPunct;\n"

    # Suffix handling shared by the three start taggers: specific guards
    # first (they only match maximal shapes, so they cannot steal a
    # longer valid shape), then boundary accept, then end-of-string.
    def start_rules(anchor, shape, accept, guards):
        rules = [f"  sub {anchor}' lookup toDead {shape} {g};\n"
                 for g in guards]
        rules.append(f"  sub {anchor}' lookup {accept} {shape} @BND;\n")
        rules.append(f"  sub {anchor}' lookup {accept} {shape};\n")
        return rules

    # ---- UUID start -------------------------------------------------------
    uuid_shape = " ".join(
        ["@Hexc"] * 7 + [hyphen] + ["@Hexc"] * 4 + [hyphen] +
        ["@Hexc"] * 4 + [hyphen] + ["@Hexc"] * 4 + [hyphen] +
        ["@Hexc"] * 12)
    uuid_guards = ["@Ac", f"{hyphen} @Ac", f"{colon} @Hexc",
                   f"{period} @Dc"]
    fea += ("lookup tagUuid {\n" +
            "".join(start_rules("@Hex", uuid_shape, "toUuid1",
                                uuid_guards)) +
            "} tagUuid;\n")

    # ---- MAC start --------------------------------------------------------
    mac_rules = []
    for sep in (colon, hyphen):
        shape = " ".join(["@Hexc"] + [sep, "@Hexc", "@Hexc"] * 5)
        guards = ["@Ac", f"{colon} @Ac", f"{hyphen} @Hexc",
                  f"{period} @Dc"]
        mac_rules += start_rules("@Hex", shape, "toMac1", guards)
    fea += "lookup tagMac {\n" + "".join(mac_rules) + "} tagMac;\n"

    # ---- IPv4 start ---------------------------------------------------------
    # First-octet token options with their validity; later octets are
    # length-only here (validity is checked at each dot). Chunked into
    # one lookup per first-octet length to keep rule sets modest.
    first_octets = {
        1: [(["@D"], True)],
        2: [(["@D", "@Dc"], True)],
        3: [([f"@{a}", f"@{b}", f"@{c}"], True) for a, b, c in VALID3] +
           [([f"@{a}", f"@{b}", f"@{c}"], False) for a, b, c in INVALID3],
    }
    later = [["@Dc"], ["@Dc", "@Dc"], ["@Dc", "@Dc", "@Dc"]]
    ip_lookups = []
    for length, options in first_octets.items():
        # Phases across all shapes: guards, boundary accepts, then
        # end-of-string accepts last, so a short shape's end accept
        # cannot steal the prefix of a longer, guarded shape
        # (1.2.3.4444). Anchor is the first octet's first token, so
        # its digit-value class decides validity.
        phased = [[], [], []]
        for first, valid in options:
            accept = "toIp1" if valid else "toBad1"
            for o2 in later:
                for o3 in later:
                    for o4 in later:
                        shape = " ".join(first[1:] + [period] + o2 +
                                         [period] + o3 + [period] + o4)
                        guards = [f"{period} @Dc", "@Lc"]
                        if len(o4) == 3:
                            guards.append("@Dc")
                        for g in guards:
                            phased[0].append(
                                f"  sub {first[0]}' lookup toDead "
                                f"{shape} {g};\n")
                        phased[1].append(
                            f"  sub {first[0]}' lookup {accept} "
                            f"{shape} @BND;\n")
                        phased[2].append(
                            f"  sub {first[0]}' lookup {accept} "
                            f"{shape};\n")
        rules = phased[0] + phased[1] + phased[2]
        name = f"tagIp{length}"
        fea += f"lookup {name} {{\n" + "".join(rules) + f"}} {name};\n"
        ip_lookups.append(name)

    # ---- propagation: IPv4 --------------------------------------------------
    # Octet patterns after a dot, longest first so a 3-digit octet is
    # never read as a shorter one; validity from the class table.
    def octet_patterns():
        pats = []
        for a, b, c in INVALID3:
            # first digit of a later octet is .cont: map plain classes
            pats.append(([f"@{x}" for x in
                          (a.replace("D", "Dc", 1), b, c)], False))
        for a, b, c in VALID3:
            pats.append(([f"@{x}" for x in
                          (a.replace("D", "Dc", 1), b, c)], True))
        pats.append((["@Dc", "@Dc"], True))
        pats.append((["@Dc"], True))
        return pats

    rules = []
    for k in range(1, 4):
        for toks, valid in octet_patterns():
            look = " ".join(toks + ([period] if k < 3 else []))
            target = f"toIpDot{k + 1}{'ok' if valid else 'bad'}"
            rules.append(f"  sub @prevIp{k} {period}' lookup {target} "
                         f"{look};\n")
    for k in range(2, 5):
        rules.append(f"  sub {period}.ipDot{k}ok @Dc' lookup toIp{k};\n")
        rules.append(f"  sub {period}.ipDot{k}bad @Dc' lookup toBad{k};\n")
    # continuation digits keep their octet's ok/bad colour
    for k in range(1, 5):
        ok_prev = " ".join(f"{g}.ip{k}" for g in digits)
        bad_prev = " ".join(f"{g}.bad{k}" for g in digits)
        rules.append(f"  sub [{ok_prev}] @Dc' lookup toIp{k};\n")
        rules.append(f"  sub [{bad_prev}] @Dc' lookup toBad{k};\n")
    fea += "lookup propagateIp {\n" + "".join(rules) + "} propagateIp;\n"

    # ---- propagation: MAC ---------------------------------------------------
    rules = []
    for k in range(1, 6):
        for sep in (colon, hyphen):
            rules.append(f"  sub @prevMac{k} {sep}' lookup toMacSep{k + 1} "
                         f"@Hexc @Hexc;\n")
    for k in range(2, 7):
        rules.append(f"  sub {colon}.macSep{k} @Hexc' lookup toMac{k};\n")
        rules.append(f"  sub {hyphen}.macSep{k} @Hexc' lookup toMac{k};\n")
    for k in range(1, 7):
        rules.append(f"  sub @prevMac{k} @Hexc' lookup toMac{k};\n")
    fea += "lookup propagateMac {\n" + "".join(rules) + "} propagateMac;\n"

    # ---- propagation: UUID --------------------------------------------------
    rules = []
    for k in range(1, 5):
        rules.append(f"  sub @prevUuid{k} {hyphen}' lookup toUuidSep{k + 1} "
                     f"@Hexc;\n")
    for k in range(2, 6):
        rules.append(f"  sub {hyphen}.uuidSep{k} @Hexc' lookup toUuid{k};\n")
    for k in range(1, 6):
        rules.append(f"  sub @prevUuid{k} @Hexc' lookup toUuid{k};\n")
    fea += ("lookup propagateUuid {\n" + "".join(rules) +
            "} propagateUuid;\n")

    fea += ("feature calt {\n"
            "  lookup markAlnum;\n"
            "  lookup markAfterPunct;\n"
            "  lookup tagUuid;\n"
            "  lookup tagMac;\n"
            + "".join(f"  lookup {n};\n" for n in ip_lookups) +
            "  lookup propagateIp;\n"
            "  lookup propagateMac;\n"
            "  lookup propagateUuid;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "192.168.0.1   10.0.0.256",
    "AA:BB:CC:DD:EE:FF",
    "550e8400-e29b-41d4-a716-446655440000",
    "999.1.1.1   8.8.8.8:53   1.2.3.4.5",
]

if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT IPGuard")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-IPGuard.ttf"))
    ap.add_argument("--family", default="SmartOT IPGuard")
    args = ap.parse_args()
    print(build_ipguard(args.base, args.out, args.family))
