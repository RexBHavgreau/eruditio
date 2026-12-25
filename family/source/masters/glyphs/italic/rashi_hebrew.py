#!/usr/bin/env python3
"""Put Noto Rashi Hebrew's consonants into Eruditio Italic.

The Italic has no Hebrew of its own.  This script takes the Hebrew letters
from the Noto Rashi Hebrew donor (donor-fonts/noto-rashi-hebrew), as the
Italic's Hebrew, the way Rashi script is used for italics in Hebrew:

  1. make one weight of Rashi's variable font (--wght, default 450),
  2. scale it so the top of he (U+05D4) is as high as in Eruditio Regular's
     Hebrew (--height, default 589),
  3. give the letters that have a kotz (the thorn at the top left of the roof:
     ב ד ה ח ך כ ם ס פ ק ר ת) the kotz of Eruditio Regular's final pe (ף)
     in place of Rashi's own narrow stub, at the same size,
  4. give final kaf (ך) the rounded right shoulder of Rashi's own final pe (ף)
     in place of its square one: ף's shoulder, leaned to the slant of ך's stem,
     replaces everything right of x 285 (in ף) and above y 250,
  5. simplify every outline with FontForge's Simplify (points only at corners,
     extremes and where the shape needs them, within 1 unit of the original;
     about 40% of Rashi's points), rounded to tenths of a unit, then merge any
     two curves that meet smoothly into one wherever that moves the outline less
     than 2 units and leaves no top, bottom or side inside it (35% of Rashi's
     points in all),
  6. write each letter's outline and advance width into EruditioItalic.sfd
     as text (FontForge never saves the .sfd).

The letters stay upright, as Rashi is drawn; they are not slanted.

Weight 450 was chosen by ink: at the same height, Rashi 450 covers as much of
its advance widths as Eruditio Regular's Hebrew does, less the 4% by which the
Italic's lowercase is lighter than the Regular's.

Letters: the 27 consonants U+05D0-05EA and the Yiddish ligatures U+05F0-05F2.
Vowel points and accents are not included: the Italic has no Hebrew marks yet,
so pointed Hebrew in the Italic shows its points from a fallback font.

CHEAT SHEET (python3 with fontTools and skia-pathops; FontForge must be installed)
  report what would be written, nothing changed:
      python3 family/source/masters/glyphs/italic/rashi_hebrew.py
  write the letters into EruditioItalic.sfd:
      python3 family/source/masters/glyphs/italic/rashi_hebrew.py --apply
  lighter or heavier (Rashi's weight axis runs 100-900):
      python3 family/source/masters/glyphs/italic/rashi_hebrew.py --wght 400 --apply
  larger or smaller (height of he in font units):
      python3 family/source/masters/glyphs/italic/rashi_hebrew.py --height 600 --apply
  keep Rashi's own kotzim:
      python3 family/source/masters/glyphs/italic/rashi_hebrew.py --rashi-kotz --apply
  keep Rashi's own square shoulder on ך:
      python3 family/source/masters/glyphs/italic/rashi_hebrew.py --rashi-shoulder --apply
  take ף's kotz from a different depth below its tip (default 61):
      python3 family/source/masters/glyphs/italic/rashi_hebrew.py --kotz-depth 55 --apply
  then rebuild the Italic:
      fontforge -lang=py -script family/source/build.py \\
          --config family/source/build-config-Italic.json

Running it again replaces the letters it wrote before.  A letter that was not
written by this script (for example one you redrew by hand) is left alone; to
let the script replace it again, delete that glyph from the .sfd first.
"""
import argparse, math, os, re, subprocess, sys, tempfile

import pathops

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', '..'))
SFD_DEFAULT = os.path.join(ROOT, 'family/source/masters/EruditioItalic.sfd')
REGULAR_DEFAULT = os.path.join(ROOT, 'family/source/masters/EruditioRegular.sfd')
DONOR_DEFAULT = os.path.join(ROOT, 'donor-fonts/noto-rashi-hebrew/fonts/variable/NotoRashiHebrew[wght].ttf')
LETTERS = list(range(0x05D0, 0x05EB)) + [0x05F0, 0x05F1, 0x05F2]
KOTZ = [ord(c) for c in 'בדהחךכםספקרת']
KOTZ_FROM = 0x05E3      # Eruditio Regular's final pe
KOTZ_DEPTH = 61         # the kotz is the part of ף less than this far below its tip
CUT_WIDTH = 62          # how much of a Rashi letter's top left is replaced
JOIN_RADIUS = 40        # corners where the kotz meets the roof are rounded over about this distance
SIMPLIFY_ERROR = 1.0    # FontForge's Simplify may move an outline this many units
SHOULDER = {0x05DA: 0x05E3}   # ך takes the rounded shoulder of ף
SHOULDER_Y = 250        # the stem is cut here (the letter's own height)
SHOULDER_X = 285        # and the roof here (in ף; where both roofs are as thick)
MARKER = 'rashi_hebrew'
CREDIT = 'Copyright 2022 The Noto Project Authors (https://github.com/notofonts/hebrew)'
NOTE = ('The Hebrew letters are modified from Noto Rashi Hebrew, licensed under the SIL Open Font '
        'License 1.1. The license is retained at donor-fonts/noto-rashi-hebrew/OFL.txt.')


class SplineSetPen(BasePen):
    """FontForge SplineSet text; quadratic curves come out as exact cubics"""
    def __init__(self, glyphset=None, digits=0):
        super().__init__(glyphset); self.lines = []; self.start = None; self.digits = digits
    def fmt(self, *pts):
        return ' '.join('%g' % (round(v, self.digits) + 0) for p in pts for v in p)
    def _moveTo(self, p):
        self.start = p; self.lines.append('%s m 1' % self.fmt(p))
    def _lineTo(self, p):
        self.lines.append(' %s l 1' % self.fmt(p))
    def _curveToOne(self, a, b, c):
        self.lines.append(' %s c 0' % self.fmt(a, b, c))
    def _closePath(self):
        cur = self._getCurrentPoint()
        if cur is not None and self.fmt(cur) != self.fmt(self.start):
            self._lineTo(self.start)
    _endPath = _closePath


def sfd_path(sfd, code):
    """one glyph's outline from a FontForge .sfd, as a pathops Path"""
    text = open(sfd, encoding='utf-8', newline='').read().replace('\r\n', '\n')
    m = re.search(r'\nEncoding: %d %d \d+\n' % (code, code), text)
    block = text[m.end():text.index('EndChar', m.end())]
    if 'SplineSet' not in block:
        sys.exit('%s: U+%04X has no outline' % (sfd, code))
    path = pathops.Path(); pen = path.getPen(); open_ = False
    for line in block[block.index('SplineSet') + 9:block.index('EndSplineSet')].split('\n'):
        t = line.split()
        if not t: continue
        v = [float(x) for x in t[:-2]]
        if t[-2] == 'm':
            if open_: pen.closePath()
            pen.moveTo(v[0:2]); open_ = True
        elif t[-2] == 'l':
            pen.lineTo(v[0:2])
        elif t[-2] == 'c':
            pen.curveTo(v[0:2], v[2:4], v[4:6])
    if open_: pen.closePath()
    return path


def runs(path, y):
    """the ink along the line at height y, as (left, right) pairs"""
    box = pathops.Path(); p = box.getPen()
    p.moveTo((-2000, y - 0.5)); p.lineTo((-2000, y + 0.5)); p.lineTo((3000, y + 0.5)); p.lineTo((3000, y - 0.5)); p.closePath()
    out = []
    for c in pathops.op(path, box, pathops.PathOp.INTERSECTION).contours:
        b = c.bounds; out.append((b[0], b[2]))
    return sorted(out)


def rect(x0, y0, x1, y1):
    r = pathops.Path(); p = r.getPen()
    p.moveTo((x0, y0)); p.lineTo((x1, y0)); p.lineTo((x1, y1)); p.lineTo((x0, y1)); p.closePath()
    return r


def kotz_piece(regular, depth):
    """the kotz of the Regular's final pe: the part less than depth below its tip"""
    pe = sfd_path(regular, KOTZ_FROM)
    top = pe.bounds[3]
    piece = pathops.op(pe, rect(-2000, top - depth, 3000, top + 10), pathops.PathOp.INTERSECTION)
    left = runs(piece, top - depth + 1)[0][0]
    return piece, left, top - depth


def vruns(path, x):
    """the ink along the vertical line at x, as (bottom, top) pairs"""
    return sorted((c.bounds[1], c.bounds[3]) for c in
                  pathops.op(path, rect(x - 0.5, -2000, x + 0.5, 3000), pathops.PathOp.INTERSECTION).contours)


def put_shoulder(path, donor):
    """replace the letter's right shoulder with the donor's: the donor is leaned to the
    slant of the letter's stem and moved so stems and roofs meet; the seams are rounded"""
    def mid(p, y):
        r = runs(p, y)[-1]; return (r[0] + r[1]) / 2
    ys = SHOULDER_Y
    lean = (mid(path, ys + 60) - mid(path, ys)) / 60 - (mid(donor, ys + 60) - mid(donor, ys)) / 60
    def moved(dx, dy):
        m = pathops.Path()
        donor.draw(TransformPen(m.getPen(), (1, 0, lean, 1, dx - lean * (ys - dy), dy)))
        return m
    dx = dy = 0.0
    for _ in range(6):                    # stems meet at the cut, roof tops at the cut in the roof
        dx = runs(path, ys)[-1][1] - runs(moved(0, dy), ys)[-1][1]
        xk = SHOULDER_X + dx
        dy += vruns(path, xk)[-1][1] - vruns(moved(dx, dy), xk)[-1][1]
    xk = SHOULDER_X + dx; piece = moved(dx, dy)
    keep = pathops.op(path, rect(xk, ys, 3000, 3000), pathops.PathOp.DIFFERENCE)
    piece = pathops.op(piece, rect(xk - 4, ys - 4, 3000, 3000), pathops.PathOp.INTERSECTION)
    path = pathops.op(keep, piece, pathops.PathOp.UNION)
    roof = vruns(path, xk - 10)[-1]
    path, _ = smooth_joins(path, (xk - 30, roof[0] - 40, xk + 30, roof[1] + 10), 30)
    path, _ = smooth_joins(path, (xk - 100, ys - 30, xk + 200, ys + 30), 40)
    return path


def put_kotz(path, piece, piece_left, piece_bottom):
    """replace the narrow stub at the top left of a Rashi letter by the kotz"""
    top = path.bounds[3]
    roof = None
    for d in range(1, 120):                       # the roof starts where the top run gets wide
        r = runs(path, top - d)
        if r and r[0][1] - r[0][0] > 100:
            roof = top - d; left = r[0][0]; break
    if roof is None:
        return path, None
    # cut the stub off a little inside the roof, and sink the kotz a little deeper, so the
    # outlines cross cleanly instead of running along each other
    cut, base = roof - 3, roof - 6
    path = pathops.op(path, rect(-2000, cut, left + CUT_WIDTH, top + 10), pathops.PathOp.DIFFERENCE)
    x0 = runs(path, base)[0][0] + 1
    k = pathops.Path(); piece.draw(TransformPen(k.getPen(), (1, 0, 0, 1, x0 - piece_left, base - piece_bottom)))
    path = pathops.op(path, k, pathops.PathOp.UNION)
    # the joins between the kotz and the roof come out as corners: round them
    path, n = smooth_joins(path, (left - 20, roof - 30, left + CUT_WIDTH + 60, roof + 15), JOIN_RADIUS)
    return path, (top, roof)


class CubicPen(BasePen):
    """contours as lists of cubic segments (lines and quadratics made cubic)"""
    def __init__(self):
        super().__init__(None); self.contours = []
    def _moveTo(self, p):
        self.contours.append([]); self.start = p
    def _lineTo(self, p):
        a = self._getCurrentPoint()
        self.contours[-1].append((a, lerp(a, p, 1 / 3), lerp(a, p, 2 / 3), p))
    def _curveToOne(self, b, c, d):
        self.contours[-1].append((self._getCurrentPoint(), b, c, d))
    def _closePath(self):
        a = self._getCurrentPoint()
        if dist(a, self.start) > 1e-6: self._lineTo(self.start)
    _endPath = _closePath


def lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
def dist(a, b): return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
def unit(v):
    n = (v[0] ** 2 + v[1] ** 2) ** 0.5
    return (v[0] / n, v[1] / n) if n > 1e-9 else (0.0, 0.0)

def split(seg, t):
    a, b, c, d = seg
    ab, bc, cd = lerp(a, b, t), lerp(b, c, t), lerp(c, d, t)
    abc, bcd = lerp(ab, bc, t), lerp(bc, cd, t); m = lerp(abc, bcd, t)
    return (a, ab, abc, m), (m, bcd, cd, d)

def tangent(seg, end):
    """direction of travel at the segment's start (end=False) or end (end=True)"""
    a, b, c, d = seg
    pts = (d, c, b, a) if end else (a, b, c, d)
    for q in pts[1:]:
        if dist(q, pts[0]) > 1e-6:
            v = unit((q[0] - pts[0][0], q[1] - pts[0][1]))
            return (-v[0], -v[1]) if end else v
    return (0.0, 0.0)

def seglen(seg):
    pts = [split(seg, t)[0][3] if t < 1 else seg[3] for t in [i / 16 for i in range(1, 17)]]
    return sum(dist(p, q) for p, q in zip([seg[0]] + pts, pts))

def trim(seg, r, from_end):
    """cut the segment r units (along it) from one end; returns the part kept"""
    lo, hi = 0.0, 1.0
    for _ in range(30):
        t = (lo + hi) / 2
        part = split(seg, 1 - t)[1] if from_end else split(seg, t)[0]   # the piece cut away
        if seglen(part) < r: lo = t
        else: hi = t
    t = (lo + hi) / 2
    return split(seg, 1 - t)[0] if from_end else split(seg, t)[1]


def smooth_joins(path, box, radius):
    """round every sharp corner inside box (x0, y0, x1, y1) with a curve"""
    pen = CubicPen(); path.draw(pen)
    out = pathops.Path(); op = out.getPen(); rounded = 0
    inside = lambda p: box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]
    for segs in pen.contours:
        # drop the tiny segments the boolean leaves at a join; the next segment starts where
        # the dropped one did, its first handle moved with it
        i = 0
        while i < len(segs) and len(segs) > 2:
            s = segs[i]
            if dist(s[0], s[3]) < 3 and seglen(s) < 4:
                j = (i + 1) % len(segs); n = segs[j]
                dx, dy = s[0][0] - n[0][0], s[0][1] - n[0][1]
                segs[j] = (s[0], (n[1][0] + dx, n[1][1] + dy), n[2], n[3])
                del segs[i]; i = 0
            else:
                i += 1
        guard = 0
        while guard < 50:
            guard += 1
            for i in range(len(segs)):
                a, b = segs[i], segs[(i + 1) % len(segs)]
                if not inside(a[3]): continue
                ta, tb = tangent(a, True), tangent(b, False)
                if ta[0] * tb[0] + ta[1] * tb[1] > 0.985: continue      # already smooth (under ~10 degrees)
                # turn the list so the corner is between the last segment and the first, then cut
                # radius units of outline away on each side, across as many segments as that takes
                segs = segs[i + 1:] + segs[:i + 1]
                r = radius
                while len(segs) > 4 and seglen(segs[-1]) <= r:
                    r -= seglen(segs.pop())
                segs[-1] = trim(segs[-1], r, True)
                r = radius
                while len(segs) > 4 and seglen(segs[0]) <= r:
                    r -= seglen(segs.pop(0))
                segs[0] = trim(segs[0], r, False)
                A, B = segs[-1][3], segs[0][0]
                da, db = tangent(segs[-1], True), tangent(segs[0], False)
                k = 0.45 * dist(A, B)
                segs.append((A, (A[0] + da[0] * k, A[1] + da[1] * k), (B[0] - db[0] * k, B[1] - db[1] * k), B))
                rounded += 1
                break
            else:
                break
        op.moveTo(segs[0][0])
        for s in segs:
            if all(abs((s[3][0] - s[0][0]) * (q[1] - s[0][1]) - (s[3][1] - s[0][1]) * (q[0] - s[0][0]))
                   < 0.01 * max(dist(s[0], s[3]), 1e-9) for q in (s[1], s[2])):
                op.lineTo(s[3])                   # straight: keep it a line
            else:
                op.curveTo(s[1], s[2], s[3])
        op.closePath()
    return out, rounded


# ---- fewer points: merge two curves into one where the shape allows --------------------

def bez(seg, t):
    a, b, c, d = seg; u = 1 - t
    return tuple(u**3 * a[k] + 3*u*u*t * b[k] + 3*u*t*t * c[k] + t**3 * d[k] for k in (0, 1))

def dbez(seg, t):
    a, b, c, d = seg; u = 1 - t
    return tuple(3*u*u * (b[k]-a[k]) + 6*u*t * (c[k]-b[k]) + 3*t*t * (d[k]-c[k]) for k in (0, 1))

def fit_cubic(pts, P0, P3, t0, t1):
    """the cubic from P0 to P3, leaving along t0 and arriving along t1, nearest to pts"""
    L = [0.0]
    for p, q in zip(pts, pts[1:]): L.append(L[-1] + dist(p, q))
    us = [l / L[-1] for l in L]
    seg = None
    for _ in range(8):
        c00 = c01 = c11 = x0 = x1 = 0.0
        for p, u in zip(pts, us):
            v = 1 - u; b1, b2 = 3*v*v*u, 3*v*u*u
            A1 = (t0[0]*b1, t0[1]*b1); A2 = (-t1[0]*b2, -t1[1]*b2)
            r = tuple(p[k] - (P0[k]*(v**3 + b1) + P3[k]*(b2 + u**3)) for k in (0, 1))
            c00 += A1[0]**2 + A1[1]**2; c01 += A1[0]*A2[0] + A1[1]*A2[1]; c11 += A2[0]**2 + A2[1]**2
            x0 += A1[0]*r[0] + A1[1]*r[1]; x1 += A2[0]*r[0] + A2[1]*r[1]
        det = c00*c11 - c01*c01
        if abs(det) < 1e-9: return None
        a1 = (x0*c11 - c01*x1) / det; a2 = (c00*x1 - c01*x0) / det
        chord = dist(P0, P3)
        if a1 <= 0 or a2 <= 0 or a1 > 1.5 * chord or a2 > 1.5 * chord: return None
        seg = (P0, (P0[0] + t0[0]*a1, P0[1] + t0[1]*a1), (P3[0] - t1[0]*a2, P3[1] - t1[1]*a2), P3)
        new = []
        for p, u in zip(pts, us):          # move each sample's parameter to its nearest point
            q = bez(seg, u); d1 = dbez(seg, u)
            den = d1[0]**2 + d1[1]**2
            new.append(min(1.0, max(0.0, u - ((q[0]-p[0])*d1[0] + (q[1]-p[1])*d1[1]) / den)) if den > 1e-9 else u)
        us = new
    return seg

def max_error(seg, pts):
    """how far the samples are from the cubic (densely searched)"""
    cs = [bez(seg, i / 200) for i in range(201)]
    return max(min(dist(p, c) for c in cs) for p in pts)

def shallow_extremes(seg, P0, P3, limit=2.0):
    """True if the cubic has no top, bottom or side inside it that stands out more than limit"""
    cs = [bez(seg, i / 100) for i in range(101)]
    for k in (0, 1):
        lo, hi = min(P0[k], P3[k]), max(P0[k], P3[k])
        if min(c[k] for c in cs) < lo - limit or max(c[k] for c in cs) > hi + limit:
            return False
    return True

def merge_points(lines, tol=2.0, smooth=10.0):
    """take out on-curve points where the two curves on either side can be one"""
    contours = []
    for l in lines:
        t = l.split()
        if len(t) < 3 or t[-2] not in 'mlc': continue
        v = [float(x) for x in t[:-2]]
        if t[-2] == 'm': contours.append([(v[0], v[1])]); segs = contours[-1]
        elif t[-2] == 'l': segs.append(('l', (v[0], v[1])))
        else: segs.append(('c', (v[0], v[1]), (v[2], v[3]), (v[4], v[5])))
    out = ['SplineSet']
    for c in contours:
        start, items = c[0], c[1:]
        # as cubic segments, remembering which were lines
        segs, cur = [], start
        for it in items:
            if it[0] == 'l': segs.append(['l', (cur, lerp(cur, it[1], 1/3), lerp(cur, it[1], 2/3), it[1])])
            else: segs.append(['c', (cur, it[1], it[2], it[3])])
            cur = segs[-1][1][3]
        if segs and dist(segs[-1][1][3], start) > 1e-6:
            segs.append(['l', (cur, lerp(cur, start, 1/3), lerp(cur, start, 2/3), start)])
        for sg in segs:                            # what each segment must stay close to: the outline as it came
            sg.append([bez(sg[1], k / 12) for k in range(1, 12)])
        cos_s = math.cos(math.radians(smooth))
        while len(segs) > 2:
            best = None
            for i in range(len(segs)):
                A, B = segs[i - 1], segs[i]
                if A[0] == 'l' and B[0] == 'l':
                    continue                       # two lines meeting: a corner, or already merged by FontForge
                ta, tb = tangent(A[1], True), tangent(B[1], False)
                if ta[0]*tb[0] + ta[1]*tb[1] < cos_s: continue      # a corner stays
                P0, P3 = A[1][0], B[1][3]
                pts = [P0] + A[2] + [A[1][3]] + B[2] + [P3]
                seg = fit_cubic(pts, P0, P3, tangent(A[1], False), tangent(B[1], True))
                if seg is None or not shallow_extremes(seg, P0, P3): continue
                e = max_error(seg, pts)
                if e <= tol and (best is None or e < best[0]): best = (e, i, seg)
            if best is None: break
            e, i, seg = best
            merged = ['c', seg, segs[i - 1][2] + [segs[i - 1][1][3]] + segs[i][2]]
            if i == 0:
                segs = [merged] + segs[1:-1]
            else:
                segs = segs[:i - 1] + [merged] + segs[i + 1:]
        f = lambda *ps: ' '.join('%g' % (round(v, 1) + 0) for p in ps for v in p)
        out.append('%s m 1' % f(segs[0][1][0]))
        for kind, sg, _ in segs:
            out.append(' %s l 1' % f(sg[3]) if kind == 'l' else ' %s c 0' % f(sg[1], sg[2], sg[3]))
    out.append('EndSplineSet')
    return out


SIMPLIFY_SCRIPT = r"""
import sys, fontforge
f = fontforge.open(sys.argv[1]); err = float(sys.argv[3])
for g in f.glyphs():
    g.removeOverlap()
    g.addExtrema('all')
    g.simplify(err, ('mergelines', 'smoothcurves', 'setstarttoextremum', 'removesingletonpoints'))
    g.addExtrema('all')
    g.round(10)        # tenths of a unit: whole units would leave small kinks at smooth points
    g.correctDirection()                         # FontForge's way: outer contours clockwise ...
    layer = g.foreground
    for c in layer: c.reverseDirection()         # ... turned round: counter-clockwise, as in the rest of the Italic
    g.foreground = layer
f.save(sys.argv[2])
"""


def simplify(glyphs, error):
    """run FontForge's Simplify over the outlines: points only where the shape needs them"""
    d = tempfile.mkdtemp()
    src, dst, script = (os.path.join(d, n) for n in ('in.sfd', 'out.sfd', 'simplify.py'))
    open(script, 'w').write(SIMPLIFY_SCRIPT)
    chars = []
    for i, (u, (width, ss)) in enumerate(sorted(glyphs.items())):
        chars += ['StartChar: uni%04X' % u, 'Encoding: %d %d %d' % (u, u, i), 'Width: %d' % width,
                  'LayerCount: 2', 'Fore'] + ss + ['EndChar', '']
    head = ['SplineFontDB: 3.2', 'FontName: tmp', 'FullName: tmp', 'FamilyName: tmp', 'Weight: Regular',
            'Ascent: 819', 'Descent: 205', 'LayerCount: 2', 'Layer: 0 0 "Back" 1', 'Layer: 1 0 "Fore" 0',
            'Encoding: UnicodeFull', 'BeginChars: 1114112 %d' % len(glyphs), '']
    open(src, 'w').write('\n'.join(head + chars + ['EndChars', 'EndSplineFont', '']))
    r = subprocess.run(['fontforge', '-lang=py', '-script', script, src, dst, str(error)],
                       capture_output=True, text=True)
    if r.returncode or not os.path.exists(dst):
        sys.exit('FontForge could not simplify the outlines:\n' + r.stderr[-2000:])
    text = open(dst, encoding='utf-8').read()
    out = {}
    for u in glyphs:
        m = re.search(r'\nEncoding: %d %d \d+\n' % (u, u), text)
        block = text[m.end():text.index('EndChar', m.end())]
        ss = block[block.index('SplineSet'):block.index('EndSplineSet') + len('EndSplineSet')]
        out[u] = (glyphs[u][0], merge_points(ss.split('\n')))
    return out


def letters(donor, wght, height, regular=None, depth=KOTZ_DEPTH, shoulders=True):
    var = TTFont(donor)
    font = instancer.instantiateVariableFont(var, {'wght': wght})
    gs = font.getGlyphSet(); cmap = font.getBestCmap()
    bp = BoundsPen(gs); gs[cmap[0x05D4]].draw(bp)
    scale = height / bp.bounds[3]
    kotz = kotz_piece(regular, depth) if regular else None
    out = {}; tops = {}
    def outline(u):
        rec = DecomposingRecordingPen(gs); gs[cmap[u]].draw(rec)
        path = pathops.Path()
        rec.replay(TransformPen(path.getPen(), (scale, 0, 0, scale, 0, 0)))
        return pathops.simplify(path)         # PostScript direction, overlaps removed
    for u in LETTERS:
        name = cmap[u]
        path = outline(u)
        if shoulders and u in SHOULDER:
            path = put_shoulder(path, outline(SHOULDER[u]))
        if kotz and u in KOTZ:
            path, tops[u] = put_kotz(path, *kotz)
            if tops[u] is None:
                sys.exit('U+%04X: no roof found under the kotz' % u)
        pen = SplineSetPen(digits=3); path.draw(pen)
        out[u] = (round(gs[name].width * scale), ['SplineSet'] + pen.lines + ['EndSplineSet'])
    return scale, simplify(out, SIMPLIFY_ERROR), tops


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sfd', default=SFD_DEFAULT, help='Italic master (default: %(default)s)')
    ap.add_argument('--donor', default=DONOR_DEFAULT, help='Noto Rashi variable font (default: %(default)s)')
    ap.add_argument('--wght', type=float, default=450, help="Rashi weight, 100-900 (default: %(default)s)")
    ap.add_argument('--height', type=float, default=589, help='height of he in font units (default: %(default)s)')
    ap.add_argument('--regular', default=REGULAR_DEFAULT, help='where the kotz comes from (default: %(default)s)')
    ap.add_argument('--kotz-depth', type=float, default=KOTZ_DEPTH,
                    help="how far below the tip of ף the kotz is cut off (default: %(default)s)")
    ap.add_argument('--rashi-kotz', action='store_true', help="keep Rashi's own kotzim")
    ap.add_argument('--rashi-shoulder', action='store_true', help="keep Rashi's own square shoulder on ך")
    ap.add_argument('--apply', action='store_true', help='write the letters into the .sfd')
    a = ap.parse_args()

    scale, glyphs, tops = letters(a.donor, a.wght, a.height, None if a.rashi_kotz else a.regular, a.kotz_depth,
                                   not a.rashi_shoulder)
    print('Noto Rashi Hebrew weight %g, scaled %.4f (he %g units high)' % (a.wght, scale, a.height))
    if tops:
        print("  kotz of ף (top %g units) on: " % a.kotz_depth +
              ' '.join('%s (roof %d)' % (chr(u), r) for u, (t, r) in sorted(tops.items())))
    else:
        print("  Rashi's own kotzim kept")
    print("  ך: Rashi's own square shoulder kept" if a.rashi_shoulder else "  ך: rounded shoulder of ף")
    print('  ' + ' '.join('%s %d' % (chr(u), glyphs[u][0]) for u in LETTERS))
    if not a.apply:
        print('add --apply to write them'); return

    text = open(a.sfd, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    m = re.search(r'BeginChars: (\d+) (\d+)', text); encsize, count = int(m.group(1)), int(m.group(2))
    added, done, kept = [], [], []
    for u in LETTERS:
        name = 'uni%04X' % u
        width, ss = glyphs[u]
        old = re.search(r'StartChar: \S+%sEncoding: %d %d (\d+)' % (nl, u, u), text)
        if old:
            a0 = old.start(); a1 = text.index('EndChar', a0) + len('EndChar')
            if MARKER not in text[a0:a1]:
                kept.append(chr(u)); continue
            gid = int(old.group(1))
        else:
            gid = count; count += 1
        new = nl.join(['StartChar: ' + name, 'Encoding: %d %d %d' % (u, u, gid), 'Width: %d' % width,
                       'VWidth: 0', 'Flags: W', 'LayerCount: 2', 'Fore'] + ss +
                      ['Comment: "%s wght %g height %g kotz %s"' % (MARKER, a.wght, a.height,
                       'rashi' if a.rashi_kotz else '%g' % a.kotz_depth) +
                      (' shoulder rashi' if a.rashi_shoulder and u in SHOULDER else ''), 'EndChar'])
        if old: text = text[:a0] + new + text[a1:]
        else: added.append(new)
        done.append(chr(u))
    if added:
        i = text.rindex('EndChars')
        text = text[:i] + nl.join(added) + nl + text[i:]
        text = text.replace(m.group(0), 'BeginChars: %d %d' % (encsize, count), 1)
    # credit the donor, as its license requires
    cp = re.search(r'^Copyright: (.*)$', text, re.M)
    if CREDIT not in cp.group(1):
        text = text[:cp.end(1)] + '; ' + CREDIT + text[cp.end(1):]
    uc = re.search(r'^UComments: "(.*)"$', text, re.M)
    if uc and NOTE not in uc.group(1):
        text = text[:uc.end(1)] + ' ' + NOTE + text[uc.end(1):]
    open(a.sfd, 'w', encoding='utf-8', newline='').write(text)
    print('wrote %d letters: %s' % (len(done), ' '.join(done)))
    if kept: print('left alone (not written by this script): ' + ' '.join(kept))


if __name__ == '__main__':
    main()
