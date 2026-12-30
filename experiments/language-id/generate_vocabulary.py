#!/usr/bin/env python3
"""Build a discriminative, reproducible vocabulary from AOSP LatinIME.

Pass the dictionaries/ directory of the pinned source checkout documented
in VOCABULARY.md. Rankings are input-method frequency scores, not corpus
occurrence counts. Only the derived spelling lists are shipped.
"""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import unicodedata as ud
import importlib.util

HERE=Path(__file__).resolve().parent
RECORD=re.compile(r" word=(.*?),f=(\d+),flags=([^,]*),originalFreq=(\d+)")
FILES={"EN":("en_US","en_GB"),"CZ":("cs",),"DE":("de",),"FR":("fr",),"ES":("es",),"PL":("pl",),"IT":("it",),"PT":("pt_PT","pt_BR"),"NL":("nl",)}
SOURCE_SHA256 = {'en_US_wordlist.combined.gz': '0f78dd455b532be169a23f233227b811fabced4b5bd7fc9c40cc05839793bcbd', 'en_GB_wordlist.combined.gz': '2d8555b0f1e256be9953a4575595f2fc76d559bffdf3fa4c9bd7f263185d9b58', 'cs_wordlist.combined.gz': 'd9974c28a0535f68de55fbc6c914248e82382e52a79184f54883463e67e89c5d', 'de_wordlist.combined.gz': '07ae553cd55f9901412065bad7617379908ed5f2a701d226ffde85a9b8ffd5c0', 'fr_wordlist.combined.gz': 'cc917a0a81acab0ea12089c2fb06b5c6be98c75f23a7605bfdbbeb698abfd65e', 'es_wordlist.combined.gz': '889ad52bce2933e2a30a0560b8d5a76f5334500e776a7db7c7cb3e9e79fc2652', 'pl_wordlist.combined.gz': '75a7a488e014ec3b9dbdb2527f09bca6bb28c250232d9ba50cb0ee1f8738ea45', 'it_wordlist.combined.gz': '4ac1fa3b112130416843f5abc2a61fdbd2395a41fb6a719790cd7c45934218ec', 'pt_PT_wordlist.combined.gz': '5f95bd4c2b1ada44069e9551e9eff9f1dd572f42a9edac1b23a9d7bf0445971b', 'pt_BR_wordlist.combined.gz': 'f9b7c2f610eacebc782c7d24e64d8ad2620b449defbac326507dfb5702c6c48b', 'nl_wordlist.combined.gz': 'a647ed5fdd846d3240572c9cb10fb8c30880df2ebefea6184a378adb713cd0cd'}
CAP=8000
MIN_WORD_LENGTH=3
MAX_WORD_LENGTH=24
# These familiar greetings remain deliberately reviewed cues, though the
# spellings appear as uncommon borrowings in another language's keyboard.
# Do not generalize this exception to unrelated words with different meanings
# (e.g. gift, kind, die, was, hier, aller, comment, con, es, tu, ano).
REVIEWED_LOANWORDS={"EN":("hello",),"FR":("bonjour","merci","beaucoup","bonsoir"),"ES":("hola","gracias"),"PL":("dziękuję",),"IT":("buongiorno",),"PT":("obrigado",),"NL":("goedemorgen",)}
EXCLUDE={"london","paris","berlin","praha","prague","google","facebook","youtube",
         "microsoft","amazon","wikipedia","twitter","instagram","whatsapp",
         "iphone","android","internet","email","online","ok","okay"}

def load_builder():
    spec=importlib.util.spec_from_file_location("languageid_builder",HERE/"build_language-id.py")
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def key(word):return ud.normalize("NFC",word).lower()

def read_sources(source):
    seen={lang:set() for lang in FILES}
    ranked={lang:{} for lang in FILES}
    hashes={}
    for lang,stems in FILES.items():
        for stem in stems:
            p=source/f"{stem}_wordlist.combined.gz"
            hashes[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
            if hashes[p.name]!=SOURCE_SHA256[p.name]:
                raise ValueError(f"{p.name}: differs from pinned dictionary revision")
            for line in gzip.open(p,"rt",encoding="utf-8"):
                m=RECORD.match(line)
                if not m:continue
                raw,frequency,flags,original=m.groups()
                word=key(raw)
                if not word.isalpha():continue
                # All attested spellings (including rare/proper/flagged) block
                # an unreviewed cross-language match.
                seen[lang].add(word)
                if flags not in ("","hand-added") or int(original)==0:continue
                # Prefer actual lowercase entries to proper-name-only words.
                # German noun capitalization is grammatical, so keep its
                # normal title-case entries (but never all-caps acronyms).
                if raw!=raw.lower() and not (lang=="DE" and raw==raw.capitalize()):continue
                ranked[lang][word]=max(ranked[lang].get(word,0),int(original))
    return seen,ranked,hashes

def generate(source,cap=CAP):
    base=load_builder()
    letters=set(base.LETTERS)
    seen,ranked,hashes=read_sources(source)
    result={lang:[] for lang in FILES}
    def unique(word,lang):
        return all(word not in vals for other,vals in seen.items() if other!=lang)
    for lang in FILES:
        # Keep legacy evidence that is genuinely unshared, plus reviewed
        # greetings needed by the original UI's examples.
        original=set(base.LEGACY_WORDS.get(lang,()))
        reviewed=set(REVIEWED_LOANWORDS.get(lang,()))
        core={w for w in original if unique(w,lang)}|reviewed
        core={w for w in core if all(c in letters for c in w) and w not in EXCLUDE}
        candidates=[(score,w) for w,score in ranked[lang].items()
                    if MIN_WORD_LENGTH<=len(w)<=MAX_WORD_LENGTH
                    and w not in EXCLUDE and w not in core
                    and all(c in letters for c in w) and unique(w,lang)]
        candidates.sort(key=lambda t:(-t[0],t[1]))
        vocab=core|{w for _,w in candidates[:cap-len(core)]}
        if len(vocab)!=cap:raise ValueError((lang,len(vocab),cap))
        result[lang]=sorted(vocab)
    owner={}
    for lang,words in result.items():
        for word in words:
            if word in owner:raise ValueError((word,lang,owner[word]))
            owner[word]=lang
    return {"source_revision":"a765bfeddb42edd7ded7240e79aa2939f1aef240",
            "source_sha256":hashes,"cap_per_language":cap,
            "reviewed_loanwords":REVIEWED_LOANWORDS,
            "words":result}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("--out",type=Path,default=HERE/"vocabulary.json")
    p.add_argument("--cap",type=int,default=CAP)
    a=p.parse_args()
    vocab=generate(a.source,a.cap)
    a.out.write_text(json.dumps(vocab,ensure_ascii=False,indent=1)+"\n")
    for lang,words in vocab["words"].items():print(lang,len(words))
