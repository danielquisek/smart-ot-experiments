#!/usr/bin/env python3
"""SmartOT Entities: entity highlighting in plain text, in the font
(calt + COLR). Dates, times, money, e-mails, URLs, phone numbers,
percentages and capitalised name sequences each get their own
translucent highlight band behind the text (same band technique as
Highlighter); everything else stays plain. Text layer untouched.

Pattern-based, not real NER: a font cannot understand, it can only
match shapes. Recognised shapes:

- date   2027-01-15, 15.1.2027, 15/1/2027, 15.1., 15 January 2027,
         January 15, 2027, 15th January, 15. ledna 2027, plus lone
         weekday/month words (Tuesday, January, pátek)
- time   9:30, 14:45:30, 9:30 pm, 5 pm, 9am (invalid 25:70 stays plain)
- money  €1,250, $99.50, 1 250 Kč, 50 €, 50 EUR, -50 Kč
- e-mail word@word.tld (local part matched backwards from the @)
- url    www.example.com/path, https://…, bare example.com with a
         listed TLD (notes.txt and version 1.2.3 stay plain)
- phone  +420 777 123 456, 777 123 456, 555-123-4567, (555) 123-4567
- pct    12.5%, 50 %, 50 percent
- name   capitalised sequences (Anna Novak), a single capitalised word
         mid-sentence (in Prague), names after Mr./Dr./…

Known limits: sentence-start single capitals are not names (the font
cannot tell "Anna left." from "Cats sleep."), all-caps acronyms stay
plain, "May"/"April" always read as months, a 3-3-3 spaced amount
(125 000 000 Kč) reads as a phone number, and a year directly before a
3-digit amount (2027 500 €) is swallowed into the amount. Bare numbers,
fractions (1/2) and ratios (3:2) stay plain.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math
import string

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import (load, glyph_for, add_glyph, composite,
                             set_colr, rename, fea_class)

INK = (0x1B, 0x1B, 0x2F, 0xFF)
# band colour per entity type (translucent, ink text on top)
TYPES = {
    "Date":  (0x6E, 0xB4, 0xFF, 0x96),   # sky blue
    "Time":  (0x4E, 0xD8, 0xC8, 0x96),   # teal
    "Money": (0x6E, 0xDC, 0x7A, 0x96),   # green
    "Mail":  (0xC8, 0x8E, 0xF0, 0x96),   # purple
    "Url":   (0x8E, 0x9E, 0xF0, 0x96),   # indigo
    "Phone": (0xFF, 0xA8, 0x4E, 0x96),   # orange
    "Pct":   (0xFF, 0x7A, 0x8E, 0x96),   # coral
    "Name":  (0xFF, 0xD6, 0x4E, 0x96),   # amber
}
PALETTE = [INK] + list(TYPES.values())
PAL_IDX = {t: i + 1 for i, t in enumerate(TYPES)}
CZECH = "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"


def band_glyph(f, adv):
    """Wobbly marker band spanning one glyph's advance; the wobble
    phase comes from the advance width, so neighbouring glyphs meet
    at slightly different heights (hand-drawn edge)."""
    name = f"entband.{adv}"
    if name in f["glyf"]:
        return name
    t = (adv % 89) / 89.0 * 6.28
    top_l = 668 + round(15 * math.sin(t))
    top_m = 672 + round(19 * math.sin(t + 1.3))
    top_r = 668 + round(15 * math.sin(t + 2.6))
    bot_l = -104 + round(13 * math.cos(t + 0.7))
    bot_m = -110 + round(16 * math.cos(t + 2.0))
    bot_r = -104 + round(13 * math.cos(t + 3.3))
    x0, x1, xm = -2, adv + 2, adv // 2
    pen = TTGlyphPen(None)
    pen.moveTo((x0, bot_l))
    pen.lineTo((xm, bot_m)); pen.lineTo((x1, bot_r))
    pen.lineTo((x1, top_r)); pen.lineTo((xm, top_m)); pen.lineTo((x0, top_l))
    pen.closePath()
    return add_glyph(f, name, pen.glyph(), adv, lsb=x0)


def build_entities(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    G = lambda c: glyph_for(f, c)

    # --- glyph sets -------------------------------------------------------
    lower = [G(c) for c in string.ascii_lowercase + CZECH[:15]]
    upper = [G(c) for c in string.ascii_uppercase + CZECH[15:]]
    letters = lower + upper
    digits = [G(c) for c in "0123456789"]
    d = digits
    space, nbsp = G(" "), G("\u00a0")
    spaces = [g for g in (space, nbsp) if g]
    punct = [G(c) for c in "@.:/%+-()$€£,_~?#&='"]
    charset = list(dict.fromkeys(letters + digits + punct + spaces))
    charset = [g for g in charset if g]
    at, period, colon, slash, hyphen, plus = (G(c) for c in "@.:/-+")
    comma, percent, paren_l, paren_r = G(","), G("%"), G("("), G(")")

    # banded twins per type
    for typ in TYPES:
        for g in charset:
            adv = f["hmtx"][g][0]
            band = band_glyph(f, adv)
            name = f"{g}.ent{typ}"
            composite(f, name, [(band, 0, 0), (g, 0, 0)], adv)
            layers[name] = [(band, PAL_IDX[typ]), (g, 0)]

    def cls(name, glyphs):
        return fea_class(name, [g for g in glyphs if g])

    fea = ""
    fea += cls("lower", lower) + cls("upper", upper) + cls("letters", letters)
    fea += cls("digits", digits) + cls("sp", spaces)
    local = letters + digits + [G(c) for c in "._%+-"]
    domain = letters + digits + [hyphen]
    fea += cls("local", local) + cls("domain", domain)
    url_chars = letters + digits + [G(c) for c in "-_~/?#@!$&*+=%"]
    fea += cls("urlChars", url_chars)
    for typ in TYPES:
        fea += cls(f"ent{typ}", [f"{g}.ent{typ}" for g in charset])
    fea += cls("entMoneyDigit", [f"{g}.entMoney" for g in digits])
    fea += cls("entPctDigit", [f"{g}.entPct" for g in digits])
    fea += cls("entUrlAny", [f"{g}.entUrl" for g in charset])
    fea += cls("upperOrEntName", upper + [f"{g}.entName" for g in upper])
    fea += cls("lowerOrEntName", lower + [f"{g}.entName" for g in lower])
    fea += cls("guardNum", digits + [period, slash])
    fea += cls("guardTime", digits + [colon])
    fea += cls("guardWord", digits + letters)
    fea += cls("letterOrEntMail",
               letters + [f"{g}.entMail" for g in charset])
    fea += cls("letterOrEntName",
               letters + [f"{g}.entName" for g in charset])

    # nested substitution lookups, one per type
    for typ in TYPES:
        fea += f"lookup to{typ} {{\n" + "".join(
            f"  sub {g} by {g}.ent{typ};\n" for g in charset) + f"}} to{typ};\n"

    # --- rule helpers -------------------------------------------------------
    def marked(tokens, typ, mark=None):
        """Chained rule banding the marked tokens (default: all)."""
        if mark is None:
            mark = range(len(tokens))
        return "  sub " + " ".join(
            f"{t}' lookup to{typ}" if i in mark else t
            for i, t in enumerate(tokens)) + ";\n"

    def guarded(tokens, typ, before=None, after=None, mark=None):
        """marked() plus ignore rules for forbidden neighbours."""
        if mark is None:
            mark = range(len(tokens))
        plain = " ".join(f"{t}'" if i in mark else t
                         for i, t in enumerate(tokens))
        out = ""
        if before:
            out += f"  ignore sub {before} {plain};\n"
        if after:
            out += f"  ignore sub {plain} {after};\n"
        return out + marked(tokens, typ, mark)

    def lit(word):
        return [G(c) for c in word]

    def seqs(*parts):
        """Cartesian token sequences; each part is a token or list of
        alternative token-sequences."""
        out = [[]]
        for part in parts:
            alts = part if isinstance(part, list) and part and \
                isinstance(part[0], list) else [[part]] if not isinstance(part, list) else [part]
            out = [o + a for o in out for a in alts]
        return out

    lookups = []  # (name, rules, repeats) in application order

    def append_chunked(name, rule_list, chunk=220):
        """Split a big lookup: one huge contextual lookup overflows
        GSUB subtable offsets. Order is preserved across chunks."""
        for i in range(0, len(rule_list), chunk):
            lookups.append((f"{name}{i // chunk}",
                            "".join(rule_list[i:i + chunk]), 1))

    # --- e-mail (Redact mechanism, banded instead of barred) ----------------
    email_rules = []
    for dlen in range(1, 33):
        email_rules.append(
            "  sub @local " + f"{at}' lookup toMail "
            + " ".join(["@domain"] * dlen) + f" {period} @letters @letters;\n")
    lookups.append(("emailAt", "".join(email_rules), 1))
    lookups.append(("emailFwd",
                    "  sub @entMail @domain' lookup toMail;\n"
                    f"  sub @entMail {period}' lookup toMail @letterOrEntMail;\n", 4))
    lookups.append(("emailBack", "  sub @local' lookup toMail @entMail;\n", 70))

    # --- URL ------------------------------------------------------------------
    url_rules = []
    for prefix in ("www.", "http://", "https://"):
        url_rules.append(marked(lit(prefix), "Url"))
    tlds = ("com cz org net io eu info biz de sk pl at hu fr es it nl be "
            "ch se no dk fi uk us").split()
    # .co.uk before single-TLD rules so the whole suffix bands
    toks = [period] + lit("co") + [period] + lit("uk")
    url_rules.append(
        "  ignore sub " + " ".join(toks) + " @letters;\n"
        "  sub @domain " + " ".join(f"{t}' lookup toUrl" for t in toks) + ";\n")
    for tld in tlds:
        toks = [period] + lit(tld)
        url_rules.append(
            "  ignore sub " + " ".join(toks) + " @letters;\n"
            "  ignore sub " + " ".join(toks) + " @digits;\n"
            "  sub @domain " + " ".join(f"{t}' lookup toUrl" for t in toks) + ";\n")
    lookups.append(("urlStart", "".join(url_rules), 1))
    url_fwd = ("  sub @entUrl @urlChars' lookup toUrl;\n"
               + "".join(f"  sub @entUrl {p}' lookup toUrl @urlChars;\n"
                         for p in (period, comma, G(";"), colon)))
    lookups.append(("urlFwd", url_fwd, 6))
    url_back = ("  sub @domain' lookup toUrl @entUrl;\n"
                f"  sub @domain {period}' lookup toUrl @entUrl;\n")
    lookups.append(("urlBack", url_back, 70))

    # --- dates ------------------------------------------------------------------
    day1 = [["[" + " ".join(d[1:]) + "]"]]
    day2 = [[d[0], f"[{' '.join(d[1:])}]"],
            [f"[{' '.join(d[1:3])}]", "@digits"],
            [d[3], f"[{' '.join(d[:2])}]"]]
    mon1 = [["[" + " ".join(d[1:]) + "]"]]
    mon2 = [[d[0], f"[{' '.join(d[1:])}]"],
            [d[1], f"[{' '.join(d[:3])}]"]]
    year = ["@digits"] * 4
    date_rules = []
    # ISO YYYY-MM-DD
    for toks in seqs(year, [hyphen], mon2, [hyphen], day2):
        date_rules.append(guarded(toks, "Date", before="@digits",
                                  after="@digits"))
    # D.M.YYYY and D/M/YYYY (longest first), then D.M.
    for sep in (period, slash):
        for toks in seqs(day2 + day1, [sep], mon2 + mon1, [sep], year):
            date_rules.append(guarded(toks, "Date",
                                      before="@guardNum",
                                      after="@digits"))
    for toks in seqs(day2 + day1, [period], mon2 + mon1, [period]):
        date_rules.append(guarded(toks, "Date",
                                  before="@guardNum",
                                  after="@digits"))
    append_chunked("dateNumeric", sorted(date_rules, key=lambda r: -r.count("'")))

    months_en = ("January February March April May June July August "
                 "September October November December").split()
    months_abbr = "Jan Feb Mar Apr Jun Jul Aug Sep Sept Oct Nov Dec".split()
    months_cz = ("ledna února března dubna května června července srpna "
                 "září října listopadu prosince").split()
    ordinals = ["st", "nd", "rd", "th"]
    mdate = []
    for month in months_en + months_abbr:
        m = lit(month)
        for toks in seqs(day2 + day1, ["@sp"], [m], ["@sp"], year):
            mdate.append(guarded(toks, "Date", before="@digits",
                                 after="@digits"))
        for suf in ordinals:
            for toks in seqs(day2 + day1, [lit(suf)], ["@sp"], [m],
                             ["@sp"], year):
                mdate.append(guarded(toks, "Date", before="@digits",
                                     after="@digits"))
            for toks in seqs(day2 + day1, [lit(suf)], ["@sp"], [m]):
                mdate.append(guarded(toks, "Date", before="@digits",
                                     after="@letters"))
        for toks in seqs(day2 + day1, ["@sp"], [m]):
            mdate.append(guarded(toks, "Date", before="@digits",
                                 after="@letters"))
        for toks in seqs([m], ["@sp"], day2 + day1, [comma], ["@sp"], year):
            mdate.append(guarded(toks, "Date", before="@letters",
                                 after="@digits"))
        for suf in ordinals:
            for toks in seqs([m], ["@sp"], day2 + day1, [lit(suf)]):
                mdate.append(guarded(toks, "Date", before="@letters",
                                     after="@letters"))
        for toks in seqs([m], ["@sp"], day2 + day1):
            mdate.append(guarded(toks, "Date", before="@letters",
                                 after="@digits"))
    for month in months_cz:
        m = lit(month)
        for toks in seqs(day2 + day1, [period], ["@sp"], [m], ["@sp"], year):
            mdate.append(guarded(toks, "Date", before="@digits",
                                 after="@digits"))
        for toks in seqs(day2 + day1, [period], ["@sp"], [m]):
            mdate.append(guarded(toks, "Date", before="@digits",
                                 after="@letters"))
    append_chunked("dateMonth", sorted(mdate, key=lambda r: -r.count("'")))

    weekdays = ("Monday Tuesday Wednesday Thursday Friday Saturday "
                "Sunday pondělí úterý středa čtvrtek pátek sobota "
                "neděle").split()
    word_rules = []
    for word in weekdays + months_en + [m for m in months_abbr if m != "Jan"]:
        word_rules.append(guarded(lit(word), "Date", before="@letters",
                                  after="@letters"))
    append_chunked("dateWord", sorted(word_rules, key=lambda r: -r.count("'")))

    # --- times ------------------------------------------------------------------
    hour = [[f"[{' '.join(d)}]"],
            [d[0], "@digits"],
            [d[1], "@digits"],
            [d[2], f"[{' '.join(d[:4])}]"]]
    minute = [[f"[{' '.join(d[:6])}]", "@digits"]]
    ampm = [lit(w) for w in ("am", "pm", "AM", "PM")]
    time_rules = []
    for toks in seqs(hour, [colon], minute, [colon], minute):
        time_rules.append(guarded(toks, "Time",
                                  before="@guardTime",
                                  after="@digits"))
    for toks in seqs(hour, [colon], minute, ["@sp"], ampm):
        time_rules.append(guarded(toks, "Time",
                                  before="@guardTime",
                                  after="@letters"))
    for toks in seqs(hour, [colon], minute, ampm):
        time_rules.append(guarded(toks, "Time",
                                  before="@guardTime",
                                  after="@letters"))
    for toks in seqs(hour, [colon], minute):
        # after=@guardTime (digit or colon): 12:30:99 stays plain
        # rather than banding the valid-looking 12:30 prefix
        time_rules.append(guarded(toks, "Time",
                                  before="@guardTime",
                                  after="@guardTime"))
    hour12 = [[f"[{' '.join(d[1:])}]"], [d[1], f"[{' '.join(d[:3])}]"]]
    for toks in seqs(hour12, ["@sp"], ampm):
        time_rules.append(guarded(toks, "Time", before="@digits",
                                  after="@letters"))
    for toks in seqs(hour12, ampm):
        time_rules.append(guarded(toks, "Time", before="@digits",
                                  after="@letters"))
    append_chunked("time", sorted(time_rules, key=lambda r: -r.count("'")))

    # --- phones -------------------------------------------------------------------
    def groups(sizes, sep):
        toks = []
        for i, size in enumerate(sizes):
            if i:
                toks.append(sep)
            toks += ["@digits"] * size
        return toks

    phone_rules = []
    for cc in (1, 2, 3):
        for sizes in ([3, 3, 3], [3, 3, 4], [2, 4, 4], [3, 4, 4]):
            toks = [plus] + ["@digits"] * cc + ["@sp"] + groups(sizes, "@sp")
            phone_rules.append(guarded(toks, "Phone",
                                       before="@guardWord",
                                       after="@digits"))
    for total in range(9, 13):  # +420777123456
        toks = [plus] + ["@digits"] * total
        phone_rules.append(guarded(toks, "Phone",
                                   before="@guardWord",
                                   after="@digits"))
    for cc in (2, 3):  # 00420 777 123 456
        toks = [d[0], d[0]] + ["@digits"] * cc + ["@sp"] + groups([3, 3, 3], "@sp")
        phone_rules.append(guarded(toks, "Phone", before="@digits",
                                   after="@digits"))
    for sizes, sep in (([3, 3, 3], "@sp"), ([3, 3, 4], "@sp"),
                       ([3, 3, 4], hyphen), ([3, 3, 3], hyphen)):
        phone_rules.append(guarded(groups(sizes, sep), "Phone",
                                   before="@guardWord",
                                   after="@digits"))
    for sep in (hyphen, "@sp"):
        toks = [paren_l] + ["@digits"] * 3 + [paren_r, "@sp"] + groups([3, 4], sep)
        phone_rules.append(guarded(toks, "Phone", before="@letters",
                                   after="@digits"))
    append_chunked("phone", sorted(phone_rules, key=lambda r: -r.count("'")))

    # --- money ----------------------------------------------------------------------
    symbols = [G(c) for c in "€$£"]
    units = [[s] for s in symbols] + [lit(u) for u in
                                      ("Kč", "CZK", "EUR", "USD", "GBP")]
    money_rules = []
    for sym in symbols:  # €50, € 50, -€50
        money_rules.append(guarded([sym, "@digits"], "Money", mark=[0, 1]))
        money_rules.append(guarded([sym, "@sp", "@digits"], "Money"))
        money_rules.append(guarded([hyphen, sym, "@digits"], "Money",
                                   before="@guardWord", mark=[0]))
        money_rules.append(guarded([hyphen, sym, "@sp", "@digits"], "Money",
                                   before="@guardWord", mark=[0]))
    for unit in units:  # 50 €, 50€, -50 Kč
        money_rules.append(guarded(["@digits", "@sp"] + unit, "Money",
                                   after="@letters"))
        money_rules.append(guarded(["@digits"] + unit, "Money",
                                   after="@letters"))
    lookups.append(("moneyStart", "".join(money_rules), 1))
    # forward: digits/separators after a banded amount (symbol-first),
    # space only before a 3-digit group with a sane following context
    money_fwd = (
        "  sub @entMoney @digits' lookup toMoney;\n"
        f"  sub @entMoney [ {comma} {period} ]' lookup toMoney @digits;\n"
        "  sub @entMoney @sp' lookup toMoney @digits @digits @digits "
        f"[ {comma} {period} ] @digits;\n"
        "  sub @entMoney @sp' lookup toMoney @digits @digits @digits "
        "@sp @lower;\n"
        "  sub @entMoney @sp' lookup toMoney @digits @digits @digits "
        f"[ {period} {comma} {G(';')} {colon} ] @sp;\n"
        # bare final group: €1 250 at end of text or before a stop
        "  sub @entMoney @sp' lookup toMoney @digits @digits @digits;\n")
    lookups.append(("moneyFwd", money_fwd, 6))
    # backward: the rest of the amount left of a banded digit/unit
    money_back = (
        "  sub @digits' lookup toMoney @entMoney;\n"
        f"  sub [ {comma} {period} ]' lookup toMoney @entMoneyDigit;\n"
        "  sub @digits' lookup toMoney @sp @entMoneyDigit @entMoneyDigit "
        "@entMoneyDigit @sp @entMoney;\n"
        "  sub @digits' lookup toMoney @sp @entMoneyDigit @entMoneyDigit "
        "@entMoneyDigit @entMoney;\n"
        f"  ignore sub @guardWord {hyphen}' @entMoneyDigit;\n"
        f"  sub {hyphen}' lookup toMoney @entMoneyDigit;\n"
        "  sub @entMoneyDigit @sp' lookup toMoney @entMoneyDigit;\n")
    lookups.append(("moneyBack", money_back, 18))

    # --- percentages ------------------------------------------------------------------
    pct_rules = [
        guarded(["@digits", percent], "Pct"),
        guarded(["@digits", "@sp", percent], "Pct"),
        guarded(["@digits", "@sp"] + lit("percent"), "Pct",
                after="@letters"),
    ]
    lookups.append(("pctStart", "".join(pct_rules), 1))
    pct_back = (
        f"  ignore sub @guardWord {hyphen}' @entPctDigit;\n"
        f"  sub {hyphen}' lookup toPct @entPctDigit;\n"
        "  sub @digits' lookup toPct @entPct;\n"
        f"  sub [ {comma} {period} ]' lookup toPct @entPctDigit;\n")
    lookups.append(("pctBack", pct_back, 24))

    # --- names ---------------------------------------------------------------------------
    title_rules = []
    for title in ("Mr.", "Mrs.", "Ms.", "Dr.", "Prof.", "Mr", "Mrs", "Ms", "Dr"):
        toks = lit(title) + ["@sp", "@upper", "@lower"]
        title_rules.append(marked(toks, "Name",
                                  mark=list(range(len(toks) - 1))))
    lookups.append(("nameTitle", "".join(title_rules), 1))
    single_rules = []
    # Kč is a currency, not a name (money usually bands it first anyway)
    kc = lit("Kč")
    single_rules.append(f"  ignore sub @lower @sp {kc[0]}' {kc[1]};\n")
    for k in range(1, 12):
        single_rules.append(
            "  ignore sub @upper " + " ".join(["@lower"] * k)
            + " @sp @upper' @lower;\n")
    # single capitalised word mid-sentence (not after . ! ?)
    for before in ("@lower", comma, G(";"), colon):
        toks = [before, "@sp", "@upper", "@lower"]
        single_rules.append(marked(toks, "Name", mark=[2]))
        toks = [before, "@sp", "@upper", G("'"), "@upper", "@lower"]
        single_rules.append(marked(toks, "Name", mark=[2]))
    for before in (paren_l, G("“"), G('"')):
        if before:
            single_rules.append(marked([before, "@upper", "@lower"], "Name",
                                       mark=[1]))
    lookups.append(("nameSingle", "".join(single_rules), 1))
    # two+ capitalised words (sentence-start names the single rule
    # cannot claim): first word 2-12 letters
    two_rules = []
    for k in range(1, 12):
        toks = ["@upper"] + ["@lower"] * k + ["@sp", "@upper", "@lower"]
        two_rules.append(marked(toks, "Name", mark=[0]))
        # hyphenated first name: Mary-Jane Watson bands as one name
        toks = ["@upper"] + ["@lower"] * k + [hyphen, "@upper", "@lower"]
        two_rules.append(marked(toks, "Name", mark=[0]))
        toks = (["@upper"] + ["@lower"] * k
                + [G("'"), "@upper", "@lower"])
        two_rules.append(marked(toks, "Name", mark=[0]))
    # O'Brien Smith: no lowercase before the apostrophe
    two_rules.append(marked(["@upper", G("'"), "@upper", "@lower"],
                            "Name", mark=[0]))
    lookups.append(("nameTwo", "".join(two_rules), 1))
    name_fwd = (
        "  sub @entName @letters' lookup toName;\n"
        f"  sub @entName [ {G(chr(39))} {hyphen} ]' lookup toName "
        "@letterOrEntName;\n"
        "  sub @entName @sp' lookup toName @upperOrEntName @lowerOrEntName;\n"
        f"  sub @entName @sp' lookup toName @upper {G(chr(39))} @upper @lower;\n"
        "  sub @entName @upper' lookup toName @lower;\n")
    lookups.append(("nameFwd", name_fwd, 8))

    # --- assemble calt (definition order = application order) -------------------
    refs = ""
    for name, rules, times in lookups:
        for i in range(times):
            lname = name if times == 1 else f"{name}{i}"
            fea += f"lookup {lname} {{\n{rules}}} {lname};\n"
            refs += f"  lookup {lname};\n"
    fea += "feature calt {\n" + refs + "} calt;\n"

    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "On Tuesday 15 January 2027 at 9:30, Anna Novak emailed "
    "anna.novak@example.com about the €1,250 invoice, a 12.5% rise, and "
    "asked Maria Garcia to call +420 777 123 456 or visit "
    "www.example.com/report before Friday 17:00.",
    "Meet Dr. Lee on 2027-01-15 at 5 pm, pay $99.50 or 1 250 Kč "
    "(50 percent).",
    "Plain words, version 1.2.3, ratio 3:2, notes.txt and 42 stay plain.",
]
VIDEO_LINES = ["On Tuesday 15 January 2027 at 9:30,",
               "Anna Novak emailed anna.novak@example.com"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Entities")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "..", "..", "fonts-ttf", "SmartOT-Entities.ttf"))
    ap.add_argument("--family", default="SmartOT Entities")
    args = ap.parse_args()
    print(build_entities(args.base, args.out, args.family))
