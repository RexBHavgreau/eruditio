#!/usr/bin/env python3
r"""Build Bold lowercase letters from the Regular outlines, keeping the curves smooth.

Every on-curve point moves outward from the ink along its normal, by

        side gain = THIN/2 + (THICK - THIN)/2 * |nx|^2

where nx is the horizontal part of the normal: upright strokes (normal pointing
left or right) gain THICK in all, flat strokes (normal pointing up or down) gain
THIN, and slanted strokes something in between, as the stress of the Regular
asks.  Each point's two handles move with it, so a smooth point stays smooth (no
new angles), and each handle is lengthened or shortened along its own direction
as the segment grows, so the curves keep their fullness (no flat spots).  Corners
move along their mitre.  The new outline runs the same way round as the Bold's own
glyph did (the Bold's outlines run the other way from the Regular's).  The outline is then scaled vertically from the baseline
so the x-height matches the Bold's (447 against the Regular's 436).

The defaults come from the Bold Latin itself: the Regular o's sides are 86 units
thick and the Bold's 142 (+56), its top and bottom 39 and 42 (+3); n's stems gain 54.

The new glyph keeps the Regular's side bearings, times --bearing (default 0.86, the
Bold o's 32 against the Regular's 37), so the width comes from the new outline.
Anchors follow: x by the shift of the ink centre, y by the vertical scale.

The script reports the result for each letter: stroke widths before and after, and
any corner or inflection the change would have created (it should find none).

CHEAT SHEET (from the repository root; plain python3 with numpy, matplotlib to draw)
  report only, for c and e (nothing written):
      python3 family/source/masters/glyphs/bold/embolden.py c e
  a preview picture: Regular, current Bold, built Bold, side by side, with points:
      python3 family/source/masters/glyphs/bold/embolden.py c e --png /tmp/bold.png
  e with its own upright gain (its bowl has no point at the thickest place):
      python3 family/source/masters/glyphs/bold/embolden.py c e:66
  heavier upright strokes, lighter thin ones:
      python3 family/source/masters/glyphs/bold/embolden.py c e --thick 60 --thin 2
  write them into the Bold master (only the outline, width and anchors of each):
      python3 family/source/masters/glyphs/bold/embolden.py c e --apply
  then rebuild the Bold:
      fontforge -lang=py -script family/source/build.py --config family/source/build-config-bold.json

The masters are edited as text (CRLF kept); FontForge never saves them.  Composite
glyphs (accented letters) are not touched: move their accents afterwards.
"""
import argparse, math, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MASTERS = os.path.normpath(os.path.join(HERE, '..', '..'))
REGULAR = os.path.join(MASTERS, 'EruditioRegular.sfd')
BOLD = os.path.join(MASTERS, 'EruditioBold.sfd')


REF_STROKE = 55    # a Regular stroke this thick gains the full amount
LOW_STROKE = 20    # one this thin (or thinner) gains only the thin amount


def load(p): return open(p, encoding='utf-8', newline='').read()


def block(text, name):
    i = text.index('StartChar: %s\r\n' % name)
    return i, text.index('EndChar\r\n', i) + len('EndChar\r\n')


def fore(b):
    i = b.index('Fore\r\nSplineSet\r\n') + len('Fore\r\nSplineSet\r\n')
    return i, b.index('EndSplineSet', i)


def parse(ss):
    """SplineSet text -> contours, each a list of [p0, h1, h2, p1] or [p0, p1] segments"""
    contours, cur, last = [], None, None
    for line in ss.split('\r\n'):
        v = line.split()
        if len(v) < 3: continue
        n = [float(x) for x in v[:-2]]; op = v[-2]
        if op == 'm':
            cur = []; contours.append(cur); last = np.array(n[:2])
        elif op == 'l':
            p = np.array(n[:2]); cur.append([last, p]); last = p
        elif op == 'c':
            a, b, c = np.array(n[:2]), np.array(n[2:4]), np.array(n[4:6])
            cur.append([last, a, b, c]); last = c
    return contours


def fmt(v):
    v = round(float(v), 2) + 0
    return str(int(v)) if v == int(v) else ('%.2f' % v).rstrip('0').rstrip('.')


def write(contours):
    out = []
    for c in contours:
        out.append('%s %s m 0' % (fmt(c[0][0][0]), fmt(c[0][0][1])))
        for s in c:
            if len(s) == 2: out.append(' %s %s l 0' % (fmt(s[1][0]), fmt(s[1][1])))
            else: out.append(' ' + ' '.join(fmt(x) for p in s[1:] for x in p) + ' c 0')
    return '\r\n'.join(out) + '\r\n'


def area(c):
    a = 0
    for s in c:
        ts = np.linspace(0, 1, 9)
        pts = [bez(s, t) for t in ts]
        for p, q in zip(pts, pts[1:]): a += p[0] * q[1] - q[0] * p[1]
    return a / 2


def bez(s, t):
    if len(s) == 2: return s[0] * (1 - t) + s[1] * t
    a, b, c, d = s
    return (1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c + t**3*d


def dbez(s, t):
    if len(s) == 2: return s[1] - s[0]
    a, b, c, d = s
    return 3*(1-t)**2*(b-a) + 6*(1-t)*t*(c-b) + 3*t*t*(d-c)


def ddbez(s, t):
    if len(s) == 2: return np.zeros(2)
    a, b, c, d = s
    return 6*(1-t)*(c-2*b+a) + 6*t*(d-2*c+b)


def unit(v):
    n = np.hypot(*v); return v / n if n > 1e-9 else v * 0


def tangents(s):
    """direction leaving the start and arriving at the end of a segment"""
    if len(s) == 2: d = unit(s[1] - s[0]); return d, d
    a, b, c, d = s
    t0 = unit(b - a) if np.hypot(*(b - a)) > 1e-6 else unit(c - a)
    t1 = unit(d - c) if np.hypot(*(d - c)) > 1e-6 else unit(d - b)
    return t0, t1


def ink_test(contours):
    from matplotlib.path import Path
    paths = [Path(np.array([bez(s, t) for s in c for t in np.linspace(0, 1, 24)])) for c in contours]
    def inside(pts):
        r = np.zeros(len(pts), bool)
        for p in paths: r ^= p.contains_points(pts)
        return r
    return inside


def local_thickness(inside, p, inward):
    """how far the ink goes from p, the shortest of the rays within 70 degrees of inward"""
    best = 1e9; steps = np.arange(1.0, 400, 1.0)
    for deg in range(-70, 71, 10):
        r = math.radians(deg); d = np.array([inward[0] * math.cos(r) - inward[1] * math.sin(r),
                                             inward[0] * math.sin(r) + inward[1] * math.cos(r)])
        ins = inside(p + np.outer(steps, d))
        out = np.where(~ins)[0]
        L = steps[out[0]] if len(out) else 400
        best = min(best, L)
    return best


def embolden(contours, thick, thin, outer_sign, ref=REF_STROKE, low=LOW_STROKE, rule=None):
    """move every node outward; returns new contours.  rule(thickness, normal) -> gain of one side
    replaces the thick/thin rule (bold_italic.py uses it for Hebrew, whose thick strokes lie flat)"""
    inside = ink_test(contours)
    new = []
    big = max(contours, key=lambda c: abs(area(c)))
    sign = outer_sign if area(big) > 0 else -outer_sign   # outer contours turn this way, counters the other
    for c in contours:
        n = len(c)
        moves = []
        for i in range(n):                       # node i = start of segment i
            tin = tangents(c[i - 1])[1]; tout = tangents(c[i])[0]
            nin = np.array([tin[1], -tin[0]]) * sign; nout = np.array([tout[1], -tout[0]]) * sign
            t = local_thickness(inside, c[i][0], -unit(nin + nout))
            share = min(max((t - low) / (ref - low), 0.0), 1.0)
            def gain(nv):
                return rule(t, nv) if rule else thin / 2 + (thick - thin) / 2 * nv[0] ** 2 * share
            if np.dot(tin, tout) > 0.995:      # smooth: one normal
                nv = unit(nin + nout); moves.append(nv * gain(nv))
            else:                               # corner: mitre of the two offsets
                g1, g2 = gain(nin), gain(nout)
                # solve p + a*tin-ish so the point sits g1 off the incoming line and g2 off the outgoing
                A = np.array([nin, nout]); rhs = np.array([g1, g2])
                try: m = np.linalg.solve(A, rhs)
                except np.linalg.LinAlgError: m = nin * g1
                if np.hypot(*m) > 3 * max(g1, g2): m = unit(m) * 3 * max(g1, g2)
                moves.append(m)
        # a short segment (a terminal, a small rounded corner) must not turn round or bend the other way:
        # where it would, it moves as a whole, by the average of its two ends' moves
        for _ in range(20):
            bad = False
            for i, s in enumerate(c):
                j = (i + 1) % n
                old = s[-1] - s[0]; nw = old + moves[j] - moves[i]
                L = np.hypot(*old)
                bends = len(s) == 4 and seg_inflections([s[0] + moves[i], s[1] + moves[i], s[2] + moves[j], s[3] + moves[j]]) > seg_inflections(s)
                if L < 40 and (np.dot(old, nw) <= 0.3 * L * L or bends):
                    avg = (moves[i] + moves[j]) / 2
                    if np.hypot(*(moves[i] - avg)) > 1e-6: moves[i] = moves[j] = avg; bad = True
            if not bad: break
        out = []
        for i, s in enumerate(c):
            m0, m1 = moves[i], moves[(i + 1) % n]
            if len(s) == 2:
                out.append([s[0] + m0, s[1] + m1]); continue
            a, b, cc, d = s
            na, nd = a + m0, d + m1
            ch0, ch1 = d - a, nd - na
            def scaled(h, chord_old, chord_new):
                L = np.hypot(*h)
                if L < 1e-9: return h
                u = h / L; po = abs(np.dot(chord_old, u)); pn = abs(np.dot(chord_new, u))
                k = pn / po if po > 1e-6 else 1.0
                return h * min(max(k, 0.6), 1.6)
            nb = na + scaled(b - a, ch0, ch1); nc = nd + scaled(cc - d, ch0, ch1)
            out.append([na, nb, nc, nd])
        for i in range(n):                       # a smooth join stays smooth when a line turns
            a_, b_ = c[i - 1], c[i]
            if np.dot(tangents(a_)[1], tangents(b_)[0]) < 0.998: continue
            pa, pb = out[i - 1], out[i]
            if len(pa) == 2 and len(pb) == 4:
                d = unit(pa[1] - pa[0]); L = np.hypot(*(pb[1] - pb[0])); pb[1] = pb[0] + d * L
            elif len(pa) == 4 and len(pb) == 2:
                d = unit(pb[1] - pb[0]); L = np.hypot(*(pa[3] - pa[2])); pa[2] = pa[3] - d * L
        for i, (so, sn) in enumerate(zip(c, out)):   # no S-bend where the Regular has none
            if len(sn) == 4 and (seg_inflections(sn) > seg_inflections(so) or flat_share(sn) > flat_share(so) + 0.001):
                out[i] = unbend(sn, seg_inflections(so), flat_share(so))
        new.append(out)
    return new


def curvatures(s, ts):
    """the signed curvature of a curve at each of ts"""
    a, b, c, d = np.asarray(s, float)
    u, t = 1 - ts[:, None], ts[:, None]
    d1 = 3 * u * u * (b - a) + 6 * u * t * (c - b) + 3 * t * t * (d - c)
    d2 = 6 * u * (c - 2 * b + a) + 6 * t * (d - 2 * c + b)
    return (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.maximum(np.hypot(d1[:, 0], d1[:, 1]) ** 3, 1e-9)


BEND_AT, FLAT_AT = np.linspace(0.02, 0.98, 60), np.linspace(0.02, 0.98, 80)


def seg_inflections(s):
    if len(s) == 2: return 0
    ks = curvatures(s, BEND_AT); sg = np.sign(ks[np.abs(ks) > 1e-5])
    return int(np.sum(sg[1:] != sg[:-1]))


def flat_share(s):
    """the share of a curve that is nearly straight (radius over 2000 units)"""
    if len(s) == 2: return 1.0
    return float(np.mean(np.abs(curvatures(s, FLAT_AT)) < 1 / 2000))


def unbend(s, allowed, flat=0.0):
    """shorten or lengthen the two handles (never turning them) as little as will take the S-bend
    and any new flat stretch out"""
    a, b, c, d = s
    ks = np.linspace(0.05, 1.8, 36)
    for k1, k2 in sorted(((p, q) for p in ks for q in ks), key=lambda k: (k[0] - 1) ** 2 + (k[1] - 1) ** 2):
        t = [a, a + (b - a) * k1, d + (c - d) * k2, d]
        if seg_inflections(t) <= allowed and flat_share(t) <= flat: return t
    return s


def reverse(contours):
    """the same outlines, drawn the other way round"""
    out = []
    for c in contours:
        segs = [s[::-1] for s in c[::-1]]
        out.append(segs)
    return out


def same_turn(new, like):
    """turn new the way the target master's own glyph turns (the Bold runs the other way from the Regular)"""
    big = lambda cs: max(cs, key=lambda c: abs(area(c)))
    if like and (area(big(new)) > 0) != (area(big(like)) > 0):
        return reverse(new)
    return new


def scale_y(contours, k):
    return [[[p * np.array([1, k]) for p in s] for s in c] for c in contours]


def bounds(contours):
    pts = np.array([bez(s, t) for c in contours for s in c for t in np.linspace(0, 1, 40)])
    return pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()


def shift(contours, dx):
    return [[[p + np.array([dx, 0]) for p in s] for s in c] for c in contours]


def corners(contours, tol=3.0):
    """nodes where the curve turns by more than tol degrees"""
    out = []
    for c in contours:
        for i in range(len(c)):
            t1 = tangents(c[i - 1])[1]; t0 = tangents(c[i])[0]
            ang = math.degrees(math.acos(max(-1, min(1, float(np.dot(t1, t0))))))
            if ang > tol: out.append((tuple(np.round(c[i][0], 1)), round(ang)))
    return out


def inflections(contours):
    """number of sign changes of the curvature inside curve segments, and the flattest bend"""
    n = 0
    for c in contours:
        for s in c:
            if len(s) == 2: continue
            ks = []
            for t in np.linspace(0.02, 0.98, 60):
                d1, d2 = dbez(s, t), ddbez(s, t)
                ks.append((d1[0] * d2[1] - d1[1] * d2[0]) / max(np.hypot(*d1) ** 3, 1e-9))
            ks = np.array(ks); big = np.abs(ks) > 1e-5
            sg = np.sign(ks[big]); n += int(np.sum(sg[1:] != sg[:-1]))
    return n


def strokes(contours):
    """thickness across the left side at mid x-height, and through the top and bottom at the ink centre"""
    from matplotlib.path import Path
    paths = []
    for c in contours:
        v = [bez(s, t) for s in c for t in np.linspace(0, 1, 30)]
        paths.append(Path(np.array(v)))
    def runs(pts):
        ins = np.zeros(len(pts), bool)
        for p in paths: ins ^= p.contains_points(pts)
        d = np.diff(np.r_[0, ins.astype(int), 0]); s = np.where(d == 1)[0]; e = np.where(d == -1)[0]
        return [(pts[a], pts[b - 1]) for a, b in zip(s, e)]
    x0, y0, x1, y1 = bounds(contours)
    xs = np.arange(x0 - 5, x1 + 5, 0.5); row = runs(np.c_[xs, np.full_like(xs, 215)])
    ys = np.arange(y0 - 5, y1 + 5, 0.5); cx = (x0 + x1) / 2; col = runs(np.c_[np.full_like(ys, cx), ys])
    left = row[0][1][0] - row[0][0][0] if row else 0
    return round(left), [round(b[1] - a[1]) for a, b in col]


def glyph(text, name):
    i, j = block(text, name); b = text[i:j]; k, l = fore(b)
    w = int(re.search(r'\r\nWidth: (\d+)', b).group(1))
    anchors = re.findall(r'AnchorPoint: "([^"]+)" (-?[\d.]+) (-?[\d.]+) (\w+) (\d+)', b)
    return b, parse(b[k:l]), w, anchors


def build(reg, name, thick, thin, xheight_k, bearing):
    b, cs, w, anchors = glyph(reg, name)
    x0, _, x1, _ = bounds(cs); lsb, rsb = x0, w - x1
    new = scale_y(embolden(cs, thick, thin, outer_sign=1), xheight_k)
    nx0, _, nx1, _ = bounds(new)
    new = shift(new, lsb * bearing - nx0)
    nx0, _, nx1, _ = bounds(new)
    width = int(round(nx1 + rsb * bearing))
    dc = (nx0 + nx1) / 2 - (x0 + x1) / 2
    anc = [(n, float(x) + dc, float(y) * xheight_k if float(y) > 0 else float(y), kind, idx) for n, x, y, kind, idx in anchors]
    return cs, new, width, anc


def put(bold, name, contours, width, anchors):
    i, j = block(bold, name); b = bold[i:j]; k, l = fore(b)
    contours = same_turn(contours, parse(b[k:l]))
    b = b[:k] + write(contours) + b[l:]
    b = re.sub(r'\r\nWidth: \d+', '\r\nWidth: %d' % width, b, count=1)
    for n, x, y, kind, idx in anchors:
        b = re.sub(r'AnchorPoint: "%s" -?[\d.]+ -?[\d.]+ %s %s' % (re.escape(n), kind, idx),
                   'AnchorPoint: "%s" %s %s %s %s' % (n, fmt(round(x)), fmt(round(y)), kind, idx), b)
    return bold[:i] + b + bold[j:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('glyphs', nargs='+', help='glyph names, e.g. c e; e:66 gives e its own --thick')
    ap.add_argument('--thick', type=float, default=56, help='gain of upright strokes, both sides together (default 56)')
    ap.add_argument('--thin', type=float, default=3, help='gain of flat strokes (default 3)')
    ap.add_argument('--xheight', type=float, default=447 / 436, help='vertical scale (default 447/436)')
    ap.add_argument('--bearing', type=float, default=0.86, help='side bearings, times the Regular\'s (default 0.86)')
    ap.add_argument('--png', help='draw Regular, current Bold and the built Bold to this file')
    ap.add_argument('--apply', action='store_true', help='write into the Bold master')
    a = ap.parse_args()
    reg, bold = load(REGULAR), load(BOLD)
    rows = []
    for g in a.glyphs:
        g, _, own = g.partition(':')
        cs, new, width, anc = build(reg, g, float(own) if own else a.thick, a.thin, a.xheight, a.bearing)
        _, bcs, bw, _ = glyph(bold, g)
        print('%s: width %d (Bold now %d); left stroke / top-bottom: Regular %s, Bold now %s, built %s'
              % (g, width, bw, strokes(cs), strokes(bcs), strokes(new)))
        fl = lambda x: sum(1 for c in x for s in c if len(s) == 4 and flat_share(s) > 0)
        print('   corners over 3 deg: Regular %d, built %d;  S-bends: Regular %d, built %d;  curves with a flat stretch: Regular %d, built %d'
              % (len(corners(cs)), len(corners(new)), inflections(cs), inflections(new), fl(cs), fl(new)))
        rows.append((g, cs, bcs, new, width, bw, glyph(reg, g)[2]))
        if a.apply: bold = put(bold, g, new, width, anc)
    if a.png: draw(rows, a.png)
    if a.apply:
        open(BOLD, 'w', encoding='utf-8', newline='').write(bold); print('wrote', BOLD)
    else:
        print('(report only; add --apply to write)')


def draw(rows, png):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.path import Path
    from matplotlib.patches import PathPatch
    fig, axes = plt.subplots(len(rows), 3, figsize=(12, 4.2 * len(rows)))
    axes = np.atleast_2d(axes)
    for r, (g, cs, bcs, new, width, bw, rw) in enumerate(rows):
        for ax, (title, c, w) in zip(axes[r], [('Regular ' + g, cs, rw), ('Bold now', bcs, bw), ('built from Regular', new, width)]):
            v, codes = [], []
            for con in c:
                v.append(con[0][0]); codes.append(Path.MOVETO)
                for s in con:
                    if len(s) == 2: v.append(s[1]); codes.append(Path.LINETO)
                    else: v += [s[1], s[2], s[3]]; codes += [Path.CURVE4] * 3
                v.append(con[0][0]); codes.append(Path.CLOSEPOLY)
            ax.add_patch(PathPatch(Path(np.array(v), codes), fc='#222', ec='none'))
            for con in c:
                for s in con:
                    ax.plot(*s[0], 'o', color='#e33', ms=3)
                    if len(s) == 4:
                        ax.plot([s[0][0], s[1][0]], [s[0][1], s[1][1]], color='#39f', lw=.6)
                        ax.plot([s[3][0], s[2][0]], [s[3][1], s[2][1]], color='#39f', lw=.6)
            ax.axvline(0, color='#aaa', lw=.5); ax.axvline(w, color='#aaa', lw=.5)
            ax.set_xlim(-30, 500); ax.set_ylim(-60, 500); ax.set_aspect('equal'); ax.axis('off')
            ax.set_title('%s  (width %d)' % (title, w), fontsize=10)
    fig.tight_layout(); fig.savefig(png, dpi=100)


if __name__ == '__main__':
    main()
