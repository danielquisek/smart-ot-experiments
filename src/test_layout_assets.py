#!/usr/bin/env python3
"""Read-only HarfBuzz regression smoke test for the layout migration.

Linux requires libharfbuzz.so.0 (apt install libharfbuzz0b). For migration
tests, pass the staged output directory; non-migrated fonts are read from
the repository. --exclude is useful while separately fixing a few fonts.
"""
import argparse
import ctypes as C
import ctypes.util
from itertools import product
import json
from pathlib import Path
import random
import re
from datetime import date
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
HB = C.CDLL(ctypes.util.find_library("harfbuzz") or "libharfbuzz.so.0")


def bind(name, result, *args):
    method = getattr(HB, name)
    method.restype = result
    method.argtypes = args
    return method


P, I, U, S = C.c_void_p, C.c_int, C.c_uint, C.c_char_p
blob = bind("hb_blob_create_from_file_or_fail", P, S)
face = bind("hb_face_create", P, P, U)
font = bind("hb_font_create", P, P)
ot = bind("hb_ot_font_set_funcs", None, P)
buffer = bind("hb_buffer_create", P)
add = bind("hb_buffer_add_utf8", None, P, S, I, U, I)
guess = bind("hb_buffer_guess_segment_properties", None, P)


class Feature(C.Structure):
    _fields_ = [(name, U) for name in ("tag", "value", "start", "end")]


class Glyph(C.Structure):
    _fields_ = [(name, U) for name in ("codepoint", "mask", "cluster", "var1", "var2")]


class Position(C.Structure):
    _fields_ = [(name, I) for name in ("x_advance", "y_advance", "x_offset", "y_offset", "var")]


feature = bind("hb_feature_from_string", I, S, I, C.POINTER(Feature))
shape = bind("hb_shape", None, P, P, C.POINTER(Feature), U)
infos = bind("hb_buffer_get_glyph_infos", C.POINTER(Glyph), P, C.POINTER(U))
positions = bind("hb_buffer_get_glyph_positions", C.POINTER(Position), P, C.POINTER(U))


class Shaper:
    def __init__(self, path):
        with TTFont(path) as tt:
            self.names = tt.getGlyphOrder()
        self.blob = blob(str(path).encode())
        assert self.blob, path
        self.face = face(self.blob, 0)
        self.font = font(self.face)
        ot(self.font)

    def close(self):
        for kind in ("font", "face", "blob"):
            value = getattr(self, kind, None)
            if value:
                bind(f"hb_{kind}_destroy", None, P)(value)
                setattr(self, kind, None)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def run(self, value, calt=True):
        buf = buffer()
        raw = value.encode()
        add(buf, raw, len(raw), 0, len(raw))
        guess(buf)
        ft = Feature()
        assert feature(f"calt={int(calt)}".encode(), -1, C.byref(ft))
        shape(self.font, buf, C.byref(ft), 1)
        n = U()
        gs = infos(buf, C.byref(n))
        ps = positions(buf, C.byref(n))
        output = [(self.names[gs[i].codepoint], gs[i].cluster,
                   ps[i].x_advance, ps[i].y_advance, ps[i].x_offset, ps[i].y_offset)
                  for i in range(n.value)]
        bind("hb_buffer_destroy", None, P)(buf)
        return output

    def glyphs(self, value):
        return [r[0] for r in self.run(value)]


def near_same_position(a, b):
    # Compare exact design-unit positions, not rendered pixel estimates.
    return [r[1:] for r in a] == [r[1:] for r in b]


def sample_qa(assets, excluded, ttf_only, require_all):
    registry = json.loads((ROOT / "experiments.json").read_text())
    samples = {e["name"]: e["sample"] for e in registry}
    count = lines = patched = 0
    for original in sorted((ROOT / "fonts-ttf").glob("SmartOT-*.ttf")):
        name = original.stem.removeprefix("SmartOT-")
        if name in excluded:
            continue
        path = assets / "fonts-ttf" / original.name
        migrated = path.exists() and path.resolve() != original.resolve()
        if not path.exists():
            path = original
        if migrated:
            patched += 1
        with TTFont(path, lazy=True) as new, TTFont(original, lazy=True) as old:
            if require_all or migrated:
                assert {"GPOS", "GDEF"}.issubset(new.keys()), name
            assert new.getGlyphOrder() == old.getGlyphOrder(), name
            assert new.reader["GSUB"] == old.reader["GSUB"], name
            if migrated:
                for tag in old.reader.keys():
                    if tag not in {"GPOS", "GDEF", "OS/2", "hmtx", "hhea", "head"}:
                        assert old.reader[tag] == new.reader[tag], (name, tag)
            if not ttf_only:
                web = (assets if migrated else ROOT) / "fonts" / (original.stem + ".woff2")
                with TTFont(web, lazy=True) as wf:
                    assert wf.getGlyphOrder() == new.getGlyphOrder(), name
                    assert wf.reader["GSUB"] == new.reader["GSUB"], name
                    if require_all or migrated:
                        assert {"GPOS", "GDEF"}.issubset(wf.keys()), name
        with Shaper(original) as before, Shaper(path) as after:
            for line in samples[name.removesuffix("-fallback")].splitlines():
                if not line.strip():
                    continue
                lines += 1
                for flag in (False, True):
                    a, b = before.run(line, flag), after.run(line, flag)
                    assert [(r[0], r[1]) for r in a] == [(r[0], r[1]) for r in b], (name, line, flag, a, b)
                    assert all(r[0] != ".notdef" for r in b), (name, line)
        count += 1
    print(f"Sample QA: {count} fonts ({patched} migrated), {lines} nonempty lines, glyphs/clusters and GSUB unchanged.", flush=True)


def path_for(assets, name):
    out = assets / "fonts-ttf" / ("SmartOT-" + name + ".ttf")
    if not out.exists():
        out = ROOT / "fonts-ttf" / out.name
    return out


def positioning_qa(assets):
    with Shaper(ROOT / "base" / "SmartOT-Base.ttf") as base:
        for name in ("Vowels", "WordShape", "Kern", "Guides", "Ligature"):
            with Shaper(path_for(assets, name)) as s:
                for value in ("AV", "To", "Ta", "Wa", "r.", "office", "waffle",
                              "A\u0301\u0308", "i\u0327"):
                    expected = base.run(value, False)
                    for calt in (False, True):
                        observed = s.run(value, calt)
                        assert near_same_position(expected, observed), (name, value, calt, expected, observed)
    for name, value in (("Spacing", "a a"), ("CodeMono", "`iiii`"),
                        ("Barcode", " 5901234123457 ")):
        with Shaper(ROOT / "fonts-ttf" / ("SmartOT-" + name + ".ttf")) as old:
            with Shaper(path_for(assets, name)) as new:
                # The experiment's deliberately changed spacing survives;
                # use probes where the old/new result has no base kerning.
                a, b = old.run(value), new.run(value)
                assert [r[:2] for r in a] == [r[:2] for r in b], (name, value)
                if name in {"Barcode", "CodeMono"}:
                    assert [r[2] for r in a] == [r[2] for r in b], (name, value)
                if name == "Spacing":
                    assert next(r[2] for r in b if r[0] == "space") == 618
    # Neutral outlines use source sidebearing, including hidden state twins.
    for name, letter in (("Vowels", "a.blue"), ("WordShape", "b.blue")):
        with TTFont(path_for(assets, name)) as f:
            src = letter.split(".")[0]
            assert f["hmtx"][letter] == f["hmtx"][src], (name, letter)
    print("Positioning QA: 90 calt on/off base-position comparisons, deliberate metric probes, neutral sidebearings passed.", flush=True)



def raster_qa(assets):
    from PIL import Image, ImageDraw, ImageFont
    for name, value in (("Vowels", " a "), ("WordShape", " b "),
                        ("Vowels", "Á̈")):
        font = ImageFont.truetype(path_for(assets, name), 1000)
        base = ImageFont.truetype(ROOT / "base" / "SmartOT-Base.ttf", 1000)
        def ink_bbox(f, calt):
            im = Image.new("L", (2200,2400))
            ImageDraw.Draw(im).text((200,400), value, font=f, fill=255,
                                    features=["calt" if calt else "-calt"])
            return im.getbbox()
        assert ink_bbox(font, True) == ink_bbox(font, False) == ink_bbox(base, False), (name, value)
    print("Monochrome FreeType/RAQM: neutral and decomposed-color-twin bounding boxes match base.", flush=True)

def semantic_qa(assets, excluded):
    rng = random.Random(230)
    def luhn(s):
        return sum(((int(x)*2-9 if int(x)*2>9 else int(x)*2)
                    if i%2 else int(x))
                   for i,x in enumerate(reversed(s))) % 10 == 0

    groups = {13:(4,4,4,1),14:(4,6,4),15:(4,6,5),16:(4,4,4,4),
              17:(4,4,4,4,1),18:(4,4,4,4,2),19:(4,4,4,4,3)}
    with Shaper(path_for(assets, "Checksum")) as f:
        n = 0
        for le, group in groups.items():
            for _ in range(250):
                prefix = "".join(str(rng.randrange(10)) for _ in range(le-1))
                valid = prefix + next(str(i) for i in range(10) if luhn(prefix+str(i)))
                invalid = valid[:-1] + str((int(valid[-1])+1)%10)
                for digits in (valid, invalid):
                    off = 0; chunks = []
                    for size in group:
                        chunks.append(digits[off:off+size]); off += size
                    for value in (digits, " ".join(chunks)):
                        g = f.glyphs(value)[-1]
                        assert g.endswith(".green" if luhn(digits) else ".red"), value
                        n += 1
        print(f"Checksum: {n} Luhn cases passed.", flush=True)

    def ean(s):
        return sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(s)) % 10 == 0
    with Shaper(path_for(assets, "Barcode")) as f:
        for _ in range(2000):
            prefix = "".join(str(rng.randrange(10)) for _ in range(12))
            valid = prefix + next(str(i) for i in range(10) if ean(prefix+str(i)))
            for d in (valid, valid[:-1] + str((int(valid[-1])+1)%10)):
                assert ("_green" if ean(d) else "_red") in f.glyphs(" "+d+" ")[-2], d
        print("Barcode: 4000 EAN-13 cases passed.", flush=True)

    with Shaper(path_for(assets, "IPGuard")) as f:
        for j,k in product(range(4), range(1000)):
            octets=[42,177,7,204]; octets[j]=k
            value=".".join(map(str,octets)); g=f.glyphs(value)
            start=sum(len(str(x))+1 for x in octets[:j])
            assert any(".bad" in x for x in g[start:start+len(str(k))]) == (k>255), value
        print("IPGuard: 4000 single-octet probes passed.", flush=True)

    if "Expiry" not in excluded:
        with Shaper(path_for(assets, "Expiry")) as f:
            reference=date(2026,12,30); count=0
            for y,m,d in product(range(2025,2029),range(1,13),range(1,32)):
                try:
                    delta=(date(y,m,d)-reference).days
                    expected="red" if delta<0 else "amber" if delta<=30 else "green"
                except ValueError:
                    expected=None
                for value in (f"{d}.{m}.{y}",f"{d:02}.{m:02}.{y}",f"{y}-{m:02}-{d:02}"):
                    g=f.glyphs(value)
                    actual=next((x for x in ("red","amber","green")
                                 if any(y.endswith("."+x) for y in g)),None)
                    assert actual==expected, (value,actual,expected)
                    count+=1
            print(f"Expiry: {count} valid/invalid date probes passed.", flush=True)

    with Shaper(path_for(assets, "Math")) as f:
        eqs = []
        for op in ("+","-","x","*","×"):
            domain=range(13) if op in "x*×" else range(21)
            for a,b in product(domain,domain):
                n={"+":a+b,"-":a-b,"x":a*b,"*":a*b,"×":a*b}[op]
                eqs += [(a,op,b,n,True),(a,op,b,n+rng.choice((-1,1)),False)]
        for op in ("/","÷"):
            for b,q in product(range(1,13),range(13)):
                eqs += [(b*q,op,b,q,True),(b*q,op,b,q+rng.choice((-1,1)),False)]
        for le in range(2,6):
            for _ in range(100):
                a=rng.randrange(10**(le-1),10**le); b=rng.randrange(10)
                for op,n in (("+",a+b),("-",a-b),("x",a*b)):
                    if op=="-" and len(str(n))<le-1: continue
                    for v,ok in ((n,True),(n+rng.choice((-1,1)),False)):
                        eqs.append((a,op,b,v,ok))
                        if op in "+x":eqs.append((b,op,a,v,ok))
        for a,op,b,value,ok in eqs:
            equation=f"{a} {op} {b} = {value}"
            g=f.glyphs(equation)[-len(str(value)):]
            actual=all(re.search(r"\.(?:g[01]|green|m[0-8])$",x) for x in g)
            assert actual==ok, (equation,ok,g)
        print(f"Math: {len(eqs)} tested in documented ranges passed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets-dir", type=Path, default=ROOT)
    parser.add_argument("--exclude", default="")
    parser.add_argument("--ttf-only", action="store_true")
    parser.add_argument("--require-all", action="store_true")
    parser.add_argument("--semantic", action="store_true")
    parser.add_argument("--raster", action="store_true", help="Also test monochrome ink bounds (requires Pillow/RAQM)")
    args = parser.parse_args()
    excluded = set(args.exclude.split(",")) if args.exclude else set()
    sample_qa(args.assets_dir, excluded, args.ttf_only, args.require_all)
    positioning_qa(args.assets_dir)
    if args.raster:
        raster_qa(args.assets_dir)
    if args.semantic:
        semantic_qa(args.assets_dir, excluded)


if __name__ == "__main__":
    main()
