#!/usr/bin/env python3
"""SmartOT 148 exact English travel/conversation phrases receive Czech interlinear glosses.

Type one of 148 listed English travel phrases, such as where is the station. or we have a reservation., ending with a boundary. A fixed Czech gloss appears above each word; phrases are stored in the font, not translated dynamically.

Limits: Exact phrases with single spaces only, first-word capitalisation supported. Other wording stays literal. Editorial alignment can shift individual meanings; some phrases use masculine forms.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, add_glyph, composite, set_colr, rename

# (english phrase, [czech gloss per english word])
SENTENCES = [
    # the original twelve everyday sentences
    ("the cat sleeps", ["ta", "kočka", "spí"]),
    ("the dog runs fast", ["ten", "pes", "běží", "rychle"]),
    ("I love Prague", ["já", "miluji", "Prahu"]),
    ("we drink hot coffee", ["my", "pijeme", "horkou", "kávu"]),
    ("she reads a book", ["ona", "čte", "jednu", "knihu"]),
    ("my friend lives here", ["můj", "přítel", "bydlí", "tady"]),
    ("children play in park", ["děti", "si hrají", "v", "parku"]),
    ("good morning my friend", ["dobré", "ráno", "můj", "příteli"]),
    ("the train arrives tomorrow", ["ten", "vlak", "přijede", "zítra"]),
    ("I speak Czech slowly", ["já", "mluvím", "česky", "pomalu"]),
    ("we learn new words", ["my", "se učíme", "nová", "slova"]),
    ("thank you very much", ["děkuji", "ti", "velmi", "moc"]),

    # greetings and basics
    ("hello how are you", ["ahoj", "jak", "se", "máš"]),
    ("good afternoon everyone", ["dobré", "odpoledne", "všichni"]),
    ("good evening sir", ["dobrý", "večer", "pane"]),
    ("good night see you tomorrow",
     ["dobrou", "noc", "uvidíme", "se", "zítra"]),
    ("welcome to Prague", ["vítejte", "v", "Praze"]),
    ("what is your name", ["jaké", "je", "vaše", "jméno"]),
    ("my name is Peter", ["moje", "jméno", "je", "Petr"]),
    ("I am from London", ["já", "jsem", "z", "Londýna"]),
    ("I live in Prague", ["já", "bydlím", "v", "Praze"]),
    ("please speak more slowly", ["prosím", "mluvte", "ještě", "pomaleji"]),
    ("speak English please", ["mluvte", "anglicky", "prosím"]),
    ("I understand a little", ["já", "rozumím", "jen", "trochu"]),
    ("excuse me please", ["odpusťte", "mi", "prosím"]),
    ("many thanks for everything",
     ["mnohokrát", "děkuji", "za", "všechno"]),

    # directions
    ("where is the station", ["kde", "je", "to", "nádraží"]),
    ("where is the toilet", ["kde", "je", "ten", "záchod"]),
    ("where is the castle", ["kde", "je", "ten", "hrad"]),
    ("where is the pharmacy", ["kde", "je", "ta", "lékárna"]),
    ("where is the hospital", ["kde", "je", "ta", "nemocnice"]),
    ("where is the airport", ["kde", "je", "to", "letiště"]),
    ("where is the hotel", ["kde", "je", "ten", "hotel"]),
    ("where is the restaurant", ["kde", "je", "ta", "restaurace"]),
    ("is it very far", ["je", "to", "velmi", "daleko"]),
    ("how far is it", ["jak", "daleko", "je", "to"]),
    ("turn left at corner", ["odbočte", "doleva", "na", "rohu"]),
    ("turn right at lights", ["odbočte", "doprava", "na", "semaforu"]),
    ("go straight on please", ["jděte", "rovně", "dál", "prosím"]),
    ("cross the street here", ["přejděte", "tu", "ulici", "tady"]),
    ("the entrance is over there",
     ["ten", "vchod", "je", "hned", "támhle"]),
    ("it is near the river", ["to", "je", "blízko", "té", "řeky"]),
    ("show me the map", ["ukažte", "mi", "tu", "mapu"]),
    ("we need a map", ["my", "potřebujeme", "jednu", "mapu"]),

    # food and drink
    ("I would like coffee", ["já", "bych", "rád", "kávu"]),
    ("we would like water", ["my", "bychom", "rádi", "vodu"]),
    ("a table for two", ["jeden", "stůl", "pro", "dva"]),
    ("the menu please", ["ten", "lístek", "prosím"]),
    ("what do you recommend", ["co", "pak", "vy", "doporučujete"]),
    ("I eat no meat", ["já", "nejím", "žádné", "maso"]),
    ("without nuts please", ["bez", "ořechů", "prosím"]),
    ("I have an allergy", ["já", "mám", "jednu", "alergii"]),
    ("the soup is delicious", ["ta", "polévka", "je", "výborná"]),
    ("this cake tastes wonderful", ["ten", "dort", "chutná", "skvěle"]),
    ("more bread please", ["více", "chleba", "prosím"]),
    ("a glass of water", ["jedna", "sklenice", "plná", "vody"]),
    ("still or sparkling water", ["neperlivou", "nebo", "perlivou", "vodu"]),
    ("the bill please", ["ten", "účet", "prosím"]),
    ("can I pay here", ["můžu", "já", "platit", "tady"]),
    ("I drink tea without sugar",
     ["já", "piju", "čaj", "bez", "cukru"]),

    # hotel
    ("I have a reservation", ["já", "mám", "jednu", "rezervaci"]),
    ("we need a room", ["my", "potřebujeme", "jeden", "pokoj"]),
    ("a room with shower", ["jeden", "pokoj", "se", "sprchou"]),
    ("for two nights please", ["na", "dvě", "noci", "prosím"]),
    ("what time is breakfast", ["v", "kolik", "je", "snídaně"]),
    ("where is the lift", ["kde", "je", "ten", "výtah"]),
    ("the key please", ["ten", "klíč", "prosím"]),
    ("my room is cold", ["můj", "pokoj", "je", "studený"]),
    ("the shower is broken", ["ta", "sprcha", "je", "rozbitá"]),
    ("there is no towel", ["tu", "není", "žádný", "ručník"]),
    ("can we check in", ["můžeme", "se", "už", "ubytovat"]),
    ("checkout is at eleven", ["odhlášení", "je", "v", "jedenáct"]),
    ("please wake me early", ["prosím", "vzbuďte", "mě", "brzy"]),
    ("extra pillow please", ["další", "polštář", "prosím"]),
    ("we leave tomorrow morning", ["my", "odjíždíme", "zítra", "ráno"]),

    # emergencies
    ("help me please", ["pomozte", "mi", "prosím"]),
    ("call an ambulance please", ["zavolejte", "jednu", "sanitku", "prosím"]),
    ("call the police please", ["zavolejte", "tu", "policii", "prosím"]),
    ("I need a doctor", ["já", "potřebuji", "jednoho", "lékaře"]),
    ("we need help now", ["my", "potřebujeme", "pomoc", "teď"]),
    ("there is a fire", ["tam", "je", "velký", "požár"]),
    ("I lost my passport", ["já", "ztratil", "svůj", "pas"]),
    ("my phone was stolen", ["můj", "telefon", "byl", "ukraden"]),
    ("my bag is missing", ["moje", "taška", "se", "ztratila"]),
    ("it hurts very much", ["to", "bolí", "velmi", "moc"]),
    ("my head hurts badly", ["moje", "hlava", "bolí", "hrozně"]),
    ("I need medicine today", ["já", "potřebuji", "léky", "dnes"]),
    ("please wait with me", ["prosím", "počkejte", "se", "mnou"]),
    ("be careful on stairs", ["buďte", "opatrní", "na", "schodech"]),
    ("the child is ill", ["to", "dítě", "je", "nemocné"]),

    # shopping
    ("what does this cost", ["co", "přesně", "tohle", "stojí"]),
    ("that is too expensive", ["to", "je", "příliš", "drahé"]),
    ("do you take cards", ["berete", "vy", "platební", "karty"]),
    ("I pay by card", ["já", "platím", "raději", "kartou"]),
    ("cash or card please", ["hotově", "nebo", "kartou", "prosím"]),
    ("a bag please", ["jednu", "tašku", "prosím"]),
    ("I need smaller size", ["já", "potřebuji", "menší", "velikost"]),
    ("do you have larger", ["máte", "vy", "ještě", "větší"]),
    ("this fits very well", ["tohle", "sedí", "velmi", "dobře"]),
    ("I will take it", ["já", "si", "vezmu", "to"]),
    ("just looking thanks", ["jen", "se dívám", "děkuji"]),
    ("where is the checkout", ["kde", "je", "ta", "pokladna"]),
    ("can I try this", ["můžu", "si", "vyzkoušet", "to"]),
    ("the receipt please", ["tu", "účtenku", "prosím"]),

    # transport
    ("a ticket to Brno", ["jeden", "lístek", "do", "Brna"]),
    ("two tickets please", ["dva", "lístky", "prosím"]),
    ("when does train leave", ["kdy", "ten", "vlak", "odjíždí"]),
    ("which platform is it", ["které", "nástupiště", "je", "to"]),
    ("this train goes where", ["ten", "vlak", "jede", "kam"]),
    ("we change in Brno", ["my", "přestupujeme", "v", "Brně"]),
    ("the bus is late", ["ten", "autobus", "má", "zpoždění"]),
    ("next stop please", ["další", "zastávka", "prosím"]),
    ("I get off here", ["já", "vystupuji", "právě", "tady"]),
    ("a taxi to the airport", ["jedno", "taxi", "na", "to", "letiště"]),
    ("please drive more slowly", ["prosím", "jeďte", "ještě", "pomaleji"]),
    ("stop here please", ["zastavte", "tady", "prosím"]),
    ("the road is closed", ["ta", "silnice", "je", "uzavřená"]),
    ("we fly home tomorrow", ["my", "letíme", "domů", "zítra"]),
    ("where is the tram", ["kde", "je", "ta", "tramvaj"]),
]

# Extra editorial fixed travel phrases; aligned glosses, not a translator.
for _s,_g in [('could you help me', ['mohl byste', 'mi', 'prosím', 'pomoci']), ('I do not understand', ['já', 'tomu', 'vůbec', 'nerozumím']), ('please repeat that slowly', ['prosím', 'zopakujte', 'to', 'pomalu']), ('where can I pay', ['kde', 'mohu', 'já', 'zaplatit']), ('can I have receipt', ['mohu', 'prosím', 'dostat', 'účtenku']), ('the price is wrong', ['ta', 'cena', 'je', 'špatná']), ('is breakfast included', ['je', 'snídaně', 'zahrnuta']), ('we have a reservation', ['my', 'máme', 'jednu', 'rezervaci']), ('here is my passport', ['tady', 'je', 'můj', 'pas']), ('I lost my keys', ['já', 'ztratil jsem', 'svoje', 'klíče']), ('where can we park', ['kde', 'můžeme', 'my', 'zaparkovat']), ('when does it close', ['kdy', 'se', 'to', 'zavírá']), ('what time is it', ['kolik', 'hodin', 'je', 'teď']), ('I feel very cold', ['je', 'mi', 'velká', 'zima']), ('we need some help', ['my', 'potřebujeme', 'trochu', 'pomoci']), ('please call a doctor', ['prosím', 'zavolejte', 'nějakého', 'lékaře']), ('where is the entrance', ['kde', 'je', 'ten', 'vchod']), ('where is the exit', ['kde', 'je', 'ten', 'východ']), ('where is the lift', ['kde', 'je', 'ten', 'výtah']), ('is this seat free', ['je', 'toto', 'místo', 'volné']), ('can we sit here', ['můžeme', 'my', 'sedět', 'tady']), ('this is very good', ['tohle', 'je', 'velmi', 'dobré']), ('we need more time', ['my', 'potřebujeme', 'více', 'času']), ('I am very sorry', ['já', 'se', 'velmi', 'omlouvám']), ('have a nice day', ['mějte', 'jeden', 'hezký', 'den']), ('see you next week', ['uvidíme', 'se', 'příští', 'týden']), ('when is our flight', ['kdy', 'je', 'náš', 'let']), ('how much is it', ['kolik', 'to', 'vlastně', 'stojí']), ('does this contain milk', ['obsahuje', 'tohle', 'nějaké', 'mléko']), ('is the water safe', ['je', 'ta', 'voda', 'bezpečná'])]:
    if _s not in {x for x,_ in SENTENCES}: SENTENCES.append((_s,_g))

BLUE = (0x00, 0x57, 0xB8, 0xFF)
GLOSS_SCALE, GLOSS_Y = 0.40, 865


def build(base_path, out_path, family):
    f = load(base_path)
    cmap = f.getBestCmap()

    def gf(ch):
        return cmap.get(ord(ch))

    # every character used must exist in the base font; a missing gloss
    # letter would silently drop out of the gloss line
    for sentence, glosses in SENTENCES:
        assert len(sentence.split(" ")) == len(glosses), sentence
        for ch in sentence + " ".join(glosses):
            assert gf(ch), (sentence, ch)
    assert len({s for s, _ in SENTENCES}) == len(SENTENCES), "duplicate phrase"

    layers = {}
    scaled_cache, layer_cache, twin_cache = {}, {}, {}

    def scaled_twin(gname):
        if gname not in scaled_cache:
            name = f"{gname}.pb{int(GLOSS_SCALE * 100)}"
            pen = TTGlyphPen(f.getGlyphSet())
            f.getGlyphSet()[gname].draw(
                TransformPen(pen, (GLOSS_SCALE, 0, 0, GLOSS_SCALE, 0, 0)))
            add_glyph(f, name, pen.glyph(),
                      int(f["hmtx"][gname][0] * GLOSS_SCALE))
            scaled_cache[gname] = name
        return scaled_cache[gname]

    def gloss_twin(word, gloss):
        """First letter of `word`, with `gloss` centred above the whole word.

        Cached by (word, gloss): the same word glossed the same way in
        several phrases shares one twin glyph.
        """
        if (word, gloss) in twin_cache:
            return twin_cache[(word, gloss)]
        first = gf(word[0])
        word_w = sum(f["hmtx"][gf(ch)][0] for ch in word)
        gloss_w = sum(int(f["hmtx"][gf(ch)][0] * GLOSS_SCALE) for ch in gloss)
        x = (word_w - gloss_w) // 2
        parts = []
        for ch in gloss:
            g = gf(ch)
            if ch != " ":
                if (g, x) not in layer_cache:
                    lname = f"pb.g{len(layer_cache)}"
                    composite(f, lname, [(scaled_twin(g), x, GLOSS_Y)], 0)
                    layer_cache[(g, x)] = lname
                parts.append((layer_cache[(g, x)], 0))
            x += int(f["hmtx"][g][0] * GLOSS_SCALE)
        twin = f"pb.t{len(twin_cache)}"
        composite(f, twin, [(first, 0, 0)] + [(p[0], 0, 0) for p in parts],
                  f["hmtx"][first][0])
        layers[twin] = [(first, 0xFFFF)] + parts
        twin_cache[(word, gloss)] = twin
        return twin

    space = gf(" ")
    boundary = [gf(c) for c in " .,!?;:)]}\"'"]
    boundary = [b for b in boundary if b]
    bclass = " ".join(boundary)
    letters = [gf(c) for c in
               "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "0123456789"
               "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽäöüßàâçèêëîïôùûÿñøåæœãÄÖÜÀÂÇÈÊËÎÏÔÙÛŸÑØÅÆŒÃ"]
    lclass = " ".join(sorted({g for g in letters if g}))

    fea = ""
    rules = []
    lookup_of = {}
    # longest phrases first, so a phrase contained in a longer one
    # cannot gloss its words before the longer phrase gets them
    ordered = sorted(SENTENCES,
                       key=lambda s: (-len(s[0].split(" ")), -len(s[0])))
    for sentence, glosses in ordered:
        words = sentence.split(" ")
        # first word in both cases ("Where is..." / "where is...")
        first_forms = {words[0], words[0][0].upper() + words[0][1:],
                       words[0][0].lower() + words[0][1:]}
        for first_word in sorted(first_forms):
            form_words = [first_word] + words[1:]
            # One rule per word (feaLib allows only one run of marked
            # glyphs per rule): each rule carries the whole phrase as
            # context and swaps that word's first letter for its gloss
            # twin. Context first-letters accept the plain glyph or the
            # already-glossed twin, since earlier rules have fired.
            lookups, twins = [], []
            for word, gloss in zip(form_words, glosses):
                twin = gloss_twin(word, gloss)
                if twin not in lookup_of:
                    name = f"pb{len(lookup_of)}"
                    fea += (f"lookup {name} {{ sub {gf(word[0])} "
                            f"by {twin}; }} {name};\n")
                    lookup_of[twin] = name
                lookups.append(lookup_of[twin])
                twins.append(twin)
            for wi in range(len(form_words)):
                seq, ignore = [], []
                for wj, word in enumerate(form_words):
                    if wj:
                        seq.append(space)
                        ignore.append(space)
                    first = gf(word[0])
                    if wj == wi:
                        seq.append(f"{first}' lookup {lookups[wi]}")
                        ignore.append(f"{first}'")
                    else:
                        seq.append(f"[{first} {twins[wj]}]")
                        ignore.append(f"[{first} {twins[wj]}]")
                    seq.extend(gf(ch) for ch in word[1:])
                    ignore.extend(gf(ch) for ch in word[1:])
                # never gloss a phrase glued onto a preceding word
                rules.append(f"  ignore sub [{lclass}] {' '.join(ignore)} [{bclass}];\n")
                rules.append(f"  sub {' '.join(seq)} [{bclass}];\n")
                # end of text also glosses (not glued on either side)
                rules.append(f"  ignore sub [{lclass}] {' '.join(ignore)};\n")
                rules.append(f"  ignore sub {' '.join(ignore)} [{lclass}];\n")
                rules.append(f"  sub {' '.join(seq)};\n")
    # Chunk the rules into extension lookups: 119 phrases make ~1800
    # chaining rules, whose subtable offsets overflow a single lookup
    # (16-bit offsets). useExtension gives 32-bit offsets; the feature
    # applies the chunks in order, so longest-first still holds.
    chunk = 125  # multiple of 5 rules per word, so ignore+sub
    # groups never split across lookups (ignore is lookup-local)
    names = []
    for i in range(0, len(rules), chunk):
        name = f"pbRules{len(names)}"
        fea += (f"lookup {name} useExtension {{\n"
                + "".join(rules[i:i + chunk]) + f"}} {name};\n")
        names.append(name)
    fea += ("feature calt {\n"
            + "".join(f"  lookup {n};\n" for n in names)
            + "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [BLUE])
    rename(f, family)
    if "OS/2" in f:
        f["OS/2"].usWinAscent = max(f["OS/2"].usWinAscent, 1300)
    f.save(out_path)
    return out_path


SAMPLES = ["where is the station.", "we would like water.",
           "I have a reservation.", "help me please."]
VIDEO = ["where is the station ", "the bill please "]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Phrasebook")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Phrasebook.ttf"))
    ap.add_argument("--family", default="SmartOT Phrasebook")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
