#!/usr/bin/env python3
"""gen_below_pairs.py - write below-pairs.fea, which arranges a Hebrew letter's below marks.

USAGE
    python3 gen_below_pairs.py BUILT.otf OUT.fea [--qof-left N] [--stack HEX,HEX] [--slant DEG] [--kaf-out FILE]
    python3 gen_below_pairs.py -h

    BUILT.otf   a font built from EruditioRegular.sfd (only its mark outlines are read)
    OUT.fea     where to write the feature file (normally this folder's below-pairs.fea)
    --qof-left N    how far left of qof's below anchor a group of marks may start, in font units
                    (default 145, Regular and Bold; the Italic's qof takes 109)
    --stack HEX,..  more letters whose second mark goes under the first, as under the narrow letters
                    (the Italic: 05DC,05E7, its lamed and qof, which are too narrow for two side by
                    side; two vowels on a lamed, as in Jerusalem, still stand side by
                    side). A stacked qof moves a wide lone vowel (a hataf) right, clear of the descender
    --slant DEG     the slant of an italic (the Italic: 11): a mark under another goes down along the
                    slant, and yetiv and dehi stand under the letter's right edge as slanted (default 0)
    --kaf-out FILE  where to write the final-kaf rules (default: kaf-dagesh.fea beside OUT.fea)

EXAMPLE (from the repository root)
    fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
    python3 family/source/features/hebrew/gen_below_pairs.py \
        family/build/EruditioRegular.otf family/source/features/hebrew/below-pairs.fea
    fontforge -lang=py -script family/source/build.py --config family/source/build-config.json

    Run it again after changing the outline of any below mark, a letter's below anchor, or SIDE,
    GAP, QOF_X, QOF_LEFT or KAF, so the moves below match.

WHAT IT DOES
    Every below mark (vowel, meteg, below accent) is attached to its letter by the SFD's HebrewMark
    lookup; none is attached to another mark. The contextual lookups written here then give each
    mark of a letter its own final move, so the result does not depend on whether a text engine
    carries one mark's move on to marks attached to it (HarfBuzz does, Word does not):
      most letters    side by side from right to left, SIDE apart, the group centred under the
                      letter (the dotted circle, U+25CC, is treated as one of these)
      narrow letters  (gimel, vav, zayin, yod, nun, final nun, and their dagesh forms) no room
                      beside: each further mark goes under the one before it, GAP apart
      qof             side by side, moved so the group starts QOF_LEFT units from the left, clear
                      of the descender
      final kaf       the vowel stays inside the letter (with a dagesh, kaf-dagesh.fea drops it
                      below the dagesh in Regular); the next mark goes under it at the usual
                      height, a third beside that
    The moves are added up from three lookups: HebBelowShift moves the whole group (centring, qof),
    HebBelowSecond places the second mark against the first (and the third with it), HebBelowThird
    places the third against the second.
    Yetiv and dehi (the prepositive below accents) are placed apart from that group, as Taamey D,
    SBL Hebrew and the Bomberg print place them: the accent's right edge under the letter's right
    edge. They stand on a word's first letter, so the space to the right is free: where the letter's
    vowel would come within YGAP of the accent (narrow letters, ayin, qof), the accent moves right
    to leave YGAP and the vowel stays where it is. Geresh muqdam, the prepositive above accent, is
    placed the same way above the letter: its right edge over the letter's right edge, then moved
    right clear of another mark above it (revia, the shin dot). Where two or three marks come before
    dehi or yetiv (a vowel and meteg, or MAM's hataf + ZWJ + meteg), the clearance is measured with
    HarfBuzz on the built font. A dehi repeated mid-word (MAM marks the stress so) on a narrow letter
    goes centred under the vowel; on a final letter, left of the vowel and clear of the descender.
    Qamats (qamats qatan, hataf qamats) beside atnah is the one pair set SIDE apart ink to ink rather than box to
    box: atnah's arm fits under the end of qamats's bar, so the pair comes closer (TUCK) and is
    centred as the narrower group it makes.
    Widths are grouped to Q units and the centring moves rounded to R units, to keep the lookups few.
"""
import os, sys
OPT={"--qof-left":"145","--stack":"","--slant":"0","--kaf-out":""}
if "-h" in sys.argv or "--help" in sys.argv: print(__doc__); sys.exit(0)
for o in OPT:
    if o in sys.argv[:-1]: i=sys.argv.index(o); OPT[o]=sys.argv[i+1]; del sys.argv[i:i+2]
if len(sys.argv)!=3: print(__doc__); sys.exit(2)
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
SIDE=40; GAP=50; Q=10; R=10; QOF_X=370; QOF_LEFT=QOF_X-int(OPT["--qof-left"]); KAF=(250,440)     # only QOF_LEFT-QOF_X is used
KAF_VOWEL_DOWN=140  # final kaf with a dagesh: the vowel moves down this far, below the dagesh (there is no room above it)
KAF_QUBUTS_DOWN=40  # qubuts is already clear of the dagesh; a long drop would hit the mark under the letter
U=lambda u:"uni%04X"%u
BELOW=[U(u) for u in (0x05B0,0x05B1,0x05B2,0x05B3,0x05B4,0x05B5,0x05B6,0x05B7,0x05B8,0x05BB,0x05C7,0x05C5,
                      0x0591,0x05A2,0x0596,0x059B,0x05A3,0x05A4,0x05A5,0x05A6,0x05A7,0x05AA,0x05BD)]
VOWELS=[U(u) for u in (0x05B0,0x05B1,0x05B2,0x05B3,0x05B4,0x05B5,0x05B6,0x05B7,0x05B8,0x05BB,0x05C7)]; DAGESH=U(0x05BC)
YET=U(0x059A); YGAP=30      # yetiv: at the letter's right edge, YGAP clear of the vowel
f=TTFont(sys.argv[1]); gs=f.getGlyphSet(); cm=f.getBestCmap()
NARROW=[cm[u] for u in (0x05D2,0x05D5,0x05D6,0x05D9,0x05E0,0x05DF,0xFB32,0xFB35,0xFB36,0xFB39,0xFB40,0xFB4B,0xFB1D)]
QOF=[cm[0x05E7],cm[0xFB47]]; QOFSTACK=[]
STACK={int(h,16) for h in OPT["--stack"].split(",") if h}
if STACK:
    STACK|={{0x05DC:0xFB3C,0x05E7:0xFB47}.get(u,u) for u in STACK}          # and the forms with a dagesh
    NARROW+=[cm[u] for u in sorted(STACK) if u in cm]
    if 0x05E7 in STACK: QOFSTACK=QOF; QOF=[]
FKAF=[cm[0x05DA],cm[0xFB3A]]
ALL={cm[u] for u in list(range(0x05D0,0x05EB))+list(range(0x05F0,0x05F3))+list(range(0xFB1D,0xFB50))+[0x25CC] if u in cm}   # 25CC: dotted circle
ALL|={g for g in ("uni05E2.short",) if g in f.getGlyphOrder()}               # unencoded alternates
CENTRE=sorted(ALL-set(NARROW)-set(QOF)-set(FKAF))
PRE=[U(u) for u in (0x059A,0x05AD,0x059D) if u in cm]   # prepositive accents: yetiv, dehi, geresh muqdam
PRE_ABOVE={U(0x059D)}                                    # above the letter: no vowel to keep clear of
def below_anchor(n,m=None):  # x of the letter's hb_below anchor (or of mark m's own anchor), from GPOS
    m=m or YET
    for lk in f["GPOS"].table.LookupList.Lookup:
        for st in lk.SubTable:
            st=getattr(st,"ExtSubTable",st)
            if getattr(st,"Format",0)!=1 or type(st).__name__!="MarkBasePos": continue
            mc=st.MarkCoverage.glyphs
            if m not in mc or (n is not None and n not in st.BaseCoverage.glyphs): continue
            rec=st.MarkArray.MarkRecord[mc.index(m)]
            if m!=YET: return rec.MarkAnchor.XCoordinate
            cls=rec.Class
            a=st.BaseArray.BaseRecord[st.BaseCoverage.glyphs.index(n)].BaseAnchor[cls]
            return a.XCoordinate
def bbox(n): b=BoundsPen(gs); gs[n].draw(b); return b.bounds
import math
TAN=math.tan(math.radians(float(OPT["--slant"])))
def width(n): b=bbox(n); return b[2]-b[0]
rnd=lambda v: R*round(v/R)
# each mark's extent relative to the point where it attaches to the letter (its own hb_below anchor)
AX={n:below_anchor(None,n) or 0 for n in BELOW}
def ext(n): x0,y0,x1,y1=bbox(n); a=AX[n]; return round(x0-a),round(y0),round(x1-a),round(y1)
E={n:ext(n) for n in BELOW}
B={n:bbox(n) for n in BELOW}
L={n:E[n][0] for n in BELOW}; RT={n:E[n][2] for n in BELOW}; CC={n:round((E[n][0]+E[n][2])/2) for n in BELOW}
CB={n:round(CC[n]-TAN*(E[n][3]-E[n][1])/2) for n in BELOW}; CT={n:round(CC[n]+TAN*(E[n][3]-E[n][1])/2) for n in BELOW}  # the mark's (slanted) axis at its bottom and top
W={n:Q*round(width(n)/Q) for n in BELOW}
def classes(key):        # marks grouped by a value: {value: [marks]}
    g={}
    for n in BELOW: g.setdefault(key(n),[]).append(n)
    return g
WG=classes(lambda n:W[n]); ws=sorted(WG)
centre=lambda *w: rnd((sum(w)+SIDE*len(w))/2)
def qof(w1,*rest):       # move the first mark so the last one's left edge is at QOF_LEFT
    s=QOF_LEFT-QOF_X+w1/2+sum(rest)+SIDE*len(rest)
    return max(rnd(s), centre(*rest))
CLS={}                   # class definitions: name -> marks
def cls(prefix,v,marks):
    name=f"@HebB{prefix}{v}".replace("-","m").replace(",","_").replace("(","").replace(")","").replace(" ","")
    CLS[name]=sorted(marks); return name
MOVES=set()
def mv(dx,dy=0):
    MOVES.add((dx,dy)); return f"HebMove_{dx}_{dy}".replace("_-","_m")
# Qamats (qamats qatan, hataf qamats) beside atnah: qamats's bar is high and its stem central, so atnah's arm
# fits under the bar's end. The pair is set SIDE apart ink to ink, not box to box: TUCK[(first,
# second)] is how much closer the second comes than the usual rule puts it.
from fontTools.pens.recordingPen import RecordingPen
def ink(n):              # points along the outline, relative to the mark's own anchor
    r=RecordingPen(); gs[n].draw(r); pts=[]; cur=None
    for op,a in r.value:
        if op=="moveTo": cur=a[0]; pts.append(cur)
        elif op in ("lineTo","curveToOne","curveTo"):
            c=[cur]+list(a)
            for t in [i/24 for i in range(1,25)]:
                if len(c)==2: x=c[0][0]*(1-t)+c[1][0]*t; y=c[0][1]*(1-t)+c[1][1]*t
                else: x,y=[sum(k*(1-t)**(3-i)*t**i*c[i][d] for i,k in enumerate((1,3,3,1))) for d in (0,1)]
                pts.append((x,y))
            cur=a[-1]
    return [(x-AX[n],y) for x,y in pts]
def tuck(m1,m2):         # m2 left of m1: how far right of the box-to-box place it can go, by R
    p1=ink(m1); p2=ink(m2); dx=L[m1]-SIDE-RT[m2]; s=0
    while min((x1-x2-dx-s-R)**2+(y1-y2)**2 for x1,y1 in p1 for x2,y2 in p2)>=SIDE**2: s+=R
    return s
TUCK={}
for q in [U(0x05B8),U(0x05C7),U(0x05B3)]:
    for pair in ((q,U(0x0591)),(U(0x0591),q)):
        t=tuck(*pair)
        if t: TUCK[pair]=t
print("tucked:",{f"{a}+{b}":t for (a,b),t in TUCK.items()})
# 1. HebBelowShift: the whole group moves (most letters: centred; qof: clear of the descender)
shift=[]
for a in ws:
    for b in ws:
        v=mv(centre(a,b)); shift.append(f"  pos @HebCentre @HebBelow' lookup {v} {cls('W',a,WG[a])}' lookup {v} {cls('W',b,WG[b])}' lookup {v};")
for a in ws:
    for b in ws:
        v=mv(qof(a,b)); shift.append(f"  pos @HebQof {cls('W',a,WG[a])}' lookup {v} {cls('W',b,WG[b])}' lookup {v} @HebBelow' lookup {v};")
for (m1,m2),t in sorted(TUCK.items()):  # a tucked pair: with a third mark first, then alone; each
    for b in ws:                        # before the rules for any pair of that many marks
        v=mv(centre(W[m2]-t,b)); shift.insert(0,f"  pos @HebCentre {m1}' lookup {v} {m2}' lookup {v} {cls('W',b,WG[b])}' lookup {v};")
    v=mv(qof(W[m1],W[m2]-t)); shift.insert(0,f"  pos @HebQof {m1}' lookup {v} {m2}' lookup {v} @HebBelow' lookup {v};")
    shift.append(f"  pos @HebQof {m1}' lookup {v} {m2}' lookup {v};")
    v=mv(centre(W[m2]-t)); shift.append(f"  pos @HebCentre {m1}' lookup {v} {m2}' lookup {v};")
for a in ws:
    for b in ws:
        v=mv(qof(a,b)); shift.append(f"  pos @HebQof {cls('W',a,WG[a])}' lookup {v} {cls('W',b,WG[b])}' lookup {v};")
for a in ws:
    v=mv(centre(a)); shift.append(f"  pos @HebCentre @HebBelow' lookup {v} {cls('W',a,WG[a])}' lookup {v};")
if not QOF: shift=[r for r in shift if "@HebQof " not in r]
if QOFSTACK:             # a stacked qof: a mark too wide for its place moves right, clear of the descender
    for a in ws:
        d=int(R*-(-(a/2-(QOF_X-QOF_LEFT))//R))
        if d>0:
            v=mv(d)
            shift+=[f"  pos @HebQofStacked {cls('W',a,WG[a])}' lookup {v} @HebBelow' lookup {v} @HebBelow' lookup {v};",
                    f"  pos @HebQofStacked {cls('W',a,WG[a])}' lookup {v} @HebBelow' lookup {v};",f"  pos @HebQofStacked {cls('W',a,WG[a])}' lookup {v};"]
# 2. HebBelowSecond: the second mark against the first, and a third moved with it
#    side by side: the second's right edge SIDE left of the first's left edge
#    narrow:       the second centred under the first, GAP below it
#    final kaf:    the second centred under the first, KAF lower (under the letter)
second=[]
def pairs(base,key1,key2,f):
    g1=classes(key1); g2=classes(key2)
    for k1,m1 in sorted(g1.items()):
        for k2,m2 in sorted(g2.items()):
            v=mv(*f(k1,k2)); c1=cls('A',k1,m1); c2=cls('B',k2,m2)
            second.append(f"  pos {base} {c1} {c2}' lookup {v} @HebBelow' lookup {v};")
            second.append(f"  pos {base} {c1} {c2}' lookup {v};")
for (m1,m2),t in sorted(TUCK.items()):
    v=mv(L[m1]-SIDE-RT[m2]+t,0)
    second.append(f"  pos @HebSideBase {m1} {m2}' lookup {v} @HebBelow' lookup {v};")
    second.append(f"  pos @HebSideBase {m1} {m2}' lookup {v};")
# a stacked lamed with two vowels (Jerusalem): the first stays under the lamed; the second, with any accent
# or meteg between them, goes on to its left, below the next letter (a mem, which has no mark there)
DV3=[]
if 0x05DC in STACK:
    lam="[%s]"%" ".join(cm[u] for u in (0x05DC,0xFB3C) if u in cm)
    v1s=[U(0x05B8),U(0x05B7)]; v2s=[U(0x05B7),U(0x05B4),U(0x05B0)]
    for a in v1s:
        for b in v2s:
            if a==b: continue
            v=mv(L[a]-SIDE-RT[b]); second.append(f"  pos {lam} {a} {b}' lookup {v};")
            for x in [m for m in BELOW if m not in VOWELS]:
                v=mv(L[a]-SIDE-RT[x]); second.insert(0,f"  pos {lam} {a} {x}' lookup {v} {b}' lookup {v};")
                v=mv(L[x]-SIDE-RT[b]); DV3.append(f"  pos {lam} {a} {x} {b}' lookup {v};")
pairs("@HebSideBase",lambda n:L[n],lambda n:RT[n],lambda l1,r2:(l1-SIDE-r2,0))
pairs("@HebNarrow",lambda n:(CB[n],E[n][1]),lambda n:(CT[n],E[n][3]),lambda a,b:(a[0]-b[0]-round(TAN*GAP),a[1]-GAP-b[1]))
pairs("@HebFinalKaf",lambda n:CC[n],lambda n:CC[n],lambda c1,c2:(c1-c2-round(TAN*KAF[1]),-KAF[1]))
# 3. HebBelowThird: the third mark against the second (as above; final kaf: beside it)
third=list(DV3)
def triples(base,key2,key3,f):
    g2=classes(key2); g3=classes(key3)
    for k2,m2 in sorted(g2.items()):
        for k3,m3 in sorted(g3.items()):
            v=mv(*f(k2,k3)); third.append(f"  pos {base} @HebBelow {cls('A',k2,m2)} {cls('B',k3,m3)}' lookup {v};")
triples("@HebSideKaf",lambda n:L[n],lambda n:RT[n],lambda l2,r3:(l2-SIDE-r3,0))
triples("@HebNarrow",lambda n:(CB[n],E[n][1]),lambda n:(CT[n],E[n][3]),lambda a,b:(a[0]-b[0]-round(TAN*GAP),a[1]-GAP-b[1]))
yrules=[]; YX=set(); TWO={}; THREE={}; MID={}
VOWELS=[U(u) for u in (0x05B0,0x05B1,0x05B2,0x05B3,0x05B4,0x05B5,0x05B6,0x05B7,0x05B8,0x05BB,0x05C7)]; METEG=U(0x05BD)
import uharfbuzz as hb
HB=hb.Font(hb.Face(hb.Blob.from_file_path(sys.argv[1]))); UNI={g:chr(u) for u,g in cm.items()}
ALT={"uni05E2.short":(cm.get(0x05E2),{"ss01":True})}   # unencoded alternates: shaped as their letter with the feature
def letter(n):           # (character, features) that the built font shapes as glyph n
    if n in ALT and ALT[n][0] in UNI: return UNI[ALT[n][0]],ALT[n][1]
    return (UNI[n],{}) if n in UNI else (None,{})
def hbmarks(n,marks,y=False):    # (mark, x of its origin[, y]) as the built font places marks on letter n
    c,fe=letter(n)
    if c is None or any(g not in UNI for g in marks): return []
    b=hb.Buffer(); b.add_str(c+"".join(UNI[g] for g in marks)); b.guess_segment_properties(); hb.shape(HB,b,fe)
    return [(f.getGlyphOrder()[i.codepoint],p.x_offset)+((p.y_offset,) if y else ()) for i,p in zip(b.glyph_infos,b.glyph_positions) if f.getGlyphOrder()[i.codepoint] in marks]
def hbtext(n,marks):     # (glyph, x of its origin) of the marks, as the built font sets letter n and these characters
    c,fe=letter(n)
    if c is None: return []
    b=hb.Buffer(); b.add_str(c+marks); b.guess_segment_properties(); hb.shape(HB,b,fe)
    return [(f.getGlyphOrder()[i.codepoint],p.x_offset) for i,p in zip(b.glyph_infos,b.glyph_positions) if f.getGlyphOrder()[i.codepoint]!=n]
def desc_left(n,y0,y1):  # left edge of the letter's ink between heights y0 and y1 (a final letter's descender)
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    import numpy as np
    from PIL import Image, ImageDraw
    from fontTools.pens.basePen import BasePen
    class P(BasePen):
        def __init__(s): super().__init__(gs); s.polys=[]; s.cur=[]
        def _moveTo(s,p): s.cur=[p]
        def _lineTo(s,p): s.cur.append(p)
        def _curveToOne(s,p1,p2,p3):
            p0=s.cur[-1]
            for t in np.linspace(0,1,12)[1:]:
                s.cur.append(tuple((1-t)**3*np.array(p0)+3*(1-t)**2*t*np.array(p1)+3*(1-t)*t*t*np.array(p2)+t**3*np.array(p3)))
        def _closePath(s): s.polys.append(s.cur); s.cur=[]
        _endPath=_closePath
    pen=P(); gs[n].draw(pen); im=Image.new("1",(1000,1000)); d=ImageDraw.Draw(im)
    for q in pen.polys:
        if len(q)>2: d.polygon([(x+200,600-y) for x,y in q],fill=1)
    m=np.array(im); band=m[max(0,int(600-y1)):int(600-y0)]; xs=np.where(band.any(0))[0]
    return xs[0]-200 if len(xs) else 10**4
DESC={cm[u] for u in (0x05DA,0x05DF,0x05E3,0x05E5,0xFB3A) if u in cm}
pname=lambda m,d:("HebYetiv%d"%d if m==YET else "HebPre%s_%d"%(m[3:],d)).replace("-","m")
for P in PRE:
  YB=bbox(P); PA=below_anchor(None,P) if P!=YET else 0
  for n in sorted(ALL):
    ax=below_anchor(n)
    if ax is None: continue
    dx=rnd(bbox(n)[2]-(0 if P in PRE_ABOVE else TAN*(bbox(n)[3]+17))-ax-(YB[2]-PA))   # the accent's right edge under the letter's
    left=ax+dx+YB[0]-PA
    if P not in PRE_ABOVE and n in DESC:   # final kaf, nun, pe, tsade: only a repeated (stress) mark comes here.
      # Its vowel sits in the bowl, above the accent: the accent goes YGAP left of the descender.
      # Its vowel sits in the bowl beside it: the accent goes SIDE left of the vowel and YGAP left of
      # the descender, at the height the accent is attached at.
      ay=[y for g,x,y in hbmarks(n,(P,),True)][0]
      d0=min(dx,rnd(desc_left(n,YB[1]+ay,YB[3]+ay)-YGAP-(left-dx+YB[2]-YB[0])))
      rgt=lambda d: left-dx+d+YB[2]-YB[0]            # the accent's right edge after a move d
      byv={}
      for v in BELOW:
        vl=min([x+B[g][0] for g,x,y in hbmarks(n,(v,),True)] or [rgt(d0)+SIDE])
        byv.setdefault(min(d0,rnd(d0+vl-SIDE-rgt(d0)) if vl-SIDE<rgt(d0) else d0),[]).append(v)
      for d,vs in sorted(byv.items()):
        YX.add((P,d)); yrules+=[f"  pos {n}{' @HebBelow'*k} [{' '.join(vs)}] {P}' lookup {pname(P,d)};" for k in (1,0)]
      YX.add((P,d0)); yrules.append(f"  pos {n} {P}' lookup {pname(P,d0)};"); continue
    by={}
    for v in ([] if P in PRE_ABOVE else BELOW):   # a vowel or accent before it: move the accent right, clear of it
        need=B[v][2]-below_anchor(n,v)+ax+YGAP-left
        by.setdefault(int(dx+max(0,R*-(-need//R))),[]).append(v)
    for d,vs in sorted(by.items()):
        YX.add((P,d)); yrules.append(f"  pos {n} [{' '.join(vs)}] {P}' lookup {pname(P,d)};")
    YX.add((P,dx)); yrules.append(f"  pos {n} {P}' lookup {pname(P,dx)};")
    if P in PRE_ABOVE:   # the letter's below marks may come between: they do not change its place
      yrules[-1:-1]=[f"  pos {n}{' @HebBelow'*k} {P}' lookup {pname(P,dx)};" for k in (2,1)]; continue
    # a vowel and meteg before it (either order): measured as the built font sets them
    worst=dx
    for v in VOWELS:
      for pair in ((v,METEG),(METEG,v)):
        r=max([x+B[g][2] for g,x in hbmarks(n,pair)] or [left-YGAP])
        worst=max(worst,int(dx+max(0,R*-(-(r+YGAP-left)//R))))
    TWO.setdefault((P,worst),[]).append(n)
    # a hataf, ZWJ and meteg (the meteg between the hataf's two parts, as MAM spells it): three marks
    for h in (0x05B1,0x05B2,0x05B3):
      r=max([x+B[g][2] for g,x in hbtext(n,chr(h)+"\u200D\u05BD") if g in B] or [left-YGAP])
      worst=max(worst,int(dx+max(0,R*-(-(r+YGAP-left)//R))))
    THREE.setdefault((P,worst),[]).append(n)
    # repeated on the stressed letter, mid-word (MAM): on a narrow letter there is no room to the right
    # of the vowel, the letter before stands there, nor to its left, where the next letter stands: the
    # accent goes centred under the vowel, GAP below it, as the narrow letters' second marks do
    if n in NARROW and P==U(0x05AD):   # dehi only: MAM does not repeat yetiv
      x0=left-dx-YB[0]                       # the accent's origin, unmoved
      y0=[y for g,x,y in hbmarks(n,(P,),True)][0]
      for v in VOWELS:
        for g,x,y in hbmarks(n,(v,),True):
          dm=(rnd(x+(B[v][0]+B[v][2])/2-x0-(YB[0]+YB[2])/2), int(R*((y+B[v][1]-GAP-YB[3]-y0)//R)))
          MID.setdefault((P,dm),{}).setdefault(n,[]).append(v)
mid={}
for (P,d),nv in MID.items():
  for n,vs in nv.items(): mid.setdefault((P,d,tuple(vs)),[]).append(n)
midr=[]; YXY=set()
pname2=lambda m,d:("HebPre%s_%d_%d"%(m[3:],d[0],d[1])).replace("-","m")
for (P,d,vs),ns in sorted(mid.items()):
  YXY.add((P,d)); c="["+" ".join(ns)+"]"
  midr+=[f"  pos @HebLetters{' @HebBelowYetiv'*k} {c} [{' '.join(vs)}] {P}' lookup {pname2(P,d)};" for k in (2,1,0)]
for (P,d),ns in sorted(TWO.items()):
  YX.add((P,d)); yrules.insert(0,f"  pos [{' '.join(ns)}] @HebBelow @HebBelow {P}' lookup {pname(P,d)};")
for (P,d),ns in sorted(THREE.items()):
  YX.add((P,d)); yrules.insert(0,f"  pos [{' '.join(ns)}] @HebBelow @HebBelow @HebBelow {P}' lookup {pname(P,d)};")
# Geresh muqdam against the other marks above its letter (revia, shin dot ...), in either order:
# moved right till its left edge is YGAP clear of them, where their heights overlap.
ABOVE=[U(u) for u in (0x0592,0x0593,0x0594,0x0595,0x0597,0x0598,0x0599,0x059C,0x059E,0x059F,0x05A0,0x05A1,
                      0x05A8,0x05A9,0x05AB,0x05AC,0x05AE,0x05B9,0x05BA,0x05C1,0x05C2,0x05C4) if u in cm]
arules=[]
for P in PRE_ABOVE & set(PRE):
  PB=bbox(P); worst={}
  for n in sorted(ALL):
    own=hbmarks(n,(P,),True)
    if not own: continue
    px,py=own[0][1],own[0][2]; d=0
    for m in ABOVE:
      at=hbmarks(n,(m,),True)
      if not at: continue
      x,y=at[0][1],at[0][2]; MB=bbox(m)
      if MB[1]+y>PB[3]+py+YGAP or MB[3]+y<PB[1]+py-YGAP: continue     # not at the same height
      d=max(d,int(R*-(-(x+MB[2]+YGAP-(px+PB[0]))//R)))
    if d>0: worst.setdefault(d,[]).append(n)
  # one move per letter, the most any of these marks needs: the rules stay few
  for d,ns in sorted(worst.items()):
    YX.add((P,d)); c="["+" ".join(ns)+"]"; A="@HebAbovePre"
    arules+=[f"  pos {c} {A} {A} {P}' lookup {pname(P,d)};",f"  pos {c} {A} {P}' lookup {pname(P,d)} {A};",
             f"  pos {c} {P}' lookup {pname(P,d)} {A} {A};",f"  pos {c} {A} {P}' lookup {pname(P,d)};",
             f"  pos {c} {P}' lookup {pname(P,d)} {A};"]
# Letters with the same rule share one rule over a class of them. A letter's rules never match the
# same text.
def merge(rules):
  out=[]; by={}
  for r in rules:
    t=r.split(" ",4)                     # "", "", "pos", letter, rest
    if t[3].startswith("["): out.append(r); continue
    by.setdefault(t[4],[]).append(t[3])
  return out+[f"  pos {ns[0] if len(ns)==1 else '['+' '.join(ns)+']'} {rest}" for rest,ns in by.items()]
yrules=midr+merge(yrules)                # mid-word first: the first rule that matches is the one applied
o=["# Generated by gen_below_pairs.py from the built font: do not edit by hand; run that script instead.",
   "# Each below mark is attached to its letter (SFD: HebrewMark); these lookups give each mark of a",
   "# letter its own move, so that no mark depends on another mark's move.",
   "languagesystem hebr dflt;","",
   "@HebCentre = ["+" ".join(CENTRE)+"];","@HebNarrow = ["+" ".join(sorted(NARROW))+"];",*(["@HebQof = ["+" ".join(QOF)+"];"] if QOF else ["@HebQofStacked = ["+" ".join(QOFSTACK)+"];"]),"@HebFinalKaf = ["+" ".join(FKAF)+"];",
   "@HebSideBase = ["+" ".join(CENTRE+QOF)+"];","@HebSideKaf = ["+" ".join(CENTRE+QOF+FKAF)+"];",
   "@HebBelow = ["+" ".join(BELOW)+"];","@HebBelowYetiv = ["+" ".join(BELOW+PRE)+"];","@HebLetters = ["+" ".join(sorted(ALL))+"];","@HebAbovePre = ["+" ".join(ABOVE)+"];","@HebAboveAndPre = ["+" ".join(ABOVE+sorted(PRE_ABOVE&set(PRE)))+"];"]
o+=[f"{k} = ["+" ".join(v)+"];" for k,v in sorted(CLS.items())]+[""]
o+=[f"lookup {mv(dx,dy)} {{ pos @HebBelow <{dx} {dy} 0 0>; }} {mv(dx,dy)};" for dx,dy in sorted(MOVES)]
o+=[f"lookup {pname(P,v)} {{ pos {P} <{v} 0 0 0>; }} {pname(P,v)};" for P,v in sorted(YX)]
o+=[f"lookup {pname2(P,v)} {{ pos {P} <{v[0]} {v[1]} 0 0>; }} {pname2(P,v)};" for P,v in sorted(YXY)]
o+=["","lookup HebBelowShift {","  lookupflag UseMarkFilteringSet @HebBelow;"]+shift+["} HebBelowShift;","",
    "lookup HebBelowSecond {","  lookupflag UseMarkFilteringSet @HebBelow;"]+second+["} HebBelowSecond;","",
    "lookup HebBelowThird {","  lookupflag UseMarkFilteringSet @HebBelow;"]+third+["} HebBelowThird;","",
    "lookup HebYetivPlace {","  lookupflag UseMarkFilteringSet @HebBelowYetiv;"]+yrules+["} HebYetivPlace;",""]
if arules: o+=["lookup HebPreAbovePlace {","  lookupflag UseMarkFilteringSet @HebAboveAndPre;"]+arules+["} HebPreAbovePlace;",""]
o+=["feature mkmk {","  script hebr;","  lookup HebBelowShift;","  lookup HebBelowSecond;","  lookup HebBelowThird;","  lookup HebYetivPlace;"]+(["  lookup HebPreAbovePlace;"] if arules else [])+["} mkmk;",""]
open(sys.argv[2],"w").write("\n".join(o))
# Regular only: the final-kaf rule is tuned to Regular's letter shapes (Bold's kaf has other clearances), so it has its own file
kf=["# Generated by gen_below_pairs.py from the built font: do not edit by hand; run that script instead.",
    "# Regular only: with a dagesh in a final kaf, the vowel drops below the dagesh (there is no room above it).",
    "@HebKafLetters = ["+" ".join(FKAF)+"];","@HebKafVowels = ["+" ".join(VOWELS)+"];","@HebKafMarks = ["+" ".join(VOWELS+[DAGESH])+"];",
    "@HebKafVowelsDeep = ["+" ".join(v for v in VOWELS if v!=U(0x05BB))+"];","",
    f"lookup HebVowelDown {{ pos @HebKafVowelsDeep <{-round(TAN*KAF_VOWEL_DOWN)} -{KAF_VOWEL_DOWN} 0 0>; pos {U(0x05BB)} <{-round(TAN*KAF_QUBUTS_DOWN)} -{KAF_QUBUTS_DOWN} 0 0>; }} HebVowelDown;","",
    "lookup HebKafDagesh {","  lookupflag UseMarkFilteringSet @HebKafMarks;",
    f"  pos @HebKafLetters @HebKafVowels' lookup HebVowelDown {DAGESH};",
    f"  pos @HebKafLetters {DAGESH} @HebKafVowels' lookup HebVowelDown;","} HebKafDagesh;","",
    "feature mkmk {","  script hebr;","  lookup HebKafDagesh;","} mkmk;",""]
open(OPT["--kaf-out"] or os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])),"kaf-dagesh.fea"),"w").write("\n".join(kf))
print("width groups",len(ws),"rules",len(shift)+len(second)+len(third)+len(yrules),"moves",len(MOVES),"classes",len(CLS))
