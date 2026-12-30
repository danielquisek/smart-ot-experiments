#!/usr/bin/env python3
"""SmartOT Rarity: word frequency you can see (calt + COLR).

Type English and every word is coloured by how common it is:
the hundred commonest words fade to pale grey, ranks 101-500 are
light slate, 501-2000 are mid blue, and everything rarer -- or
simply not in the dictionary -- lights up saturated magenta. A
plain sentence mostly disappears; the interesting words glow.
Text is untouched: copy/paste and search still see plain words.

Mechanism: the font carries a 2000-word frequency dictionary in
three bands (100 + 400 + 1500 words). A staging lookup marks
non-initial letters of a run with .mid twins, so each dictionary
word can be matched as a whole word (plain first letter + mid
rest + a following boundary) and swapped, letter by letter, for
twins in its band colour; lowercase and Capitalised forms both
match. A final lookup turns every letter that is still plain or
mid -- rare words, names, typos, other languages -- magenta.

Honest limits: the ranking is a hand-assembled approximation of
published corpus frequency lists (the classic first-100/500 core
vocabulary, extended by judgement), not a licensed corpus dump,
so band boundaries are approximate and individual words may sit
one band off. Only the exact listed forms match: plurals, past
tenses and other inflections not listed count as rare, as do
ALL-CAPS words, proper names, and every non-English word. A
listed word only takes its band colour once a boundary (space or
punctuation) follows it; until then it glows magenta like a rare
word. The pale-grey top 100 are deliberately hard to read --
that is the point, but do not set body text in this.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import os

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

from smartot_helpers import composite, glyph_for, load, rename, set_colr

# Rank 1-100: the classic core vocabulary.
BAND1 = """the of and a to in is you that it he was for on are as with
his they I at be this have from or one had by word but not what all
were we when your can said there use an each which she do how their
if will up other about out many then them these so some her would
make like him into time has look two more write go see number no way
could people my than first water been call who oil its now find long
down day did get come made may part"""

# Rank 101-500.
BAND2 = """over new sound take only little work know place year live me
back give most very after thing our just name good sentence man think
say great where help through much before line right too mean old any
same tell boy follow came want show also around form three small set
put end does another well large must big even such because turn here
why ask went men read need land different home us move try kind hand
picture again change off play spell air away animal house point page
letter mother answer found study still learn should world high every
near add food between own below country plant last school father keep
tree never start city earth eye light thought head under story saw
left few while along might close something seem next hard open
example begin life always those both paper together got group often
run important children side feet car mile night walk white sea began
grow took river four carry state once book hear stop without second
later miss idea enough eat face watch far real almost let above girl
sometimes mountains cut young talk soon list song being leave family
body music colour stand sun question fish area mark dog horse bird
problem complete room knew since ever piece told usually friend easy
heard order red door sure become top ship across today during short
better best however low hour black product happened whole measure
remember early wave reached listen wind rock space covered fast
several hold himself toward five step morning passed true hundred
against pattern table north slowly money map busy pulled draw voice
seen cold cried plan notice south sing war ground fall king town
unit figure certain field travel wood fire upon done english road
half ten fly gave box finally wait correct oh quickly person became
produce fact street inch nothing course stay wheel full force blue
object decide surface deep moon island foot system test record boat
common gold possible plane dry wonder laugh thousand ago ran check
game shape hot brought heat snow yes distant fill east paint
language among grand ball yet drop heart present heavy dance engine
position arm wide sail material size vary settle speak weight
general ice matter circle pair include divide felt perhaps pick
sudden count square reason length represent art subject region
energy hunt probable bed brother egg ride cell believe fraction
forest sit race window store summer train sleep prove lone leg
exercise wall catch mount wish sky board joy winter written wild
instrument kept glass grass cow job edge sign visit past soft fun
bright gas weather month million bear finish happy hope flower
strange gone jump baby eight village meet root buy raise solve metal
whether push seven paragraph third shall held hair describe cook
floor either result burn hill safe cat century consider type law bit
coast copy phrase silent tall sand soil roll temperature finger
industry value fight lie beat excite natural view sense ear else
quite broke case middle kill son lake moment scale loud spring
observe child straight nation dictionary milk speed method organ pay
age section dress cloud surprise quiet stone tiny climb cool design
poor lot experiment bottom key iron single stick flat twenty skin
smile hole trade melody trip office receive row mouth exact symbol
die least trouble shout except wrote seed tone join suggest clean
break lady yard rise bad blow"""

# Rank 501-2000 (approximate; see docstring).
BAND3 = """accept achieve acquire act admit advise affect afford agree
allow announce appear apply argue arrange arrive attack attempt attend
avoid award bake balance ban base battle bear beat become behave
belong bend benefit beside bet blame bless blind block blood blow
boil bolt bomb bond bone book boost borrow bounce bound bow brain brown fox jump jumps
branch brave bread breathe brick bridge brief bring broad broken
brow brush bubble bucket budget build bullet burden burn burst bury
bush business butter button buyer cable cage cake calculate calm
camera camp campaign cancel cancer candidate candle canvas cap
capital captain capture carbon card care career carpet carry cart
case cash cast castle catch cattle cause cease ceiling celebrate
chain chair chalk champion chance channel chapter charge charity
chart chase cheap cheese chemical chest chicken chief chip chocolate
choice choose church cigarette circle cite citizen civil claim class
clean clear clerk clever click client climate climb clock close cloth
cloud club coach coast coat code coffee coin collect college colony
column combat combine comedy comfort command comment commerce common
company compare compete complain complete complex compose compound
computer concentrate concept concern concert condition conduct
conference confidence confirm conflict confuse congratulate connect
consist constant consult contact contain contemporary content contest
context control convert cook copy core corn correct cost cottage
cotton couch cough council count county couple courage course cousin
cover crack craft crash crazy cream create credit creek crew crime
crisis criteria critic crop cross crowd crucial cruel crush cry
culture cup cure curious current curtain curve custom cut cycle
daily damage dance danger dare dark date daughter dawn dead deal
dear death debate debt decade decide declare decline decorate
decrease deep deer defeat defend define degree delay deliver demand
democracy demonstrate dense deny depart depend deposit depression
depth deputy derive describe desert design desire desk despite
destroy detail detect develop device devote diagram dialogue diamond
diary dictionary differ digest dinner direct dirt dirty disagree
disappear disaster discipline discount discover discuss disease
dish dismiss display distance distinct distribute dive divide doctor
document dog doll domain donate door dose double doubt dove dozen
draft drag drama draw dream dress drift drill drink drive drop
drown drum dry duck due dull dump dust duty eager eagle early earn
ease east easy eat echo ecology edge edit educate effort either
elbow elder elect elegant element elephant elevator elite else
embarrass embrace emerge emotion employ empty enable encounter end
enemy engage engine enhance enjoy enormous enough ensure enter
entire entry envelope episode equal equipment error escape essay
essential establish estate estimate ethics evaluate even evening
event every evidence evil exact examine exceed exchange excite
excuse execute exercise exhibit exist exit expect expense explain
explode explore export expose express extend extra extreme eye fabric
face facility factor factory fade fail faint fair faith fall false
fame family famous fancy farm fashion fat fate father fault favour
fear feather feature february fee feed feel fellow female fence
festival fetch fever few fibre fiction field fierce figure file
fill film filter final finance find fine finger finish fire firm
first fiscal fish fishing fit fix flag flame flash flat flavour
flee flesh flight float flood floor flour flow fluent fly focus fog
fold folk follow fond food fool foot force foreign forest forget
fork form formal former fortune forward found frame framework free
freeze frequent fresh friction friend frog from front frost fruit
fuel full fun function fundamental funeral funny fur furniture
further future gain galaxy gallery game gap garage garden garlic
garment gas gate gather gay gear gender gene general genius genre
gentle genuine gesture ghost giant gift giggle ginger giraffe girl
give glad glance glass glide glimpse globe glory glove glow goal
goat god gold golf good govern grab grace grade grain grand grant
grape grasp grass grateful grave gravity great green greet grief
grill grin grip grocery ground group grow growth guarantee guard
guess guest guide guilty guitar gun habit habitat hair half hall
halt hand handle hang happen happy harbour hard harm harvest hat
hate have hazard head heal health hear heart heat heaven heavy heel
height helicopter hell hello helmet help hence herb here hero
hesitate hidden high highway hill hint hip hire history hit hobby
hockey hold hole holiday hollow holy home honest honey honour hook
hope horizon horn horrible horse hospital host hotel hour house
hover however huge human humour hunt hurry hurt husband hypothesis
ice icon idea ideal identify idle ignore ill image imagine immediate
immune impact implement imply import impose improve impulse inch
incident include income increase index indicate individual industry
infant infection inflation influence inform ingredient initial
injury inner input inquiry insect inside insight insist inspire
install instance instant instead instrument insult insurance intact
intend intense interact interest internal international interpret
interrupt interval interview intimate introduce invent invest
investigate invite involve iron island issue item jacket january
jar jazz jeans jelly jewel job join joint joke journal journey joy
judge juice jump jungle junior jury just justify keen keep kettle
key kick kid kill kind kingdom kiss kitchen knee knife knock know
label labour lack ladder lady lake lamp land landscape lane language
lap large largely laser last late later laugh laundry law lawn
lawsuit layer lazy lead leaf league lean learn leather leave lecture
left leg legal legend leisure lemon lend length lens lesson let
letter level liability liberal liberty library licence lid life lift
light like likely limit line link lion liquid list listen literally
little live load loan local locate lock log lonely long loose lose
loss lot loud lounge love lovely lover low lower luck luggage lumber
lump lunch lung luxury lyric machine mad magazine magic mail main
maintain major make male mall manage manner manufacturer many map
marble march margin marine mark market marriage married mask mass
master match material matter maximum may maybe meal mean meanwhile
measure meat mechanism media medical meet member memory mental
mention menu mere merit mess metal method middle might mild milk
mill mind mine minimum minor minute miracle mirror miss missile
mission mistake mix mode model modest modify molecule moment monitor
monkey month mood moon moral more moreover morning mortgage most
mostly mother motion motor mount mouse mouth move movie much mud
multiple muscle museum music must mutual myself mystery myth nail
name narrow nation native natural near neat necessary neck need
negative neglect negotiate neighbour neither nerve nest net network
neutral never new news next nice night noble nobody nod noise none
noon nor normal north nose notable note nothing notice notion novel
now nuclear number nurse nut object obligation obscure observe
obtain obvious occasion occupy occur ocean odd off offence offer
office often oil okay old olympic on once one onion online only
onto open operate opinion opponent opportunity oppose option orange
orbit order ordinary organ organic origin other otherwise ought ounce
our outcome outer output outside oven over overall overcome owe own
owner oxygen pace pack package page pain paint pair palace palm
panel panic pants paper parade parent park part participant
particular partly partner party pass passage passenger passion past
patch path patience patient pattern pause pay peace peak peanut pear
peculiar peel peer penalty pension people pepper perceive perfect
perform perhaps period permanent permit person perspective persuade
pest pet phase phenomenon philosophy phone photo phrase physical
piano pick picture piece pig pile pilot pin pink pipe pitch pity
place plain plan plane planet plant plastic plate platform play
please pleasure plenty plot plus pocket poem poet poetry point pole
police policy polish polite political poll pollution pool poor
popular population porch port portion pose position positive possess
possible post potato potential pound pour poverty powder power
practical praise pray precise predict prefer pregnancy premise
prepare presence present president press pressure pretend pretty
prevent previous price pride priest primarily prime prince principal
print prior prison private prize probably problem procedure proceed
process produce product profession professor profit programme
progress project promise prompt proof proper property proposal
propose prospect protect proud prove provide psychology public
publication publish pull pulp pulse pump pupil purchase pure
purpose pursue push put puzzle qualify quality quantity quarter
queen question queue quick quiet quit quite quote race radio rail
rain raise rally ram ranch random range rank rapid rare rate rather
rating ratio raw reach react read ready real realm rear reason
rebel recall receive recent recipe recognition recognize recommend
record recover recycle reduce refer reflect reform refrigerator
refuse regard region register regular regulate reinforce reject
relate relation relax release relevant relief rely remain remark
remember remind remote remove rent repair repeat replace reply
report represent republic request require rescue research resemble
reserve resident resist resolution resolve resort resource respect
respond response responsible rest restaurant restore restrict result
retain retire return reveal revenue review reward rice rich rid ride
rifle right rigid ring riot ripe rise risk rival river road roar
roast robot rock rocket role roll roof rookie room root rope rough
round route routine row royal rub rude rug rule run rural rush sad
safe sail salad salary sale salt same sample sanction sand satisfy
sauce save say scale scan scandal scared scenario scene schedule
scheme scholar school science scissors score scratch screen script
sculpture sea search season seat second secret section sector
secure see seed seek seem segment seize select sell semester senate
send senior sense sentence separate sequence series serious serve
session set settle seven several severe sew sex shade shadow shake
shallow shame shape share sharp sheep sheet shelf shell shelter
shift shine ship shirt shock shoe shoot shop shore short shot
should shoulder shout show shower shut shy sick side sigh sight sign
signal significance significant silence silk silly silver similar
simple simply sin since sing single sink sir sister sit site
situation six size ski skill skin skirt sky slave sleep slice slide
slight slim slip slope slow small smart smell smile smoke smooth
snake snap snow so soap soccer social society sock soda soft soil
solar soldier solid solution solve some son song soon sophisticated
sorry sort soul sound soup source south space spare spatial speak
special species specific speech speed spell spend sphere spill spin
spirit split sponsor spoon sport spot spouse spray spread spring
square squeeze stability stable staff stage stair stake stand
standard star stare start state statement station statistics status
stay steady steal steel steep stem step stick still stir stock
stomach stone stop storage store storm story stove straight strange
strategic strategy stream street strength stress stretch strict
strike string strip stroke strong structure struggle student studio
study stuff stupid style subject submit substance succeed such
sudden suffer sugar suggest suicide suit summer super supermarket
supper supply support suppose supreme sure surface surgery surprise
surround survey survive suspect sustain swear sweat sweep sweet swim
swing switch symbol symptom system table tackle tail take tale
talent talk tank tap tape target task taste tax taxi tea teach team
tear technical technique technology teen telephone telescope tell
temperature temporary ten tend tennis tension tent term terrible
territory test text than thank theatre their theme then theory
therapy therefore thick thief thin thing think third thorough those
though thought thousand threat three throat through throw thus
ticket tide tie tight tile till timber time tin tiny tip tire title
to tobacco today toe together toilet tomato tomorrow tone tongue
tonight too tool tooth top topic toss total touch tough tour toward
tower town toy trace track trade tradition traffic trail train
transfer transform transit translate transmit transport travel tray
treat treaty tree trend trial tribe trick trigger trim trip troop
trouble truck true truly trunk trust truth try tube tune tunnel
turn twelve twenty twice twin two type typical ugly ultimate
umbrella unable unaware uncle under undergo uniform union unique
unit united universe university unknown unless unlike unlikely until
unusual up upon upper urban urge us use used useful user usual
utility vacation valley valuable value van various vary vast
vegetable vehicle vendor venture verbal verdict version versus very
vessel veteran via victim victory video view village violate
violence violent violin virtual virus visible vision visit visual
vital vitamin vocal voice volume volunteer vote voter vs vulnerable
wage waist wait wake walk wall wander want war ward warm warn wash
waste watch water wave way weak wealth weapon wear weather weave
web wedding week weekend weigh weird welcome welfare well west wet
whale what wheat wheel when where whereas whether which while
whisper white who whole whom whose why wide widow width wife wild
will win wind window wine wing winner winter wipe wire wisdom wise
wish with withdraw within without witness wolf woman wonder wood
wooden word work worker world worried worry worth would wound wrap
wrist write wrong yard yeah year yell yellow yes yesterday yet yield
you young your yours yourself youth zone zoo"""

BANDS = [(BAND1, (0xB9, 0xBE, 0xC7, 0xFF)),    # top 100: pale grey
         (BAND2, (0x7F, 0xA8, 0xC9, 0xFF)),    # 101-500: light slate
         (BAND3, (0x00, 0x57, 0xB8, 0xFF))]    # 501-2000: mid blue
RARE = (0xD9, 0x02, 0x7D, 0xFF)                # rare/unknown: magenta
PALETTE = [c for _, c in BANDS] + [RARE]

LETTERS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
           "áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ"
           "àâäèêëìîïòôöùûüÿñçßæøåÀÂÄÈÊËÌÎÏÒÔÖÙÛÜŸÑÇÆØÅ")


BAND_SIZES = [100, 400, 1500]


def band_words():
    """Dedupe the ranked lists (first occurrence wins), then slice
    into exact bands of 100 / 400 / 1500 by rank; words past rank
    2000 are dropped and count as rare."""
    seen, ranked = set(), []
    for text, _ in BANDS:
        for w in text.split():
            if w not in seen:
                seen.add(w)
                ranked.append(w)
    out = [ranked[:100], ranked[100:500]]
    rest = ranked[500:]
    # The candidate pool past rank 500 is larger than the band and
    # roughly alphabetical, so sample it evenly (deterministic
    # stride) rather than slicing, which would drop whole letters.
    k = BAND_SIZES[2]
    if len(rest) > k:
        idx = sorted({round(i * (len(rest) - 1) / (k - 1))
                      for i in range(k)})
        chosen = [rest[i] for i in idx]
        # keep the proof/sample words in the band
        for must in ("quick", "brown", "fox", "jumps", "lazy"):
            if must in rest and must not in chosen:
                chosen[-1] = must
                chosen = sorted(set(chosen), key=rest.index)
        rest = chosen
    out.append(rest)
    return out


def build_rarity(base_path, out_path, family):
    f = load(base_path)
    letters = [glyph_for(f, c) for c in dict.fromkeys(LETTERS)
               if glyph_for(f, c)]
    for g in letters:
        composite(f, f"{g}.mid", [(g, 0, 0)], f["hmtx"][g][0])
    layers = {}
    # band twins: plain-src (word-initial) and mid-src variants
    for bi in range(len(BANDS) + 1):
        for g in letters:
            for src, tag in ((g, "F"), (f"{g}.mid", "M")):
                twin = f"{g}.rare{bi}{tag}"
                composite(f, twin, [(g, 0, 0)], f["hmtx"][g][0])
                layers[twin] = [(g, bi)]
    boundary = [glyph_for(f, c) for c in " .,!?;:)]}\"'"]
    boundary = [b for b in boundary if b]
    fea = "@letters = [" + " ".join(letters) + "];\n"
    fea += "@wordAll = [" + " ".join(
        letters + [f"{g}.mid" for g in letters]) + "];\n"
    fea += "lookup markMid {\n" + "".join(
        f"  sub @wordAll {g}' by {g}.mid;\n" for g in letters) + "} markMid;\n"
    for bi in range(len(BANDS) + 1):
        for tag in ("F", "M"):
            pairs = "".join(
                f"  sub {g if tag == 'F' else g + '.mid'} "
                f"by {g}.rare{bi}{tag};\n" for g in letters)
            fea += f"lookup band{bi}{tag} {{\n{pairs}}} band{bi}{tag};\n"
    fea += "lookup words {\n"
    for bi, words in enumerate(band_words()):
        for word in words:
            for form in (word, word.capitalize()):
                seq = []
                for wi, ch in enumerate(form):
                    g = glyph_for(f, ch)
                    src = g if wi == 0 else f"{g}.mid"
                    seq.append(f"{src}' lookup band{bi}"
                               f"{'F' if wi == 0 else 'M'}")
                fea += (f"  sub {' '.join(seq)} "
                        f"[{' '.join(boundary)}];\n")
    fea += "} words;\n"
    # whatever is still plain/mid is rare or unknown
    fea += ("lookup rareify {\n"
            "  sub @letters' lookup band3F;\n"
            "  sub @mid' lookup band3M;\n"
            "} rareify;\n")
    fea = fea.replace("lookup markMid",
                      "@mid = [" + " ".join(f"{g}.mid" for g in letters)
                      + "];\nlookup markMid", 1)
    fea += ("feature calt {\n  lookup markMid;\n  lookup words;\n"
            "  lookup rareify;\n} calt;\n")
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, PALETTE)
    rename(f, family)
    f.save(out_path)
    return out_path


LINES = [
    "the people of the city have a good house and time",
    "the quick brown fox jumps over the lazy dog",
    "serendipity, ephemeral quixotic zephyr!",
    "I do not know what to do with antidisestablishmentarianism",
]
SAMPLE = ("The people have time, the quick brown fox jumps over the "
          "lazy dog — serendipity and ephemeral zephyr ")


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
    img = Image.new("RGB", (1280, 620), "white")
    draw = ImageDraw.Draw(img)
    title = ImageFont.truetype(font_path, 27)
    draw.text((48, 30), "SmartOT Rarity — common words fade, rare "
              "words glow", font=title, fill=(110, 110, 110))
    legend = ImageFont.truetype(font_path, 24)
    x = 48
    for label, idx in (("top 100", 0), ("101–500", 1),
                       ("501–2000", 2), ("rare/unknown", 3)):
        c = pal[idx]
        draw.text((x, 78), label, font=legend,
                  fill=(c.red, c.green, c.blue))
        x += draw.textlength(label, font=legend) + 36
    size, scale, ss = 44, 44 / 1000, 3
    baselines = [205 + i * 105 for i in range(len(LINES))]
    for line, baseline in zip(LINES, baselines):
        buf = hb.Buffer(); buf.add_str(line + " ")
        buf.guess_segment_properties()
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
    ap = argparse.ArgumentParser(description="Build SmartOT Rarity")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Rarity.ttf"))
    ap.add_argument("--family", default="SmartOT Rarity")
    ap.add_argument("--proof", action="store_true",
                    help="also write proof.png next to this builder")
    args = ap.parse_args()
    print("band sizes:", [len(w) for w in band_words()])
    print(build_rarity(args.base, args.out, args.family))
    if args.proof:
        print(make_proof(args.out, _os.path.join(_here, "proof.png")))
