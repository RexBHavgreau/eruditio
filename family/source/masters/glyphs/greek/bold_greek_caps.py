#!/usr/bin/env python3
r"""Rebuild the bold Greek capitals Γ Δ Θ Λ Ξ Σ Φ Ψ Ω from the Regular outlines.

Only the thick strokes are made heavier, by what the same kind of stroke gains in
the Bold Latin; thin strokes and serifs keep their Regular size, and the small
serifs at the ends of bars gain about 10 units, as E's do in Bold.

  letter  model in the Bold Latin   change
  Γ       E, F                      stem +53
  Σ       Z                         upper diagonal +64; lower diagonal and bars kept
  Λ Δ     A                         right stroke +57; left stroke kept; rounded apex cap
  Θ       O                         Bold O exactly, plus Regular Θ's bar, shortened to fit
  Φ Ω     O                         round sides +61; Φ's stem +53
  Ψ       H                         stem +53, arms +55
  Ξ       E                         bars kept; only the end serifs grow

Each glyph keeps the advance width it has in the Bold master (so spacing and kerning
stay), the width change is shared between the two sidebearings, and its anchors
follow the outline. Every move is horizontal, so serif bottoms and bars stay flat.

CHEAT SHEET
  report only (nothing is written):
    python3 bold_greek_caps.py
  one or a few letters:
    python3 bold_greek_caps.py --only Sigma,Xi
  write the new outlines into the Bold master:
    python3 bold_greek_caps.py --apply
  write to another file instead:
    python3 bold_greek_caps.py --apply --out /tmp/Bold-test.sfd
  a preview picture (Regular, Bold master, new), needs matplotlib:
    python3 bold_greek_caps.py --png preview.png

The SFD is edited as text (CRLF kept); FontForge never saves it. After --apply,
rebuild the Bold font:
  fontforge -lang=py -script family/source/build.py --config family/source/build-config-bold.json
Running --apply twice gives the same result: the outlines always come from Regular.
"""
import argparse, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
MASTERS = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'hebrew'))
import hebrew_weight as hw

NAMES = ['Gamma', 'Delta', 'Theta', 'Lambda', 'Xi', 'Sigma', 'Phi', 'Psi', 'Omega']


def load(path): return open(path, encoding='utf-8', newline='').read()


def span(text, name):
    i = text.index('StartChar: %s\r\n' % name); j = text.index('EndChar', i)
    a = text.index('SplineSet\r\n', text.index('\r\nFore\r\n', i)) + len('SplineSet\r\n'); b = text.index('EndSplineSet', a)
    assert b < j; return a, b


def contours(text, name):
    a, b = span(text, name); return hw.parse(text[a:b])[0]


def width(text, name):
    i = text.index('StartChar: %s\r\n' % name); return int(re.search(r'Width: (-?\d+)', text[i:]).group(1))


def shift(cs, dx, dy=0):
    return [[[k, [(x + dx, y + dy) for x, y in p], f, i] for k, p, f, i in c] for c in cs]
import numpy as np
from PIL import Image, ImageDraw


def polys(cs):
    return [[hw.bez(*s, t) for s in hw.segments(k) for t in np.linspace(0, 1, 13)[:-1]] for k in cs]


def runs_at(cs, y):
    """ink runs (x0, x1) on the horizontal line at y."""
    r = hw.Raster(cs); i = int(round(r.h - (y - r.y0) * hw.S)); row = list(r.ink[i]) + [0]
    out, st = [], None
    for j, v in enumerate(row):
        if v and st is None: st = j
        if not v and st is not None: out.append(((st / hw.S) + r.x0, (j / hw.S) + r.x0)); st = None
    return out


def smooth_nodes(old, new, tol=0.995):
    """Where a node was smooth in old (its handles in line), line its handles up in new."""
    for oc, nc in zip(old, new):
        m = len(oc)
        closes = np.hypot(oc[-1][1][-1][0] - oc[0][1][0][0], oc[-1][1][-1][1] - oc[0][1][0][1]) < 1e-6
        last = m - 1
        for i in range(m):
            # node i ends command i (the closing command ends at node 0)
            ci = last if (i == 0 and closes) else i
            nxt = (ci + 1) if ci + 1 < m else (1 if closes else None)
            if nxt is None or oc[ci][0] != 'c' or oc[nxt][0] != 'c':
                continue
            P = np.array(oc[ci][1][2]); a = np.array(oc[ci][1][1]) - P; b = np.array(oc[nxt][1][0]) - P
            la, lb = np.hypot(*a), np.hypot(*b)
            if la < 1e-6 or lb < 1e-6 or float(np.dot(a, b)) / (la * lb) > -tol:
                continue
            Pn = np.array(nc[ci][1][2]); an = np.array(nc[ci][1][1]) - Pn; bn = np.array(nc[nxt][1][0]) - Pn
            u = bn / (np.hypot(*bn) or 1) - an / (np.hypot(*an) or 1); u = u / (np.hypot(*u) or 1)
            nc[ci][1][1] = tuple(Pn - u * np.hypot(*an)); nc[nxt][1][0] = tuple(Pn + u * np.hypot(*bn))
            if i == 0 and closes:
                nc[0][1][0] = tuple(Pn)
    return new


def split_xextrema(cs, lo=0.04, hi=0.96):
    """Add a smooth node wherever a curve turns vertical inside a segment (its leftmost or
    rightmost point), so that point is a node and moves with horizontal growth."""
    out = []
    for c in cs:
        nc, last = [], None
        for kind, pts, fl, ind in c:
            if kind != 'c':
                nc.append([kind, list(pts), fl, ind]); last = np.array(pts[-1], float); continue
            p0, p1, p2, p3 = last, *[np.array(p, float) for p in pts]
            a = -p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]; b = 2 * (p0[0] - 2 * p1[0] + p2[0]); cc = p1[0] - p0[0]
            ts = []
            if abs(a) < 1e-9:
                if abs(b) > 1e-9: ts = [-cc / b]
            else:
                disc = b * b - 4 * a * cc
                if disc >= 0: ts = [(-b + s * disc ** 0.5) / (2 * a) for s in (1, -1)]
            ts = sorted(t for t in ts if lo < t < hi)
            seg, done = (p0, p1, p2, p3), 0.0
            for t in ts:
                tt = (t - done) / (1 - done)
                q0, q1, q2, q3 = seg
                a1 = q0 + (q1 - q0) * tt; b1 = q1 + (q2 - q1) * tt; c1 = q2 + (q3 - q2) * tt
                a2 = a1 + (b1 - a1) * tt; b2 = b1 + (c1 - b1) * tt; m = a2 + (b2 - a2) * tt
                nc.append(['c', [tuple(a1), tuple(a2), tuple(m)], ' 256', ind])
                seg, done = (m, b2, c1, q3), t
            nc.append(['c', [tuple(seg[1]), tuple(seg[2]), tuple(seg[3])], fl, ind]); last = seg[3]
        out.append(nc)
    return out


def _nearest(P, line):
    """nearest point on a polyline: (signed distance (left of direction = +), normal, distance past the ends)."""
    best = None
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        a, b = np.array((ax, ay), float), np.array((bx, by), float)
        v = b - a; L = np.hypot(*v); u = v / L
        t = float(np.dot(P - a, u)); tc = min(max(t, 0.0), L)
        Q = a + u * tc; dist = np.hypot(*(P - Q))
        if best is None or dist < best[0]:
            n = np.array((-u[1], u[0]))
            past = max(0.0, -t) if tc == 0 else (max(0.0, t - L) if tc == L else 0.0)
            best = (dist, float(np.dot(P - (a + u * t), n)), n, past)
    return best[1], best[2], best[3]


def hgrow(cs, strokes):
    """Like grow, but every move is horizontal (so serif bottoms and bars stay flat).
    stroke: line (polyline along the stroke), h (extra horizontal thickness),
    right (share of h added on the +x side, default 0.5), reach (number or f(x, y)), fade."""
    def disp(P):
        P = np.array(P, float); dx = 0.0
        for s in strokes:
            d, n, past = _nearest(P, s['line'])
            reach = s.get('reach', 120); reach = reach(*P) if callable(reach) else reach
            fade = s.get('fade', 40)
            ad = abs(d)
            w = 1.0 if ad <= reach else max(0.0, 1 - (ad - reach) / fade)
            w *= max(0.0, 1 - past / s.get('endfade', fade))
            sx = d * n[0]                                   # >0: point lies on the +x side
            ramp = s.get('ramp', 3.0); ramp = ramp(*P) if callable(ramp) else ramp
            t = min(1.0, abs(sx) / ramp)
            r = s.get('right', 0.5)
            side = s.get('rfn' if sx > 0 else 'lfn')
            if side: w *= side(*P)
            dx += (t * s['h'] * r if sx > 0 else -t * s['h'] * (1 - r)) * w
        return dx
    out = [[[k, [(x + disp((x, y)), y) for x, y in pts], fl, ind] for k, pts, fl, ind in c] for c in cs]
    return smooth_nodes(cs, out)


def centres(cs, ys, pick):
    """centre line through one stroke: pick(runs) chooses the run at each y."""
    return [((lambda r: (r[0] + r[1]) / 2)(pick(runs_at(cs, y))), y) for y in ys]


def extend(line, lo=-60, hi=720):
    (x0, y0), (x1, y1) = line[0], line[1]; (xa, ya), (xb, yb) = line[-2], line[-1]
    def at(xa, ya, xb, yb, y): return xa + (xb - xa) * (y - ya) / (yb - ya)
    first = (at(x0, y0, x1, y1, lo if y0 < y1 else hi), lo if y0 < y1 else hi)
    last = (at(xa, ya, xb, yb, hi if y0 < y1 else lo), hi if y0 < y1 else lo)
    return [first] + line + [last]


STEM, ROUND = 53, 61
def serifzone(core, serif, lo=70, hi=590):
    return lambda x, y: core if lo < y < hi else serif
def vline(x, lo=-60, hi=720): return [(x, lo), (x, hi)]
def stub(x, ylo, yhi, h, inward_right):   # small vertical serif at a bar's end
    return dict(line=vline(x, ylo, yhi), h=h, right=1.0 if inward_right else 0.0, reach=lambda X, Y: 40, fade=8, endfade=10)
def rec(R, n):
    c = contours(R, n)
    if n == 'Gamma':
        return [dict(line=vline(152.5), h=STEM, right=0.95, reach=130, fade=40),
                stub(459.5, 540, 700, 12, False)]
    if n == 'Xi':
        return [stub(92, 470, 600, 10, True), stub(564.5, 470, 600, 10, False),
                stub(86.5, 50, 200, 10, True), stub(590, 50, 200, 10, False),
                stub(195, 270, 390, 6, True), stub(472, 270, 390, 6, False)]
    if n == 'Theta':
        return 'special'
    if n in ('Lambda', 'Delta'):
        ys = [120, 200, 300, 400, 480]
        right = centres(c, ys, lambda rs: rs[-1])
        top = max(y for cc in c for k, pts, fl, ind in cc for x, y in pts)
        return [dict(line=extend(right), h=57, right=0.77, reach=serifzone(50, 140, 60, 900), fade=30,
                     lfn=lambda x, y: min(1.0, max(0.0, (top - 120 - y) / 330)),
                     ramp=lambda x, y: 3 + 70 * min(1.0, max(0.0, (y - (top - 160)) / 100)))]
    if n == 'Sigma':
        ys = [600, 520, 470, 420, 370]
        diag = centres(c, ys, lambda rs: rs[0] if len(rs) == 1 else min(rs, key=lambda r: abs((r[0]+r[1])/2 - 250)))
        return [dict(line=diag, h=64, right=0.86, reach=48, fade=25, endfade=40),
                stub(522, 470, 600, 10, False), stub(555, 60, 200, 10, False)]
    if n == 'Phi':
        return [dict(line=vline(300.5), h=STEM, reach=serifzone(46, 130), fade=25),
                dict(line=vline(61, 200, 460), h=ROUND, right=0.93, reach=50, fade=150),
                dict(line=vline(546.5, 200, 460), h=ROUND, right=0.07, reach=50, fade=150)]
    if n == 'Psi':
        ys = [560, 520, 470, 420, 380]
        L = centres(c, ys, lambda rs: rs[0]); Rr = centres(c, ys, lambda rs: rs[-1])
        return [dict(line=vline(399.5), h=STEM, reach=serifzone(46, 130), fade=25),
                dict(line=L, h=55, right=0.5, reach=45, fade=30, endfade=60),
                dict(line=Rr, h=55, right=0.5, reach=45, fade=30, endfade=60)]
    if n == 'Omega':
        return [dict(line=vline(133.5, 180, 480), h=ROUND, right=0.93, reach=50, fade=120),
                dict(line=vline(648, 180, 480), h=ROUND, right=0.07, reach=50, fade=120),
                stub(72, -20, 140, 10, True), stub(708, -20, 140, 10, False)]
def theta(R, B):
    o = [[list(s) for s in cc] for cc in contours(B, 'O')]
    reg = contours(R, 'Theta'); bar = [cc for cc in reg if all(130 < y < 460 for _, pts, _, _ in cc for x, y in pts)]
    # Regular gaps between bar and inner sides 75/74; Bold O counter 201..559 → same gaps scaled 0.81
    cx = 364; lo, hi = 201 + 61, 559 - 61; half = (510 - 218) / 2; nh = (hi - lo) / 2
    out = []
    for cc in bar:
        out.append([[k, [(x - (half - nh) if x > cx else x + (half - nh), y) for x, y in pts], fl, ind] for k, pts, fl, ind in cc])
    out = shift(out, (lo + hi) / 2 - cx)
    return o + out
def build(R, B, n):
    if n == 'Theta': return theta(R, B)
    return hgrow(split_xextrema(contours(R, n)), rec(R, n))
def place(R, B, n, cs):
    """keep the Bold advance; share the width change between the sidebearings."""
    rr = [x for p in polys(contours(R, n)) for x, y in p]; nn = [x for p in polys(cs) for x, y in p]
    wR, wB = width(R, n), width(B, n)
    grow = (max(nn) - min(nn)) - (max(rr) - min(rr))
    lsb = min(rr) + ((wB - wR) - grow) / 2
    return shift(cs, lsb - min(nn))

def anchors(text, n):
    i = text.index('StartChar: %s\r\n' % n); j = text.index('EndChar', i)
    return {m.group(1): (float(m.group(2)), float(m.group(3)))
            for m in re.finditer(r'AnchorPoint: "(\w+)" (-?[\d.]+) (-?[\d.]+) basechar', text[i:j])}


def ink_centre(cs):
    xs = [x for p in polys(cs) for x, y in p]; return (min(xs) + max(xs)) / 2


def splice(R, B, names):
    t = B
    for n in names:
        cs = place(R, B, n, build(R, B, n))
        a, b = span(t, n); t = t[:a] + hw.write(cs, '\r\n') + t[b:]
        ra = anchors(R, n); off = ink_centre(cs) - ink_centre(contours(R, n))
        i = t.index('StartChar: %s\r\n' % n); j = t.index('EndChar', i)
        def fix(m):
            x = ra[m.group(1)][0] + off if m.group(1) in ra else float(m.group(2))
            return 'AnchorPoint: "%s" %s %s basechar' % (m.group(1), hw.fmt(round(x)), m.group(3))
        t = t[:i] + re.sub(r'AnchorPoint: "(\w+)" (-?[\d.]+) (-?[\d.]+) basechar', fix, t[i:j]) + t[j:]
    return t


def report(R, B, names):
    f = lambda rs: ' '.join('%d-%d' % (a, b) for a, b in rs)
    for n in names:
        cs = place(R, B, n, build(R, B, n))
        print('%s  (advance %d)' % (n, width(B, n)))
        for y in (30, 150, 330, 520, 600):
            print('   y=%-3d new %-28s regular %s' % (y, f(runs_at(cs, y)), f(runs_at(contours(R, n), y))))


def preview(R, B, names, png):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    from matplotlib.path import Path; from matplotlib.patches import PathPatch
    def path(cs, dx, dy):
        v, c = [], []
        for p in polys(cs):
            v += [(x + dx, y + dy) for x, y in p] + [(0, 0)]
            c += [Path.MOVETO] + [Path.LINETO] * (len(p) - 1) + [Path.CLOSEPOLY]
        return Path(v, c)
    fig, ax = plt.subplots(figsize=(2.6 * len(names), 7)); X = 0
    for row, (lab, get) in enumerate([('Regular', lambda n: (contours(R, n), width(R, n))),
                                      ('Bold master', lambda n: (contours(B, n), width(B, n))),
                                      ('new', lambda n: (place(R, B, n, build(R, B, n)), width(B, n)))]):
        x, y = 0, (2 - row) * 850
        for n in names:
            cs, w = get(n); ax.add_patch(PathPatch(path(cs, x, y), fc='black', ec='none')); x += w
        ax.text(-40, y + 300, lab, ha='right', va='center'); X = max(X, x)
    ax.set_xlim(-300, X + 20); ax.set_ylim(-120, 2450); ax.set_aspect('equal'); ax.axis('off')
    plt.savefig(png, dpi=70, bbox_inches='tight')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--regular', default=os.path.join(MASTERS, 'EruditioRegular.sfd'), help='Regular master (outlines are read from here)')
    ap.add_argument('--bold', default=os.path.join(MASTERS, 'EruditioBold.sfd'), help='Bold master (widths, anchors, Bold O; written by --apply)')
    ap.add_argument('--only', help='comma-separated glyph names, e.g. Sigma,Xi (default: all nine)')
    ap.add_argument('--apply', action='store_true', help='write the new outlines (default: only report)')
    ap.add_argument('--out', help='with --apply: write here instead of over the Bold master')
    ap.add_argument('--png', help='also save a preview picture here')
    a = ap.parse_args()
    names = a.only.split(',') if a.only else NAMES
    bad = [n for n in names if n not in NAMES]
    if bad: ap.error('unknown glyph(s): %s; choose from %s' % (', '.join(bad), ', '.join(NAMES)))
    R, B = load(a.regular), load(a.bold)
    report(R, B, names)
    if a.png: preview(R, B, names, a.png); print('preview:', a.png)
    if a.apply:
        out = a.out or a.bold
        open(out, 'w', encoding='utf-8', newline='').write(splice(R, B, names)); print('written:', out)
    else:
        print('(report only; add --apply to write)')


if __name__ == '__main__':
    main()
