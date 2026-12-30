"""LanguageID regression and held-out authored examples using native HB."""
import ctypes.util
import json
from pathlib import Path
import random
import re
import sys
import tempfile
import unicodedata
import unittest

from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
FONT=ROOT/"fonts-ttf"/"SmartOT-LanguageID.ttf"
WOFF2=ROOT/"fonts"/"SmartOT-LanguageID.woff2"
BASE=ROOT/"base"/"SmartOT-Base.ttf"
VOCAB=json.loads((ROOT/"experiments/language-id/vocabulary.json").read_text())
WORDS=VOCAB["words"]
sys.path.insert(0,str(ROOT/"src"))
if ctypes.util.find_library("harfbuzz"):
    from test_layout_assets import Shaper
else:
    Shaper=None
MARKER=re.compile(r"\.lid(EN|CZ|DE|FR|ES|PL|IT|PT|NL)F$")
# Original authored validation sentences, used for the 5k/8k comparison.
# Everyday topics deliberately avoid reproducing the old specimen.
VALIDATION={
"EN":[
    "Rainwater collects beneath wooden stairs.",
    "Electric bicycles require reliable batteries.",
    "Fresh vegetables grow beside the greenhouse.",
    "Children painted colourful pictures yesterday.",
    "Heavy snowfall delayed several trains.",
    "Please switch off your mobile phone.",
    "Scientists measured changes in ocean temperatures.",
    "Coffee tastes better without sugar.",
    "Our neighbours renovated their kitchen last summer.",
    "Passengers waited patiently at the station.",
    "Tomorrow we celebrate another birthday.",
    "Clear instructions reduce unnecessary mistakes.",
    "Beautiful mountains surround this quiet village.",
    "Small businesses need affordable insurance.",
    "Breakfast includes bread, butter and cheese.",
],
"CZ":[
    "Výstava začíná příští sobotu.",
    "Nakoupili jsme čerstvou zeleninu na trhu.",
    "Děti namalovaly barevné obrázky.",
    "Sněžení zpozdilo několik vlaků.",
    "Zavřete prosím okno před odchodem.",
    "Elektrická kola potřebují spolehlivé baterie.",
    "Vědci měřili teplotu mořské vody.",
    "Sousedé opravili starou střechu.",
    "Cestující čekali na nádraží.",
    "Káva chutná lépe bez cukru.",
    "Přehledný návod pomáhá předcházet chybám.",
    "Krásná příroda obklopuje malou vesnici.",
    "Zítra slavíme narozeniny.",
    "Potřebujeme cenově dostupné pojištění.",
    "Snídaně obsahuje chléb, máslo a sýr.",
],
"DE":[
    "Schülerinnen besuchen das Museum.",
    "Frisches Gemüse wächst neben dem Gewächshaus.",
    "Kinder malten gestern bunte Bilder.",
    "Starker Schneefall verspätete mehrere Züge.",
    "Elektrische Fahrräder brauchen zuverlässige Batterien.",
    "Bitte schließen Sie das Fenster.",
    "Wissenschaftler untersuchten die Temperatur des Meeres.",
    "Nachbarn renovierten ihre Küche im Sommer.",
    "Reisende warteten geduldig am Bahnhof.",
    "Kaffee schmeckt besser ohne Zucker.",
    "Deutliche Anweisungen verhindern unnötige Fehler.",
    "Schöne Berge umgeben dieses ruhige Dorf.",
    "Morgen feiern wir einen Geburtstag.",
    "Kleine Unternehmen brauchen bezahlbare Versicherungen.",
    "Zum Frühstück gibt es Brot, Butter und Käse.",
],
"FR":[
    "Les enfants regardent les nuages.",
    "Des légumes poussent dans le jardin.",
    "Les voyageurs attendent patiemment à la gare.",
    "Fermez la fenêtre avant de partir.",
    "Les vélos électriques nécessitent des batteries fiables.",
    "La neige a retardé plusieurs trains.",
    "Le café est meilleur sans sucre.",
    "Les scientifiques mesurent la température de la mer.",
    "Nos voisins rénovent leur cuisine.",
    "Des instructions précises évitent les erreurs.",
    "De belles montagnes entourent ce village tranquille.",
    "Nous célébrons un anniversaire demain.",
    "Les entreprises recherchent une assurance abordable.",
    "Le petit déjeuner comprend du pain et du fromage.",
    "Elle dessine un cœur sur la feuille.",
],
"ES":[
    "Los vecinos preparan una comida deliciosa.",
    "Las verduras crecen junto al invernadero.",
    "Los niños dibujaron imágenes de colores.",
    "La nieve retrasó varios trenes.",
    "Las bicicletas eléctricas necesitan baterías fiables.",
    "Cierra la ventana antes de salir.",
    "Los científicos midieron la temperatura del mar.",
    "Compramos alimentos frescos en el mercado.",
    "Los viajeros esperaban en la estación.",
    "El café sabe mejor sin azúcar.",
    "Las instrucciones claras evitan errores.",
    "Hermosas montañas rodean este pueblo tranquilo.",
    "Mañana celebramos un cumpleaños.",
    "Las pequeñas empresas necesitan seguros asequibles.",
    "El desayuno incluye pan, mantequilla y queso.",
],
}
# Independently authored after selecting the 8k cap; not used to select
# entries or tune thresholds. Includes short and domain-specific sentences.
HELD_OUT={
"EN":[
 "Warm lighting changes the atmosphere.",
 "Adjust margins before exporting.",
 "Typography requires careful attention to spacing.",
 "We missed our connection in Brussels.",
 "Unexpected repairs cost thousands of pounds.",
 "Dogs barked loudly during the night.",
 "The restaurant serves seasonal dishes.",
 "She enjoyed walking along the river.",
 "Clouds covered the entire sky.",
 "Drivers must obey these signs.",
],
"CZ":[
 "Teplé osvětlení mění atmosféru.",
 "Upravte okraje před exportem.",
 "Typografie vyžaduje pečlivou práci s mezerami.",
 "Zmeškali jsme spoj v Bruselu.",
 "Nečekané opravy stály tisíce korun.",
 "Psi v noci hlasitě štěkali.",
 "Restaurace podává sezónní pokrmy.",
 "Procházela se podél řeky.",
 "Mraky zakryly celou oblohu.",
 "Řidiči musí dodržovat dopravní značky.",
],
"DE":[
 "Warmes Licht verändert die Atmosphäre.",
 "Ändern Sie die Ränder vor dem Export.",
 "Typografie erfordert sorgfältige Abstände.",
 "Wir verpassten unseren Anschluss in Brüssel.",
 "Unerwartete Reparaturen kosteten Tausende Euro.",
 "Hunde bellten nachts laut.",
 "Das Restaurant serviert saisonale Gerichte.",
 "Sie spazierte gerne am Fluss entlang.",
 "Wolken bedeckten den ganzen Himmel.",
 "Fahrer müssen diese Schilder beachten.",
],
"FR":[
 "Une lumière chaude change l’atmosphère.",
 "Ajustez les marges avant l’exportation.",
 "La typographie exige une attention particulière.",
 "Nous avons raté notre correspondance à Bruxelles.",
 "Les réparations imprévues ont coûté cher.",
 "Les chiens aboyaient pendant la nuit.",
 "Le restaurant sert des plats de saison.",
 "Elle aimait se promener le long de la rivière.",
 "Les nuages couvraient tout le ciel.",
 "Les conducteurs doivent respecter ces panneaux.",
],
"ES":[
 "La iluminación cálida cambia el ambiente.",
 "Ajusta los márgenes antes de exportar.",
 "La tipografía requiere atención cuidadosa al espaciado.",
 "Perdimos nuestra conexión en Bruselas.",
 "Las reparaciones inesperadas costaron miles de euros.",
 "Los perros ladraban durante la noche.",
 "El restaurante sirve platos de temporada.",
 "Ella disfrutaba caminar junto al río.",
 "Las nubes cubrían todo el cielo.",
 "Los conductores deben respetar estas señales.",
],
}
# Fresh, representative, independently authored new-language holdout.
NEW_HOLDOUT={
"PL":[
 "Świeże warzywa rosną w ogrodzie.",
 "Wczoraj dzieci narysowały kolorowe obrazki.",
 "Obfite opady śniegu opóźniły pociągi.",
 "Proszę zamknąć okno przed wyjściem.",
 "Rower elektryczny potrzebuje sprawnego akumulatora.",
 "Podróżni cierpliwie czekali na dworcu.",
 "Kawa smakuje lepiej bez cukru.",
 "Sąsiedzi odnowili swoją kuchnię.",
 "Naukowcy mierzyli temperaturę morza.",
 "Jutro obchodzimy urodziny.",
 "Przejrzyste instrukcje zapobiegają pomyłkom.",
 "Piękne góry otaczają spokojną wioskę.",
 "Skład dokumentu wymaga dokładności.",
 "Pies szczekał przez całą noc.",
 "Kierowcy muszą przestrzegać tych znaków.",
],
"IT":[
 "Le verdure fresche crescono nell’orto.",
 "I bambini hanno disegnato immagini colorate.",
 "La neve ha ritardato diversi treni.",
 "Chiudi la finestra prima di uscire.",
 "Le biciclette elettriche richiedono batterie affidabili.",
 "I viaggiatori aspettavano alla stazione.",
 "Il caffè è migliore senza zucchero.",
 "I vicini hanno rinnovato la cucina.",
 "Gli scienziati misurano la temperatura del mare.",
 "Domani festeggiamo un compleanno.",
 "Istruzioni chiare evitano errori.",
 "Montagne bellissime circondano il villaggio.",
 "Il tipografo regola attentamente la spaziatura.",
 "I cani abbaiavano tutta la notte.",
 "Gli automobilisti devono rispettare questi segnali.",
],
"PT":[
 "Os legumes frescos crescem junto da estufa.",
 "As crianças desenharam imagens coloridas.",
 "A neve atrasou vários comboios.",
 "Fecha a janela antes de sair.",
 "As bicicletas elétricas precisam de baterias fiáveis.",
 "Os passageiros esperavam na estação.",
 "O café sabe melhor sem açúcar.",
 "Os vizinhos renovaram a cozinha.",
 "Os cientistas mediram a temperatura do mar.",
 "Amanhã celebramos um aniversário.",
 "Instruções claras evitam erros.",
 "Montanhas bonitas rodeiam a aldeia tranquila.",
 "A tipografia exige atenção ao espaçamento.",
 "Os cães ladraram durante a noite.",
 "Os condutores devem respeitar estes sinais.",
],
"NL":[
 "Verse groenten groeien naast de kas.",
 "Kinderen tekenden gisteren kleurrijke plaatjes.",
 "Hevige sneeuwval vertraagde meerdere treinen.",
 "Sluit het raam voordat je vertrekt.",
 "Elektrische fietsen hebben betrouwbare accu's nodig.",
 "Reizigers wachtten geduldig op het station.",
 "Koffie smaakt beter zonder suiker.",
 "Onze buren renoveerden hun keuken.",
 "Wetenschappers maten de temperatuur van de zee.",
 "Morgen vieren wij een verjaardag.",
 "Duidelijke instructies voorkomen fouten.",
 "Prachtige bergen omringen dit rustige dorp.",
 "Typografie vraagt aandacht voor letterafstand.",
 "Honden blaften de hele nacht.",
 "Bestuurders moeten deze borden respecteren.",
],
}
AMBIGUOUS=("die was je ne a en si la un son no gift kind chat aller hier comment con es tu ano "
           "hotel piano restaurant cafe").split()
# café is shared, but cafe without accents is an attested EN spelling.
# Exclude both from this intentionally conservative negative set.
AMBIGUOUS=AMBIGUOUS[:-1]+["café","radio","casa","para","mano","come","uno","legal"]

def labels(font,value,calt=True):
    return [MARKER.search(g).group(1) for g,*_ in font.run(value,calt)
            if MARKER.search(g)]

class LanguageIDData(unittest.TestCase):
    def test_unique_balanced_and_provenance(self):
        self.assertEqual(len(VOCAB["source_sha256"]),11)
        self.assertTrue(all(len(v)==64 for v in VOCAB["source_sha256"].values()))
        self.assertEqual({k:len(v) for k,v in WORDS.items()},{k:8000 for k in ("EN","CZ","DE","FR","ES","PL","IT","PT","NL")})
        all_words=[w for group in WORDS.values() for w in group]
        self.assertEqual(len(all_words),len(set(all_words)))
        self.assertTrue(all(w==unicodedata.normalize("NFC",w).lower() and w.isalpha() for w in all_words))
        self.assertFalse(set(AMBIGUOUS)&set(all_words))

@unittest.skipUnless(Shaper,"native HarfBuzz not installed")
class LanguageIDShaping(unittest.TestCase):
    def test_every_spelling_both_supported_cases(self):
        with Shaper(FONT) as font:
            for lang,words in WORDS.items():
                for word in words:
                    for case in (word,word.capitalize()):
                        self.assertEqual(labels(font,case+" "),[lang],(lang,case))

    def test_ambiguity_boundaries_and_sentence_reset(self):
        with Shaper(FONT) as font:
            for word in AMBIGUOUS:
                self.assertEqual(labels(font,word+" "),[],word)
            for s in ("xyzzy quux qwerty.","bonjour","xbonjour ","bonjourx ","7bonjour ",
                      "bonjour7 ","bonjour_ ","bonjour-xyz ","bonjour's ","BONJOUR "):
                self.assertEqual(labels(font,s),[],s)
            for s,lang in (("The people have a house and the morning is very good.","EN"),
                           ("Děkuji, dnes jsem velmi rád.","CZ"),
                           ("Ich bin heute sehr glücklich.","DE"),
                           ("Bonjour, merci beaucoup.","FR"),
                           ("Hola, muchas gracias.","ES"),
                           ("De\u030ckuji, dnes jsem rád.","CZ"),
                           ("bonjour\u00a0","FR")):
                self.assertEqual(labels(font,s),[lang],s)
                self.assertEqual(labels(font,s,False),[],s)
            self.assertEqual(labels(font,"Hello “bonjour” merci; gracias, děkuji."),["EN"])
            self.assertEqual(labels(font,"Bonjour. Hola! Děkuji? Ich bin heute. Fresh vegetables."),["FR","ES","CZ","DE","EN"])
            self.assertEqual(labels(font,"die was comment. Bonjour."),["FR"])
            self.assertEqual(labels(font,"Děkuji, merci, hello."),["CZ"])
            self.assertEqual(labels(font,"Dziękuję. Buongiorno! Obrigado? Goedemorgen."),["PL","IT","PT","NL"])
            self.assertEqual(labels(font,"Dziękuję buongiorno obrigado goedemorgen."),["PL"])
            self.assertEqual(labels(font,"Goedemorgen, hello, gracias, buongiorno."),["NL"])
            # Ensure the word's complete letters are colored, not only
            # its flag; the rest of the sentence is plain done twins.
            gs=font.glyphs("bonjour merci.")
            self.assertEqual(gs[0],"b.lidFRF")
            self.assertEqual(gs[1:7],[c+".lidFR" for c in "onjour"])
            self.assertTrue(all(".lidFR" not in name for name in gs[7:]))

    def test_original_prose_and_raw_layout(self):
        with Shaper(FONT) as font,Shaper(BASE) as base:
            for s in ("AV To Wa office","A\u0301\u0308","i\u0327",
                      "Praha Žluťoučký","Bonjour, merci beaucoup."):
                self.assertEqual(font.run(s,False),base.run(s,False),s)

    def test_authored_sentence_sets(self):
        for name,corpus in (("cap-validation",VALIDATION),("original-language holdout",HELD_OUT),("new-language holdout",NEW_HOLDOUT)):
            seen=correct=wrong=0
            with Shaper(FONT) as font:
                for lang,sentences in corpus.items():
                    for sent in sentences:
                        result=labels(font,sent)
                        seen+=bool(result)
                        correct+=result==[lang]
                        wrong+=bool(result and result!=[lang])
                        self.assertLessEqual(len(result),1,sent)
            total=sum(map(len,corpus.values()))
            print(f"LanguageID {name}: {correct}/{total} correct, {wrong} incorrect, {total-seen} unlabelled")
            self.assertGreaterEqual(correct/total,0.85)
            self.assertLessEqual(wrong,2)

    def test_woff2_table_parity_and_shaping(self):
        try:
            with TTFont(WOFF2) as w,TTFont(FONT) as f:
                self.assertEqual(w.getGlyphOrder(),f.getGlyphOrder())
                for tag in ("GSUB","GPOS","GDEF","COLR","CPAL"):
                    self.assertEqual(w.reader[tag],f.reader[tag])
                with tempfile.TemporaryDirectory() as td:
                    decoded=Path(td)/"web.ttf";w.flavor=None;w.save(decoded)
                    with Shaper(decoded) as font:
                        self.assertEqual(labels(font,"Bonjour. Gracias!"),["FR","ES"])
        except ImportError:self.skipTest("WOFF2 Brotli decoder missing")

if __name__=="__main__":unittest.main()
