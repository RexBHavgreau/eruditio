r"""thin_diagonals.py - make the thick diagonal strokes of letters such as v w x y thinner,
leaving their thin strokes, serifs and widths as they are, and keeping the curves smooth.

USAGE
    python3 thin_diagonals.py GLYPH[:UNITS] ... [--units N] [--master Regular|Bold] [--png FILE] [--apply]
    python3 thin_diagonals.py -h

    GLYPH[:UNITS]   glyph names; v:7 takes 7 units off v's thick diagonals (perpendicular to
                    the stroke, half from each edge). Without :UNITS, --units is used.
    --units N       units to take off, when a glyph names none (default 6)
    --master M      Regular (default) or Bold
    --png FILE      draw each glyph before (grey) and after (black), with its points
    --apply         write the new outlines into the master (otherwise report only)

CHEAT SHEET (from the repository root)
    report only: stroke thickness before and after, corners and S-bends (nothing written):
        python3 family/source/masters/glyphs/latin/thin_diagonals.py v:7 w:5 x:3 y:8
    a picture of the change:
        python3 family/source/masters/glyphs/latin/thin_diagonals.py v:7 w:5 --png /tmp/thin.png
    write it, then rebuild and regenerate the kerning:
        python3 family/source/masters/glyphs/latin/thin_diagonals.py v:7 w:5 x:3 y:8 --apply
        fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
        python3 family/source/features/common/gen_kern.py family/build/EruditioRegular.otf \
            --out family/source/features/common/kern-regular.fea
        fontforge -lang=py -script family/source/build.py --config family/source/build-config.json

HOW IT WORKS
    An edge is a thick-diagonal edge when it is straight or nearly so (a curve bowing under 6
    units), at least 80 units long, leans 6-50 degrees from upright, and the ink across it is
    at least 62 units deep. Each such edge moves into the ink by half the units. Where it meets
    a corner (a crotch, a serif), the corner slides along the other edge, so that edge keeps
    its line; where it meets a smooth curve, the curve's end moves with it, so the join stays
    smooth (a piece shorter than 30 units moves whole). No curve gains an S-bend or flat stretch.
    The width and side bearings stay as they are; accented forms follow, being references.
    The master is edited as text (line endings kept); FontForge never saves it.
"""
import argparse, os, sys, math, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'bold'))
import embolden as E


def perp(cs, y):
    """(x, horizontal width, perpendicular thickness) of each stroke crossing height y"""
    inside = E.ink_test(cs)
    def runs(yy):
        xs = np.arange(-50, 900, 0.25); ins = inside(np.c_[xs, np.full_like(xs, yy)])
        d = np.diff(np.r_[0, ins.astype(int), 0]); s = np.where(d == 1)[0]; e = np.where(d == -1)[0]
        return [(xs[a], xs[b - 1]) for a, b in zip(s, e)]
    r0, r1 = runs(y - 10), runs(y + 10); out = []
    for a, b in runs(y):
        c = (a + b) / 2
        m0 = min(r0, key=lambda r: abs((r[0] + r[1]) / 2 - c), default=None)
        m1 = min(r1, key=lambda r: abs((r[0] + r[1]) / 2 - c), default=None)
        sl = ((m1[0] + m1[1]) - (m0[0] + m0[1])) / 2 / 20 if m0 and m1 else 0
        out.append((round(a), round(b - a), round((b - a) / math.sqrt(1 + sl * sl))))
    return out


MINLEN, MINT, ANG = 80, 62, (6, 50)
def edges(cs):
    inside = E.ink_test(cs); tg = []
    for ci, c in enumerate(cs):
        for si, s in enumerate(c):
            ch = s[-1] - s[0]; L = np.hypot(*ch)
            if L < MINLEN: continue
            ang = math.degrees(math.atan2(abs(ch[0]), abs(ch[1])))
            if not (ANG[0] <= ang <= ANG[1]): continue
            if len(s) == 4:   # nearly straight curves only
                dev = max(abs(cr(ch / L, E.bez(s, t) - s[0])) for t in (0.25, 0.5, 0.75))
                if dev > 6: continue
            mid = E.bez(s, 0.5); n = np.array([-ch[1], ch[0]]) / L
            if not inside(np.array([mid + n * 2]))[0]: n = -n
            if not inside(np.array([mid + n * 2]))[0]: continue
            t = E.local_thickness(inside, mid, n)
            ray = 0
            for d in np.arange(1, 300, 0.5):
                if not inside(np.array([mid + n * d]))[0]: ray = d; break
            if ray >= MINT: tg.append((ci, si, n, ray))
    return tg
def thin(cs, delta):
    cs = [[[np.array(p, float) for p in s] for s in c] for c in cs]
    tg = edges(cs); T = {(ci, si): n * delta / 2 for ci, si, n, _ in tg}
    out = [[[p.copy() for p in s] for s in c] for c in cs]
    for (ci, si), o in T.items():          # interior handles
        s = out[ci][si]
        if len(s) == 4: s[1] += o; s[2] += o
    for ci, c in enumerate(cs):
        n = len(c)
        for i in range(n):
            A, B = c[i - 1], c[i]; oa, ob = T.get((ci, (i - 1) % n)), T.get((ci, i))
            if oa is None and ob is None: continue
            p = B[0]; tA = E.tangents(A)[1]; tB = E.tangents(B)[0]
            if oa is not None and ob is not None:
                M = np.array([unit(oa), unit(ob)]); m = np.linalg.solve(M, [np.hypot(*oa), np.hypot(*ob)])
            else:
                o = ob if ob is not None else oa; slide = tA if ob is not None else tB
                k = np.dot(slide, unit(o))
                if np.dot(tA, tB) > 0.995 or abs(k) < 0.35: m = o
                else: m = slide * (np.hypot(*o) / k)
            out[ci][i][0] = out[ci][i][0] + m; out[ci][i - 1][-1] = out[ci][i - 1][-1] + m
            if np.allclose(m, ob if ob is not None else oa):   # translated: keep the neighbour's handle parallel
                if ob is None:          # neighbour after the node: segment i
                    j = i
                    while True:
                        sj = out[ci][j]
                        if len(sj) == 4: sj[1] = sj[1] + m
                        if np.hypot(*(c[j][-1] - c[j][0])) >= 30 or (ci, (j + 1) % n) in T: break
                        if len(sj) == 4: sj[2] = sj[2] + m       # short: carry it whole
                        sj[-1] = sj[-1] + m; j = (j + 1) % n; out[ci][j][0] = out[ci][j][0] + m
                else:                   # neighbour before the node: segment i-1
                    j = (i - 1) % n
                    while True:
                        sj = out[ci][j]
                        if len(sj) == 4: sj[2] = sj[2] + m
                        if np.hypot(*(c[j][-1] - c[j][0])) >= 30 or (ci, (j - 1) % n) in T: break
                        if len(sj) == 4: sj[1] = sj[1] + m
                        sj[0] = sj[0] + m; j = (j - 1) % n; out[ci][j][-1] = out[ci][j][-1] + m
    for ci, c in enumerate(cs):            # no S-bend or flat stretch where there was none
        for si, (so, sn) in enumerate(zip(c, out[ci])):
            if len(sn) == 4 and (E.seg_inflections(sn) > E.seg_inflections(so) or E.flat_share(sn) > E.flat_share(so) + 0.001):
                out[ci][si] = E.unbend(sn, E.seg_inflections(so), E.flat_share(so))
    return out, tg
def cr(a, b): return a[0] * b[1] - a[1] * b[0]
def unit(v): return v / np.hypot(*v)


def draw(rows, png):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, len(rows), figsize=(4.2 * len(rows), 4.6))
    axs = np.atleast_1d(axs)
    for ax, (g, old, new) in zip(axs, rows):
        for cs, col, lw in ((old, '#bbbbbb', 3), (new, 'k', 1)):
            for c in cs:
                pts = np.array([E.bez(s, t) for s in c for t in np.linspace(0, 1, 30)]); ax.plot(pts[:, 0], pts[:, 1], color=col, lw=lw)
        for c in new:
            for s in c: ax.plot(*s[0], 'o', color='r', ms=2.5)
        ax.set_title(g); ax.set_aspect('equal'); ax.axis('off')
    fig.savefig(png, dpi=110, bbox_inches='tight')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('glyphs', nargs='+', help='glyph names; v:7 gives v its own units')
    ap.add_argument('--units', type=float, default=6, help='units to take off thick diagonals (default 6)')
    ap.add_argument('--master', default='Regular', choices=['Regular', 'Bold'], help='master to read and write (default Regular)')
    ap.add_argument('--png', help='draw before and after to this file')
    ap.add_argument('--apply', action='store_true', help='write into the master')
    a = ap.parse_args()
    path = E.REGULAR if a.master == 'Regular' else E.BOLD
    text = E.load(path); rows = []
    for spec in a.glyphs:
        g, _, own = spec.partition(':'); units = float(own) if own else a.units
        b, cs, w, anc = E.glyph(text, g)
        new, tg = thin(cs, units)
        print('%s: %d thick-diagonal edges, %g units off;  corners %d -> %d;  S-bends %d -> %d'
              % (g, len(tg), units, len(E.corners(cs)), len(E.corners(new)), E.inflections(cs), E.inflections(new)))
        for y in (200, 300):
            print('    strokes at y %d (x, across, perpendicular): %s -> %s' % (y, perp(cs, y), perp(new, y)))
        rows.append((g, cs, new))
        if a.apply:
            i, j = E.block(text, g); blk = text[i:j]; k, l = E.fore(blk)
            text = text[:i] + blk[:k] + E.write(new) + blk[l:] + text[j:]
    if a.png: draw(rows, a.png); print('drew', a.png)
    if a.apply:
        open(path, 'w', encoding='utf-8', newline='').write(text); print('wrote', path)
    else:
        print('(report only; add --apply to write)')


if __name__ == '__main__':
    main()
