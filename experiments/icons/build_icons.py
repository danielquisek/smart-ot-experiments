#!/usr/bin/env python3
"""SmartOT Icons: a small drawn icon appears before recognised entities.

Type a contact card and the font itself annotates it: an envelope
before an e-mail address, a handset before a phone number, a link
before a URL, a calendar before a date or time, a banknote before
money, a percent badge before a percentage, a person before a
capitalised name pair, and a map pin before a street address
("12 Main Street"). The icons are extra glyphs inserted by calt
multiple substitution (one glyph becomes icon + itself), drawn as
simple geometric COLR artwork in this builder. The text layer never
changes: copy/paste keeps the original, calt off removes the icons.

Mechanism (pattern detection only, no parsing):
 1. protect: a Latin letter/digit preceded by a letter/digit becomes
    an identical .cont twin, so only entity-initial glyphs stay plain
    and patterns can anchor at a start (including start of text).
    Digits after a thousands/decimal separator or a currency symbol
    are protected too, so an amount cannot re-trigger mid-number.
 2. each entity type then runs in precedence order (e-mail, URL,
    address, date/time, phone, money, percent, name). A match swaps
    its first glyph for icon + a .done twin of that glyph, so no
    second icon can fire on the same entity.
 3. e-mail/URL/address additionally claim their interior with state
    twins (identical rendering): e-mail propagates backwards from a
    validated @domain.tld to find its start, URL claims to the next
    space, address claims up to its Street/Road/... suffix. That
    stops e.g. the capitalised street name earning a person icon.

Scope: e-mails need @ + domain + dot + 2-letter TLD (ASCII local
part); URLs need http://, https:// or www.; phones need grouped
formats (+420 777 123 456, 415-555-0132, (415) 555-0132, ...);
dates are YYYY-MM-DD, DD/MM/YYYY (also . or -), "12 May 2027",
"May 12, 2027", times HH:MM; money is $/£/€ before an amount or
USD/EUR/GBP/CZK/Kč/dollars/pounds/euros after one (glued or spaced); percent is an amount
before % or the word percent; a name is two capitalised words;
an address is a house number, capitalised street words and a
listed street suffix (Street, Road, Avenue, Lane, Drive, ... St,
Rd, Ave, ...).

Limits: shapes, not meaning. Any two capitalised words earn a
person ("Quick Brown" too; The/This/weekdays are excepted, single
capitalised words and plain numbers stay plain), a bare domain
(example.com) earns nothing, contiguous phone numbers without a
leading + and dates without a year are missed, invalid dates/times
(99/99/9999, 25:70) still earn a calendar, and a suffix amount hard after another
number ("777 123 456 USD") can earn a second icon. Latin letters
only (to Latin Extended-A); all-caps names do not match.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (load, cmap, glyph_for, composite, add_glyph,
                              set_colr, rename, fea_class)

# ---------------------------------------------------------------- icons
# Palette (index = position). Icons sit in x 30..650, y 20..680 of a
# 740-unit advance, roughly cap height, so they read as small pictograms
# in running text rather than emoji-sized pictures.
PALETTE = [
    (0x1B, 0x6A, 0xC9, 0xFF),   # 0 blue      envelope, link
    (0xFF, 0xFF, 0xFF, 0xFF),   # 1 white     counters, details
    (0x9E, 0xC8, 0xEE, 0xFF),   # 2 pale blue envelope folds
    (0x0E, 0x7A, 0x3D, 0xFF),   # 3 green     handset, banknote
    (0x7F, 0xC8, 0x9B, 0xFF),   # 4 pale green handset stripe
    (0x0E, 0x8A, 0x8A, 0xFF),   # 5 teal      second link, shoulders
    (0xD9, 0x2B, 0x2B, 0xFF),   # 6 red       calendar, pin
    (0xF5, 0xE9, 0xC8, 0xFF),   # 7 cream     banknote inner
    (0x7B, 0x3F, 0xB8, 0xFF),   # 8 purple    percent badge
    (0xE8, 0x7A, 0x1E, 0xFF),   # 9 orange    person head
    (0x8F, 0x1D, 0x1D, 0xFF),   # 10 dark red pin centre
]
ICON_ADV = 740


def _area(pts):
    return sum(x1 * y2 - x2 * y1
               for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1])) / 2


def _contour(pts, hole=False):
    """Polygon contour with TrueType winding (outer CW, hole CCW)."""
    pts = [(round(x), round(y)) for x, y in pts]
    if (_area(pts) > 0) != hole:
        pts.reverse()
    return pts


def rect(x0, y0, x1, y1):
    return _contour([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def rrect(x0, y0, x1, y1, r, hole=False):
    pts = []
    for cx, cy, a0 in [(x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90),
                       (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)]:
        for a in range(a0, a0 + 91, 15):
            pts.append((cx + r * math.cos(math.radians(a)),
                        cy + r * math.sin(math.radians(a))))
    return _contour(pts, hole)


def circle(cx, cy, r, hole=False, n=36):
    return _contour([(cx + r * math.cos(2 * math.pi * i / n),
                      cy + r * math.sin(2 * math.pi * i / n))
                     for i in range(n)], hole)


def ring(cx, cy, r_out, r_in):
    return [circle(cx, cy, r_out), circle(cx, cy, r_in, hole=True)]


def poly(pts):
    return _contour(pts)


def thick_line(p0, p1, w):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    d = math.hypot(dx, dy)
    nx, ny = -dy / d * w / 2, dx / d * w / 2
    return _contour([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny),
                     (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)])


def thick_polyline(pts, w):
    """One contour per segment; overlaps merge visually in one layer."""
    return [thick_line(a, b, w) for a, b in zip(pts, pts[1:])]


def arc_band(cx, cy, r_out, r_in, a_from, a_to, n=28):
    outer = [(cx + r_out * math.cos(math.radians(a_from + (a_to - a_from) * i / n)),
              cy + r_out * math.sin(math.radians(a_from + (a_to - a_from) * i / n)))
             for i in range(n + 1)]
    inner = [(cx + r_in * math.cos(math.radians(a_from + (a_to - a_from) * i / n)),
              cy + r_in * math.sin(math.radians(a_from + (a_to - a_from) * i / n)))
             for i in range(n, -1, -1)]
    return _contour(outer + inner)


def rotated(contours, cx, cy, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    out = []
    for pts in contours:
        moved = [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]
        out.append(_contour(moved, hole=_area(pts) > 0))
    return out


def icon_layers():
    """{icon name: [(palette index, [contours]), ...]} back to front."""
    mail = [
        (0, [rrect(40, 82, 640, 618, 45)]),
        (1, [rrect(88, 130, 592, 570, 32)]),
        (2, thick_polyline([(92, 134), (272, 318)], 30)
            + thick_polyline([(588, 134), (408, 318)], 30)),
        (0, thick_polyline([(92, 566), (340, 330), (588, 566)], 46)),
    ]
    # handset: arc band bulging NE, earpieces at the NW and SE ends
    ear = [rrect(-118, -66, 118, 66, 60)]
    phone = [
        (3, [arc_band(340, 340, 302, 202, 138, -48)]
            + rotated(ear, 158, 522, -45) + rotated(ear, 522, 158, -45)),
        (4, [arc_band(340, 340, 262, 238, 128, -38)]),
    ]
    link_a = [rrect(-215, -120, 215, 120, 116),
              rrect(-148, -52, 148, 52, 50, hole=True)]
    link = [
        (0, rotated(link_a, 245, 440, -45)),
        (5, rotated(link_a, 435, 240, -45)),
    ]
    dots = [circle(x, y, 34) for x in (192, 340, 488) for y in (352, 208)]
    calendar = [
        (6, [rrect(72, 58, 608, 602, 42)]),
        (1, [rrect(110, 96, 570, 468, 28)]),
        (6, dots),
        (1, [circle(192, 534, 26), circle(488, 534, 26)]),
        (6, [rrect(168, 556, 216, 682, 22), rrect(464, 556, 512, 682, 22)]),
    ]
    money = [
        (3, [rrect(30, 138, 650, 542, 38)]),
        (7, [rrect(66, 174, 614, 506, 28)]),
        (3, [circle(340, 340, 112)]
            + [circle(x, y, 30) for x in (126, 554) for y in (446, 234)]),
        (7, [rect(326, 252, 354, 428)]),
        (3, [rect(282, 326, 398, 354)]),
    ]
    percent = [
        (8, [circle(340, 340, 302)]),
        (1, [thick_line((228, 212), (452, 468), 58)]
            + ring(238, 448, 90, 48) + ring(442, 232, 90, 48)),
    ]
    shoulders = _contour(
        [(340 + 258 * math.cos(math.radians(a)),
          142 + 258 * math.sin(math.radians(a))) for a in range(0, 181, 10)]
        + [(82, 42), (598, 42)])
    person = [
        (5, [shoulders]),
        (9, [circle(340, 472, 146)]),
        (1, [poly([(288, 252), (392, 252), (340, 132)])]),
    ]
    pin_arc = [(340 + 218 * math.cos(math.radians(a)),
                432 + 218 * math.sin(math.radians(a)))
               for a in range(222, -41, -8)]
    pin = [
        (6, [_contour(pin_arc + [(340, 24)])]),
        (1, [circle(340, 432, 94)]),
        (10, [circle(340, 432, 40)]),
    ]
    icons = {"mail": mail, "phone": phone, "link": link,
             "calendar": calendar, "money": money, "percent": percent,
             "person": person, "pin": pin}
    # scale the artwork up a touch so the pictograms stay legible at
    # text sizes (drawn box ~690x720 of the 740 advance, cap height)
    def grow(contours):
        return [[(round(350 + (x - 340) * 1.10),
                  round(347 + (y - 335) * 1.10)) for x, y in pts]
                for pts in contours]
    return {name: [(pal, grow(contours)) for pal, contours in spec]
            for name, spec in icons.items()}


# ---------------------------------------------------------------- build
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December",
          "Jan", "Feb", "Mar", "Apr", "Jun", "Jul", "Aug", "Sep", "Sept",
          "Oct", "Nov", "Dec"]
STREET_SUFFIXES = ["Street", "Road", "Avenue", "Lane", "Drive", "Boulevard",
                   "Square", "Place", "Court", "Terrace", "Crescent",
                   "Close", "Way",
                   "St", "Rd", "Ave", "Ln", "Dr", "Blvd", "Sq", "Pl",
                   "Ct", "Ter"]
# capitalised words that must not start a "name" pair
NAME_STOP = ["The", "This", "That", "These", "Those", "Dear", "Hello",
             "Thanks", "Please", "Monday", "Tuesday", "Wednesday",
             "Thursday", "Friday", "Saturday", "Sunday"]


def build_icons(base_path, out_path, family):
    f = load(base_path)
    cm = cmap(f)

    def latin(cat):
        return [g for cp, g in sorted(cm.items())
                if cp < 0x250 and unicodedata.category(chr(cp)) == cat]

    upper, lower = latin("Lu"), latin("Ll")
    letters = upper + lower
    digits = [glyph_for(f, c) for c in "0123456789"]
    ascii_letters = [glyph_for(f, c) for c in
                     "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"]
    space, nbsp = glyph_for(f, " "), glyph_for(f, "\u00a0")
    spaces = [g for g in (space, nbsp) if g]
    G = {c: glyph_for(f, c) for c in
         "@.,%+-_:/()$£€'~?#[]!$&*;="}

    # ---- twin factories -------------------------------------------------
    made = {}

    def twin(src, suffix, base=None):
        """Identical-rendering twin of glyph `src` (outline of `base`)."""
        name = f"{src}.{suffix}"
        if name not in made:
            base = base or src.split(".")[0]
            composite(f, name, [(base, 0, 0)], f["hmtx"][base][0])
            made[name] = base
        return name

    cont = {g: twin(g, "cont") for g in letters + digits}
    done = {g: twin(g, "done") for g in
            letters + digits + [G[c] for c in "+()$£€-._%:,/"] if g}
    lower_cont = [cont[g] for g in lower]
    digits_cont = [cont[g] for g in digits]

    def seq(word):
        """Glyph sequence for a word after a boundary: first glyph plain,
        following letters/digits .cont (as protect leaves them)."""
        out = []
        for i, ch in enumerate(word):
            g = glyph_for(f, ch)
            out.append(cont[g] if i and g in cont else g)
        return " ".join(out)

    # ---- icon glyphs ------------------------------------------------------
    layers = {}
    icon_glyph = {}
    for name, spec in icon_layers().items():
        base = f"icon.{name}"
        layer_names = []
        for i, (pal, contours) in enumerate(spec):
            pen = TTGlyphPen(None)
            for pts in contours:
                pen.moveTo(pts[0])
                for p in pts[1:]:
                    pen.lineTo(p)
                pen.closePath()
            lname = f"{base}.{i}"
            lsb = min(x for pts in contours for x, _ in pts)
            add_glyph(f, lname, pen.glyph(), ICON_ADV, lsb=lsb)
            layer_names.append((lname, pal))
        # base glyph = monochrome composite of the layers (non-COLR
        # fallback silhouette); COLR paints the layers in colour
        composite(f, base, [(n, 0, 0) for n, _ in layer_names], ICON_ADV)
        f["hmtx"][base] = (ICON_ADV,
                           min(f["hmtx"][n][1] for n, _ in layer_names))
        layers[base] = layer_names
        icon_glyph[name] = base

    # ---- classes ----------------------------------------------------------
    fea = ""
    fea += fea_class("upper", upper)
    fea += fea_class("lower", lower)
    fea += fea_class("letters", letters)
    fea += fea_class("digits", digits)
    fea += fea_class("digitsCont", digits_cont)
    fea += fea_class("digitsAny", digits + digits_cont)
    fea += fea_class("lowerCont", lower_cont)
    fea += fea_class("alnum", letters + digits)
    fea += fea_class("alnumAny", letters + digits
                     + [cont[g] for g in letters + digits])
    fea += fea_class("sp", spaces)

    # ---- nested lookups ---------------------------------------------------
    def single_lookup(name, mapping):
        rules = "".join(f"  sub {s} by {t};\n" for s, t in mapping.items())
        return f"lookup {name} {{\n{rules}}} {name};\n"

    def insert_lookup(name, icon, sources):
        """Multiple substitution: glyph -> icon + its .done twin.
        sources: {glyph to replace: base glyph for the .done twin}."""
        rules = "".join(f"  sub {s} by {icon_glyph[icon]} {done[b]};\n"
                        for s, b in sources.items())
        return f"lookup {name} {{\n{rules}}} {name};\n"

    fea += single_lookup("toCont", cont)
    fea += single_lookup("keepSpace", {g: g for g in spaces})
    # .done twins for the marked interior of a name pair
    name_done = {}
    for g in upper:
        name_done[g] = done[g]
    for g in lower:
        name_done[cont[g]] = twin(cont[g], "done", base=g)
    fea += single_lookup("toNameDone", name_done)

    stages = []          # (lookup name, rules) in application order

    def stage(name, rules, times=1):
        for i in range(times):
            stages.append((f"{name}{i}" if times > 1 else name, rules))

    # ---- 1. protect -------------------------------------------------------
    stage("protect",
          "  sub @alnumAny @alnum' lookup toCont;\n"
          f"  sub @digitsAny [{G[',']} {G['.']}] @digits' lookup toCont;\n"
          f"  sub [{G['$']} {G['£']} {G['€']}] @digits' lookup toCont;\n"
          f"  sub [{G['$']} {G['£']} {G['€']}] @sp @digits' lookup toCont;\n"
          f"  sub {G['+']} @digits' lookup toCont;\n")

    # ---- 2. e-mail ----------------------------------------------------------
    local_punct = [G[c] for c in "._%+-"]
    local_src = ascii_letters + digits + local_punct
    local_any = local_src + [cont[g] for g in ascii_letters + digits]
    mail = {g: twin(g, "mail", base=g.split(".")[0]) for g in local_any}
    mail[G["@"]] = twin(G["@"], "mail")  # period is in local_punct
    mail_done = {g: twin(g, "maildone", base=g.split(".")[0])
                 for g in local_any + [G["@"]]}
    fea += fea_class("localAny", local_any)
    fea += fea_class("domainAny",
                     ascii_letters + digits
                     + [cont[g] for g in ascii_letters + digits] + [G["-"]])
    fea += fea_class("mailTwins", sorted(mail.values()))
    fea += fea_class("mailDoneTwins", sorted(mail_done.values()))
    fea += single_lookup("toMail", mail)
    fea += single_lookup("toMailDone",
                         {mail[g]: mail_done[g] for g in mail})
    ascii_upper = [glyph_for(f, c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    ascii_lower = [glyph_for(f, c) for c in "abcdefghijklmnopqrstuvwxyz"]
    fea += fea_class("asciiLetters", ascii_letters)
    fea += fea_class("asciiLowerCont", [cont[g] for g in ascii_lower])
    fea += fea_class("asciiUpperCont", [cont[g] for g in ascii_upper])
    # mark the @ only when domain.tld follows (domain 1-15 glyphs,
    # TLD at least 2 letters; subdomains match at the first dot)
    email_mark = "".join(
        f"  sub @localAny {G['@']}' lookup toMail "
        + " ".join(["@domainAny"] * dlen)
        + f" {G['.']} @asciiLetters [@asciiLowerCont @asciiUpperCont];\n"
        for dlen in range(1, 33))
    stage("emailMark", email_mark)
    # claim the local part backwards and the domain forwards
    stage("emailBack", "  sub @localAny' lookup toMail @mailTwins;\n", 70)
    stage("emailFwd",
          f"  sub @mailTwins [@domainAny {G['.']}]' lookup toMail;\n", 30)
    # if claiming stopped at an unclaimable letter/digit (e.g. á in the
    # local part), this is not the entity start: no icon at all
    stage("emailGuard",
          "  sub @alnumAny @mailTwins' lookup toMailDone;\n")
    # every claimed glyph except the first becomes .maildone, leaving
    # the leftmost .mail twin to receive the envelope
    stage("emailNonLeft",
          "  sub [@mailTwins @mailDoneTwins] @mailTwins' "
          "lookup toMailDone;\n", 3)
    fea += insert_lookup("insMail", "mail",
                         {mail[g]: g.split(".")[0] for g in local_src})
    stage("emailInsert", "  sub @mailTwins' lookup insMail;\n")

    # ---- 3. URL -------------------------------------------------------------
    url_punct = [G[c] for c in ".-_~:/?#[]@!$&'()*+,;=%" if G[c]]
    url_src = (ascii_letters + digits
               + [cont[g] for g in ascii_letters + digits] + url_punct)
    url_twin = {g: twin(g, "url", base=g.split(".")[0]) for g in url_src}
    fea += fea_class("urlTarget", url_src)
    fea += fea_class("urlTwins", sorted(url_twin.values()))
    fea += single_lookup("toUrl", url_twin)
    fea += insert_lookup("insLink", "link",
                         {glyph_for(f, "h"): glyph_for(f, "h"),
                          glyph_for(f, "w"): glyph_for(f, "w")})
    h, w = glyph_for(f, "h"), glyph_for(f, "w")
    # seq() leaves the first letter plain and the rest .cont; the
    # marked glyph is that first letter, the rest is lookahead
    stage("urlInsert",
          f"  sub {h}' lookup insLink {' '.join(seq('https').split(' ')[1:])} "
          f"{G[':']} {G['/']} {G['/']} @alnum;\n"
          + f"  sub {h}' lookup insLink {' '.join(seq('http').split(' ')[1:])} "
          f"{G[':']} {G['/']} {G['/']} @alnum;\n"
          + f"  sub {w}' lookup insLink {' '.join(seq('www').split(' ')[1:])} "
          f"{G['.']} @alnum;\n")
    # claim the rest of the token (to the next space) so nothing inside
    # the URL earns its own icon
    stage("urlClaim",
          f"  sub [{icon_glyph['link']} {done[h]} {done[w]} @urlTwins] "
          "@urlTarget' lookup toUrl;\n", 40)

    # ---- 4. street address --------------------------------------------------
    addr_end = {}
    for suffix in STREET_SUFFIXES:
        cap = glyph_for(f, suffix[0])
        addr_end[cap] = twin(cap, "addrend")
    fea += fea_class("addrEndCaps", sorted(addr_end.values()))
    fea += single_lookup("toAddrEnd", addr_end)
    stage("addrSuffix",
          "".join(f"  sub @sp {seq(s).split(' ', 1)[0]}' lookup toAddrEnd "
                  f"{' '.join(seq(s).split(' ')[1:])};\n"
                  for s in STREET_SUFFIXES))
    fea += insert_lookup("insPin", "pin", {g: g for g in digits})
    # Claim the capitalised street name backwards from the suffix
    # (any number of words: 12 Martin Luther King Boulevard). The
    # claim stops at the house number, whose digits are not claimable,
    # and claimed capitals cannot earn a person icon.
    street_src = upper + lower_cont + spaces
    street_twin = {g: twin(g, "street", base=g.split(".")[0])
                   for g in street_src}
    fea += fea_class("streetTarget", street_src)
    fea += fea_class("streetTwins", sorted(street_twin.values()))
    fea += fea_class("streetSpaces", [street_twin[g] for g in spaces])
    fea += fea_class("streetCaps", [street_twin[g] for g in upper])
    fea += single_lookup("toStreet", street_twin)
    stage("streetClaim",
          "  sub @streetTarget' lookup toStreet "
          "[@streetTwins @addrEndCaps];\n", 80)
    # pin before a house number (1-5 digits, optional letter: 12A)
    # that stands directly before the claimed street name
    pin_rules = []
    for ndig in range(1, 6):
        for house_letter in ("", " @asciiUpperCont"):
            pin_rules.append(
                f"  sub @digits' lookup insPin"
                f"{' @digitsCont' * (ndig - 1)}{house_letter} "
                "@streetSpaces @streetCaps;\n")
    stage("addrPin", "".join(pin_rules))

    # Interior marking shared by date/time and phone: matched glyphs
    # become .done twins so a tail of the match (the 30:45 inside
    # 9:30:45, the year inside a date) cannot earn a second icon.
    keep_done = {g: g for g in spaces}
    keep_done.update({g: done[g] for g in digits + letters})
    keep_done.update({cont[g]: twin(cont[g], "done", base=g)
                      for g in digits + letters})
    for ch in ")-:,/":
        keep_done[G[ch]] = done[G[ch]]
    fea += single_lookup("toKeepDone", keep_done)
    kd = "' lookup toKeepDone"

    # ---- 5. date / time -------------------------------------------------------
    month_caps = {glyph_for(f, m[0]): glyph_for(f, m[0]) for m in MONTHS}
    fea += insert_lookup("insCal", "calendar",
                         {**{g: g for g in digits}, **month_caps})

    def num(n):
        return "@digits" + " @digitsCont" * (n - 1)

    def num_any(n):
        """Number after a separator: first digit may be plain or .cont
        (protect claims digits after . and ,)."""
        return "@digitsAny" + " @digitsCont" * (n - 1)

    date_rules = []
    # YYYY-MM-DD
    date_rules.append(
        f"  sub @digits' lookup insCal @digitsCont @digitsCont @digitsCont "
        f"{G['-']} {num(2)} {G['-']} {num(2)};\n")
    # DD/MM/YYYY, DD.MM.YYYY, DD-MM-YYYY (1-2 digit day and month)
    for sep in (G["/"], G["."], G["-"]):
        for dlen in (2, 1):
            for mlen in (2, 1):
                date_rules.append(
                    f"  sub @digits' lookup insCal"
                    f"{' @digitsCont' * (dlen - 1)} {sep} {num_any(mlen)} "
                    f"{sep} {num_any(4)};\n")
    # 12 May 2027 / May 12, 2027 / May 12 2027 (longest month first so
    # September wins over Sep at the same position)
    for month in sorted(MONTHS, key=len, reverse=True):
        for dlen in (2, 1):
            date_rules.append(
                f"  sub @digits' lookup insCal{' @digitsCont' * (dlen - 1)} "
                f"@sp {seq(month)} @sp {num(4)};\n")
            cap = glyph_for(f, month[0])
            rest = " ".join(seq(month).split(" ")[1:])
            date_rules.append(
                f"  sub {cap}' lookup insCal {rest} @sp {num(dlen)} "
                f"{G[',']} @sp {num(4)};\n")
            date_rules.append(
                f"  sub {cap}' lookup insCal {rest} @sp {num(dlen)} "
                f"@sp {num(4)};\n")
    # HH:MM
    for hlen in (2, 1):
        date_rules.append(
            f"  sub @digits' lookup insCal{' @digitsCont' * (hlen - 1)} "
            f"{G[':']} {num(2)};\n")
    def mark_interior(rule):
        """Add toKeepDone to every token after the icon-marked one."""
        toks = rule.strip().rstrip(";").split()
        out = []
        seen_icon = False
        i = 0
        while i < len(toks):
            tok = toks[i]
            if tok == "lookup":
                out += [tok, toks[i + 1]]
                seen_icon = True
                i += 2
                continue
            if seen_icon and not tok.endswith("'"):
                tok += kd
            out.append(tok)
            i += 1
        return "  " + " ".join(out) + ";\n"

    date_rules = [mark_interior(r) for r in date_rules]
    stage("dateInsert", "".join(date_rules))

    # ---- 6. phone -------------------------------------------------------------
    fea += insert_lookup("insPhone", "phone",
                         {**{g: g for g in digits},
                          G["+"]: G["+"], G["("]: G["("]})

    def group(n):
        return "@digits" + " @digitsCont" * (n - 1)

    def grouped(sizes, sep="@sp"):
        return f" {sep} ".join(group(n) for n in sizes)

    # Interior glyphs of a phone match are marked .done too (see
    # toKeepDone above): the scanner only skips the marked run, and
    # the tail of an international number (777 123 456) is itself a
    # national number that must not earn a second handset.

    def marked_group(n, first="@digits"):
        return f"{first}{kd}" + f" @digitsCont{kd}" * (n - 1)

    phone_rules = []
    # international, grouped: +420 777 123 456 / +44 20 7946 0958 / ...
    for sizes in ([3, 3, 3, 3], [2, 2, 4, 4], [1, 3, 3, 4], [3, 3, 4],
                  [2, 4, 4], [3, 9], [3, 6]):
        # digit after + is .cont (protect), so the country-code group
        # is all .cont; later groups start plain after their space
        first = f" @digitsCont{kd}" * sizes[0]
        second = f" @sp{kd} @digits{kd}"
        rest = " @digitsCont" * (sizes[1] - 1)
        if len(sizes) > 2:
            rest += " @sp " + grouped(sizes[2:])
        phone_rules.append(
            f"  sub {G['+']}' lookup insPhone{first}{second}{rest};\n")
    # international, contiguous: +420777123456
    for n in range(12, 8, -1):
        phone_rules.append(
            f"  sub {G['+']}' lookup insPhone"
            f"{' @digitsCont' * n};\n")
    # national grouped, spaces or hyphens: 777 123 456, 415-555-0132,
    # 00420 777 123 456 (tail is a national number: mark through it)
    for sizes in ([3, 3, 4], [3, 3, 3], [5, 3, 3, 3]):
        head = ("@digits' lookup insPhone"
                + f" @digitsCont{kd}" * (sizes[0] - 1)
                + f" @sp{kd} @digits{kd}")
        rest = " @digitsCont" * (sizes[1] - 1) + " @sp " + group(sizes[2])
        phone_rules.append(f"  sub {head}{rest};\n")
    for sizes in ([3, 3, 4], [3, 3, 3]):
        head = (f"@digits' lookup insPhone @digitsCont{kd} @digitsCont{kd}"
                f" {G['-']}{kd} @digits{kd}")
        rest = (" @digitsCont" * (sizes[1] - 1)
                + f" {G['-']} " + group(sizes[2]))
        phone_rules.append(f"  sub {head}{rest};\n")
    # (415) 555-0132
    phone_rules.append(
        f"  sub {G['(']}' lookup insPhone {marked_group(3)} "
        f"{G[')']}{kd} @sp{kd} @digits{kd} @digitsCont @digitsCont "
        f"{G['-']} {group(4)};\n")
    stage("phoneInsert", "".join(phone_rules))

    # ---- 7. money ---------------------------------------------------------------
    fea += insert_lookup("insMoney", "money",
                         {**{g: g for g in digits},
                          G["$"]: G["$"], G["£"]: G["£"], G["€"]: G["€"],
                          G["-"]: G["-"]})
    fea += single_lookup("toSymDone",
                         {G[c]: done[G[c]] for c in "$£€"})
    money_rules = []
    for sym in (G["$"], G["£"], G["€"]):
        money_rules.append(
            f"  sub {G['-']}' lookup insMoney {sym}' lookup toSymDone "
            "@digitsAny;\n")
        money_rules.append(f"  sub {sym}' lookup insMoney @digitsAny;\n")
        money_rules.append(
            f"  sub {sym}' lookup insMoney @sp @digitsAny;\n")
    # amount before a currency word/code; longest amount first so the
    # match anchors at the amount's first digit
    amount_rest = f"[@digitsCont {G[',']} {G['.']} @digits]"
    for length in range(12, 0, -1):
        amount = "@digits' lookup insMoney" + f" {amount_rest}" * (length - 1)
        for word in ("USD", "EUR", "GBP", "CZK", "Kč",
                     "dollars", "pounds", "euros"):
            money_rules.append(f"  sub {amount} @sp {seq(word)};\n")
            # glued suffix (50USD, 50Kč): protect has made every
            # letter of the suffix .cont, including the first
            glued = " ".join(cont[glyph_for(f, ch)] for ch in word)
            money_rules.append(f"  sub {amount} {glued};\n")
    stage("moneyInsert", "".join(money_rules))

    # ---- 8. percent ---------------------------------------------------------------
    fea += insert_lookup("insPercent", "percent",
                         {**{g: g for g in digits}, G["-"]: G["-"]})
    percent_rules = []
    for length in range(8, 0, -1):
        amount = ("@digits' lookup insPercent"
                  + f" {amount_rest}" * (length - 1))
        percent_rules.append(f"  sub {amount} {G['%']};\n")
        percent_rules.append(f"  sub {amount} @sp {G['%']};\n")
        percent_rules.append(f"  sub {amount} @sp {seq('percent')};\n")
        # -50%: icon before the minus, as with -$50
        minus = (f"{G['-']}' lookup insPercent @digits' lookup toKeepDone"
                 + f" {amount_rest}' lookup toKeepDone" * (length - 1))
        percent_rules.append(f"  sub {minus} {G['%']};\n")
        percent_rules.append(f"  sub {minus} @sp {G['%']};\n")
        percent_rules.append(f"  sub {minus} @sp {seq('percent')};\n")
    stage("percentInsert", "".join(percent_rules))

    # ---- 9. capitalised name -------------------------------------------------------
    stop_caps = {}
    for word in NAME_STOP:
        cap = glyph_for(f, word[0])
        stop_caps[cap] = twin(cap, "namesafe")
    fea += single_lookup("toNameSafe", stop_caps)
    stage("nameProtect",
          "".join(f"  sub {seq(word).split(' ', 1)[0]}' lookup toNameSafe "
                  f"{' '.join(seq(word).split(' ')[1:])} @sp;\n"
                  for word in NAME_STOP))
    fea += insert_lookup("insPerson", "person", {g: g for g in upper})
    name_rules = []
    for a in range(1, 12):
        marked = ("@upper' lookup insPerson"
                  + " @lowerCont' lookup toNameDone" * a
                  + " @sp' lookup keepSpace @upper' lookup toNameDone")
        # hyphenated first name: Mary-Jane Watson, person before Mary
        marked_h = ("@upper' lookup insPerson"
                    + " @lowerCont' lookup toNameDone" * a
                    + f" {G['-']}' lookup toKeepDone"
                    + " @upper' lookup toNameDone")
        for b in range(1, 12):
            name_rules.append(
                f"  sub {marked} {' '.join(['@lowerCont'] * b)};\n")
            # surname only needs confirming, not measuring: one
            # lowercase after its capital is enough lookahead
            name_rules.append(
                f"  sub {marked_h} "
                f"{' '.join(['@lowerCont'] * b)} @sp "
                f"@upper @lowerCont;\n")
    stage("nameInsert", "".join(name_rules))

    # ---- assemble calt --------------------------------------------------------------
    # HarfBuzz applies a feature's lookups in LookupList index order
    # (= definition order here), so stage lookups are defined in
    # application order, after all nested lookups above.
    refs = ""
    for name, rules in stages:
        fea += f"lookup {name} {{\n{rules}}} {name};\n"
        refs += f"  lookup {name};\n"
    fea += "feature calt {\n" + refs + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "Jane Smith",
    "jane.smith@example.com",
    "+420 777 123 456",
    "www.example.com/jane",
    "12 Main Street",
    "Meeting 12 May 2027, 14:30",
    "Budget $1,250, up 25%",
    "plain words and 42 cats stay plain",
]
VIDEO_LINES = ["Jane Smith", "jane.smith@example.com",
               "+420 777 123 456", "12 Main Street"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Icons")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Icons.ttf"))
    ap.add_argument("--family", default="SmartOT Icons")
    args = ap.parse_args()
    print(build_icons(args.base, args.out, args.family))
