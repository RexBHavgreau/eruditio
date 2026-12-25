#!/usr/bin/env python3
"""Build missing Eruditio Italic glyphs out of references to glyphs it already has.

The Italic lacks a few hundred characters that the Regular has.  Many of them
are rotations, mirror images, copies or combinations of Italic glyphs that do
exist, so they can be made without drawing anything: reversed primes are the
primes mirrored, turned letters (ɐ ə ɥ ʇ ∀ ∇ ...) are letters rotated 180°,
Ȁ-ȗ are letters plus a double grave or an inverted breve, and so on.

Every new glyph is written into the .sfd as FontForge references with an
affine matrix, so editing the source glyph updates the built one.  Mirrors,
turns and flips are done along the italic slant (not the true vertical), so a
turned or mirrored letter keeps leaning the same way as the rest of the font.

Glyph positions are measured from a build of the font, so build first.

CHEAT SHEET
  report only (nothing is written):
      python3 build_from_refs.py
  write the glyphs into EruditioItalic.sfd:
      python3 build_from_refs.py --apply
  only some glyphs (names as in the Regular, comma separated):
      python3 build_from_refs.py --only uni2035,uni2036,uni2037 --apply
  list every recipe:
      python3 build_from_refs.py --list
  superiors, inferiors and fractions with 5-9 are built once small_figures.py
  has made five.dnom ... nine.dnom:
      fontforge -lang=py -script small_figures.py --apply
      python3 build_from_refs.py --apply

  then rebuild:
      fontforge -lang=py -script family/source/build.py \\
          --config family/source/build-config-Italic.json

Running it again is safe: a glyph it built earlier is rebuilt in place (same
glyph id).  A glyph that has been given its own outline since is left alone,
and so is any glyph that did not come from this script.

Characters it does NOT build (no Italic parts to build them from): circled
letters and figures (the Italic has no circle), ʃ ʒ ʔ ɲ ɳ and the other
hooked IPA letters, Ѣ Ґ Ѵ Ͱ Ͳ Ͷ, ₤, ⊂ ∈ and their negations, and the Hebrew.
"""
import argparse, math, os, re, sys
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.basePen import BasePen
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', '..'))
SFD_DEFAULT = os.path.join(ROOT, 'family/source/masters/EruditioItalic.sfd')
OTF_DEFAULT = os.path.join(ROOT, 'family/build/EruditioItalic.otf')

T = math.tan(math.radians(11))      # the Italic leans 11°
XH, CAP = 430, 658                  # x-height and cap height
SMALL = 0.612                       # scale of the Italic's superscript letters
MARKER = 'build_from_refs'          # stored in each glyph this script writes
FRACTION_GAP = 230    # mean white space on each side of the fraction slash
SUP_CLEAR = 35        # closest a superior figure may come to a full-size figure before it
TAKE_OVER = set()     # glyphs made of references by hand that the recipes respace

# --------------------------------------------------------------------------
# affine matrices (a, b, c, d, e, f):  x' = a x + c y + e,  y' = b x + d y + f
# "u" is the upright coordinate u = x - T*y, so operations follow the slant.
# --------------------------------------------------------------------------
I = (1, 0, 0, 1, 0, 0)

def mul(m2, m1):
    """m2 after m1"""
    a1, b1, c1, d1, e1, f1 = m1; a2, b2, c2, d2, e2, f2 = m2
    return (a2*a1 + c2*b1, b2*a1 + d2*b1, a2*c1 + c2*d1, b2*c1 + d2*d1,
            a2*e1 + c2*f1 + e2, b2*e1 + d2*f1 + f2)

def shift(du, dy=0):        return (1, 0, 0, 1, du + T*dy, dy)
def mirror(uc):             return (-1, 0, 2*T, 1, 2*uc, 0)
def turn(uc, yc):           return (-1, 0, 0, -1, 2*uc + 2*T*yc, 2*yc)
def flip(yc):               return (1, 0, -2*T, -1, 2*T*yc, 2*yc)
def scale(s, uc=0, yc=0):   return (s, 0, 0, s, (1-s)*(uc + T*yc), (1-s)*yc)
def vscale(s, yc=0):        return (1, 0, T*(s-1), s, T*yc*(1-s), yc*(1-s))
def rotate(deg, x, y):      # true rotation about (x, y), for arrows
    r = math.radians(deg); co, si = math.cos(r), math.sin(r)
    return (co, si, -si, co, x - co*x + si*y, y - si*x - co*y)

def apply(m, x, y):
    a, b, c, d, e, f = m
    return a*x + c*y + e, b*x + d*y + f

# --------------------------------------------------------------------------
class Font:
    """The .sfd text plus a built font to measure outlines with."""
    def __init__(self, sfd, otf):
        self.path = sfd
        self.t = open(sfd, encoding='utf-8', newline='').read()
        self.nl = '\r\n' if '\r\n' in self.t else '\n'
        self.otf = TTFont(otf); self.gs = self.otf.getGlyphSet()
        self.g = {}
        for m in re.finditer(r'StartChar: (\S+)' + self.nl + r'Encoding: (-?\d+) (-?\d+) (\d+)', self.t):
            a = m.start(); b = self.t.index('EndChar', a) + len('EndChar')
            blk = self.t[a:b]
            anchors = {}
            for mm in re.finditer(r'AnchorPoint: "([^"]+)" (-?[\d.]+) (-?[\d.]+) (\w+)', blk):
                anchors[(mm.group(1), mm.group(4))] = (float(mm.group(2)), float(mm.group(3)))
            self.g[m.group(1)] = dict(enc=int(m.group(2)), uni=int(m.group(3)), gid=int(m.group(4)),
                                      width=int(re.search(r'Width: (-?\d+)', blk).group(1)),
                                      anchors=anchors, blk=blk,
                                      ours=MARKER in blk, outline='SplineSet' in blk)
        self.new = {}          # name -> Glyph built by a recipe

    def has(self, n): return n in self.g or n in self.new

    def width(self, n):
        return self.new[n].width if n in self.new else self.g[n]['width']

    def anchor(self, n, cls, kind):
        src = self.new[n].anchors if n in self.new else self.g[n]['anchors']
        return src.get((cls, kind))

    def draw(self, n, pen, m=I):
        if n in self.new:
            for src, mm in self.new[n].comps: self.draw(src, pen, mul(m, mm))
        elif n in self.gs:
            self.gs[n].draw(TransformPen(pen, m))

    def ub(self, n, m=I):
        """upright bounds (umin, ymin, umax, ymax) of glyph n placed with matrix m"""
        p = BoundsPen(None); self.draw(n, p, mul((1, 0, -T, 1, 0, 0), m))
        return p.bounds

    def xb(self, n, m=I):
        """true (not upright) bounds"""
        p = BoundsPen(None); self.draw(n, p, m); return p.bounds

    def points(self, n, m=I):
        """points along the outline of glyph n placed with matrix m"""
        p = _Sampler(); self.draw(n, p, m); return np.array(p.p)

    def uc(self, n, m=I):
        b = self.ub(n, m); return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


class _Sampler(BasePen):
    def __init__(self): super().__init__(None); self.p = []; self.c = (0, 0)
    def _moveTo(self, p): self.c = p; self.p.append(p)
    def _lineTo(self, p):
        for t in np.linspace(0, 1, 12)[1:]:
            self.p.append((self.c[0] + (p[0] - self.c[0]) * t, self.c[1] + (p[1] - self.c[1]) * t))
        self.c = p
    def _curveToOne(self, a, b, c):
        p0, a, b, c = map(np.array, (self.c, a, b, c))
        for t in np.linspace(0, 1, 16)[1:]:
            self.p.append(tuple((1-t)**3*p0 + 3*(1-t)**2*t*a + 3*(1-t)*t**2*b + t**3*c))
        self.c = tuple(c)

def mindist(A, B, dx):
    """closest approach of outline A and outline B set dx to its right"""
    B = B + (dx, 0); return np.sqrt(((A[:, None, :] - B[None, :, :])**2).sum(-1)).min()

def meangap(A, B, dx):
    """mean horizontal white space between A's right edge and B's left edge (B set dx to the
    right), over the heights both cover"""
    B = B + (dx, 0); g = []
    for y in np.arange(max(A[:, 1].min(), B[:, 1].min()) + 10, min(A[:, 1].max(), B[:, 1].max()) - 10, 8):
        a = A[np.abs(A[:, 1] - y) < 5]; b = B[np.abs(B[:, 1] - y) < 5]
        if len(a) and len(b): g.append(b[:, 0].min() - a[:, 0].max())
    return float(np.mean(g))


class Glyph:
    def __init__(self, name, uni, width=0, mark=False):
        self.name, self.uni, self.width, self.mark = name, uni, width, mark
        self.comps, self.anchors = [], {}
    def add(self, src, m=I): self.comps.append((src, m)); return self


# --------------------------------------------------------------------------
# recipe helpers
# --------------------------------------------------------------------------
def copy(F, name, uni, src):
    g = Glyph(name, uni, F.width(src)).add(src)
    g.anchors = dict(F.g[src]['anchors']) if src in F.g else dict(F.new[src].anchors)
    return g

def letter_anchors(F, g, ref):
    """top/bottom anchors over the ink of a turned or mirrored letter"""
    b = F.ub(g.name)
    top = F.anchor(ref, 'top', 'basechar'); ty = top[1] if top else XH
    if b[3] > ty + 40: ty = b[3] + (ty - (F.ub(ref)[3] if top else ty))
    u = (b[0] + b[2]) / 2
    g.anchors[('top', 'basechar')] = (round(u + T*ty), round(ty))
    g.anchors[('bottom', 'basechar')] = (round(u), 0)

def turned(F, name, uni, src, yc):
    W = F.width(src); g = Glyph(name, uni, W).add(src, turn(W/2, yc))
    F.new[name] = g; letter_anchors(F, g, src); return g

def mirrored(F, name, uni, src):
    W = F.width(src); g = Glyph(name, uni, W).add(src, mirror(W/2))
    F.new[name] = g; letter_anchors(F, g, src); return g

def accented(F, name, uni, base, mark, cls='top'):
    b = F.anchor(base, cls, 'basechar'); k = F.anchor(mark, cls, 'mark')
    g = Glyph(name, uni, F.width(base)).add(base).add(mark, shift(b[0] - k[0] - T*(b[1]-k[1]), b[1] - k[1]))
    src = F.g[base]['anchors'] if base in F.g else F.new[base].anchors
    g.anchors = {kk: v for kk, v in src.items() if kk[0] != cls}
    return g

def mark_like(F, g, ref, ink_ref=None):
    """give mark g the anchors of mark ref, kept at the same place relative to the ink centre"""
    ur, _ = F.uc(ink_ref or ref)
    F.new[g.name] = g; ug, _ = F.uc(g.name); du = ug - ur
    for k, (x, y) in (F.g[ref]['anchors'] if ref in F.g else F.new[ref].anchors).items():
        g.anchors[k] = (round(x + du), y)

def place(F, src, uc, top=None, bottom=None, cy=None, m0=I):
    """matrix putting src's ink (after m0) with upright centre uc and the given top/bottom/centre y"""
    b = F.ub(src, m0); u = (b[0] + b[2]) / 2
    dy = (top - b[3]) if top is not None else (bottom - b[1]) if bottom is not None else \
         (cy - (b[1] + b[3]) / 2) if cy is not None else 0
    return mul(shift(uc - u, dy), m0)

def below(F, name, uni, src, m0=I):
    """a mark moved under the letter, where the dot below sits"""
    ref = F.ub('dotbelowcomb'); uc = (ref[0] + ref[2]) / 2
    g = Glyph(name, uni, 0, True).add(src, place(F, src, uc, top=ref[3], m0=m0))
    mark_like(F, g, 'dotbelowcomb'); return g

def above(F, name, uni, parts, bottom=500):
    """parts [(src, matrix)] stacked over the letter, centred like the dot above"""
    ref = F.ub('dotaccentcomb'); uc = (ref[0] + ref[2]) / 2
    g = Glyph(name, uni, 0, True)
    tmp = Glyph('__tmp', -1); tmp.comps = parts; F.new['__tmp'] = tmp
    m = place(F, '__tmp', uc, bottom=bottom); del F.new['__tmp']
    for s, mm in parts: g.add(s, mul(m, mm))
    mark_like(F, g, 'dotaccentcomb')
    top = F.ub(name)[3]; x, y = g.anchors[('top', 'basechar')]
    g.anchors[('top', 'basechar')] = (round(x + T*(top + 20 - y)), round(top + 20))
    return g

def overlay(F, name, uni, src, m0=I, cy=XH/2):
    """a mark drawn through the middle of a lowercase letter"""
    ref = F.anchor('dotaccentcomb', 'top', 'mark'); u = ref[0] - T*ref[1]
    g = Glyph(name, uni, 0, True).add(src, place(F, src, u, cy=cy, m0=m0))
    g.anchors[('top', 'mark')] = ref; F.new[name] = g; return g

def vline(F, h):
    """the vertical bar | shortened to height h (stroke width unchanged)"""
    b = F.ub('bar'); return ('bar', vscale(h / (b[3] - b[1]), b[1]))

def spacing(F, g, lsb, rsb, upright=True):
    F.new[g.name] = g; b = F.ub(g.name) if upright else F.xb(g.name)
    g.comps = [(s, mul(shift(lsb - b[0]), m)) for s, m in g.comps]
    g.width = round(lsb + b[2] - b[0] + rsb); return g


# --------------------------------------------------------------------------
# the recipes
# --------------------------------------------------------------------------
def recipes(F):
    R = []
    def add(g):
        F.new[g.name] = g; R.append(g); return g

    # reversed primes: the primes mirrored along the slant
    for name, uni, src in [('uni2035', 0x2035, 'minute'), ('uni2036', 0x2036, 'second'),
                           ('uni2037', 0x2037, 'uni2034')]:
        W = F.width(src); add(Glyph(name, uni, W).add(src, mirror(W/2)))

    # two- and three-em dashes: one unbroken line, the em dash stretched, with its own side
    # bearings.  The shear undoes what the stretch does to the slant of the dash's ends.
    eb = F.xb('emdash')
    for name, uni, k in [('uni2E3A', 0x2E3A, 2), ('uni2E3B', 0x2E3B, 3)]:
        c = -(k - 1) * 0.27
        b = F.xb('emdash', (k, 0, c, 1, 0, 0))
        add(Glyph(name, uni, round(b[2] - b[0] + eb[0] + F.width('emdash') - eb[2]))
            .add('emdash', (k, 0, c, 1, eb[0] - b[0], 0)))
    # dialytika and varia, koronis, Greek numeral signs
    tm = (0.86, 0, 0, 0.962, 119, 25)          # how uni0385 places its tonos
    tb = F.ub('tonos', tm); tu = (tb[0] + tb[2]) / 2
    add(Glyph('uni1FED', 0x1FED, F.width('uni0385'))
        .add('dieresis', place(F, 'dieresis', tu, cy=F.uc('dieresis')[1]))
        .add('varia', place(F, 'varia', tu, bottom=tb[1], m0=(0.86, 0, 0, 0.962, 0, 0))))
    add(copy(F, 'koronis', 0x1FBD, 'psili'))
    add(copy(F, 'numeral-greek', 0x0374, 'tonos'))
    tb = F.ub('tonos')
    add(Glyph('lowernumeral-greek', 0x0375, F.width('tonos')).add('tonos', shift(-20, -tb[3] - 10)))

    # spaces and invisible controls
    for name, uni, w in [('enquad', 0x2000, 500), ('emquad', 0x2001, 1000), ('enspace', 0x2002, 500),
                         ('emspace', 0x2003, 1000), ('threeperemspace', 0x2004, 333),
                         ('fourperemspace', 0x2005, 250), ('sixperemspace', 0x2006, 166),
                         ('figurespace', 0x2007, F.width('zero')),
                         ('punctuationspace', 0x2008, F.width('period')),
                         ('thinspace', 0x2009, 166), ('hairspace', 0x200A, 100),
                         ('mediumspace-math', 0x205F, 222),
                         ('uni200C', 0x200C, 0), ('uni200D', 0x200D, 0), ('uni200E', 0x200E, 0),
                         ('uni200F', 0x200F, 0), ('uni034F', 0x034F, 0)]:
        add(Glyph(name, uni, w, mark=(uni == 0x034F)))

    # combining marks ------------------------------------------------------
    for sfx, gr, br in [('', 'gravecomb', 'brevecomb'), ('.case', 'gravecomb.case', 'brevecomb.case')]:
        # double grave: the double acute mirrored along the slant, so its two strokes are
        # parallel and as far apart as the double acute's; centred and sitting where the grave does
        g = Glyph('uni030F' + sfx, 0x030F if not sfx else -1, 0, True)
        ug, _ = F.uc(gr)
        g.add('hungarumlautcomb' + sfx, place(F, 'hungarumlautcomb' + sfx, ug, bottom=F.ub(gr)[1], m0=mirror(0)))
        g.anchors = dict(F.g[gr]['anchors']); add(g)
        ux, uy = F.uc(br)
        g = Glyph('uni0311' + sfx, 0x0311 if not sfx else -1, 0, True).add(br, turn(ux, uy))
        g.anchors = dict(F.g[br]['anchors']); add(g)
    # candrabindu: breve with a dot over it
    bb = F.ub('brevecomb'); ux = (bb[0] + bb[2]) / 2
    g = Glyph('uni0310', 0x0310, 0, True).add('brevecomb').add('dotaccentcomb', place(F, 'dotaccentcomb', ux, bottom=bb[3] + 18))
    g.anchors = dict(F.g['brevecomb']['anchors']); add(g)
    x, y = g.anchors[('top', 'basechar')]; top = F.ub('uni0310')[3]
    g.anchors[('top', 'basechar')] = (round(x + T*(top + 20 - y)), round(top + 20))
    # comma above = turned comma above rotated; koronis is the same mark
    ux, uy = F.uc('commaturnedabovecomb')
    g = Glyph('uni0313', 0x0313, 0, True).add('commaturnedabovecomb', turn(ux, uy))
    g.anchors = dict(F.g['commaturnedabovecomb']['anchors']); add(g)
    g = Glyph('uni0343', 0x0343, 0, True).add('uni0313'); g.anchors = dict(F.new['uni0313'].anchors); add(g)
    # perispomeni as a combining mark, where the tilde sits
    tb = F.ub('tildecomb')
    g = Glyph('uni0342', 0x0342, 0, True).add('perispomeni', place(F, 'perispomeni', (tb[0] + tb[2]) / 2, bottom=tb[1]))
    mark_like(F, g, 'tildecomb'); add(g)
    # dot above right
    g = Glyph('uni0358', 0x0358, 0, True).add('dotaccentcomb', shift(150, -60))
    g.anchors = dict(F.g['dotaccentcomb']['anchors']); add(g)
    # marks moved below
    add(below(F, 'uni0316', 0x0316, 'gravecomb'))
    add(below(F, 'uni0317', 0x0317, 'acutecomb'))
    add(below(F, 'uni032C', 0x032C, 'caroncomb'))
    ux, uy = F.uc('brevecomb'); add(below(F, 'uni032F', 0x032F, 'brevecomb', turn(ux, uy)))
    add(below(F, 'uni0320', 0x0320, 'macroncomb'))
    add(below(F, 'uni0329', 0x0329, *vline(F, 150)))
    s, m = vline(F, 150)
    g = Glyph('__vv', -1); g.comps = [(s, mul(shift(-40), m)), (s, mul(shift(40), m))]; F.new['__vv'] = g
    ref = F.ub('dotbelowcomb'); m2 = place(F, '__vv', (ref[0] + ref[2]) / 2, top=ref[3]); del F.new['__vv']
    g = Glyph('uni0348', 0x0348, 0, True); g.comps = [(s, mul(m2, mm)) for s, mm in [(s, mul(shift(-40), m)), (s, mul(shift(40), m))]]
    mark_like(F, g, 'dotbelowcomb'); add(g)
    rb = F.ub('ringcomb'); rw = rb[2] - rb[0]
    g = Glyph('__rr', -1); g.comps = [('ringcomb', scale(0.7)), ('ringcomb', mul(shift(rw*0.75), scale(0.7)))]; F.new['__rr'] = g
    ref = F.ub('dotbelowcomb'); m2 = place(F, '__rr', (ref[0] + ref[2]) / 2, top=ref[3]); del F.new['__rr']
    g = Glyph('uni035A', 0x035A, 0, True); g.comps = [('ringcomb', mul(m2, scale(0.7))), ('ringcomb', mul(m2, mul(shift(rw*0.75), scale(0.7))))]
    mark_like(F, g, 'dotbelowcomb'); add(g)
    # low lines: the underscore as a mark, once and twice
    ref = F.ub('dotbelowcomb'); u = (ref[0] + ref[2]) / 2; ub_ = F.ub('underscore')
    m = place(F, 'underscore', u, top=ub_[3])
    g = Glyph('uni0332', 0x0332, 0, True).add('underscore', m); mark_like(F, g, 'dotbelowcomb', 'dotbelowcomb'); add(g)
    g = Glyph('uni0333', 0x0333, 0, True).add('underscore', m).add('underscore', mul(shift(0, -95), m))
    mark_like(F, g, 'dotbelowcomb', 'dotbelowcomb'); add(g)
    # vertical lines above, double overline
    add(above(F, 'uni030D', 0x030D, [vline(F, 150)]))
    s, m = vline(F, 150); add(above(F, 'uni030E', 0x030E, [(s, mul(shift(-40), m)), (s, mul(shift(40), m))]))
    g = Glyph('uni033F', 0x033F, 0, True).add('overlinecomb').add('overlinecomb', shift(0, 100))
    g.anchors = dict(F.g['overlinecomb']['anchors']); x, y = g.anchors[('top', 'basechar')]
    g.anchors[('top', 'basechar')] = (round(x + T*100), y + 100); add(g)
    # overlays through the letter
    add(overlay(F, 'uni0334', 0x0334, 'tildecomb'))
    add(overlay(F, 'uni0335', 0x0335, 'hyphen', cy=236))
    add(overlay(F, 'uni0336', 0x0336, 'endash', cy=231))
    sb = F.ub('slash'); add(overlay(F, 'uni0337', 0x0337, 'slash', scale(0.55, (sb[0]+sb[2])/2, (sb[1]+sb[3])/2)))
    add(overlay(F, 'uni0338', 0x0338, 'slash', cy=XH/2 + 40))
    # small letters above (Medieval superscript letters)
    for uni, src in [(0x0363, 'uni1D43'), (0x0364, 'uni1D49'), (0x0365, 'uni2071'), (0x0366, 'uni1D52'),
                     (0x0367, 'uni1D58'), (0x0368, 'uni1D9C'), (0x0369, 'uni1D48'), (0x036A, 'uni02B0'),
                     (0x036B, 'uni1D50'), (0x036C, 'uni02B3'), (0x036D, 'uni1D57'), (0x036E, 'uni1D5B'),
                     (0x036F, 'uni02E3')]:
        add(above(F, 'uni%04X' % uni, uni, [(src, I)], bottom=490))

    # letters ----------------------------------------------------------------
    for name, uni, src in [('uni0251', 0x0251, 'a'), ('uni025B', 0x025B, 'epsilon'), ('uni0263', 0x0263, 'gamma'),
                           ('uni0269', 0x0269, 'iota'), ('uni0278', 0x0278, 'phi'), ('increment', 0x2206, 'Delta'),
                           ('Fita-cy', 0x0472, 'Theta'), ('uni0261', 0x0261, 'g'), ('uni1D45', 0x1D45, 'uni1D43')]:
        add(copy(F, name, uni, src))
    for name, uni, src in [('uni0250', 0x0250, 'a'), ('uni0252', 0x0252, 'a'), ('uni01DD', 0x01DD, 'e'),
                           ('uni0259', 0x0259, 'e'), ('schwa-cy', 0x04D9, 'e'), ('uni0265', 0x0265, 'h'),
                           ('uni026F', 0x026F, 'm'), ('uni0287', 0x0287, 't'), ('uni028C', 0x028C, 'v'),
                           ('uni028D', 0x028D, 'w'), ('uni028E', 0x028E, 'y'), ('uni0279', 0x0279, 'r'),
                           ('uni029E', 0x029E, 'k')]:
        add(turned(F, name, uni, src, XH/2))
    for name, uni, src in [('uni019C', 0x019C, 'M'), ('uni2C6F', 0x2C6F, 'A'), ('universal', 0x2200, 'A'),
                           ('uni0245', 0x0245, 'V'), ('gradient', 0x2207, 'Delta')]:
        add(turned(F, name, uni, src, CAP/2))
    for name, uni, src in [('uni0186', 0x0186, 'C'), ('uni0254', 0x0254, 'c'), ('uni018E', 0x018E, 'E'),
                           ('uni0258', 0x0258, 'e'), ('uni025C', 0x025C, 'epsilon'),
                           ('sigmaLunateReversedSymbol', 0x037B, 'sigmaLunateSymbol')]:
        add(mirrored(F, name, uni, src))
    # superscript turned letters
    for name, uni, src in [('uni1D44', 0x1D44, 'uni1D43'), ('uni1D4A', 0x1D4A, 'uni1D49'),
                           ('uni1D5A', 0x1D5A, 'uni1D50'), ('uni02B4', 0x02B4, 'uni02B3')]:
        ux, uy = F.uc(src); add(Glyph(name, uni, F.width(src)).add(src, turn(ux, uy)))
    W = F.width('uni1D9C'); add(Glyph('uni1D53', 0x1D53, W).add('uni1D9C', mirror(W/2)))
    # inverted small capital R: flipped top to bottom
    ux, uy = F.uc('r.sc'); add(Glyph('uni0281', 0x0281, F.width('r.sc')).add('r.sc', flip(uy)))
    # dotted lunate sigmas
    for name, uni, src in [('sigmaLunateDottedSymbol', 0x037C, 'sigmaLunateSymbol'),
                           ('sigmaLunateDottedReversedSymbol', 0x037D, 'sigmaLunateReversedSymbol')]:
        b = F.ub(src); g = Glyph(name, uni, F.width(src)).add(src)
        g.add('period', place(F, 'period', (b[0] + b[2]) / 2, cy=(b[1] + b[3]) / 2, m0=scale(0.8))); add(g)
    # schwa with dieresis
    add(accented(F, 'uni04DB', 0x04DB, 'schwa-cy', 'dieresiscomb'))
    # letters with double grave and inverted breve
    for base, dg, ib in [('A', 0x0200, 0x0202), ('a', 0x0201, 0x0203), ('E', 0x0204, 0x0206),
                         ('e', 0x0205, 0x0207), ('I', 0x0208, 0x020A), ('idotless', 0x0209, 0x020B),
                         ('O', 0x020C, 0x020E), ('o', 0x020D, 0x020F), ('R', 0x0210, 0x0212),
                         ('r', 0x0211, 0x0213), ('U', 0x0214, 0x0216), ('u', 0x0215, 0x0217)]:
        sfx = '.case' if base[0].isupper() else ''
        add(accented(F, 'uni%04X' % dg, dg, base, 'uni030F' + sfx))
        add(accented(F, 'uni%04X' % ib, ib, base, 'uni0311' + sfx))

    # superiors, inferiors, numerators and fractions, once small_figures.py has
    # made five.dnom ... nine.dnom.  The superiors and fractions that already
    # existed (built from references by hand) are respaced with the new ones, so
    # all of them follow the same rules.
    if all(f + '.dnom' in F.g for f in 'five six seven eight nine'.split()):
        D = 'zero one two three four five six seven eight nine'.split()
        nb = F.ub('one.numr'); db = F.ub('one.dnom'); nshift = nb[1] - db[1]
        for i, f in enumerate(D[5:]):
            w = F.width(f + '.dnom')
            add(Glyph(f + '.numr', -1, w).add(f + '.dnom', shift(0, nshift)))
            add(Glyph('uni%04X' % (0x2085 + i), 0x2085 + i, w).add(f + '.dnom'))
        # superiors: raised small figures, with enough space on the left to clear
        # the leaning top of any full-size figure before them
        default = [F.points(d) for d in D]
        sups = ['zerosuperior', 'onesuperior', 'twosuperior', 'threesuperior', 'foursuperior'] + \
               ['uni%04X' % u for u in range(0x2075, 0x207A)]
        for f, name in zip(D, sups):
            m = shift(0, 363); sp = F.points(f + '.dnom', m)
            extra = 0
            for _ in range(8):      # moving right opens a diagonal gap by less than the move
                worst = min(mindist(dp, sp, F.width(d) + extra) for d, dp in zip(D, default))
                if worst >= SUP_CLEAR - 0.5: break
                extra += SUP_CLEAR - worst
            extra = round(extra)
            uni = F.g[name]['uni'] if name in F.g else int(name[3:], 16)
            add(Glyph(name, uni, F.width(f + '.dnom') + extra).add(f + '.dnom', mul(shift(extra), m)))
            TAKE_OVER.add(name)
        # fractions: the same white space on each side of the slash
        fw = F.width('fraction'); slash = F.points('fraction')
        for name, nu, de in [('onequarter', 'one', 'four'), ('onehalf', 'one', 'two'),
                             ('threequarters', 'three', 'four'), ('uni2153', 'one', 'three'),
                             ('uni2154', 'two', 'three'),
                             ('uni2155', 'one', 'five'), ('uni2156', 'two', 'five'),
                             ('uni2157', 'three', 'five'), ('uni2158', 'four', 'five'),
                             ('uni2159', 'one', 'six'), ('uni215A', 'five', 'six'),
                             ('uni215B', 'one', 'eight'), ('uni215C', 'three', 'eight'),
                             ('uni215D', 'five', 'eight'), ('uni215E', 'seven', 'eight')]:
            x1 = round(F.width(nu + '.numr') + FRACTION_GAP - meangap(F.points(nu + '.numr'), slash, F.width(nu + '.numr')))
            x2 = round(x1 + fw + FRACTION_GAP - meangap(slash, F.points(de + '.dnom'), fw))
            uni = F.g[name]['uni'] if name in F.g else int(name[3:], 16)
            add(Glyph(name, uni, x2 + F.width(de + '.dnom')).add(nu + '.numr').add('fraction', shift(x1))
                .add(de + '.dnom', shift(x2)))
            TAKE_OVER.add(name)

    # arrows and relations ---------------------------------------------------
    lw = F.width('leftArrow'); d = 130
    add(Glyph('uni2194', 0x2194, F.width('rightArrow') + d).add('leftArrow').add('rightArrow', shift(d)))
    ub_ = F.ub('upArrow'); db_ = F.ub('downArrow')
    add(Glyph('uni2195', 0x2195, F.width('upArrow')).add('upArrow')
        .add('downArrow', shift((ub_[0] + ub_[2]) / 2 - (db_[0] + db_[2]) / 2)))
    ab = F.ub('rightArrow'); cx, cy = (ab[0] + ab[2]) / 2, (ab[1] + ab[3]) / 2
    for name, uni, deg in [('uni2196', 0x2196, 135), ('uni2197', 0x2197, 45),
                           ('uni2198', 0x2198, -45), ('uni2199', 0x2199, -135)]:
        g = Glyph(name, uni).add('rightArrow', rotate(deg, cx, cy)); add(spacing(F, g, 30, 30, upright=False))
    sb = F.ub('slash'); slash_small = scale(0.6, (sb[0] + sb[2]) / 2, (sb[1] + sb[3]) / 2)
    for name, uni, src in [('uni219A', 0x219A, 'leftArrow'), ('uni219B', 0x219B, 'rightArrow'),
                           ('uni21AE', 0x21AE, 'uni2194')]:
        b = F.ub(src); g = Glyph(name, uni, F.width(src)).add(src)
        g.add('slash', place(F, 'slash', (b[0] + b[2]) / 2, cy=(b[1] + b[3]) / 2, m0=slash_small)); add(g)
    s, m = vline(F, ab[3] - ab[1])
    g = Glyph('uni21A6', 0x21A6, F.width('rightArrow') + 30).add('rightArrow', shift(30))
    g.add(s, place(F, s, ab[0] + 30 + 12, bottom=ab[1], m0=m)); add(g)
    for name, uni, src in [('uni226E', 0x226E, 'less'), ('uni226F', 0x226F, 'greater'),
                           ('uni2270', 0x2270, 'lessequal'), ('uni2271', 0x2271, 'greaterequal')]:
        b = F.ub(src); h = (b[3] - b[1] + 160) / (sb[3] - sb[1])
        g = Glyph(name, uni, F.width(src)).add(src)
        g.add('slash', place(F, 'slash', (b[0] + b[2]) / 2, cy=(b[1] + b[3]) / 2,
                             m0=scale(h, (sb[0] + sb[2]) / 2, (sb[1] + sb[3]) / 2))); add(g)
    # dotted circle: twelve small dots
    r = 250; cyc = 290
    g = Glyph('uni25CC', 0x25CC)
    for k in range(12):
        a = math.radians(30 * k); x = 300 + r * math.cos(a); y = cyc + r * math.sin(a)
        g.add('period', place(F, 'period', x - T*y, cy=y, m0=scale(0.55)))
    add(spacing(F, g, 60, 60, upright=False))
    return R


# --------------------------------------------------------------------------
def fmt(v):
    v = round(v, 5)
    return str(int(v)) if v == int(v) else ('%.5f' % v).rstrip('0').rstrip('.')

def block(F, g, enc, uni, gid):
    nl = F.nl; L = ['StartChar: ' + g.name, 'Encoding: %d %d %d' % (enc, uni, gid),
                    'Width: %d' % g.width, 'VWidth: 0', 'Flags: W']
    if g.mark: L.append('GlyphClass: 4')
    for (cls, kind), (x, y) in sorted(g.anchors.items(), key=lambda kv: (kv[0][1] != 'mark', kv[0])):
        L.append('AnchorPoint: "%s" %s %s %s 0' % (cls, fmt(x), fmt(y), kind))
    L += ['LayerCount: 2', 'Fore']
    for src, m in g.comps:
        s = F.g[src] if src in F.g else None
        gid_s = s['gid'] if s else F.newgid[src]; uni_s = s['uni'] if s else F.new[src].uni
        L.append('Refer: %d %d N %s 2' % (gid_s, uni_s, ' '.join(fmt(v) for v in m)))
    L.append('Comment: "%s"' % MARKER)
    L.append('EndChar')
    return nl.join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sfd', default=SFD_DEFAULT, help='Italic master (default: %(default)s)')
    ap.add_argument('--font', default=OTF_DEFAULT, help='built Italic used for measuring (default: %(default)s)')
    ap.add_argument('--only', help='comma-separated glyph names to (re)build')
    ap.add_argument('--apply', action='store_true', help='write the glyphs into the .sfd')
    ap.add_argument('--list', action='store_true', help='list every recipe and stop')
    a = ap.parse_args()

    F = Font(a.sfd, a.font)
    R = recipes(F)
    only = set(a.only.split(',')) if a.only else None
    todo, skipped = [], []
    for g in R:
        if only and g.name not in only: continue
        old = F.g.get(g.name)
        if old and not old['ours'] and not (g.name in TAKE_OVER and not old['outline']):
            skipped.append(g.name); continue
        todo.append(g)
    if a.list or not a.apply:
        for g in todo:
            parts = ', '.join(s for s, _ in g.comps) or '(empty)'
            state = 'rebuild' if g.name in F.g else 'new'
            print('%-34s %-6s %-7s w=%-5d %s' % (g.name, ('U+%04X' % g.uni) if g.uni >= 0 else '', state, g.width, parts))
        if skipped: print('left alone (not built by this script):', ' '.join(skipped))
        print('%d glyphs; add --apply to write them' % len(todo)); return

    # assign glyph ids: rebuilt glyphs keep theirs, new ones go at the end
    m = re.search(r'BeginChars: (\d+) (\d+)', F.t); encsize, count = int(m.group(1)), int(m.group(2))
    F.newgid = {}
    for n, gg in F.g.items(): F.newgid[n] = gg['gid']
    nextgid, nextenc = count, encsize
    t = F.t; added = []
    for g in todo:
        if g.name in F.g: continue
        F.newgid[g.name] = nextgid; nextgid += 1
    for g in R:                      # glyphs referenced by todo but built earlier
        if g.name not in F.newgid and g.name in F.g: F.newgid[g.name] = F.g[g.name]['gid']
    for g in todo:
        if g.name in F.g:
            old = F.g[g.name]
            t = t.replace(old['blk'], block(F, g, old['enc'], g.uni, old['gid']))
        else:
            enc = g.uni if g.uni >= 0 else nextenc
            if g.uni < 0: nextenc += 1
            added.append(block(F, g, enc, g.uni, F.newgid[g.name]))
    if added:
        i = t.rindex('EndChars')
        t = t[:i] + F.nl.join(added) + F.nl + t[i:]
        t = t.replace(m.group(0), 'BeginChars: %d %d' % (nextenc, nextgid), 1)
    open(a.sfd, 'w', encoding='utf-8', newline='').write(t)
    print('wrote %d glyphs (%d new) into %s' % (len(todo), len(added), os.path.relpath(a.sfd, ROOT)))
    if skipped: print('left alone (not built by this script):', ' '.join(skipped))


if __name__ == '__main__':
    main()
