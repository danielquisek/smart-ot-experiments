#!/usr/bin/env python3
"""SmartOT Syllable: English, Spanish and Czech syllable colouring.

Syllables alternate ink/blue, resetting to ink at each word. Text layer
untouched. One font, three languages, no language switch: the mechanisms
below are layered so each language gets the treatment it needs.

English (dictionary + rules fallback): English spelling does not mark
syllable boundaries reliably (silent e, vowel teams like ea/oa/ee/oo,
closed vs open syllables: cam-el vs ca-ble), so the font carries a
dictionary of 1923 common English words (British spellings) with
hand-marked syllables, matched whole-word by calt in lowercase and
Capitalised form. Words not in the dictionary fall through to the
general rules below, which colour many of them correctly (ba-na-na,
com-pu-ter, ta-ble) and approximate the rest.

Spanish (regular rules): Spanish syllabification is regular enough for
spelling rules: strong vowels a e o and weak i u form diphthongs
(ai ei oi au eu ou, ia ie io ua ue uo, iu ui, incl. triphthongs by
chaining), strong+strong and accented weak í/ú are hiatus (po-e-ta,
rí-o, pa-ís), onset maximisation with inseparable pairs (pr br tr dr
cr gr fr pl bl cl gl fl) and digraphs ll/ch/rr that never split
(ca-lle, co-che, pe-rro), silent u in que/gui (que-so, gui-ta-rra),
final -y as diphthong glide (rey, es-toy) but onset before a vowel
(a-yer, ma-yor). Three words where a diphthong spans silent h are
listed as exceptions (ahi-ja-do).

Czech (rules, as before): diphthongs ou/au/eu, other vowel sequences
hiatus, syllabic r/l (Petr, Brno, vlk, čtvrtek, ja-bl-ko), onset pairs
incl. tř/kř/ch/kv. Because Spanish ia/ie/io/ua/ue are diphthongs in
the shared rules, common Czech words where those sequences are hiatus
are listed as exceptions (Ma-ri-e, his-to-ri-e, rá-di-o, si-tu-a-ce),
matched like the English dictionary, along with a few
morphological-boundary words the cluster rules split late (po-hled,
praž-ský, br-něn-ský): 221 Czech exceptions in all.

How: every letter is pre-marked .o1; dictionary lookups rewrite whole
listed words to final .o/.n/.d + colour variants; then one
left-to-right calt lookup rewrites each remaining .o1 using the
previous glyph's variant as state (onset/nucleus/coda + colour) and
bounded lookahead to split consonant clusters between vowels.

Limits (approximation): dictionary words need a following space or
punctuation to match (until then, and at the very end of a text, the
rules colour them approximately), lowercase dictionary words at the
very start of a text use the rules, ALL-CAPS uses the rules, and
inflections not listed (e.g. bananas, unimportant) use the rules.
Homographs follow the English dictionary (radio = ra-di-o, not Spanish
ra-dio; piano = pi-a-no, not pia-no; taxi = tax-i, not ta-xi;
audience = au-di-ence, not Czech au-di-en-ce). Rare English
words are approximate: unknown ea/oa/ee/oo words split as two
syllables, silent-e and -ed endings may colour as extra syllables, and
spoken reductions follow dictionary division (fam-i-ly, veg-e-ta-ble).
Czech words with ia/ie/io/ua/ue hiatus that are not listed colour
Spanish-style (pia-no for Czech pi-a-no). Spanish: diphthongs across
silent h are only fixed for the three listed words, tl splits
(at-las), and foreign clusters may split wrongly. Colour resets per
word rather than alternating through the sentence.
"""
import os
import unicodedata

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import (INK, BLUE, load, cmap, glyph_for, composite,
                              set_colr, rename, fea_class)

HERE = os.path.dirname(os.path.abspath(__file__))
VOWELS = set("aeiouyáéíóúůýěäëïöüÿàèìòùâêîôûãõåæœ")
VOWELS |= {c.upper() for c in list(VOWELS)}
# diphthongs: strong+weak, weak+strong, weak+weak (Spanish; Czech
# ou/au/eu included). Accented weak í/ú never joins (hiatus); accented
# strong á/é/ó does (diá-lo-go, tam-bién).
DIPHTHONGS = ("ai ei oi au eu ou ia ie io ua ue uo iu ui üi üe "
              "ái éi ói áu éu óu iá ié ió uá ué uó").split()
# intervocalic onset pairs: obstruent + liquid, digraphs ll/ch/rr,
# English th/sh/ph/wh, Czech tř/kř/ch/kv/gv/hr/ml
PAIRS = ("br dr gr kr pr tr vr zr žr šr fr hr "
         "bl dl gl kl pl vl zl žl fl ml "
         "bř dř kř př tř vř zř ch kv gv cr cl ll rr th sh ph wh").split()
SUFFIXES = ("o1", "o2", "n1", "n2", "d1", "d2")
# Dictionary letters use .e1 instead of .o1 for onset colour 1:
# .o1 means "undecided" to the rule machine, which would recolour
# a dictionary onset it mistook for an unprocessed letter.
DICT_SUFFIXES = SUFFIXES + ("e1",)

# Dictionary entries: hyphenated syllables, space separated.
# English: common words, British spellings, dictionary division.
EN_WORDS = """
make take cake lake wake bake shake snake plate late
date gate hate rate state name game same came time
like bike ride side wide hide smile while white write
drive five nine line fine mine shine quite home come
some done none love move prove house mouse please cheese
these those whose close nose rose chose lose use cute
huge tube june rule read bread head dead team dream
cream clean speak weak break great steak heart learn earth
heard sea tea eat meat seat heat beat neat treat
cheap beach teach reach each peach coach boat coat goat
road load soap moon soon noon spoon room food good
book look cook took foot wood blood flood door floor
poor four your tour sure pure cure fire hire wire
bear wear pear hair fair pair chair stair their there
where were here more eye bye dye lie tie pie
die buy guy school fool cool pool tool wool boot
root shoot tooth smooth truth youth soup group route juice
bus-y sug-ar dur-ing eu-rope i-de-a ar-e-a ra-di-o au-di-o li-on di-et
qui-et sci-ence cli-ent pa-tient ex-pe-ri-ence au-di-ence so-ci-e-ty va-ri-e-ty anx-i-e-ty di-a-ry
cre-ate the-a-tre re-al re-al-ly re-al-ise re-al-i-ty peo-ple lit-tle bot-tle mid-dle
pad-dle rid-dle ket-tle bat-tle cat-tle set-tle bub-ble rub-ble has-sle strug-gle
ap-ple ta-ble ca-ble a-ble un-a-ble en-a-ble dis-a-ble yel-low hel-lo fol-low
fel-low pil-low wil-low shal-low hol-low bor-row sor-row to-mor-row nar-row spar-row
ar-row el-bow rain-bow sha-dow win-dow wid-ow mead-ow mil-li-on bil-li-on vil-lage
col-lege col-league col-lect cor-rect ar-rive sor-ry car-ry mar-ry hur-ry wor-ry
cher-ry ber-ry mer-ry fer-ry lor-ry mir-ror er-ror hor-ror ter-ror car-rot
par-rot bar-rel squir-rel cur-rent cur-ren-cy oc-cur-rence in-ter-rupt val-ley al-ley trol-ley
hock-ey chim-ney mon-key don-key tur-key hon-ey mon-ey jour-ney fam-i-ly an-i-mal
cap-i-tal hos-pi-tal gen-er-al sev-er-al nat-u-ral cam-er-a his-to-ry li-brar-y fa-vour-ite choc-o-late
com-fort-a-ble veg-e-ta-ble in-ter-est-ing dif-fer-ent busi-ness hol-i-day ba-na-na com-pu-ter im-por-tant un-der-stand
pho-to-graph pho-tog-ra-phy rec-ord pres-ent beau-ti-ful won-der-ful care-ful use-ful help-ful col-our-ful
neigh-bour be-hav-iour a-vail-a-ble pos-si-ble im-pos-si-ble re-spon-si-ble ter-ri-ble hor-ri-ble in-cred-i-ble suit-a-ble
val-u-a-ble rea-son-a-ble fash-ion-a-ble prob-a-ble prob-a-bly u-su-al-ly fi-nal-ly ac-tu-al-ly nat-u-ral-ly gen-er-al-ly
es-pe-cial-ly par-tic-u-lar-ly im-me-di-ate-ly for-tu-nate-ly un-for-tu-nate-ly sud-den-ly qui-et-ly care-ful-ly beau-ti-ful-ly suc-cess-ful-ly
hap-pi-ly eas-i-ly luck-i-ly health-i-ly heav-i-ly read-i-ly stead-i-ly bus-i-ly nois-i-ly an-gri-ly
hun-gri-ly nev-er riv-er sev-en e-lev-en de-vel-op en-ve-lope lev-el trav-el mod-el
cam-el lem-on mel-on cab-in rob-in drag-on wag-on par-don cot-ton but-ton
kit-ten mit-ten writ-ten hid-den sud-den wood-en gold-en gar-den bur-den kitch-en
chick-en chil-dren lis-ten of-ten sof-ten fas-ten cas-tle whis-tle wres-tle bris-tle
moth-er fath-er broth-er sis-ter daugh-ter weath-er feath-er leath-er rath-er gath-er
wheth-er fur-ther mur-der or-der bor-der cor-ner din-ner win-ner run-ner swim-mer
sum-mer win-ter num-ber mem-ber re-mem-ber de-cem-ber no-vem-ber oc-to-ber sep-tem-ber teach-er
lead-er read-er writ-er play-er sing-er danc-er work-er driv-er farm-er hunt-er
paint-er bak-er mak-er speak-er lis-ten-er vis-i-tor ac-tor doc-tor au-thor ed-i-tor
sail-or tail-or morn-ing eve-ning af-ter-noon night light right eight weight
height straight through thought though e-nough laugh caught taught bought
brought fought sought ought naugh-ty mon-day tues-day wednes-day thurs-day fri-day
sat-ur-day sun-day jan-u-ar-y feb-ru-ar-y march a-pril au-gust spring au-tumn sea-son
sun-ny rain-y cloud-y wind-y snow-y storm-y thun-der light-ning break-fast lunch
sup-per hun-gry thirst-y de-li-cious tast-y yum-my or-ange plum grape straw-ber-ry
rasp-ber-ry blue-ber-ry black-ber-ry pine-ap-ple co-co-nut man-go ki-wi po-ta-to to-ma-to on-ion
gar-lic pep-per cu-cum-ber let-tuce cab-bage broc-co-li cau-li-flow-er mush-room but-ter toast
ce-re-al por-ridge pan-cake waf-fle bis-cuit cook-ie jam jel-ly sand-wich piz-za
pas-ta noo-dle rice sal-ad sau-sage ba-con beef pork lamb fish
shrimp crab lob-ster dog cat bird horse cow pig sheep
duck goose rab-bit wolf fox deer e-le-phant gi-raffe kan-ga-roo pen-guin
dol-phin whale shark oc-to-pus but-ter-fly bee ant spi-der snail frog
tur-tle liz-ard croc-o-dile di-no-saur u-ni-corn mer-maid fair-y wiz-ard witch ghost
mon-ster ro-bot pi-rate prin-cess prince queen king tow-er bridge cit-y
town coun-try moun-tain o-cean is-land for-est des-ert jun-gle flow-er tree
leaf grass tu-lip dai-sy sun-flow-er seed plant face ear mouth
tongue neck shoul-der arm hand fin-ger thumb leg toe knee
stom-ach chest back brain bone skin bod-y per-son man wo-man
wo-men child ba-by friend grand-moth-er grand-fath-er grand-ma grand-pa cous-in aunt
un-cle niece neph-ew hus-band wife stran-ger stu-dent nurse fish-er class-room
les-son home-work ques-tion an-swer lan-guage eng-lish syl-la-ble sen-tence let-ter pic-ture
sto-ry page word al-pha-bet dic-tion-ar-y mu-se-um cin-e-ma sta-tion air-port ho-tel
res-tau-rant shop mar-ket bak-er-y phar-ma-cy post of-fice bank park play-ground
swim-ming hap-py sad an-gry tired scared brave kind friend-ly fun-ny
sil-ly se-ri-ous nois-y loud soft hard rough sharp bright dark
heav-y strong fast slow quick eas-y dif-fi-cult sim-ple oth-er an-oth-er
first sec-ond third last next ear-ly young old new big
small large ti-ny e-nor-mous pret-ty ug-ly love-ly spe-cial na-tion-al in-ter-na-tion-al
ed-u-ca-tion in-for-ma-tion nec-es-sar-y prob-lem na-ture fu-ture cul-ture ad-ven-ture crea-ture fea-ture
friends yes-ter-day to-day to-night week-end birth-day par-ty sur-prise bal-loon can-dle
play play-ing played walk walk-ing walked talk talk-ing talked work
work-ing worked look-ing looked cook-ing cooked wait wait-ing wait-ed want
want-ed need need-ed help help-ing helped ask ask-ing asked an-swer-ing
an-swered lis-ten-ing lis-tened watch watch-ing watched wash wash-ing washed brush
brush-ing brushed jump jump-ing jumped climb climb-ing climbed swim swam
run run-ning ran sing sing-ing sang dance danc-ing danced read-ing
writ-ing wrote draw draw-ing drew paint paint-ing paint-ed song mu-sic
gui-tar pi-a-no vi-o-lin trum-pet drum flute go go-ing went com-ing
see see-ing saw mak-ing made tak-ing give giv-ing gave find
find-ing found think think-ing buy-ing bring bring-ing teach-ing catch catch-ing
eat-ing ate drink drink-ing drank sleep sleep-ing slept wak-ing woke
speak-ing spoke tell tell-ing told say say-ing said hear hear-ing
feel feel-ing felt keep keep-ing kept leave leav-ing left mean
mean-ing meant meet meet-ing met be-gin be-gin-ning be-gan be-come be-com-ing
be-came grow grow-ing grew know know-ing knew throw throw-ing threw
fly fly-ing flew driv-ing drove rid-ing rode choose choos-ing for-get
for-get-ting for-got un-der-stood stand stood sit sit-ting sat win win-ning
won los-ing lost pay pay-ing paid send send-ing sent build
build-ing built spend spend-ing spent cut cut-ting put put-ting set
set-ting hit hit-ting shut shut-ting let let-ting o-pen o-pen-ing o-pened
clos-ing closed start start-ing start-ed stop stop-ping stopped fin-ish fin-ish-ing
fin-ished ar-riv-ing ar-rived trav-el-ling trav-elled vis-it vis-it-ing vis-it-ed stay stay-ing
stayed live liv-ing lived dy-ing died lov-ing loved lik-ing liked
hat-ing hat-ed hope hop-ing hoped wish wish-ing wished try try-ing
tried cry cry-ing cried laugh-ing laughed smil-ing smiled shout shout-ing
shout-ed whis-per whis-per-ing whis-pered col-our col-ours col-oured fa-vour-ites neigh-bours or-gan-ise
or-gan-ised re-al-ised rec-og-nise rec-og-nised prac-tise prac-tice li-cence de-fence of-fence cen-tre
me-tre li-tre fi-bre pro-gramme cat-a-logue di-a-logue trav-el-ler can-celled la-belled mod-elled
fu-elled fu-el jew-el-ler-y py-ja-mas mum mum-my dad-dy sci-en-tist ex-per-i-ment e-lec-tric
e-lec-tric-i-ty mag-net grav-i-ty en-er-gy plan-et star sun sky cloud rain
snow wind storm cliff cave coast har-bour light-house tun-nel pal-ace
cot-tage tent car-a-van bi-cy-cle mo-tor-bike aer-o-plane hel-i-cop-ter train tram bus
trac-tor am-bu-lance en-gine po-lice of-fi-cer fire-fight-er par-a-med-ic health health-y un-health-y
med-i-cine tooth-ache head-ache stom-ach-ache ear-ache back-ache cough cold fe-ver tem-per-a-ture
plas-ter band-age vi-ta-min ex-er-cise mus-cle skel-e-ton lung liv-er kid-ney nail
egg sweet can-dy lol-li-pop ice cus-tard pud-ding tart muf-fin brown-ie
dough-nut crois-sant ba-guette burg-er spa-ghet-ti ma-ca-ro-ni la-sagne ri-sot-to pa-el-la su-shi
cur-ry stew cas-se-role roast grill fry boil steam hip-po-pot-a-mus rhi-noc-er-os
al-li-ga-tor jel-ly-fish star-fish sea-horse os-trich pea-cock fla-min-go hedge-hog ham-ster guin-ea
tor-toise cha-me-le-on cat-er-pil-lar drag-on-fly la-dy-bird grass-hop-per crick-et scor-pi-on cen-ti-pede mil-li-pede
earth-worm slug bee-tle moth wasp hor-net fore-cast de-gree cel-si-us fahr-en-heit
mi-nus plus e-quals ad-di-tion sub-trac-tion mul-ti-pli-ca-tion di-vi-sion frac-tion dec-i-mal per-cent-age
tri-an-gle square rec-tan-gle cir-cle o-val di-a-mond pen-ta-gon hex-a-gon oc-ta-gon par-al-lel
per-pen-dic-u-lar an-gle edge sur-face vol-ume length width depth meas-ure rul-er
cen-ti-me-tre mil-li-me-tre ki-lo-me-tre gram ki-lo-gram min-ute hour cal-en-dar sched-ule time-ta-ble
may ju-ly mid-night mid-day christ-mas east-er hal-low-een bon-fire fire-works val-en-tine
day key-board screen print-er lap-top tab-let tel-e-phone mo-bile tel-e-vi-sion xy-lo-phone
har-mon-i-ca clar-i-net sax-o-phone cel-lo ban-jo u-ku-le-le en-cy-clo-pae-di-a at-las globe map
com-pass tel-e-scope mi-cro-scope bin-oc-u-lars mag-ni-fy-ing glass ther-mom-e-ter ba-rom-e-ter treas-ure vol-ca-no
earth-quake tsu-na-mi hur-ri-cane tor-na-do av-a-lanche bliz-zard drought wild-fire au-ro-ra e-clipse
me-te-or com-et as-ter-oid gal-ax-y u-ni-verse as-tro-naut rock-et sat-el-lite space-ship a-li-en
fos-sil ex-hi-bi-tion gal-ler-y con-cert fes-ti-val car-ni-val pa-rade cir-cus mag-ic ma-gi-cian
phoe-nix grif-fin cen-taur min-o-taur lab-y-rinth my-thol-o-gy leg-end folk-lore fair-y-tale sto-ry-book
chap-ter par-a-graph vow-el con-so-nant punc-tu-a-tion com-ma full mark ex-cla-ma-tion a-pos-tro-phe
quo-ta-tion brack-et are have does goes be-ing seen gone tries
used us-ing do-ing stud-y-ing car-ry-ing en-joy-ing fol-low-ing un-der-stand-ing con-sid-er-ing de-vel-op-ing
ap-pear-ing cov-er-ing pro-duc-ing de-cid-ing re-ceiv-ing a-gree-ing al-low-ing con-tin-u-ing re-quir-ing year
life place case week com-pa-ny sys-tem gov-ern-ment stud-y is-sue ser-vice
pow-er par-ent oth-ers re-sult change rea-son re-search mo-ment force pub-lic
be-cause be-fore be-tween with-out with-in how-ev-er there-fore in-stead oth-er-wise mean-while
af-ter-wards to-geth-er al-read-y some-times cer-tain-ly def-i-nite-ly re-cent-ly cur-rent-ly pre-vi-ous-ly o-rig-i-nal-ly
ba-si-cal-ly lit-er-al-ly se-ri-ous-ly ob-vi-ous-ly clear-ly quick-ly po-lite-ly rude-ly brave-ly lone-ly
live-ly week-ly year-ly one two three twelve thir-teen four-teen fif-teen
six-teen sev-en-teen eight-een nine-teen twen-ty thir-ty for-ty fif-ty six-ty sev-en-ty
eight-y nine-ty hun-dred thou-sand sev-enth ninth e-lev-enth twen-ti-eth thir-ti-eth green
pur-ple sil-ver bronze plas-tic met-al pa-per card-board crys-tal mar-ble gran-ite
con-crete stone smoke noise voice si-lence a-part-ment street pave-ment cross-ing
ca-fe church mosque tem-ple syn-a-gogue ca-the-dral mon-as-ter-y pris-on par-lia-ment u-ni-ver-si-ty
nurs-er-y kin-der-gar-ten sta-di-um yacht ca-noe kay-ak sub-ma-rine tax-i un-der-ground rail-way
mo-tor-way traf-fic lug-gage suit-case back-pack tick-et pass-port vi-sa sou-ve-nir post-card
par-cel pack-age an-kle heel cheek fore-head eye-brow eye-lash throat thigh
meal rec-i-pe in-gre-di-ent fla-vour taste smell emp-ty stale ripe baked
fried boiled roast-ed grilled steamed fro-zen melt-ed chopped sliced grat-ed
peeled mashed scram-bled toast-ed but-tered salt-ed sug-ared spiced sea-soned fla-voured
field will well call fall ball wall tall sell spell
still fill pull dull bell fell shell swell dwell skill
hill ill mill pill till doll roll toll bull null
skull has had was been sold broke shook stole wore
hid led lay lit rang sank shot slid spun stuck
swung tore withdrew bro-ken cho-sen driv-en eat-en fall-en for-got-ten giv-en
grown known rid-den rise ris-en shak-en sung spok-en steal stol-en
swum tak-en thrown worn drawn flown ring rung sink sunk
spin stick swing tear torn with-draw with-drawn ref-er-ence con-fer-ence dif-fer-ence
pref-er-ence in-flu-ence se-quence con-se-quence pa-tience con-science o-be-di-ence vio-lence ab-sence pres-ence
es-sence pre-tence in-no-cence con-ven-i-ence in-con-ven-i-ence ad-vice de-vice no-tice jus-tice dis-tance
in-stance sub-stance im-por-tance re-sis-tance as-sis-tance ex-is-tence per-sis-tence in-sis-tence con-sis-tence sit-u-a-tion
def-i-ni-tion rec-og-ni-tion or-gan-i-sa-tion pop-u-la-tion hap-pi-ness sad-ness kind-ness dark-ness bright-ness weak-ness
sick-ness ill-ness a-ware-ness lone-li-ness friend-li-ness clean-li-ness emp-ti-ness heav-i-ness read-i-ness ug-li-ness
love-li-ness live-li-ness de-vel-op-ment de-part-ment a-gree-ment state-ment move-ment doc-u-ment in-stru-ment en-vi-ron-ment
ar-gu-ment judge-ment ar-range-ment man-age-ment e-quip-ment treat-ment pun-ish-ment es-tab-lish-ment en-ter-tain-ment ad-ver-tise-ment
an-nounce-ment im-prove-ment a-chieve-ment re-quire-ment en-joy-ment em-ploy-ment un-em-ploy-ment re-tire-ment ex-cite-ment ac-tiv-i-ty
au-thor-i-ty ma-jor-i-ty mi-nor-i-ty pri-or-i-ty cu-ri-os-i-ty ve-loc-i-ty ca-pac-i-ty a-bil-i-ty pos-si-bil-i-ty prob-a-bil-i-ty
re-spon-si-bil-i-ty a-vail-a-bil-i-ty flex-i-bil-i-ty vis-i-bil-i-ty cre-a-tiv-i-ty sen-si-tiv-i-ty gen-er-os-i-ty di-ver-si-ty ad-ver-si-ty in-ten-si-ty
den-si-ty im-men-si-ty cu-ri-ous fu-ri-ous var-i-ous ob-vi-ous pre-vi-ous spa-cious con-scious anx-ious
vic-to-ri-ous mys-te-ri-ous glo-ri-ous no-to-ri-ous har-mo-ni-ous cour-te-ous right-eous hid-e-ous gor-geous fa-mous
ner-vous dan-ger-ous poi-son-ous gen-er-ous nu-mer-ous hu-mour-ous glam-our-ous vig-our-ous sus-pi-cious am-bi-tious
nu-tri-tious con-ta-gious cour-a-geous out-ra-geous ad-van-ta-geous so-cial of-fi-cial com-mer-cial fi-nan-cial es-sen-tial
po-ten-tial in-i-tial par-tial sub-stan-tial in-flu-en-tial con-fi-den-tial res-i-den-tial ma-te-ri-al in-dus-tri-al im-pe-ri-al
ed-i-to-ri-al mem-o-ri-al his-to-ri-an li-brar-i-an veg-e-tar-i-an pe-des-tri-an hu-man-i-tar-i-an hope-ful thank-ful grate-ful
faith-ful law-ful aw-ful dread-ful fear-ful cheer-ful play-ful joy-ful peace-ful pow-er-ful
suc-cess-ful stress-ful harm-ful pain-ful use-less hope-less help-less care-less fear-less end-less
count-less price-less home-less wire-less re-gard-less nev-er-the-less art-ist pi-an-ist gui-tar-ist vi-o-lin-ist
cell-ist flut-ist drum-mer ac-tress wait-ress god-dess li-on-ess ti-gress em-press duch-ess
for-tress mat-tress hun-tress cig-a-rette cas-sette brun-ette kitch-en-ette ga-zette cour-gette vin-ai-grette
sil-hou-ette mar-i-on-ette stat-u-ette suf-fra-gette rou-lette pi-rou-ette et-i-quette ome-lette toil-ette pal-ette
chi-nese jap-a-nese por-tu-guese vi-et-nam-ese e-gyp-ti-an eth-i-o-pi-an mo-roc-can al-ge-ri-an tu-ni-si-an li-by-an
su-da-nese ni-ge-ri-an an-go-lan zam-bi-an na-mib-i-an mad-a-gas-can mau-ri-ti-an scot-tish welsh i-rish
french ger-man span-ish i-tal-i-an greek turk-ish rus-sian u-krain-i-an po-lish czech
slo-vak hun-gar-i-an ro-ma-ni-an bul-gar-i-an ser-bi-an cro-a-ti-an bos-ni-an al-ba-ni-an mac-e-do-ni-an slo-ve-ni-an
es-to-ni-an lat-vi-an lith-u-a-ni-an fin-nish swed-ish nor-we-gi-an dan-ish ice-land-ic basque cat-a-lan
si-cil-i-an sar-din-i-an cor-si-can mal-tese cy-pri-ot ko-re-an thai bur-mese cam-bo-di-an la-o-ti-an
ma-lay-si-an sin-ga-por-e-an in-do-ne-si-an fil-i-pi-no mon-go-li-an ti-bet-an nep-a-lese bhu-ta-nese bang-la-desh-i sri-lank-an
in-di-an pak-i-stan-i af-ghan i-ra-ni-an i-ra-qi syr-i-an leb-a-nese jor-da-ni-an is-rae-li pal-es-tin-i-an
sau-di yem-en-i o-man-i qa-tar-i ku-wait-i uz-bek ka-zakh ar-me-ni-an geor-gi-an a-mer-i-can
ca-na-di-an mex-i-can gua-te-ma-lan hon-du-ran nic-a-ra-guan cos-ta-ri-can pan-a-ma-ni-an cu-ban ja-mai-can hai-ti-an
do-min-i-can ba-ha-mi-an bar-ba-di-an guy-a-nese ve-ne-zu-e-lan co-lom-bi-an e-cua-do-ri-an pe-ru-vi-an bo-liv-i-an par-a-guay-an
u-ru-guay-an ar-gen-tin-e-an chil-e-an bra-zil-i-an aus-tral-i-an new-zea-land-er pa-pu-an fi-ji-an ton-gan sa-mo-an
rhy-thm rhyme ham-let
"""
# Czech exceptions: ia/ie/io/ua/ue/ui/iu hiatus the Spanish diphthong
# rules would merge, plus le-ti-ště.
CZ_WORDS = """
ma-ri-e his-to-ri-e e-ner-gi-e i-tá-li-e fran-ci-e an-gli-e rá-di-o
stu-di-o bi-o-lo-gi-e ge-o-gra-fi-e fi-lo-zo-fi-e po-e-zi-e te-o-ri-e
ka-te-go-ri-e ma-te-ri-ál spe-ci-ál-ní so-ci-ál-ní ak-tu-ál-ní
in-di-vi-du-ál-ní vir-tu-ál-ní ma-nu-ál-ní vi-zu-ál-ní sex-u-ál-ní
in-te-lek-tu-ál-ní ri-tu-ál ma-nu-ál si-tu-a-ce e-va-lu-a-ce punk-tu-a-ce
fluk-tu-a-ce fi-a-lo-vá fi-a-lo-vý fi-al-ka fi-a-la di-a-lekt di-a-log
di-a-mant di-a-po-zi-tiv di-a-be-tes di-a-gnó-za di-a-gram di-e-ta di-et-ní
hy-gi-e-na hy-gi-e-nic-ký kli-ent kli-en-ci kli-ent-ka pa-ci-ent pa-ci-en-ti
o-ri-en-ta-ce o-ri-en-tač-ní o-ri-en-to-va-ný ko-e-fi-ci-ent po-li-ci-e
fan-ta-zi-e ga-le-ri-e piz-ze-ri-e dro-ge-ri-e par-fu-me-ri-e psy-cho-lo-gi-e
tech-no-lo-gi-e bi-o-che-mi-e ge-o-me-tri-e sy-me-tri-e a-sy-me-tri-e
kar-di-o-lo-gi-e ra-di-o-lo-gi-e so-ci-o-lo-gi-e mi-li-on mi-li-ar-da
bi-li-on tri-li-on pi-o-nýr vi-o-lon-če-lo vi-o-la gym-ná-zi-um stu-di-um
sti-pen-di-um ak-vá-ri-um te-rá-ri-um pla-ne-tá-ri-um sym-po-zi-um ko-le-gi-um
á-ri-e le-ti-ště spe-ci-ál se-ri-ál po-ten-ci-ál
po-hled pře-hled vý-hled ná-hled do-hled o-hled vz-hled
praž-ský praž-ská praž-ské praž-ští br-něn-ský br-něn-ská br-něn-ské
br-něn-ští os-trav-ský os-trav-ská os-trav-ské os-trav-ští pl-zeň-ský
pl-zeň-ská pl-zeň-ské pl-zeň-ští li-be-rec-ký li-be-rec-ká li-be-rec-ké
li-be-rec-ští ús-tec-ký ús-tec-ká ús-tec-ké ús-tec-ští bu-dě-jo-vic-ký
bu-dě-jo-vic-ká bu-dě-jo-vic-ké kar-lo-var-ský kar-lo-var-ská
kar-lo-var-ské par-du-bic-ký par-du-bic-ká par-du-bic-ké zlín-ský zlín-ská
zlín-ské ji-hlav-ský ji-hlav-ská ji-hlav-ské o-pav-ský o-pav-ská o-pav-ské
kar-vin-ský kar-vin-ská kar-vin-ské dě-čín-ský dě-čín-ská dě-čín-ské
tep-lic-ký tep-lic-ká tep-lic-ké cho-mu-tov-ský cho-mu-tov-ská
cho-mu-tov-ské pře-rov-ský pře-rov-ská pře-rov-ské pros-tě-jov-ský
pros-tě-jov-ská pros-tě-jov-ské tře-bíč-ský tře-bíč-ská tře-bíč-ské
ha-ví-řov-ský ha-ví-řov-ská ha-ví-řov-ské kla-den-ský kla-den-ská
kla-den-ské mos-tec-ký mos-tec-ká mos-tec-ké
slo-ven-ský slo-ven-ská slo-ven-ské slo-ven-ští mo-rav-ský mo-rav-ská
mo-rav-ské mo-rav-ští slez-ský slez-ská slez-ské ha-nác-ký ha-nác-ká
ha-nác-ké va-laš-ský va-laš-ská va-laš-ské slo-vác-ký slo-vác-ká slo-vác-ké
chod-ský chod-ská chod-ské kr-ko-noš-ský kr-ko-noš-ská kr-ko-noš-ské
šu-mav-ský šu-mav-ská šu-mav-ské bes-kyd-ský bes-kyd-ská bes-kyd-ské
je-se-nic-ký je-se-nic-ká je-se-nic-ké or-lic-ký or-lic-ká or-lic-ké
po-lab-ský po-lab-ská po-lab-ské po-sá-zav-ský po-sá-zav-ská po-sá-zav-ské
vl-tav-ský vl-tav-ská vl-tav-ské lab-ský lab-ská lab-ské o-her-ský
o-her-ská o-her-ské
"""
# Spanish exceptions: diphthong spanning silent h.
ES_WORDS = """
ahi-ja-do ahu-mar de-sahu-cio
"""


def _parse(tokens):
    return {t.replace("-", ""): t.split("-") for t in tokens.split()}


DICTIONARY = {}
for _tokens in (EN_WORDS, CZ_WORDS, ES_WORDS):
    for _word, _syllables in _parse(_tokens).items():
        assert _word not in DICTIONARY, f"duplicate dictionary word {_word}"
        DICTIONARY[_word] = _syllables


def _variant(word, syllables):
    """Per-letter .o/.n/.d + colour suffix for a dictionary word form."""
    out = []
    pos = 0
    for i, syllable in enumerate(syllables):
        colour = 1 + i % 2
        seen_vowel = False
        for ch in syllable:
            if ch.lower() in VOWELS:
                seen_vowel = True
                phase = "n"
            elif seen_vowel:
                phase = "d"
            else:
                phase = "o"
            suf = f"{phase}{colour}"
            out.append("e1" if suf == "o1" else suf)
            pos += 1
    assert pos == len(word)
    return out


def build_syllable(base_path, out_path, family):
    f = load(base_path)
    cm = cmap(f)
    letters = [(chr(cp), g) for cp, g in sorted(cm.items())
               if cp < 0x180 and unicodedata.category(chr(cp)).startswith("L")]
    glyphs = [g for _, g in letters]
    vowels = [g for ch, g in letters if ch in VOWELS]
    consonants = [g for ch, g in letters if ch not in VOWELS]
    rl = [glyph_for(f, c) for c in "rlRL"]

    layers = {}
    for g in glyphs:
        adv = f["hmtx"][g][0]
        for suf in DICT_SUFFIXES:
            composite(f, f"{g}.{suf}", [(g, 0, 0)], adv)
            # COLR v0 layer glyphs draw at the origin; the layer is the
            # base glyph itself, already at its final position.
            layers[f"{g}.{suf}"] = [(g, 0 if suf.endswith("1") else 1)]

    fea = fea_class("V0", [f"{g}.o1" for g in vowels])
    fea += fea_class("C0", [f"{g}.o1" for g in consonants])
    fea += fea_class("RL0", [f"{g}.o1" for g in rl])
    for suf in SUFFIXES:
        fea += fea_class(suf.upper(), [f"{g}.{suf}" for g in glyphs])
    fea += fea_class("ND1", [f"{g}.n1" for g in glyphs]
                     + [f"{g}.d1" for g in glyphs])
    fea += fea_class("ND2", [f"{g}.n2" for g in glyphs]
                     + [f"{g}.d2" for g in glyphs])
    boundary = [glyph_for(f, c) for c in
                " \u00a0.,!?:;)]}>\"'‘’“”„‚«»([{<¿¡-–—/0123456789"]
    boundary = [g for g in boundary if g]
    fea += fea_class("nonL", boundary)
    fea += fea_class("bnd", boundary)
    fea += fea_class("open", boundary)

    # simple substitution lookups: pre-mark .o1, then .o1 -> state variant
    fea += "lookup markO1 {\n" + "".join(
        f"  sub {g} by {g}.o1;\n" for g in glyphs) + "} markO1;\n"
    for suf in DICT_SUFFIXES:
        name = "to" + suf.upper()
        fea += f"lookup {name} {{\n" + "".join(
            f"  sub {g}.o1 by {g}.{suf};\n" for g in glyphs) + f"}} {name};\n"

    # Dictionary lookups, chunked so no lookup overflows GSUB offsets.
    # Lowercase needs a preceding boundary (so "unimportant" does not
    # match "important"); Capitalised may start a sentence. Both need
    # a following boundary, so a listed word inside a longer word
    # never matches.
    forms = []
    for word, syllables in sorted(DICTIONARY.items()):
        for form in (word, word.capitalize()):
            variants = _variant(form, syllables)
            seq = []
            for ch, suf in zip(form, variants):
                g = glyph_for(f, ch)
                assert g, f"no glyph for {ch!r} in {word}"
                seq.append(f"{g}.o1' lookup to{suf.upper()}")
            pre = "@open " if form == word else ""
            forms.append(f"  sub {pre}{' '.join(seq)} @bnd;\n")
    dict_lookups = []
    for i in range(0, len(forms), 100):
        name = f"dict{i // 100}"
        dict_lookups.append(name)
        fea += f"lookup {name} {{\n" + "".join(forms[i:i + 100]) + f"}} {name};\n"

    rules = []
    # silent u after q/g before a vowel stays in the onset (que-so,
    # gui-ta-rra, guan-te, a-gua); must precede the onset+vowel rule
    for k in (1, 2):
        for qg in "qQgG":
            for u in "uU":
                rules.append(
                    f"  sub {glyph_for(f, qg)}.o{k} "
                    f"{glyph_for(f, u)}.o1' lookup toO{k} @V0;\n")
    for k in (1, 2):
        # previous glyph is an onset: vowel = its nucleus, consonants
        # keep building the onset, syllabic r/l = nucleus
        rules.append(f"  sub @O{k} @V0' lookup toN{k};\n")
        rules.append(f"  sub @O{k} @RL0' lookup toO{k} @V0;\n")
        rules.append(f"  sub @O{k} @RL0' lookup toN{k};\n")
        rules.append(f"  sub @O{k} @C0' lookup toO{k};\n")
    for k, flip in ((1, 2), (2, 1)):
        # y after a nucleus/coda: onset before a vowel (a-yer), else
        # diphthong glide in the same syllable (rey, boy, day)
        for y in "yY":
            rules.append(
                f"  sub @ND{k} {glyph_for(f, y)}.o1' lookup toO{flip} @V0;\n")
        for y in "yY":
            rules.append(
                f"  sub @N{k} {glyph_for(f, y)}.o1' lookup toD{k};\n")
        # diphthongs: second vowel stays in the same nucleus
        for pair in DIPHTHONGS:
            for c1 in (pair[0], pair[0].upper()):
                for c2 in (pair[1], pair[1].upper()):
                    g1, g2 = glyph_for(f, c1), glyph_for(f, c2)
                    if g1 and g2:
                        rules.append(
                            f"  sub {g1}.n{k} {g2}.o1' lookup toN{k};\n")
        # other vowel after a nucleus/coda: hiatus, next syllable
        rules.append(f"  sub @N{k} @V0' lookup toN{flip};\n")
        rules.append(f"  sub @D{k} @V0' lookup toN{flip};\n")
    for k, flip in ((1, 2), (2, 1)):
        # consonant after nucleus/coda: coda or next onset?
        for pair in PAIRS:  # onset pair before a vowel: both onset
            for c1 in (pair[0], pair[0].upper()):
                for c2 in (pair[1], pair[1].upper()):
                    g1, g2 = glyph_for(f, c1), glyph_for(f, c2)
                    if g1 and g2:
                        rules.append(
                            f"  sub @ND{k} {g1}.o1' lookup toO{flip} "
                            f"{g2}.o1 @V0;\n")
        # single consonant before a vowel: onset
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @V0;\n")
        # single consonant before a syllabic r/l nucleus: onset
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @RL0 @C0;\n")
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @RL0 @nonL;\n")
        # cluster of 2 before a vowel (not an onset pair): first is coda
        rules.append(f"  sub @ND{k} @C0' lookup toD{k} @C0 @V0;\n")
        # 3+ consonants ahead: coda (re-evaluate the rest next step)
        rules.append(f"  sub @ND{k} @C0' lookup toD{k} @C0 @C0;\n")
        # consonant before syllabic r/l at end of string: onset
        rules.append(f"  sub @ND{k} @C0' lookup toO{flip} @RL0;\n")
        # word-final cluster: coda
        rules.append(f"  sub @ND{k} @C0' lookup toD{k};\n")
    # fallbacks: word start (or after space/punctuation/digit)
    for y in "yY":  # initial y before a vowel is an onset (yo, yes)
        rules.append(f"  sub {glyph_for(f, y)}.o1' lookup toO1 @V0;\n")
    rules.append("  sub @RL0' lookup toN1 @C0;\n")   # initial syllabic r/l
    rules.append("  sub @V0' lookup toN1;\n")          # initial vowel
    # initial consonant stays .o1 (onset, colour 1)

    fea += "lookup syllable {\n" + "".join(rules) + "} syllable;\n"
    fea += ("feature calt {\n"
            "  lookup markO1;\n"
            + "".join(f"  lookup {name};\n" for name in dict_lookups)
            + "  lookup syllable;\n"
            "} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [INK, BLUE])
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "Banana, computer, beautiful day.",
    "The little syllable colours itself.",
    "Gracias, mañana, familia feliz.",
    "El perro corre en la calle.",
    "Babička peče buchty, Petr běží.",
    "Louka, Brno, vlk a čtvrtek.",
]

SAMPLE = ("Banana, syllable,\nBeautiful day.\nMañana, gracias,\n"
          "familia feliz.\nBabička, Petr\nběží do parku.")


def _shaper(font_path):
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    order = TTFont(font_path).getGlyphOrder()
    face = hb.Face(open(font_path, "rb").read())
    font = hb.Font(face)

    def shape_colours(text):
        """Colour (1/2/-) per shaped glyph, from variant suffixes."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        out = []
        for info in buf.glyph_infos:
            name = order[info.codepoint]
            suf = name.rsplit(".", 1)[-1] if "." in name else ""
            out.append(suf[-1] if suf and suf[-1] in "12" else "-")
        return "".join(out)

    return shape_colours


def check(font_path):
    """Shape every dictionary entry (lowercase and Capitalised) in
    context and verify the syllable colour boundaries."""
    shape_colours = _shaper(font_path)
    failures = []
    for word, syllables in sorted(DICTIONARY.items()):
        expected = "".join(str(1 + i % 2) * len(s)
                           for i, s in enumerate(syllables))
        for text, span in ((f"x {word} y", (2, 2 + len(word))),
                           (f"{word.capitalize()} y", (0, len(word)))):
            got = shape_colours(text)[span[0]:span[1]]
            if got != expected:
                failures.append((text, expected, got))
    total = 2 * len(DICTIONARY)
    print(f"dictionary check: {total - len(failures)}/{total} forms ok")
    for text, expected, got in failures[:20]:
        print(f"  FAIL {text!r} want {expected} got {got}")
    return not failures


def _glyph_polys(f, name):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    pen = DecomposingRecordingPen(f.getGlyphSet())
    f.getGlyphSet()[name].draw(pen)
    polys, cur, start, pos = [], None, None, None

    def quad(p0, p1, p2, n=10):
        return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
                for t in [i / n for i in range(1, n + 1)]]

    def cubic(p0, p1, p2, p3, n=12):
        return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] +
                 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
                 (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] +
                 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1])
                for t in [i / n for i in range(1, n + 1)]]

    for op, args in pen.value:
        if op == "moveTo":
            cur, start, pos = [args[0]], args[0], args[0]
        elif op == "lineTo":
            cur.append(args[0]); pos = args[0]
        elif op == "qCurveTo":
            pts = list(args)
            if pts[-1] is None:
                pts[-1] = start
            for i in range(len(pts) - 1):
                end = pts[i + 1] if i + 2 == len(pts) else (
                    (pts[i][0] + pts[i + 1][0]) / 2,
                    (pts[i][1] + pts[i + 1][1]) / 2)
                cur += quad(pos, pts[i], end)
                pos = end
        elif op == "curveTo":
            cur += cubic(pos, *args); pos = args[-1]
        elif op == "closePath":
            if cur:
                polys.append(cur)
            cur = None
    return polys


def make_proof(font_path, proof_path):
    """Shape with HarfBuzz; rasterise COLR layers from outlines
    (PIL alone renders COLR fonts monochrome)."""
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    f = TTFont(font_path)
    order = f.getGlyphOrder()
    colr = {g: [(layer.name, layer.colorID) for layer in layers]
            for g, layers in f["COLR"].ColorLayers.items()}
    pal = f["CPAL"].palettes[0]
    face = hb.Face(open(font_path, "rb").read())
    hb_font = hb.Font(face)
    img = Image.new("RGB", (1280, 150 + len(LINES) * 112), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 30), "SmartOT Syllable — English, Spanish and Czech "
              "syllables alternate ink/blue", font=title,
              fill=(110, 110, 110))
    size, scale, ss = 44, 44 / 1000, 3
    baselines = [150 + i * 112 for i in range(len(LINES))]
    for line, baseline in zip(LINES, baselines):
        buf = hb.Buffer(); buf.add_str(line); buf.guess_segment_properties()
        hb.shape(hb_font, buf)
        x = 48.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = order[info.codepoint]
            layers = colr.get(name, [(name, None)])
            for layer_glyph, pal_idx in layers:
                colour = ((27, 27, 47) if pal_idx is None or pal_idx == 0xFFFF
                          else (pal[pal_idx].red, pal[pal_idx].green,
                                pal[pal_idx].blue))
                polys = _glyph_polys(f, layer_glyph)
                if not polys:
                    continue
                xs = [p[0] for poly in polys for p in poly]
                ys = [p[1] for poly in polys for p in poly]
                w = max(1, int((max(xs) - min(xs)) * scale * ss) + 2)
                h = max(1, int((max(ys) - min(ys)) * scale * ss) + 2)
                mask = Image.new("L", (w, h), 0)
                for poly in polys:
                    m = Image.new("L", (w, h), 0)
                    ImageDraw.Draw(m).polygon(
                        [((px - min(xs)) * scale * ss,
                          (max(ys) - py) * scale * ss) for px, py in poly],
                        fill=255)
                    mask = ImageChops.difference(mask, m)
                mask = mask.resize((max(1, w // ss), max(1, h // ss)),
                                   Image.LANCZOS)
                layer_img = Image.new("RGB", mask.size, colour)
                img.paste(layer_img,
                          (int(x + (pos.x_offset + min(xs)) * scale),
                           int(baseline - (pos.y_offset + max(ys)) * scale)),
                          mask)
            x += pos.x_advance * scale
    img.save(proof_path)
    return proof_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Syllable")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Syllable.ttf"))
    ap.add_argument("--family", default="SmartOT Syllable")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    ap.add_argument("--check", action="store_true",
                    help="shape every dictionary entry and verify colours")
    args = ap.parse_args()
    print(build_syllable(args.base, args.out, args.family))
    if args.proof:
        print(make_proof(args.out, _os.path.join(_here, "proof.png")))
    if args.check:
        raise SystemExit(0 if check(args.out) else 1)
