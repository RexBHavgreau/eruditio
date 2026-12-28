#!/usr/bin/env python3
"""small_figures_even.py - even out the superior and inferior figures: one weight, one spacing.

USAGE
    python3 small_figures_even.py [--write] [--weight]
    python3 small_figures_even.py -h

    --write    change the masters (default: only print the widths before and after)
    --weight   also change the strokes of 5-9 by the amounts in WEIGHT. Run it ONCE on figures as they
               were drawn: every run adds the amount again.

CHEAT SHEET (from the repository root)
    after redrawing a small figure (zero.dnom ... nine.dnom), space the superiors and inferiors again:
        python3 sources/masters/glyphs/figures/small_figures_even.py
        python3 sources/masters/glyphs/figures/small_figures_even.py --write

WHAT IT DOES
    Spacing   Superior and inferior figures are references to the .dnom drawings. Each is placed so that the
              white on either side of it, seen upright, is the same for every figure: a 1 or a 7, open on
              one side, stands closer there than a 0. The drawings and the fractions made of them stay put.
    Weight    5-9 were made from the full-size figures and came out lighter (Regular) or heavier (Bold
              Italic) than 0-4, which Crimson drew small.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "smallcaps")]
import cyrillic_smallcaps as sc      # noqa: E402

NAMES = "zero one two three four five six seven eight nine".split()
UP = [0x2070, 0xB9, 0xB2, 0xB3, *range(0x2074, 0x207A)]
DOWN = [*range(0x2080, 0x208A)]
SLANT = {"Regular": 0, "Bold": 0, "Italic": .194, "BoldItalic": .194}
WHITE = {"Regular": 47, "Bold": 41, "Italic": 48, "BoldItalic": 43}      # mean white on each side, units
WEIGHT = {"Regular": (4.5, 1.5), "BoldItalic": (-4, -1)}                 # per side, sideways and up
DEEP = 45                 # white deeper than this inside a figure's outline counts no more


def edges(cs, slant):
    """leftmost and rightmost ink on each level, seen upright"""
    rows = {}
    for c in cs:
        p = c[-1][1][-1]
        for k, a in c:
            pts = [p] + list(a)
            for i in range(65):
                t = i / 64
                w = ((1 - t), t) if k == "l" else ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
                x, y = (sum(q[j] * f for q, f in zip(pts, w)) for j in (0, 1))
                x -= slant * y
                lo, hi = rows.get(round(y / 10), (x, x))
                rows[round(y / 10)] = min(lo, x), max(hi, x)
            p = a[-1]
    return list(rows.values())


def bearings(cs, slant, white):
    """(shift, width) that leave `white` on average on both sides"""
    r = edges(cs, slant)
    x0, x1 = min(a for a, _ in r), max(b for _, b in r)
    left = sum(min(a - x0, DEEP) for a, _ in r) / len(r)
    right = sum(min(x1 - b, DEEP) for _, b in r) / len(r)
    return white - left - x0, 2 * white - left - right + x1 - x0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="change the masters")
    ap.add_argument("--weight", action="store_true", help="also change the strokes of 5-9 (once only)")
    a = ap.parse_args()
    for style, slant in SLANT.items():
        m = sc.Master(HERE.parent.parent / f"Eruditio{style}.sfd")
        if a.weight and style in WEIGHT:
            for n in NAMES[5:]:
                for g in (n + ".dnom", n + ".numr"):
                    if m.g[g]["refs"]:
                        continue
                    cs = sc.contours(m.segs(g))
                    old = m.box(cs=cs)
                    cs = sc.grow(cs, *WEIGHT[style])
                    new = m.box(cs=cs)
                    f = (old[3] - old[1]) / (new[3] - new[1])         # the same height as before
                    cs = sc.move(cs, lambda x, y: (x, (y - new[1]) * f + old[1]))
                    m.put(g, m.g[g]["w"], cs=cs)
        line = []
        for codes, level in ((UP, 200), (DOWN, 0)):                   # raised figures lean out from this height
            for n, u in zip(NAMES, codes):
                g = m.by[u]
                (base, t), = m.refs(g)
                dx, w = bearings(sc.contours(m.segs(base)), slant, WHITE[style])
                line.append(f"{m.g[g]['w']}>{round(w)}")
                m.put(g, w, refs=[(base, (1, 0, 0, 1, round(dx + slant * max(t[5] - level, 0)), t[5]))], u=u)
        print(style, *line)
        if a.write:
            m.save()


if __name__ == "__main__":
    main()
