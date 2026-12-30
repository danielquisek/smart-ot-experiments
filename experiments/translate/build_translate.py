#!/usr/bin/env python3
"""SmartOT 627 authored English-to-Czech single-word glosses appear above the word.

Type hello, keyboard, typeface or breakfast. Reverse contextual GSUB recognises 627 English entries and places a fixed Czech gloss above each exact word. Lowercase, title and uppercase work at both shaping-run boundaries; attached Unicode word characters block false matches.

Limits: Fixed single-sense glosses, not machine translation; gender, case, inflection, phrase meaning and ambiguity are not resolved. Only listed exact word forms appear.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from smartot_helpers import load, glyph_for, add_glyph, composite, set_colr, rename, word_guard

DICT={
 "hello":"ahoj","world":"svět","cat":"kočka","dog":"pes","house":"dům",
 "water":"voda","book":"kniha","love":"láska","friend":"přítel","school":"škola",
 "city":"město","river":"řeka","sun":"slunce","moon":"měsíc","tree":"strom",
 "bird":"pták","fish":"ryba","bread":"chléb","milk":"mléko","coffee":"káva",
 "morning":"ráno","night":"noc","day":"den","year":"rok","time":"čas",
 "man":"muž","woman":"žena","child":"dítě","mother":"matka","father":"otec",
 "king":"král","queen":"královna","fire":"oheň","earth":"země","wind":"vítr",
 "rain":"déšť","snow":"sníh","summer":"léto","winter":"zima","spring":"jaro",
 "autumn":"podzim","red":"červená","blue":"modrá","green":"zelená","black":"černá",
 "white":"bílá","big":"velký","small":"malý","good":"dobrý","bad":"špatný",
 "new":"nový","old":"starý","happy":"šťastný","thank":"děkuji","please":"prosím",
 "yes":"ano","no":"ne","one":"jeden","two":"dva","three":"tři",
 "font":"písmo","letter":"písmeno","word":"slovo","language":"jazyk",
 # people and family
 "sister":"sestra","brother":"bratr","son":"syn","daughter":"dcera",
 "baby":"miminko","husband":"manžel","wife":"manželka",
 "grandmother":"babička","grandfather":"dědeček","uncle":"strýc",
 "aunt":"teta","cousin":"bratranec","neighbour":"soused",
 "teacher":"učitel","student":"student","doctor":"lékař","boy":"chlapec",
 "girl":"dívka","people":"lidé","person":"člověk","driver":"řidič",
 "writer":"spisovatel","artist":"umělec","actor":"herec",
 "customer":"zákazník","visitor":"návštěvník","partner":"partner",
 "family":"rodina","parents":"rodiče","worker":"pracovník",
 "farmer":"zemědělec",
 # home and things
 "home":"domov","room":"pokoj","kitchen":"kuchyně","bedroom":"ložnice",
 "bathroom":"koupelna","toilet":"záchod","door":"dveře","window":"okno",
 "wall":"zeď","floor":"podlaha","roof":"střecha","garden":"zahrada",
 "table":"stůl","chair":"židle","bed":"postel","key":"klíč",
 "phone":"telefon","computer":"počítač","clock":"hodiny","bag":"taška",
 "bottle":"láhev","glass":"sklenice","plate":"talíř","spoon":"lžíce",
 "fork":"vidlička","knife":"nůž","cup":"hrnek","paper":"papír",
 "pen":"pero","pencil":"tužka","money":"peníze","price":"cena",
 "ticket":"lístek","clothes":"oblečení","shirt":"košile","dress":"šaty",
 "shoes":"boty","hat":"klobouk","coat":"kabát","jacket":"bunda",
 "gift":"dárek","ball":"míč",
 # places, nature, animals
 "car":"auto","bus":"autobus","train":"vlak","bicycle":"kolo",
 "plane":"letadlo","boat":"loď","road":"silnice","street":"ulice",
 "bridge":"most","station":"stanice","airport":"letiště","shop":"obchod",
 "restaurant":"restaurace","hospital":"nemocnice","library":"knihovna",
 "theatre":"divadlo","cinema":"kino","beach":"pláž","mountain":"hora",
 "forest":"les","lake":"jezero","sea":"moře","island":"ostrov",
 "country":"země","sky":"nebe","star":"hvězda","cloud":"mrak","ice":"led",
 "flower":"květina","animal":"zvíře","horse":"kůň","cow":"kráva",
 "sheep":"ovce","chicken":"kuře","duck":"kachna","bear":"medvěd",
 "fox":"liška","rabbit":"králík","frog":"žába","butterfly":"motýl",
 "elephant":"slon",
 # food
 "food":"jídlo","breakfast":"snídaně","lunch":"oběd","dinner":"večeře",
 "apple":"jablko","banana":"banán","orange":"pomeranč","lemon":"citron",
 "strawberry":"jahoda","potato":"brambora","tomato":"rajče",
 "carrot":"mrkev","onion":"cibule","garlic":"česnek","cucumber":"okurka",
 "salad":"salát","soup":"polévka","cheese":"sýr","butter":"máslo",
 "egg":"vejce","meat":"maso","rice":"rýže","pasta":"těstoviny",
 "cake":"dort","chocolate":"čokoláda","sugar":"cukr","salt":"sůl",
 "pepper":"pepř","tea":"čaj","juice":"džus","beer":"pivo","wine":"víno",
 "fruit":"ovoce","vegetable":"zelenina","honey":"med","sandwich":"sendvič",
 # body
 "head":"hlava","face":"obličej","eye":"oko","ear":"ucho","nose":"nos",
 "mouth":"ústa","tooth":"zub","tongue":"jazyk","neck":"krk",
 "shoulder":"rameno","arm":"paže","hand":"ruka","finger":"prst",
 "leg":"noha","foot":"chodidlo","knee":"koleno","back":"záda",
 "heart":"srdce","blood":"krev","hair":"vlasy","skin":"kůže","bone":"kost",
 "body":"tělo",
 # time and everyday nouns (no "may": the modal verb would gloss as the month)
 "today":"dnes","tomorrow":"zítra","yesterday":"včera","week":"týden",
 "month":"měsíc","hour":"hodina","minute":"minuta","monday":"pondělí",
 "tuesday":"úterý","wednesday":"středa","thursday":"čtvrtek",
 "friday":"pátek","saturday":"sobota","sunday":"neděle","january":"leden",
 "february":"únor","march":"březen","april":"duben","june":"červen",
 "july":"červenec","august":"srpen","september":"září","october":"říjen",
 "november":"listopad","december":"prosinec","evening":"večer",
 "afternoon":"odpoledne","weekend":"víkend","holiday":"dovolená",
 "birthday":"narozeniny","wedding":"svatba","question":"otázka",
 "answer":"odpověď","problem":"problém","story":"příběh","song":"píseň",
 "music":"hudba","game":"hra","work":"práce","name":"jméno",
 "number":"číslo","colour":"barva",
 # adjectives, colours, numbers
 "hot":"horký","cold":"studený","fast":"rychlý","slow":"pomalý",
 "easy":"snadný","difficult":"obtížný","hard":"tvrdý","strong":"silný",
 "young":"mladý","tall":"vysoký","short":"krátký","long":"dlouhý",
 "heavy":"těžký","clean":"čistý","beautiful":"krásný",
 "important":"důležitý","sick":"nemocný","healthy":"zdravý",
 "rich":"bohatý","cheap":"levný","expensive":"drahý","right":"správný",
 "left":"levý","first":"první","last":"poslední","same":"stejný",
 "different":"odlišný","safe":"bezpečný","dangerous":"nebezpečný",
 "sad":"smutný","kind":"laskavý","brave":"statečný","wet":"mokrý",
 "dry":"suchý","favourite":"oblíbený","yellow":"žlutá","pink":"růžová",
 "purple":"fialová","brown":"hnědá","grey":"šedá","four":"čtyři",
 "five":"pět","six":"šest","seven":"sedm","eight":"osm","nine":"devět",
 "ten":"deset","eleven":"jedenáct","twelve":"dvanáct","hundred":"sto",
 "thousand":"tisíc",
 # verbs (base forms)
 "go":"jít","come":"přijít","see":"vidět","listen":"poslouchat",
 "hear":"slyšet","speak":"mluvit","say":"říct","ask":"ptát","read":"číst",
 "write":"psát","learn":"učit","teach":"vyučovat","play":"hrát",
 "eat":"jíst","drink":"pít","cook":"vařit","sleep":"spát","walk":"chodit",
 "run":"běhat","travel":"cestovat","buy":"koupit","open":"otevřít",
 "close":"zavřít","start":"začít","finish":"skončit","help":"pomáhat",
 "wait":"čekat","want":"chtít","need":"potřebovat","know":"vědět",
 "find":"najít","give":"dát","take":"vzít","meet":"setkat","call":"volat",
 "try":"zkusit","make":"dělat","remember":"pamatovat",
 "forget":"zapomenout","understand":"rozumět","laugh":"smát","sit":"sedět",
 "stand":"stát","leave":"odejít","return":"vrátit","choose":"vybrat",
 "win":"vyhrát","build":"stavět","wash":"mýt","jump":"skákat",
 "fly":"létat","grow":"růst",
 # question words, pronouns, adverbs ("I" is capital-only by design)
 "here":"tady","there":"tam","where":"kde","when":"kdy","why":"proč",
 "how":"jak","what":"co","who":"kdo","this":"tohle","now":"teď",
 "always":"vždy","never":"nikdy","I":"já","you":"ty","he":"on","she":"ona",
 "we":"my","they":"oni",
}

# Additional Czech glosses: manually authored single senses, not a corpus.
_EXTRA = {'neighborhood': 'sousedství', 'neighbor': 'soused', 'color': 'barva', 'gray': 'šedá', 'favorite': 'oblíbený', 'theater': 'divadlo', 'center': 'střed', 'centre': 'střed', 'apartment': 'byt', 'flat': 'byt', 'balcony': 'balkon', 'stairs': 'schody', 'elevator': 'výtah', 'lift': 'výtah', 'garage': 'garáž', 'cellar': 'sklep', 'ceiling': 'strop', 'furniture': 'nábytek', 'sofa': 'pohovka', 'mirror': 'zrcadlo', 'towel': 'ručník', 'soap': 'mýdlo', 'brush': 'kartáč', 'blanket': 'deka', 'pillow': 'polštář', 'fridge': 'lednice', 'oven': 'trouba', 'stove': 'sporák', 'lamp': 'lampa', 'shelf': 'police', 'wallet': 'peněženka', 'receipt': 'účtenka', 'invoice': 'faktura', 'quote': 'nabídka', 'payment': 'platba', 'account': 'účet', 'contract': 'smlouva', 'signature': 'podpis', 'office': 'kancelář', 'meeting': 'schůzka', 'deadline': 'termín', 'project': 'projekt', 'team': 'tým', 'client': 'klient', 'design': 'návrh', 'designer': 'designér', 'typeface': 'písmo', 'typography': 'typografie', 'glyph': 'glyf', 'alphabet': 'abeceda', 'spacing': 'rozestupy', 'paragraph': 'odstavec', 'sentence': 'věta', 'headline': 'titulek', 'screen': 'obrazovka', 'keyboard': 'klávesnice', 'mouse': 'myš', 'software': 'software', 'website': 'web', 'password': 'heslo', 'message': 'zpráva', 'attachment': 'příloha', 'document': 'dokument', 'picture': 'obrázek', 'photograph': 'fotografie', 'camera': 'fotoaparát', 'printer': 'tiskárna', 'colourful': 'barevný', 'colorful': 'barevný', 'train': 'vlak', 'tram': 'tramvaj', 'metro': 'metro', 'platform': 'nástupiště', 'entrance': 'vchod', 'exit': 'východ', 'map': 'mapa', 'address': 'adresa', 'village': 'vesnice', 'square': 'náměstí', 'church': 'kostel', 'castle': 'hrad', 'pharmacy': 'lékárna', 'market': 'trh', 'bakery': 'pekárna', 'museum': 'muzeum', 'hotel': 'hotel', 'passport': 'pas', 'journey': 'cesta', 'suitcase': 'kufr', 'luggage': 'zavazadla', 'reservation': 'rezervace', 'arrival': 'příjezd', 'departure': 'odjezd', 'weather': 'počasí', 'storm': 'bouře', 'fog': 'mlha', 'thunder': 'hrom', 'lightning': 'blesk', 'hill': 'kopec', 'valley': 'údolí', 'meadow': 'louka', 'desert': 'poušť', 'grass': 'tráva', 'leaf': 'list', 'branch': 'větev', 'root': 'kořen', 'stone': 'kámen', 'sand': 'písek', 'wolf': 'vlk', 'lion': 'lev', 'tiger': 'tygr', 'monkey': 'opice', 'goat': 'koza', 'pig': 'prase', 'deer': 'jelen', 'bee': 'včela', 'ant': 'mravenec', 'spider': 'pavouk', 'snake': 'had', 'whale': 'velryba', 'peach': 'broskev', 'pear': 'hruška', 'grape': 'hrozen', 'plum': 'švestka', 'cherry': 'třešeň', 'mushroom': 'houba', 'corn': 'kukuřice', 'beans': 'fazole', 'peas': 'hrášek', 'flour': 'mouka', 'cream': 'smetana', 'yoghurt': 'jogurt', 'yogurt': 'jogurt', 'fish': 'ryba', 'salmon': 'losos', 'sauce': 'omáčka', 'jam': 'džem', 'biscuit': 'sušenka', 'cookie': 'sušenka', 'menu': 'jídelní lístek', 'elbow': 'loket', 'ankle': 'kotník', 'wrist': 'zápěstí', 'thumb': 'palec', 'lung': 'plíce', 'brain': 'mozek', 'stomach': 'žaludek', 'medicine': 'lék', 'pain': 'bolest', 'fever': 'horečka', 'appointment': 'schůzka', 'quiet': 'tichý', 'loud': 'hlasitý', 'soft': 'měkký', 'smooth': 'hladký', 'rough': 'drsný', 'sharp': 'ostrý', 'empty': 'prázdný', 'full': 'plný', 'comfortable': 'pohodlný', 'useful': 'užitečný', 'careful': 'opatrný', 'friendly': 'přátelský', 'honest': 'upřímný', 'patient': 'trpělivý', 'busy': 'zaneprázdněný', 'ready': 'připravený', 'possible': 'možný', 'impossible': 'nemožný', 'correct': 'správný', 'wrong': 'nesprávný', 'simple': 'jednoduchý', 'early': 'brzy', 'late': 'pozdě', 'often': 'často', 'sometimes': 'někdy', 'usually': 'obvykle', 'soon': 'brzy', 'already': 'už', 'again': 'znovu', 'together': 'společně', 'alone': 'sám', 'almost': 'téměř', 'enough': 'dost', 'send': 'poslat', 'receive': 'obdržet', 'pay': 'platit', 'sell': 'prodat', 'draw': 'kreslit', 'paint': 'malovat', 'sing': 'zpívat', 'dance': 'tančit', 'smile': 'usmívat se', 'cry': 'plakat', 'swim': 'plavat', 'ride': 'jet', 'drive': 'řídit', 'carry': 'nést', 'bring': 'přinést', 'catch': 'chytit', 'throw': 'hodit', 'forget': 'zapomenout', 'change': 'změnit', 'move': 'přesunout', 'turn': 'otočit', 'stop': 'zastavit', 'search': 'hledat', 'explain': 'vysvětlit', 'check': 'zkontrolovat', 'count': 'počítat', 'measure': 'měřit', 'compare': 'porovnat', 'decide': 'rozhodnout', 'agree': 'souhlasit', 'thirteen': 'třináct', 'fourteen': 'čtrnáct', 'fifteen': 'patnáct', 'sixteen': 'šestnáct', 'seventeen': 'sedmnáct', 'eighteen': 'osmnáct', 'nineteen': 'devatenáct', 'twenty': 'dvacet', 'thirty': 'třicet', 'forty': 'čtyřicet', 'fifty': 'padesát', 'sixty': 'šedesát', 'seventy': 'sedmdesát', 'eighty': 'osmdesát', 'ninety': 'devadesát', 'million': 'milion'}
for _en,_cz in _EXTRA.items(): DICT.setdefault(_en,_cz)
BLUE=(0x00,0x57,0xB8,0xFF)

def scaled_twin(f,gname,scale=0.42):
    name=f"{gname}.small"
    if name in f.getGlyphOrder(): return name
    pen=TTGlyphPen(f.getGlyphSet())
    tpen=TransformPen(pen,(scale,0,0,scale,0,0))
    f.getGlyphSet()[gname].draw(tpen)
    add_glyph(f,name,pen.glyph(),int(f["hmtx"][gname][0]*scale))
    return name

def build_translate(base_path,out_path,family):
    f=load(base_path)
    upm=f["head"].unitsPerEm
    layers={}
    # translation composites over first letter, both cases
    variants={}
    for en,cz in DICT.items():
        for form in dict.fromkeys((en,en.capitalize(),en.upper())):
            first=glyph_for(f,form[0])
            name=f"{first}.tr{en}"+(".upper" if form==en.upper() and form!=en.capitalize() else "")
            comps=[(first,0,0)]
            word_w=sum(f["hmtx"][glyph_for(f,ch)][0] for ch in form)
            trans_w=sum(int(f["hmtx"][glyph_for(f,ch)][0]*0.42) for ch in cz if glyph_for(f,ch))
            x=(word_w-trans_w)//2; y=int(0.78*upm)
            for ch in cz:
                g=glyph_for(f,ch)
                if g is None: continue
                small=scaled_twin(f,g)
                comps.append((small,x,y))
                x+=int(f["hmtx"][g][0]*0.42)
            composite(f,name,comps,f["hmtx"][first][0])
            g=f["glyf"][name];g.recalcBounds(f["glyf"]);f["hmtx"][name]=(f["hmtx"][first][0],g.xMin)
            variants[form]=name
            # colour only translation layer parts: COLR layers are whole
            # glyphs, so colour via separate layer glyphs is complex; instead
            # paint composite in ink and add blue copy of small parts.
            layers[name]=[(first,0xFFFF)]+[(c[0],0) for c in comps[1:]]
            # reposition layer glyphs: COLR v0 has no offsets, so bake
            # position into per-word layer glyphs
            baked=[]
            x=(word_w-trans_w)//2
            for ch in cz:
                g=glyph_for(f,ch)
                if g is None: continue
                small=scaled_twin(f,g)
                lname=f"{small}.at{en}{x}"
                composite(f,lname,[(small,x,y)],0)
                layer=f["glyf"][lname]; layer.recalcBounds(f["glyf"])
                f["hmtx"][lname]=(0,layer.xMin)
                baked.append((lname,0))
                x+=int(f["hmtx"][g][0]*0.42)
            layers[name]=[(first,0xFFFF)]+baked
    # A single reverse contextual lookup can annotate thousands of
    # dictionary forms without creating one nested lookup per word.
    # First protect noninitial letters; then reverse rules distinguish
    # prefixes of longer tokens from exact standalone words.
    initials=sorted({glyph_for(f,form[0]) for form in variants})
    safe={g:g+".wordSafe" for g in initials}
    for g,name in safe.items():
        composite(f,name,[(g,0,0)],f["hmtx"][g][0])
    guard=sorted(set(word_guard(f))|set(safe.values()))
    fea="@guard = ["+" ".join(guard)+"];\n"
    fea+="@initial = ["+" ".join(initials)+"];\n@protected = ["+" ".join(safe[g] for g in initials)+"];\n"
    fea+="lookup Protect { sub @guard @initial' by @protected; } Protect;\n"
    fea+="lookup Annotate useExtension {\n"
    for form,name in sorted(variants.items(),key=lambda item:-len(item[0])):
        first=glyph_for(f,form[0])
        rest=" ".join(safe.get(g,g) for g in (glyph_for(f,ch) for ch in form[1:]))
        fea+=f"rsub {first}' {rest} @guard by {safe[first]};\n"
        fea+=f"rsub {first}' {rest} by {name};\n"
    fea+="} Annotate; lookup Cleanup { sub @protected by @initial; } Cleanup;\n"
    fea+="feature calt { lookup Protect; lookup Annotate; lookup Cleanup; } calt;\n"
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,[BLUE])
    rename(f,family); f.save(out_path); return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Translate")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Translate.ttf"))
    ap.add_argument("--family", default="SmartOT Translate")
    args = ap.parse_args()
    print(build_translate(args.base, args.out, args.family))
