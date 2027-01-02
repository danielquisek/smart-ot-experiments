#!/usr/bin/env python3
"""HistoryYear: type a year, the font annotates what happened.
Scoped notable years from 776 BC to 2026; other 3-4 digit years get
an era/century label. One event per year, chosen for fame."""
import os as _os, sys as _sys
_sys.path.insert(0,_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","src"))
from smartot_batch17 import *

EVENTS={
'776 BC':'first Olympic Games','753 BC':'Rome founded (tradition)',
'490 BC':'Battle of Marathon','480 BC':'Thermopylae and Salamis',
'399 BC':'Socrates executed','323 BC':'Alexander the Great dies',
'218 BC':'Hannibal crosses the Alps','146 BC':'Rome destroys Carthage',
'44 BC':'Caesar assassinated','31 BC':'Battle of Actium',
'27 BC':'Augustus, Roman Empire begins','1':'1st century begins',
'33':'crucifixion of Jesus (trad.)','64':'Great Fire of Rome',
'79':'Vesuvius buries Pompeii','117':'Roman Empire at its largest',
'313':'Edict of Milan','330':'Constantinople founded',
'410':'Rome sacked by Visigoths','476':'Western Roman Empire falls',
'622':'Hijra, Islamic calendar begins','732':'Battle of Tours',
'800':'Charlemagne crowned emperor','863':'Cyril and Methodius in Moravia',
'929':'Wenceslaus murdered','1000':'Leif Erikson reaches America',
'1066':'Battle of Hastings','1096':'First Crusade begins',
'1215':'Magna Carta','1241':'Mongols invade Europe',
'1271':'Marco Polo sets out','1347':'Black Death reaches Europe',
'1348':'Charles University founded','1357':'Charles Bridge begun',
'1415':'Jan Hus burned','1420':'Hussite Wars begin',
'1453':'Constantinople falls','1455':'Gutenberg Bible printed',
'1492':'Columbus reaches America','1517':'Luther, 95 Theses',
'1526':'Battle of Mohacs','1588':'Spanish Armada defeated',
'1618':'Thirty Years War begins','1620':'Battle of White Mountain',
'1648':'Peace of Westphalia','1666':'Great Fire of London',
'1683':'Siege of Vienna lifted','1776':'US independence declared',
'1789':'French Revolution begins','1804':'Napoleon crowned emperor',
'1815':'Battle of Waterloo','1848':'revolutions across Europe',
'1859':'Darwin publishes Origin','1861':'US Civil War begins',
'1869':'Suez Canal opens','1876':'first telephone call',
'1885':'first automobile','1889':'Eiffel Tower opens',
'1896':'first modern Olympics','1903':'Wright brothers fly',
'1905':'Einstein, relativity papers','1912':'Titanic sinks',
'1914':'First World War begins','1917':'Russian Revolution',
'1918':'Czechoslovakia founded','1928':'penicillin discovered',
'1929':'Wall Street Crash','1933':'Hitler becomes chancellor',
'1939':'Second World War begins','1945':'Second World War ends',
'1947':'India independent','1948':'communist coup in Prague',
'1949':'NATO founded','1953':'DNA double helix',
'1957':'Sputnik, first satellite','1961':'Gagarin in space',
'1963':'Kennedy assassinated','1968':'Prague Spring',
'1969':'Moon landing','1975':'Vietnam War ends',
'1977':'Charter 77','1986':'Chernobyl disaster',
'1989':'Velvet Revolution','1991':'Soviet Union dissolves',
'1993':'Czech Republic independent','1995':'World Wide Web goes public',
'2001':'9/11 attacks','2004':'EU enlarges, Czechia joins',
'2007':'first iPhone','2008':'global financial crisis',
'2011':'Fukushima disaster','2016':'Brexit referendum',
'2020':'COVID-19 pandemic','2022':'Russia invades Ukraine',
'2024':'Paris Olympics',
}
def era(year):
    if year<500: return 'late antiquity'
    if year<1000: return 'early Middle Ages'
    if year<1300: return 'high Middle Ages'
    if year<1500: return 'late Middle Ages'
    if year<1600: return 'Renaissance'
    if year<1700: return '17th century'
    if year<1800: return 'Age of Enlightenment'
    if year<1900: return '19th century'
    if year<2000: return '20th century'
    return '21st century'
def build(base,out,family):
    patterns=[]; styles={}
    for year,event in EVENTS.items():
        sid='y'+year.replace(' ','')
        styles[sid]={'color':(35,90,200,255),'weight':700,
                     'annotation':(event,(227,6,19,255)),'ann_scale':0.20}
        patterns.append((year,sid))
    # unknown years: era label, generated for 100-2026 not in table.
    # Group by era to keep pattern count sane: every year still listed.
    for year in range(100,2027):
        if str(year) in EVENTS: continue
        sid='era'+era(year).replace(' ','')
        if sid not in styles:
            styles[sid]={'color':(90,90,110,255),
                         'annotation':(era(year),(90,90,110,255)),'ann_scale':0.20}
        patterns.append((str(year),sid))
    return pattern_font(base,out,family,patterns,styles)
if __name__=="__main__":
    import argparse
    _here=_os.path.dirname(_os.path.abspath(__file__))
    ap=argparse.ArgumentParser(); ap.add_argument("--base",default=_os.path.join(_here,"..","..","base","SmartOT-Base.ttf"))
    ap.add_argument("--out",default=_os.path.join(_here,"SmartOT-HistoryYear.ttf")); ap.add_argument("--family",default="SmartOT HistoryYear")
    a=ap.parse_args(); build(a.base,a.out,a.family)
