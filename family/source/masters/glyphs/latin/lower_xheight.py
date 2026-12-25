r"""lower_xheight.py - lower the flat and serifed tops of the x-height letters (v w x y z, the
top serifs of i j m n p r u, and their relatives), leaving round tops and arches (o c e s a,
the arches of n m h r) where they are, so that these gain overshoot over the flat tops.

USAGE
    python3 lower_xheight.py [GLYPH ...] [--units N] [--master Regular|Bold] [--png FILE] [--apply]
    python3 lower_xheight.py -h

    GLYPH ...     glyph names (default: the list below)
    --units N     how far to lower the tops (default 6)
    --master M    Regular (default) or Bold
    --png FILE    draw each glyph before (grey) and after (black), with its points
    --apply       write into the master (otherwise report only)

CHEAT SHEET (from the repository root)
    report only (tops before and after, corners and S-bends):
        python3 family/source/masters/glyphs/latin/lower_xheight.py
    a picture of some of them:
        python3 family/source/masters/glyphs/latin/lower_xheight.py v n u z --png /tmp/lower.png
    write it, then rebuild and regenerate the kerning:
        python3 family/source/masters/glyphs/latin/lower_xheight.py --apply
        fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
        python3 family/source/features/common/gen_kern.py family/build/EruditioRegular.otf \
            --out family/source/features/common/kern-regular.fea
        fontforge -lang=py -script family/source/build.py --config family/source/build-config.json

HOW IT WORKS
    A top is a corner or a wedge-serif tip between y 430 and 436 with ink below it on both
    sides (round tops, whose handles are long and level, are not tops). From each top the
    tool walks along the outline in both directions while the points stay above y 360, and
    stops at any point above 436.4 (a round top or an arch). The points it reaches move down:
    by the full amount at y 400 and above (so a serif keeps its thickness), and less below,
    down to nothing at 360. Handles move with their points. Accented letters are references
    and follow; their accents stay where they are, level with the accents on o and e. The
    font's declared x-height (OS/2 sxHeight) is measured from x when the font is built.
    The master is edited as text (line endings kept); FontForge never saves it.
"""
import argparse, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'bold'))
import embolden as E

GLYPHS = ('v w x y z idotless jdotless m n p r u eng kgreenlandic ij iogonek.dotless fi f_f_i f_j f_f_j '
          'uhorn uni0268 uni0289 uni0249 uni024D uni024F uni0273 uni027D uni0272 uni0271 uni01B6 uni0292 '
          'uni026F uni0265 uni0279 uni029E uni027B izhitsa-cy').split()
LO, HI, ROUND, BASE, FULL = 430, 436.4, 436.4, 360, 400


def tops(cs):
    out = []
    for ci, c in enumerate(cs):
        for i in range(len(c)):
            p = c[i][0]
            if not (LO <= p[1] <= HI): continue
            prev = E.bez(c[i - 1], 0.97); nxt = E.bez(c[i], 0.03)
            if not (prev[1] <= p[1] + 0.3 and nxt[1] <= p[1] + 0.3): continue
            hin = np.hypot(*(c[i - 1][-1] - c[i - 1][-2])) if len(c[i - 1]) == 4 else 0
            hout = np.hypot(*(c[i][1] - c[i][0])) if len(c[i]) == 4 else 0
            t1 = E.tangents(c[i - 1])[1]; t0 = E.tangents(c[i])[0]
            ang = math.degrees(math.acos(max(-1, min(1, float(np.dot(t1, t0))))))
            if ang < 20 and min(hin or 99, hout or 99) > 15: continue
            out.append((ci, i))
    return out


def drop(y, units):
    if y >= FULL: return units
    if y <= BASE: return 0.0
    return units * (y - BASE) / (FULL - BASE)


def lower(cs, units):
    cs = [[[np.array(p, float) for p in s] for s in c] for c in cs]
    moved = {}                                     # (contour, node) -> drop
    for ci, i in tops(cs):
        c = cs[ci]; n = len(c)
        for step in (1, -1):
            j = i
            while True:
                y = c[j][0][1]
                if y > ROUND or y <= BASE: break
                moved[(ci, j)] = drop(y, units)
                j = (j + step) % n
                if j == i: break
    out = [[[p.copy() for p in s] for s in c] for c in cs]
    for (ci, j), d in moved.items():
        c = out[ci]; n = len(c)
        c[j][0][1] -= d; c[j - 1][-1][1] -= d
        if len(c[j]) == 4: c[j][1][1] -= d                 # outgoing handle
        if len(c[j - 1]) == 4: c[j - 1][2][1] -= d         # incoming handle
    for ci, c in enumerate(cs):                    # no S-bend or flat stretch where there was none
        for si, (so, sn) in enumerate(zip(c, out[ci])):
            if len(sn) == 4 and (E.seg_inflections(sn) > E.seg_inflections(so) or E.flat_share(sn) > E.flat_share(so) + 0.001):
                out[ci][si] = E.unbend(sn, E.seg_inflections(so), E.flat_share(so))
    return out, len(moved)


def draw(rows, png):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, len(rows), figsize=(3.6 * len(rows), 4.4)); axs = np.atleast_1d(axs)
    for ax, (g, old, new) in zip(axs, rows):
        for cs, col, lw in ((old, '#bbbbbb', 3), (new, 'k', 1)):
            for c in cs:
                pts = np.array([E.bez(s, t) for s in c for t in np.linspace(0, 1, 30)]); ax.plot(pts[:, 0], pts[:, 1], color=col, lw=lw)
        for c in new:
            for s in c: ax.plot(*s[0], 'o', color='r', ms=2.5)
        ax.axhline(434, color='#c33', lw=0.6); ax.axhline(437, color='#36c', lw=0.6)
        ax.set_title(g); ax.set_aspect('equal'); ax.axis('off')
    fig.savefig(png, dpi=110, bbox_inches='tight')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('glyphs', nargs='*', help='glyph names (default: the built-in list)')
    ap.add_argument('--units', type=float, default=6, help='how far to lower the tops (default 6)')
    ap.add_argument('--master', default='Regular', choices=['Regular', 'Bold'], help='master (default Regular)')
    ap.add_argument('--png', help='draw before and after to this file')
    ap.add_argument('--apply', action='store_true', help='write into the master')
    a = ap.parse_args()
    path = E.REGULAR if a.master == 'Regular' else E.BOLD
    text = E.load(path); rows = []
    for g in a.glyphs or GLYPHS:
        b, cs, w, anc = E.glyph(text, g)
        new, k = lower(cs, a.units)
        tb = sorted({round(cs[x][y][0][1]) for x, y in tops(cs)})
        ta = sorted({round(float(p[1]), 1) for c in new for s in c for p in [s[0]] if LO - a.units - 1 <= p[1] <= HI - a.units + 0.5})
        print('%-16s %2d points moved;  tops %s -> %s;  corners %d -> %d;  S-bends %d -> %d'
              % (g, k, tb, sorted({round(v) for v in ta if v >= max(tb) - a.units - 1}) if tb else '-',
                 len(E.corners(cs)), len(E.corners(new)), E.inflections(cs), E.inflections(new)))
        rows.append((g, cs, new))
        if a.apply:
            i, j = E.block(text, g); blk = text[i:j]; k0, l0 = E.fore(blk)
            text = text[:i] + blk[:k0] + E.write(new) + blk[l0:] + text[j:]
    if a.png: draw(rows, a.png); print('drew', a.png)
    if a.apply:
        open(path, 'w', encoding='utf-8', newline='').write(text); print('wrote', path)
    else:
        print('(report only; add --apply to write)')


if __name__ == '__main__':
    main()
