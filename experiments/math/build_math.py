#!/usr/bin/env python3
"""SmartOT Math: guess the result after =; red while wrong, green when right.
Pattern-matched arithmetic facts (+ - operands 0-20, x operands 0-12,
exact division with divisor 1-12 and quotient 0-12) plus column-by-column verification with carry/borrow state
glyphs for + and - with a single-digit operand against a number of up to
5 digits (either side for +), and for x by a single digit against a
2-5 digit number (either side, answer the same length or one digit
longer). Spacing variants: none and full spaces around operator and =
for the facts; the column modes (+, -, x) need full spaces, and large
multiplication is recognised with the letter x only (* and the
multiplication sign stay with the facts table). Text layer untouched.

How large multiplication works without enumerating every product: each
answer digit is first marked with the large-operand digit in its column
(.ma<a> variants, one pattern family per operand/answer length), then
the single-digit multiplier's value is propagated rightwards through
the operator, = and answer (.mb<b> / .ma<a>b<b> variants), and finally
the columns are verified right to left: the units column checks
a*b, each higher column checks a*b+carry-in, and a correct digit
becomes a green .m<carry-out> state glyph that the next column reads.
A digit that fails its column (and everything above it) stays red; a
non-zero final carry is cleaned to red by MathClean, so a short answer
such as 1508 x 9 = 3572 is not all green. The transition table is
shared by every length, which keeps the font a reasonable size.

Column + and - need the same boundary discipline as multiplication:
without it a shorter shape matches shifted inside a longer expression
(the tens digit of 259 + 7 = 266 checked as the units of 59 + 7 = 66,
the leading 1 of 2 + 9 = 11 checked as a one-digit answer), poisoning
the carry state so correct answers stay red and some wrong ones go
green. Each column shape therefore carries ignore guards for a
guard glyph before the first operand and after the answer, emitted
longest shape first like MathMulMark. Subtraction with an answer one
digit shorter than the operand (100 - 1 = 99) additionally requires
the top operand digit to equal the borrow out of the top answer
column, so 822 - 9 = 13 does not verify. Before the facts lookup,
digits glued to a preceding digit, letter, sign or similar are marked
.gd (ink) so a fact cannot match the tail of a longer number
(17 + 5 = 12), while later operand digits are expected in .gd form;
the facts context also accepts column-verified state glyphs for the
neighbouring result digits, since the column lookups may already
have greened part of a fact's answer (20 + 20 = 40). Explicit
subtable breaks keep the big lookups under the 64K subtable-offset
limit instead of relying on feaLib's overflow splitting (which was
benign but noisy and slow)."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "src"))
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from smartot_helpers import load, glyph_for, composite, set_colr, rename

RED=(0xD9,0x2B,0x2B,0xFF); GREEN=(0x0E,0x7A,0x3D,0xFF)

def build_math(base_path, out_path, family):
    f=load(base_path)
    digits=[glyph_for(f,str(d)) for d in range(10)]
    twins={}
    for d in range(10):
        for suffix in ("red","green"):
            name=f"{digits[d]}.{suffix}"
            composite(f,name,[(digits[d],0,0)],f["hmtx"][digits[d]][0])
            twins[(d,suffix)]=name
    minus=glyph_for(f,"-"); space=glyph_for(f," ")
    for suffix in ("red","green"):
        composite(f,f"{minus}.{suffix}",[(minus,0,0)],f["hmtx"][minus][0])
    for d in range(10):
        for suffix in ["g0","g1","bad"]+[f"m{c}" for c in range(9)]:
            composite(f,f"{digits[d]}.{suffix}",[(digits[d],0,0)],f["hmtx"][digits[d]][0])
    # multiplication state variants: answer digit marked with its column's
    # large-operand digit (.ma<a>), then also with the multiplier
    # (.ma<a>b<b>); both stay red until the column check passes.
    # .mb<b> variants carry the multiplier value through the expression
    # (ink, so the operands/operator look unchanged).
    for d in range(10):
        for a in range(10):
            composite(f,f"{digits[d]}.ma{a}",[(digits[d],0,0)],f["hmtx"][digits[d]][0])
            for b in range(10):
                composite(f,f"{digits[d]}.ma{a}b{b}",[(digits[d],0,0)],f["hmtx"][digits[d]][0])
    layers={}
    for d in range(10):
        layers[twins[(d,"red")]]=[(twins[(d,"red")],0)]
        layers[twins[(d,"green")]]=[(twins[(d,"green")],1)]
    layers[f"{minus}.red"]=[(f"{minus}.red",0)]
    layers[f"{minus}.green"]=[(f"{minus}.green",1)]
    for d in range(10):
        for suffix in ["g0","g1"]+[f"m{c}" for c in range(9)]:
            layers[f"{digits[d]}.{suffix}"]=[(f"{digits[d]}.{suffix}",1)]
        layers[f"{digits[d]}.bad"]=[(f"{digits[d]}.bad",0)]
        for a in range(10):
            layers[f"{digits[d]}.ma{a}"]=[(f"{digits[d]}.ma{a}",0)]
            for b in range(10):
                layers[f"{digits[d]}.ma{a}b{b}"]=[(f"{digits[d]}.ma{a}b{b}",0)]
    eq=glyph_for(f,"=")
    ops={"+":glyph_for(f,"+"),"-":minus,"x":glyph_for(f,"x"),
         "*":glyph_for(f,"*"),"/":glyph_for(f,"/"),"×":glyph_for(f,"×"),"÷":glyph_for(f,"÷")}
    for g in digits+[space,ops["x"],eq]:
        for b in range(10):
            composite(f,f"{g}.mb{b}",[(g,0,0)],f["hmtx"][g][0])
    # .gd variants (ink): a digit glued to a preceding digit, letter,
    # sign or similar, marked before the facts lookup so a fact cannot
    # match the tail of a longer number; sign/operator .gd variants
    # mark a sign that is not preceded by a digit (so not an operator
    # between operands), which then glues the following digit.
    gd=[f"{digits[d]}.gd" for d in range(10)]
    for d in range(10):
        composite(f,gd[d],[(digits[d],0,0)],f["hmtx"][digits[d]][0])
    sign_glyphs=[minus,ops["+"],ops["*"],ops["/"],ops["×"],ops["÷"],ops["x"]]
    for g in sign_glyphs:
        composite(f,f"{g}.gd",[(g,0,0)],f["hmtx"][g][0])
    period=glyph_for(f,"."); comma=glyph_for(f,",")
    reds=[twins[(d,"red")] for d in range(10)]
    def cls(name,glyphs): return f"@{name} = [{' '.join(glyphs)}];\n"
    fea=cls("DIG",digits)+cls("RED",reds)
    state_glyphs=[f"{digits[d]}.{sfx}" for d in range(10) for sfx in ["g0","g1","bad"]+[f"m{c}" for c in range(9)]]
    fea+=cls("STATE",reds+state_glyphs)
    fea+=cls("G0",[f"{digits[d]}.g0" for d in range(10)])+cls("G1",[f"{digits[d]}.g1" for d in range(10)])
    for c in range(9): fea+=cls(f"M{c}",[f"{digits[d]}.m{c}" for d in range(10)])
    fea+=cls("BAD",[f"{digits[d]}.bad" for d in range(10)])
    ma=[f"{digits[d]}.ma{a}" for d in range(10) for a in range(10)]
    mab=[f"{digits[d]}.ma{a}b{b}" for d in range(10) for a in range(10) for b in range(10)]
    fea+=cls("MA",ma)+cls("MAB",mab)+cls("MRES",reds+ma)
    letters=[glyph_for(f,ch) for ch in
             "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    mguard=digits+reds+ma+mab+letters+state_glyphs
    fea+=cls("MGUARD",mguard)
    # guard before an expression: also a sign, operator, = or decimal
    # point glued to the first operand digit blocks the shape. (Not
    # used after an answer, where a full stop must still allow green.)
    fea+=cls("GUARDB",mguard+[minus,f"{minus}.red",eq,ops["+"],ops["*"],
                              ops["/"],ops["×"],ops["÷"],period,comma])
    fea+=cls("LETTERS",letters)
    fea+=cls("DIGLIKE",digits+gd+reds+ma+mab+state_glyphs)
    fea+=cls("MARKGUARD",digits+gd+reds+ma+mab+state_glyphs+
             [g for g in letters if g!=ops["x"]]+
             [period,comma,eq]+[f"{g}.gd" for g in sign_glyphs])
    fea+=cls("COLOURED",reds+[twins[(d,"green")] for d in range(10)]+
             ma+mab+state_glyphs+[f"{minus}.red",f"{minus}.green"])
    for b in range(10):
        fea+=cls(f"MBDIG{b}",[f"{digits[d]}.mb{b}" for d in range(10)])
        fea+=cls(f"MB{b}",[f"{digits[d]}.mb{b}" for d in range(10)]+
                 [f"{space}.mb{b}",f"{ops['x']}.mb{b}",f"{eq}.mb{b}"]+
                 [f"{digits[d]}.ma{a}b{b}" for d in range(10) for a in range(10)])
    # nested single-substitution lookups that stamp the multiplier value
    # onto the glyph the propagation rule matched
    for b in range(10):
        fea+=f"lookup MathToB{b} {{\n"
        for g in [space,ops["x"],eq]+digits:
            fea+=f"  sub {g} by {g}.mb{b};\n"
        for d in range(10):
            for a in range(10):
                fea+=f"  sub {digits[d]}.ma{a} by {digits[d]}.ma{a}b{b};\n"
        fea+=f"}} MathToB{b};\n"
    fea+="feature calt {\n  lookup MathRed {\n"
    redclass="@RED"
    for pre in ([eq],[eq,space]):
        p=" ".join(pre)
        fea+=f"    sub {p} {minus}' by {minus}.red;\n"
        for nback in range(8):
            back=" ".join([redclass]*nback)
            for d in range(10):
                fea+=f"    sub {p} {back+' ' if back else ''}{digits[d]}' by {twins[(d,'red')]};\n"
                fea+=f"    sub {p} {minus}.red {back+' ' if back else ''}{digits[d]}' by {twins[(d,'red')]};\n"
    fea+="  } MathRed;\n"
    digclass="@DIG"
    stateclass="@STATE"
    def pattern(la,lc,spaced,op_glyph,large_first,k,a_digit,b_digit,c_digit,prev_state,target,top_token=None):
        sp=[space] if spaced else []
        def operand(length,is_large):
            toks=[]
            for i in range(length):
                pos=length-1-i
                if is_large and top_token is not None and pos==la-1: toks.append(top_token)
                elif is_large and pos==k and a_digit is not None: toks.append(digits[a_digit])
                elif is_large: toks.append(digclass)
                else: toks.append(digits[b_digit] if b_digit is not None else digclass)
            return toks
        left=operand(la,True) if large_first else operand(1,False)
        right=operand(1,False) if large_first else operand(la,True)
        toks=left+sp+[op_glyph]+sp+right+sp+[eq]+sp
        for i in range(lc):
            pos=lc-1-i
            if pos==k: toks.append(twins[(c_digit,"red")]+"'")
            elif pos==k-1 and prev_state: toks.append(prev_state)
            else: toks.append(stateclass)
        return "    sub "+" ".join(toks)+f" by {target};\n"
    def shape_guards(la,lc,op_glyph,large_first,k):
        # ignore rules stopping this shape matching shifted inside a
        # longer expression: a guard glyph glued before the first
        # operand, or after the answer, blocks the shape. Emitted
        # longest shape first (the loop order below), so a valid
        # longer shape has already claimed its digits before a
        # shorter shape's guard is tried at the same position.
        large=[digclass]*la
        left=large if large_first else [digclass]
        right=[digclass] if large_first else large
        toks=left+[space,op_glyph,space]+right+[space,eq,space]
        for i in range(lc):
            pos=lc-1-i
            toks.append(redclass+"'" if pos==k else stateclass)
        body=" ".join(toks)
        # a decimal point/comma glued to the answer (266.5) also blocks,
        # while a sentence full stop or comma still allows green
        return (f"    ignore sub @GUARDB {body};\n"
                f"    ignore sub {body} @MGUARD;\n"
                f"    ignore sub {body} {period} @DIG;\n"
                f"    ignore sub {body} {comma} @DIG;\n")
    def column_lookups(name,op_glyph,large_first_options,max_la,step):
        out=""
        for k in range(max_la+1):
            out+=f"  lookup {name}{k} {{\n"
            nrules=0
            for la in range(max_la,0,-1):
                for lc in ((la+1,la) if name=="MathColAdd" else (la,la-1)):
                    if lc<1 or k>lc-1: continue
                    for large_first in large_first_options:
                        if nrules>=300:
                            out+="    subtable;\n"; nrules=0
                        out+=shape_guards(la,lc,op_glyph,large_first,k)
                        nrules+=2
                        a_options=range(10) if k<la else [None]
                        for a_digit in a_options:
                            b_options=range(10) if k==0 else [None]
                            for b_digit in b_options:
                                carry_ins=[0] if k==0 else range(2)
                                for carry_in in carry_ins:
                                    r=step(k,a_digit,b_digit,carry_in)
                                    if r is None: continue
                                    c_digit,carry_out=r
                                    target=f"{digits[c_digit]}.g{carry_out}"
                                    top_token=None
                                    if name=="MathColSub" and lc==la-1 and k==lc-1:
                                        # top answer column of a shorter
                                        # answer: the borrow out must be
                                        # absorbed by the top operand
                                        # digit (100 - 1 = 99), otherwise
                                        # the digit stays red
                                        # (822 - 9 = 13). The borrow is
                                        # resolved, so the state is g0
                                        # and MathClean leaves it green.
                                        top_token=digits[carry_out]
                                        target=f"{digits[c_digit]}.g0"
                                    prev=f"@G{carry_in}" if k>0 else None
                                    out+=pattern(la,lc,True,op_glyph,large_first,k,a_digit,b_digit,c_digit,prev,target,top_token)
                                    nrules+=1
            out+=f"  }} {name}{k};\n"
        return out
    def step_add(k,a,b,carry):
        total=(a or 0)+(b if k==0 else 0)+carry
        return (total%10,total//10)
    def step_sub(k,a,b,borrow):
        diff=(a or 0)-(b if k==0 else 0)-borrow
        return (diff%10,1 if diff<0 else 0)
    def step_mul(k,a,b,carry):
        total=(a or 0)*b+carry
        return (total%10,total//10)
    fea+=column_lookups("MathColAdd",ops["+"],[True,False],5,step_add)
    fea+=column_lookups("MathColSub",ops["-"],[True],5,step_sub)
    # --- large multiplication: single digit x 2-5 digits, spaced, "x" ---
    # 1. mark each answer digit with its column's large-operand digit.
    #    Shapes are emitted longest first; an ignore guard per shape
    #    stops a shorter shape matching the tail of a longer operand
    #    (e.g. the last 5 digits of a 6-digit operand), while the
    #    longer shape's own rules, already tried, win for valid input.
    mul_rules=0
    fea+="  lookup MathMulMark {\n"
    for la in range(5,1,-1):
        for lc in (la+1,la):
            for large_first in (True,False):
                def mul_pattern(k,a_digit,c_digit):
                    large=[]
                    for i in range(la):
                        pos=la-1-i
                        large.append(digits[a_digit]
                                     if pos==k and a_digit is not None
                                     else digclass)
                    left=large if large_first else [digclass]
                    right=[digclass] if large_first else large
                    toks=left+[space,ops["x"],space]+right+[space,eq,space]
                    for i in range(lc):
                        pos=lc-1-i
                        toks.append(twins[(c_digit,"red")]+"'"
                                    if pos==k and c_digit is not None
                                    else "@MRES" if c_digit is not None
                                    else "@RED'" if pos==k else "@MRES")
                    return " ".join(toks)
                for k in range(lc):
                    fea+=f"    ignore sub @GUARDB {mul_pattern(k,None,None)};\n"
                    mul_rules+=1
                for k in range(lc):
                    for a_digit in (range(10) if k<la else [None]):
                        for c_digit in range(10):
                            target=f"{digits[c_digit]}.ma{a_digit or 0}"
                            fea+=f"    sub {mul_pattern(k,a_digit,c_digit)} by {target};\n"
                            mul_rules+=1
    fea+="  } MathMulMark;\n"
    # 2. seed the multiplier digit with its value, then propagate that
    #    value rightwards through the rest of the expression into the
    #    answer digits. Lookaheads keep propagation inside the sum.
    fea+="  lookup MathMulSeed {\n"
    for b in range(10):
        fea+=(f"    sub {ops['x']} {space} {digits[b]}' {space} {eq} "
              f"{space} @MA by {digits[b]}.mb{b};\n")
        for la in range(2,6):
            large=" ".join([digclass]*la)
            fea+=(f"    sub {digits[b]}' {space} {ops['x']} {space} "
                  f"{large} {space} {eq} {space} @MA "
                  f"by {digits[b]}.mb{b};\n")
    fea+="  } MathMulSeed;\n"
    fea+="  lookup MathMulProp {\n"
    for b in range(10):
        to=f"lookup MathToB{b}"
        fea+=f"    sub @MBDIG{b} {space}' {to} {eq} {space} @MA;\n"
        fea+=f"    sub {space}.mb{b} {eq}' {to} {space} @MA;\n"
        fea+=f"    sub {eq}.mb{b} {space}' {to} @MA;\n"
        fea+=f"    sub @MB{b} @MA' {to};\n"
        fea+=f"    sub {digits[b]}.mb{b} {space}' {to} {ops['x']} {space} @DIG;\n"
        fea+=f"    sub {space}.mb{b} {ops['x']}' {to} {space} @DIG;\n"
        fea+=f"    sub {ops['x']}.mb{b} {space}' {to} @DIG;\n"
        fea+=f"    sub @MB{b} @DIG' {to} @DIG;\n"
        fea+=f"    sub @MB{b} @DIG' {to} {space} {eq} {space} @MA;\n"
    fea+="  } MathMulProp;\n"
    # the multiplier value now lives in the answer digits, so restore
    # the operands/operator to plain glyphs (MathClean below expects a
    # plain "= " before a leading carry digit)
    fea+="  lookup MathMulUnmark {\n"
    for b in range(10):
        for g in [space,ops["x"],eq]+digits:
            fea+=f"    sub {g}.mb{b} by {g};\n"
    fea+="  } MathMulUnmark;\n"
    # 3. verify columns right to left. The units column has carry-in 0
    #    and must not be glued to a further digit/letter (extra answer
    #    digit); each step pass then checks one more column, reading
    #    the carry-out state glyph to its right. Carry-in never
    #    exceeds b-1, which prunes unreachable transitions.
    fea+="  lookup MathMulCol0 {\n"
    fea+="    ignore sub @MAB' @MGUARD;\n"
    fea+=f"    ignore sub @MAB' {period} @DIG;\n"
    fea+=f"    ignore sub @MAB' {comma} @DIG;\n"
    # a zero multiplier's answer is a single 0, shorter than any column
    # shape (the padded 0000 form goes through the columns as usual)
    for la in range(2,6):
        large=" ".join([digclass]*la)
        fea+=(f"    sub {digits[0]} {space} {ops['x']} {space} {large} "
              f"{space} {eq} {space} {twins[(0,'red')]}' "
              f"by {twins[(0,'green')]};\n")
        fea+=(f"    sub {large} {space} {ops['x']} {space} {digits[0]} "
              f"{space} {eq} {space} {twins[(0,'red')]}' "
              f"by {twins[(0,'green')]};\n")
    for a_digit in range(10):
        for b in range(10):
            c_digit,carry_out=step_mul(0,a_digit,b,0)
            fea+=(f"    sub {digits[c_digit]}.ma{a_digit}b{b}' "
                  f"by {digits[c_digit]}.m{carry_out};\n")
    fea+="  } MathMulCol0;\n"
    for step_no in range(1,6):
        fea+=f"  lookup MathMulCol{step_no} {{\n"
        for a_digit in range(10):
            for b in range(10):
                for carry_in in range(max(b,1)):
                    c_digit,carry_out=step_mul(1,a_digit,b,carry_in)
                    fea+=(f"    sub {digits[c_digit]}.ma{a_digit}b{b}' "
                          f"@M{carry_in} by {digits[c_digit]}.m{carry_out};\n")
        fea+=f"  }} MathMulCol{step_no};\n"
    print("mul mark rules",mul_rules)
    badclass="@BAD"
    for pos in range(8):
        fea+=f"  lookup MathClean{pos} {{\n"
        for pre in ([eq],[eq,space]):
            p=" ".join(pre)
            if pos==0:
                for d in range(10):
                    for sfx in ("g1",)+tuple(f"m{c}" for c in range(1,9)):
                        fea+=f"    sub {p} {digits[d]}.{sfx}' by {digits[d]}.bad;\n"
            else:
                back=" ".join([badclass]*pos)
                for d in range(10):
                    for sfx in ("g0","g1")+tuple(f"m{c}" for c in range(9)):
                        fea+=f"    sub {p} {back} {digits[d]}.{sfx}' by {digits[d]}.bad;\n"
        fea+=f"  }} MathClean{pos};\n"
    # mark signs that are not operators between operands (not preceded
    # by a digit), then mark digits glued to a preceding digit, letter,
    # sign or similar as .gd, so the facts below cannot match the tail
    # of a longer number or a signed operand (17 + 5 = 12, -7 + 5 = 12).
    # Later operand digits are expected in .gd form. A red answer digit
    # glued to a following letter is poisoned to .bad.
    fea+="  lookup MathSignMark {\n"
    for g in sign_glyphs:
        fea+=f"    ignore sub @DIGLIKE {g}' @DIG;\n"
        fea+=f"    sub {g}' @DIG by {g}.gd;\n"
    fea+="  } MathSignMark;\n"
    fea+="  lookup MathGuardMark {\n"
    for d in range(10):
        fea+=f"    sub @MARKGUARD {digits[d]}' by {gd[d]};\n"
    for d in range(10):
        fea+=f"    sub {twins[(d,'red')]}' @LETTERS by {digits[d]}.bad;\n"
        fea+=f"    sub {twins[(d,'red')]}' {period} @DIG by {digits[d]}.bad;\n"
        fea+=f"    sub {twins[(d,'red')]}' {comma} @DIG by {digits[d]}.bad;\n"
    fea+="  } MathGuardMark;\n"
    def num_glyphs(n):
        # first operand digit plain (unguarded), later digits .gd
        return [digits[int(ch)] if i==0 else gd[int(ch)]
                for i,ch in enumerate(str(n))]
    def result_glyphs(r):
        return [f"{minus}.red" if ch=="-" else twins[(int(ch),"red")] for ch in str(r)]
    def green_of(g): return g.replace(".red",".green")
    def result_class(g):
        # neighbouring result digits may already be green, either from
        # an earlier digit of this fact or from the column lookups
        if g==f"{minus}.red": return f"[{minus}.red {minus}.green]"
        for i in range(10):
            if g==twins[(i,"red")]:
                variants=[twins[(i,"red")],twins[(i,"green")],
                          f"{digits[i]}.g0",f"{digits[i]}.g1"]+\
                         [f"{digits[i]}.m{c}" for c in range(9)]
                return "["+" ".join(variants)+"]"
        raise ValueError(g)
    facts=[]
    for a in range(21):
        for b in range(21):
            facts.append((a,"+",b,a+b)); facts.append((a,"-",b,a-b))
    for a in range(13):
        for b in range(13):
            for op in ("x","*","×"): facts.append((a,op,b,a*b))
    for b in range(1,13):
        for q in range(13):
            for op in ("/","÷"): facts.append((b*q,op,b,q))
    # Facts are split into all-but-last result digit rules and
    # last-digit rules, with a marking lookup between them: a red
    # digit still followed by a coloured digit is an extra answer
    # digit beyond the fact's result (4 + 1 = 55, 13 + 3 = 166), so
    # it is poisoned to .bad before the last-digit rules can green
    # it. Earlier result digits have already greened by then, and a
    # correct last digit is followed by space, punctuation or the
    # end of the text, never by a coloured digit.
    first_rules=[]; last_rules=[]
    for a,op,b,r in facts:
        rg=result_glyphs(r)
        for spaced in (False,True):
            expr=num_glyphs(a)+([space] if spaced else [])+[ops[op]]+([space] if spaced else [])+num_glyphs(b)+([space] if spaced else [])+[eq]+([space] if spaced else [])
            for i,g in enumerate(rg):
                prev=[result_class(x) for x in rg[:i]]
                back=" ".join(expr+prev)
                look=" ".join(result_class(x) for x in rg[i+1:])
                rule=f"    sub {back} {g}' {look} by {green_of(g)};\n" if look else f"    sub {back} {g}' by {green_of(g)};\n"
                (last_rules if i==len(rg)-1 else first_rules).append(rule)
    def emit_lookup(name,rules):
        out=f"  lookup {name} {{\n"
        for i,rule in enumerate(rules):
            if i and i%1000==0:
                out+="    subtable;\n"
            out+=rule
        return out+f"  }} {name};\n"
    fea+=emit_lookup("MathGreenFirst",first_rules)
    fea+="  lookup MathExtraMark {\n"
    for d in range(10):
        fea+=f"    sub {twins[(d,'red')]}' @COLOURED by {digits[d]}.bad;\n"
    fea+="  } MathExtraMark;\n"
    fea+=emit_lookup("MathGreenLast",last_rules)
    fea+="} calt;\n"
    print("green rules",len(first_rules)+len(last_rules))
    addOpenTypeFeaturesFromString(f,fea)
    set_colr(f,layers,[RED,GREEN])
    rename(f,family)
    f.save(out_path)
    return out_path


if __name__ == "__main__":
    import argparse
    _here = _os.path.dirname(_os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Build SmartOT Math")
    ap.add_argument("--base", default=_os.path.join(_here, "..", "..", "base", "SmartOT-Base.ttf"))
    ap.add_argument("--out", default=_os.path.join(_here, "SmartOT-Math.ttf"))
    ap.add_argument("--family", default="SmartOT Math")
    args = ap.parse_args()
    print(build_math(args.base, args.out, args.family))
