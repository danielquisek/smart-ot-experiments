#!/usr/bin/env python3
"""SmartOT Redact: sensitive-looking sequences render as black bars.

calt-only detection (no text change; copy/paste keeps the original):
  * e-mail-like   word@word.tld   (local part barred backwards from the @,
                                   domain barred forwards; a TLD is required)
  * phone-like    777 123 456, +420 777 123 456, +420777123456, ...
  * long digits   any run of 8+ digits (7 or fewer stays visible)
  * names         capitalised name after a title -- Mr./Mrs./Ms. (also
                  bare Mr/Mrs/Ms), Pan/Pani/Paní, Herr/Frau, Sr./Sra.,
                  M./Mme (a second capitalised word is barred too:
                  Pan Jan Novák)

Each mechanism has its own bar glyphs (barE/barP/barD/barN per advance
width, like Mask's dots), so the state machines cannot cross-contaminate.
Bars are full-advance black rectangles (COLR black), so adjacent barred
glyphs merge into one continuous bar and layout/advances are preserved.

Known limits: pattern matching only — "400 000 000 Kč" (9 digits in 3-3-3
groups) looks like a phone number and is barred; a spaced 8-digit number
("123 456 78") is not; e-mails need a dot + 2-letter TLD; names need a
title. This is a visual redaction, NOT security: the text layer is intact.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import (load, cmap, glyph_for, composite, rect_glyph,
                              set_colr, rename, letters_of, fea_class)

BLACK = (0x00, 0x00, 0x00, 0xFF)


class Bars:
    """Black bar glyph per (mechanism, advance); collects toBar mappings."""

    def __init__(self, f):
        self.f = f
        self.by_mech = {}      # mech -> {advance: bar glyph name}
        self.sources = {}      # mech -> {source glyph: bar glyph name}
        self.layers = {}

    def bar_for(self, mech, glyph):
        adv = self.f["hmtx"][glyph][0]
        bars = self.by_mech.setdefault(mech, {})
        if adv not in bars:
            name = f"bar{mech}.{adv}"
            # overhang both sides so adjacent bars overlap into one
            # continuous bar (no hairline seams at fractional scales)
            rect_glyph(self.f, name, -25, -40, adv + 25, 740, adv)
            bars[adv] = name
            self.layers[name] = [(name, 0)]   # COLR: always black
        bar = bars[adv]
        self.sources.setdefault(mech, {})[glyph] = bar
        return bar

    def register(self, mech, glyphs):
        for g in glyphs:
            if g:
                self.bar_for(mech, g)

    def lookup_fea(self, mech, lookup_name):
        rules = "".join(f"  sub {src} by {bar};\n"
                        for src, bar in sorted(self.sources[mech].items()))
        return f"lookup {lookup_name} {{\n{rules}}} {lookup_name};\n"

    def class_fea(self, mech, class_name):
        return fea_class(class_name, sorted(set(self.by_mech[mech].values())))


def build_redact(base_path, out_path, family):
    f = load(base_path)
    cm = cmap(f)
    letters = letters_of(f)
    upper = [g for cp, g in sorted(cm.items())
             if unicodedata.category(chr(cp)) == "Lu"]
    lower = [g for cp, g in sorted(cm.items())
             if unicodedata.category(chr(cp)) == "Ll"]
    digits = [glyph_for(f, c) for c in "0123456789"]
    space, nbsp = glyph_for(f, " "), glyph_for(f, "\u00a0")
    spaces = [g for g in (space, nbsp) if g]
    at, period, hyphen = (glyph_for(f, c) for c in "@.-")
    plus = glyph_for(f, "+")

    bars = Bars(f)
    # --- register every glyph each mechanism may need to bar --------------
    local_punct = [glyph_for(f, c) for c in "._%+-"]
    local = letters + digits + [g for g in local_punct if g]
    domain = letters + digits + [hyphen]
    bars.register("E", local + domain + [at, period])
    # digit .safe twins: a digit preceded by a digit (word-internal), so a
    # phone/long-number pattern can only *start* at a run-initial digit
    for g in digits:
        composite(f, f"{g}.safe", [(g, 0, 0)], f["hmtx"][g][0])
    digits_any = digits + [f"{g}.safe" for g in digits]
    bars.register("P", digits_any + spaces + [plus])
    bars.register("D", digits_any)
    bars.register("N", letters + spaces)

    fea = ""
    fea += fea_class("letters", letters)
    fea += fea_class("upper", upper)
    fea += fea_class("lower", lower)
    fea += fea_class("digits", digits)
    fea += fea_class("digitsAny", digits_any)
    fea += fea_class("local", local)
    fea += fea_class("domain", domain)
    fea += fea_class("sp", spaces)
    for mech, cls in [("E", "barE"), ("P", "barP"), ("D", "barD"), ("N", "barN")]:
        fea += bars.class_fea(mech, cls)
    # propagation lookaheads must accept already-barred glyphs: a start
    # pattern can also match at a later group, barring the digit/letter
    # after a space/dot before the propagation pass reaches that space/dot
    fea += fea_class("digitOrBarP",
                     digits_any + sorted(set(bars.by_mech["P"].values())))
    fea += fea_class("letterOrBarE",
                     letters + sorted(set(bars.by_mech["E"].values())))
    fea += bars.lookup_fea("E", "toBarE")
    fea += bars.lookup_fea("P", "toBarP")
    fea += bars.lookup_fea("D", "toBarD")
    fea += bars.lookup_fea("N", "toBarN")
    fea += ("lookup protectDigit {\n"
            + "".join(f"  sub {g} by {g}.safe;\n" for g in digits)
            + "} protectDigit;\n")

    # --- e-mail -------------------------------------------------------------
    # 1. bar the @ only if a local char precedes it and domain.tld follows
    #    (domain 1-15 chars, TLD at least 2 letters; subdomains match via
    #    the first dot, forward propagation does the rest)
    email_rules = []
    for dlen in range(1, 16):
        dom = " ".join(["@domain"] * dlen)
        email_rules.append(
            f"  sub @local {at}' lookup toBarE {dom} {period} @letters @letters;\n")
    # 2. forward: bar domain/TLD chars after a barred glyph; a dot only if
    #    a letter follows (so a sentence-final full stop stays visible)
    fwd_e = ("  sub @barE @domain' lookup toBarE;\n"
             f"  sub @barE {period}' lookup toBarE @letterOrBarE;\n")
    # 3. backward: bar the local part, one char per lookup pass
    back_e = "  sub @local' lookup toBarE @barE;\n"

    # --- phone / long digits -------------------------------------------------
    d, da = "@digits", "@digitsAny"

    def marked(tokens, lookup):
        """Chained rule barring every token in the matched pattern at once
        (propagation then only has to cover trailing extras)."""
        return ("  sub " + " ".join(f"{t}' lookup {lookup}" for t in tokens)
                + ";\n")

    def groups(first, sizes, lead=()):
        toks = list(lead)
        for i, size in enumerate(sizes):
            if i:
                toks.append("@sp")
            toks += [first if (i == 0 and not lead) else da] + [da] * (size - 1)
        return toks

    phone_starts = [
        marked(groups(None, [3, 3, 3, 3], lead=[plus]), "toBarP"),  # +420 777 123 456
        marked([plus] + [da] * 9, "toBarP"),                        # +420777123456
        marked(groups(None, [3, 9], lead=[plus]), "toBarP"),        # +420 777123456
        marked(groups(None, [3, 3, 6], lead=[plus]), "toBarP"),     # +420 777 123456
        marked(groups(None, [3, 6], lead=[plus]), "toBarP"),        # +420 777123
        marked(groups(d, [3, 3, 3]), "toBarP"),                     # 777 123 456
        marked(groups(d, [3, 6]), "toBarP"),                        # 777 123456
        marked(groups(d, [5, 3, 3, 3]), "toBarP"),                  # 00420 777 123 456
    ]
    # propagation: digits after a phone bar; a space only if a digit (or an
    # already-barred phone glyph) follows
    fwd_p = ("  sub @barP @digitsAny' lookup toBarP;\n"
             "  sub @barP @sp' lookup toBarP @digitOrBarP;\n")
    # long digit run: run-initial digit + 7 more = 8+, then propagate
    long_start = [marked([d] + [da] * 7, "toBarD")]
    fwd_d = "  sub @barD @digitsAny' lookup toBarD;\n"

    # --- names after titles ---------------------------------------------------
    titles = ["Mr.", "Mrs.", "Ms.", "Mr", "Mrs", "Ms",
              "Pan", "Paní", "Pani",
              "Herr", "Frau",          # German
              "Sr.", "Sra.", "Sr", "Sra",   # Spanish, dot or bare
              "M.", "Mme", "Mme."]     # French (Mme. is nonstandard
                                       # but common; bare M never)
    name_rules = []
    for title in titles:
        seq = " ".join(glyph_for(f, c) for c in title)
        name_rules.append(
            f"  sub {seq} @sp @upper' lookup toBarN @lower;\n")
    # propagate through the name, then across a space to a second
    # capitalised word (Pan Jan Novák); a lower-case word stops it
    fwd_n = ("  sub @barN @letters' lookup toBarN;\n"
             "  sub @barN @sp' lookup toBarN @upper @lower;\n"
             "  sub @barN @sp' lookup toBarN @barN;\n"
             "  sub @barN @upper' lookup toBarN @lower;\n")

    # --- assemble calt ---------------------------------------------------------
    # Repeated identical lookups: each pass propagates one step. Forward
    # propagation usually completes in one left-to-right pass, but repeats
    # make it robust; backward (local part) genuinely needs one per char.
    def repeat(name, rules, times):
        out = ""
        for i in range(times):
            out += f"lookup {name}{i} {{\n{rules}}} {name}{i};\n"
        return out, "".join(f"  lookup {name}{i};\n" for i in range(times))

    # IMPORTANT: HarfBuzz applies a feature's lookups in LookupList index
    # order (= definition order in the .fea), not feature-list order, so
    # chained lookups must be *defined* in application order: e-mail first
    # (its digits must not be digit-protected or phone-matched), then digit
    # protection, phone, long digits, names.
    ordered = [("emailAt", "".join(email_rules), 1),
               ("emailFwd", fwd_e, 4),
               ("emailBack", back_e, 28),
               ("digitProtect",
                "  sub @digitsAny @digits' lookup protectDigit;\n", 1),
               ("phoneStart", "".join(phone_starts), 1),
               ("phoneFwd", fwd_p, 6),
               ("longStart", "".join(long_start), 1),
               ("longFwd", fwd_d, 4),
               ("nameStart", "".join(name_rules), 1),
               ("nameFwd", fwd_n, 6)]
    refs = ""
    for name, rules, times in ordered:
        if times == 1:
            fea += f"lookup {name} {{\n{rules}}} {name};\n"
            refs += f"  lookup {name};\n"
        else:
            defs, r_ = repeat(name, rules, times)
            fea += defs
            refs += r_
    fea += "feature calt {\n" + refs + "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, bars.layers, [BLACK])
    rename(f, family)
    f.save(out_path)
    return out_path


SAMPLES = [
    "Kontakt: jan.novak@example.cz, tel +420 777 123 456",
    "Pan Novák a Mrs. Smith podepsali smlouvu 12345678.",
    "Účet 1234567 vidět, 12345678 ne; mobil 777 123 456.",
    "Piš na a@b.cz nebo petr.svoboda+test@firma.co.uk!",
    "Mr. Dvořák, Paní Svobodová a Ms. Lee volali v 9 hodin.",
]
VIDEO_LINES = ["Kontakt: jan.novak@example.cz,",
               "tel +420 777 123 456"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Redact")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Redact.ttf"))
    ap.add_argument("--family", default="SmartOT Redact")
    args = ap.parse_args()
    print(build_redact(args.base, args.out, args.family))
