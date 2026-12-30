#!/usr/bin/env python3
"""SmartOT Chess: algebraic notation -> figurines (calt + COLR).
Piece letters K Q R B N (EN) and K D V S J (CZ) before a square render as
drawn silhouettes (base font has no U+2654-265F). O-O / O-O-O become single
castle glyphs; x capture red, + check / # mate orange. Text untouched."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
import math, os
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.ttGlyphPen import TTGlyphPen
from smartot_helpers import load, glyph_for, add_glyph, composite, rect_glyph, set_colr, rename

INK = (0x1B, 0x1B, 0x2F, 0xFF)
RED = (0xD9, 0x2B, 0x2B, 0xFF)
ORANGE = (0xE8, 0x6E, 0x00, 0xFF)
WHITE = (0xFF, 0xFF, 0xFF, 0xFF)
ADV = 620

def poly(pen, pts):
    pen.moveTo(pts[0])
    for p in pts[1:]: pen.lineTo(p)
    pen.closePath()

def circle(pen, cx, cy, r, n=20):
    poly(pen, [(cx + r*math.cos(2*math.pi*i/n), cy + r*math.sin(2*math.pi*i/n)) for i in range(n)])

def piece_glyph(f, name, kind, cx=310, s=1.0, adv=ADV):
    """Draw a piece centred at cx, scaled s (design box ~460 wide, 720 tall)."""
    def X(v): return cx + (v-310)*s*1.3
    def Y(v): return v*s
    def P(pts): return [(X(x), Y(y)) for x, y in pts]
    pen = TTGlyphPen(None)
    # plinth + stem shared by all
    poly(pen, P([(150,0),(470,0),(440,64),(180,64)]))          # base
    poly(pen, P([(205,64),(415,64),(385,150),(235,150)]))      # stem flare
    slit = None
    if kind == "king":
        poly(pen, P([(215,150),(405,150),(435,470),(185,470)]))       # body
        poly(pen, P([(175,470),(445,470),(445,545),(175,545)]))       # crown band
        poly(pen, P([(282,545),(338,545),(338,600),(395,600),(395,656),
                     (338,656),(338,720),(282,720),(282,656),(225,656),
                     (225,600),(282,600)]))                            # cross
    elif kind == "queen":
        poly(pen, P([(215,150),(405,150),(450,430),(170,430)]))
        poly(pen, P([(160,430),(190,640),(255,500),(310,665),(365,500),
                     (430,640),(460,430)]))                            # crown points
        for bx, by in [(190,665),(310,690),(430,665)]:
            circle(pen, X(bx), Y(by), 26*s)
    elif kind == "rook":
        poly(pen, P([(220,150),(400,150),(415,430),(205,430)]))
        poly(pen, P([(180,430),(440,430),(440,650),(375,650),(375,565),
                     (345,565),(345,650),(275,650),(275,565),(245,565),
                     (245,650),(180,650)]))                            # battlements
    elif kind == "bishop":
        poly(pen, P([(215,150),(405,150),(420,300),(200,300)]))
        # mitre: bulb tapering to a point (polygon approximation)
        pts = []
        for i in range(17):
            t = i/16
            ang = math.pi*t
            w = 125*math.sin(ang)**0.8
            pts.append((310-w, 300+360*t))
        for i in range(16, -1, -1):
            t = i/16
            ang = math.pi*t
            w = 125*math.sin(ang)**0.8
            pts.append((310+w, 300+360*t))
        poly(pen, P(pts))
        circle(pen, X(310), Y(685), 30*s)
        slit = [(X(275),Y(560)),(X(355),Y(430)),(X(390),Y(455)),(X(310),Y(585))]
    elif kind == "knight":
        poly(pen, P([(210,150),(430,150),(455,380),(405,600),(345,720),
                     (300,625),(215,565),(140,475),(205,420),(265,475),
                     (245,320),(215,230)]))                            # horse head, facing left
        slit = None
        # eye as white dot layer
        eye = f"{name}.eye"
        p2 = TTGlyphPen(None); circle(p2, X(300), Y(585), 17*s)
        add_glyph(f, eye, p2.glyph(), adv, lsb=int(X(283)))
        slit = eye
    elif kind == "pawn":
        poly(pen, P([(230,150),(390,150),(365,330),(255,330)]))
        poly(pen, P([(215,330),(405,330),(405,395),(215,395)]))       # collar
        circle(pen, X(310), Y(520), 115*s)
    add_glyph(f, name, pen.glyph(), adv, lsb=int(X(150)))
    extra = None
    if slit and isinstance(slit, list):
        extra = f"{name}.slit"
        p2 = TTGlyphPen(None); poly(p2, slit)
        add_glyph(f, extra, p2.glyph(), adv, lsb=int(min(x for x, y in slit)))
    elif slit:
        extra = slit
    return extra

def build(base_path, out_path, family):
    f = load(base_path)
    layers = {}
    kinds = {"K":"king","Q":"queen","R":"rook","B":"bishop","N":"knight","P":"pawn",
             "D":"queen","V":"rook","S":"bishop","J":"knight"}
    piece_of = {}
    for kind in ["king","queen","rook","bishop","knight","pawn"]:
        name = f"chess.{kind}"
        extra = piece_glyph(f, name, kind)
        layers[name] = [(name, 0)] + ([(extra, 3)] if extra else [])
        piece_of[kind] = name
    # castling: single glyphs, king + rook side by side (narrower than O-O text)
    for name, adv, rook_first in [("chess.castle", 1080, False),
                                  ("chess.castlelong", 1080, True)]:
        # build via two mini piece glyphs composited
        k = f"{name}.k"; r = f"{name}.r"
        kx, rx = (810, 270) if rook_first else (270, 810)
        piece_glyph(f, k, "king", cx=kx, s=0.95, adv=adv)
        piece_glyph(f, r, "rook", cx=rx, s=0.95, adv=adv)
        composite(f, name, [(k, 0, 0), (r, 0, 0)], adv)
        layers[name] = [(k, 0), (r, 0)]
    # red x, orange +/# twins (colour + underline bar)
    def flag_twin(ch, suffix, idx):
        g = glyph_for(f, ch); adv, lsb = f["hmtx"][g]
        bar = f"{g}.{suffix}bar"
        rect_glyph(f, bar, max(0, lsb-6), -90, adv-lsb+6, -55, adv)
        composite(f, f"{g}.{suffix}", [(g, 0, 0), (bar, 0, 0)], adv)
        layers[f"{g}.{suffix}"] = [(g, idx), (bar, idx)]
        return g
    xg = flag_twin("x", "cap", 1)
    plusg = flag_twin("+", "chk", 2)
    hashg = flag_twin("#", "chk", 2)

    files = [glyph_for(f, c) for c in "abcdefgh"]
    ranks = [glyph_for(f, c) for c in "12345678"]
    fea = f"@files = [{' '.join(files)}];\n@ranks = [{' '.join(ranks)}];\n"
    # per-piece nested lookups
    for letter, kind in kinds.items():
        g = glyph_for(f, letter)
        fea += f"lookup piece{letter} {{ sub {g} by {piece_of[kind]}; }} piece{letter};\n"
    fea += f"lookup capX {{ sub {xg} by {xg}.cap; }} capX;\n"
    fea += f"lookup chkPlus {{ sub {plusg} by {plusg}.chk; }} chkPlus;\n"
    fea += f"lookup chkHash {{ sub {hashg} by {hashg}.chk; }} chkHash;\n"
    O, hy = glyph_for(f, "O"), glyph_for(f, "-")
    guard = [glyph_for(f, c) for c in
             "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    fea = "@guard = [" + " ".join(sorted({g for g in guard if g})) + "];\n" + fea
    composite(f, f"{O}.cont", [(O, 0, 0)], f["hmtx"][O][0])
    fea += f"lookup toCont {{ sub {O} by {O}.cont; }} toCont;\n"
    fea += "feature calt {\n"
    # O-O-O-O is not castling: inert O twins break the ligature match
    for i in (0, 2, 4, 6):
        seq = [O, hy, O, hy, O, hy, O]
        pat = " ".join(
            f"{g}' lookup toCont" if j == i
            else (f"[{O} {O}.cont]" if g == O else g)
            for j, g in enumerate(seq))
        fea += f"  lookup ChessProtect{i} {{ sub {pat}; }} ChessProtect{i};\n"
        fea += f"  lookup ChessProtect{i};\n"
    fea += f"  ignore sub @guard {O}' {hy}' {O}' {hy}' {O}';\n"
    fea += f"  ignore sub {O}' {hy}' {O}' {hy}' {O}' {hy};\n"
    fea += f"  ignore sub @guard {O}' {hy}' {O}';\n"
    fea += f"  ignore sub {O}' {hy}' {O}' {hy};\n"
    fea += f"  sub {O} {hy} {O} {hy} {O} by chess.castlelong;\n"
    fea += f"  sub {O} {hy} {O} by chess.castle;\n"
    for letter in kinds:
        g = glyph_for(f, letter)
        # Qxh7, Nf3, Nbd7 (disambiguation file), R1e2 (disambiguation rank)
        tails = [f"{xg} @files @ranks", f"@files {xg} @files @ranks",
                 "@files @files @ranks", "@ranks @files @ranks",
                 "@files @ranks"]
        for tail in tails:
            fea += f"  ignore sub @guard {g}' {tail};\n"
            fea += f"  ignore sub {g}' {tail} @guard;\n"
        for tail in tails:
            fea += f"  sub {g}' lookup piece{letter} {tail};\n"
    # capture x: after a figurine (piece already substituted), after
    # figurine+disambiguation file, or pawn capture exd5
    pieces_cls = " ".join(sorted(set(piece_of.values())))
    fea += f"  sub [{pieces_cls}] {xg}' lookup capX @files @ranks;\n"
    fea += f"  sub [{pieces_cls}] @files {xg}' lookup capX @files @ranks;\n"
    fea += f"  sub @files {xg}' lookup capX @files @ranks;\n"
    # check / mate after a square or castling
    fea += f"  sub @ranks {plusg}' lookup chkPlus;\n"
    fea += f"  sub @ranks {hashg}' lookup chkHash;\n"
    fea += f"  sub chess.castle {plusg}' lookup chkPlus;\n"
    fea += f"  sub chess.castlelong {plusg}' lookup chkPlus;\n"
    fea += f"  sub chess.castle {hashg}' lookup chkHash;\n"
    fea += f"  sub chess.castlelong {hashg}' lookup chkHash;\n"
    # promotion: e8=Q, e8=Q+
    eq = glyph_for(f, "=")
    for letter in kinds:
        g = glyph_for(f, letter)
        fea += f"  sub @ranks {eq} {g}' lookup piece{letter};\n"
    fea += "} calt;\n"
    addOpenTypeFeaturesFromString(f, fea)
    set_colr(f, layers, [INK, RED, ORANGE, WHITE])
    rename(f, family)
    f.save(out_path)
    return out_path

SAMPLES = ["Nf3 d5 2. c4 e6 3. Nc3 Nf6",
           "Qxh7+ Kf8  exd5",
           "O-O  O-O-O  Qh5#",
           "Jf3 d5 2. c4 e6 3. Sc4 Vc6"]
VIDEO = ["Nf3 d5 2. c4 e6", "Qxh7+ Kf8  O-O"]


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Chess")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Chess.ttf"))
    ap.add_argument("--family", default="SmartOT Chess")
    args = ap.parse_args()
    print(build(args.base, args.out, args.family))
