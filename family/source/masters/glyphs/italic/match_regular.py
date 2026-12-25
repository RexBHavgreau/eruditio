#!/usr/bin/env python3
"""Give the Italic master the characters that Regular has and it lacked.

    barred and slashed letters    the Italic letter, with a bar like that of t-bar or a slash like O-slash's
    letters with hooks and tails  the Italic letter, its last stroke led into a tail (left tails are eng's)
    esh, eth-like and reused      refer to the Italic glyph of the same shape
    ezh, glottal stops, archaic   Regular's drawing, slanted and narrowed to the Italic's weight
    Greek, relations, marks
    circled numbers and letters   Regular's circle round the Italic figure or letter
    circled operators, Hebrew     Regular's drawing, upright: they are mathematical symbols
    letter symbols

Glyphs that refer to an Italic letter follow it when it is redrawn. The others hold their own
outline: run this again to rebuild them. It replaces the glyphs it makes, and no others.

    python3 match_regular.py [options]

Options:
    --write           change EruditioItalic.sfd (without it, only list what would be made)
    --sheet FILE.png  draw the glyphs it makes, to look at (needs matplotlib)
    -h, --help        show this text

Examples, from the repository's top folder:
    python3 family/source/masters/glyphs/italic/match_regular.py --sheet /tmp/new.png
    python3 family/source/masters/glyphs/italic/match_regular.py --write
"""
import argparse
import sys
import unicodedata
from math import hypot
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "smallcaps"))
import cyrillic_smallcaps as sc  # noqa: E402  (reads and writes masters)

MASTERS = HERE.parents[1]
SLANT = .2126
SAME = (1, 0, 0, 1, 0, 0)


# ---- strokes ---------------------------------------------------------------

def reverse(c):
    ends = [a[-1] for _, a in c]
    out = []
    for i in range(len(c) - 1, -1, -1):
        k, a = c[i]
        out.append((k, a[:-1][::-1] + [ends[i - 1]]))
    return out


def like(c, m, letter):
    """the stroke wound the same way as the letter it lies on"""
    base = max(sc.contours(m.segs(letter)), key=lambda k: abs(sc.area(k)))
    return c if sc.area(c) * sc.area(base) > 0 else reverse(c)


def bar(x0, x1, y, h=40):
    """a crossbar with t-bar's ends, its middle at height y"""
    t = [("l", [(305, 275)]), ("c", [(312, 287), (316, 297), (317, 305)]), ("c", [(318, 312), (317, 315), (313, 315)]),
         ("l", [(85, 315)]), ("c", [(80, 308), (76, 299), (74, 288)]), ("c", [(72, 279), (73, 275), (77, 275)])]
    return [(k, [(p + (x0 - 73 if p < 200 else x1 - 317), y + (q - 295) * h / 40) for p, q in a]) for k, a in t]


def slash(x0, y0, x1, y1):
    """O-slash's stroke, between two points"""
    t = [("l", [(631, 645)]), ("c", [(635, 650), (617, 664), (608, 667)]), ("l", [(92, 10)]), ("c", [(88, 5), (105, -9), (114, -13)])]
    ax, ay, bx, by = 103, -2, 620, 656
    n = hypot(bx - ax, by - ay)
    u = ((bx - ax) / n, (by - ay) / n)
    m = hypot(x1 - x0, y1 - y0)
    v = ((x1 - x0) / m, (y1 - y0) / m)

    def f(p, q):
        along, across = (p - ax) * u[0] + (q - ay) * u[1], (q - ay) * u[0] - (p - ax) * u[1]
        along += m - n if along > n / 2 else 0
        return (x0 + along * v[0] - across * v[1], y0 + along * v[1] + across * v[0])
    return [(k, [f(*p) for p in a]) for k, a in t]


def ink(m, n, y0, y1):
    """how far the glyph reaches left and right between two heights"""
    xs = []
    for c in sc.contours(m.segs(n)):
        p = c[-1][1][-1]
        for k, a in c:
            pts = [p] + a
            for i in range(41):
                t = i / 40
                if k == "l":
                    q = [pts[0][j] * (1 - t) + pts[1][j] * t for j in (0, 1)]
                else:
                    q = [pts[0][j] * (1 - t) ** 3 + 3 * pts[1][j] * t * (1 - t) ** 2 + 3 * pts[2][j] * t * t * (1 - t) + pts[3][j] * t ** 3 for j in (0, 1)]
                if y0 <= q[1] <= y1:
                    xs.append(q[0])
            p = a[-1]
    return min(xs), max(xs)


def splice(c, a, b, new):
    """replace the outline from point a to point b by the segments in new, which end at b or at a new point"""
    ends = [s[1][-1] for s in c]
    i, j = (min(range(len(ends)), key=lambda k: hypot(ends[k][0] - p[0], ends[k][1] - p[1])) for p in (a, b))
    keep = [c[k % len(c)] for k in range(j + 1, (i if i > j else i + len(c)) + 1)]
    return new + keep


def shift(segs, d):
    return [(k, [(x + d, y) for x, y in a]) for k, a in segs]


# a retroflex tail, on l's stem: from its left edge (90, 99) round to its right edge (157, 106)
TAIL = [("c", [(74, 20), (62, -80), (76, -130)]), ("c", [(93, -191), (150, -222), (205, -231)]), ("c", [(210, -228), (213, -224), (216, -218)]),
        ("c", [(219, -212), (219, -206), (216, -203)]), ("c", [(180, -190), (152, -160), (142, -110)]), ("c", [(133, -60), (138, 13), (157, 106)])]
# eng's tail: from the left edge of its last stem (298, 22) round to the right edge (369, 45)
HOOK = [("l", [(298, 22)]), ("c", [(276, -89), (238, -152), (163, -208)]), ("c", [(157, -212), (154, -214), (154, -215)]),
        ("c", [(154, -222), (157, -229), (163, -235)]), ("c", [(204, -219), (265, -175), (302, -124)]), ("c", [(331, -85), (355, -28), (369, 45)])]


# ---- the glyphs ------------------------------------------------------------

def circled(R, I, put):
    """the numbers and letters in circles: the roman master's circle round the italic master's letters"""
    for u in list(range(0x2460, 0x2474)) + list(range(0x24B6, 0x24EB)):
        n = R.by[u]
        refs = sorted(R.refs(n), key=lambda r: r[1][4])
        k = refs[0][1][0]
        x, at = 0, []
        for r, t in refs:
            at.append((r, x, t[5]))
            x += I.g[r]["w"] * k
        lo = min(px + I.box(r)[0] * k for r, px, _ in at)
        hi = max(px + I.box(r)[2] * k for r, px, _ in at)
        ring = R.box(cs=sc.contours(R.g[n]["own"]))
        cx, cy = (ring[0] + ring[2]) / 2, (ring[1] + ring[3]) / 2
        d = cx - (lo + hi) / 2
        at = [(r, (k, 0, 0, k, px + d, y)) for r, px, y in at]
        room = min(ring[2] - ring[0], ring[3] - ring[1]) / 2 - 38 - 32            # the ring's stroke, and air
        pts = [p for r, t in at for _, a in I.segs(r, t) for p in a]
        ys = [y for _, y in pts]
        reach = lambda e: max(hypot(x - cx, y + e - cy) for x, y in pts)          # noqa: E731
        most = cy - (min(ys) + max(ys)) / 2                                       # what would centre it
        e = next((most * i / 10 for i in range(11) if reach(most * i / 10) <= room), most)
        f = min(1, room / reach(e))                                               # too wide even so: smaller
        at = [(r, (k * f, 0, 0, k * f, cx + (t[4] - cx) * f, cy + (t[5] + e - cy) * f)) for r, t in at]
        put(u, n, R.g[n]["w"], at, sc.contours(R.g[n]["own"]))


def make(R, I):
    done = []

    def put(u, name, width, refs=(), cs=(), anchors=()):
        I.put(name, width, refs, cs, anchors, u)
        done.append(name)

    def bases(n, *keep):
        return [(a, x, y) for a, x, y, k in I.g[n]["anchors"] if k == "basechar"]

    def on(u, base, *strokes):
        n = R.by.get(u, f"uni{u:04X}")
        put(u, n, I.g[base]["w"], [(base, SAME)], [like(s, I, base) for s in strokes], bases(base))

    # bars: letter, height, how far past the letter on each side
    for u, b, y, l, r in ((0x180, "b", 520, 62, 62), (0x197, "I", 328, 60, 60), (0x19A, "l", 330, 62, 62), (0x1B5, "Z", 328, 95, 95),
                          (0x1B6, "z", 215, 80, 80), (0x1E5, "g", 215, 45, 45), (0x23D, "L", 300, 60, 110),
                          (0x243, "B", 335, 60, 30), (0x244, "U", 328, 55, 55), (0x248, "J", 328, 60, 60), (0x249, "j", 240, 62, 62),
                          (0x24C, "R", 245, 60, 60), (0x24D, "r", 215, 62, 62), (0x24E, "Y", 250, 85, 85), (0x24F, "y", 200, 45, 45),
                          (0x268, "i", 215, 62, 62), (0x275, "o", 215, 45, 45), (0x289, "u", 215, 45, 45), (0x2C63, "P", 200, 60, 90), (0xA793, "c", 215, 45, 90)):
        a, z = ink(I, b, y - 24, y + 24)
        on(u, b, bar(a - l, z + r, y))
    for u, b, p in ((0x23A, "A", (5, 60, 640, 585)), (0x23B, "C", (95, -45, 640, 700)), (0x23C, "c", (40, -48, 390, 482)),
                    (0x246, "E", (-15, 60, 640, 610)), (0x247, "e", (38, -48, 390, 482)), (0x2C65, "a", (45, -48, 445, 482))):
        on(u, b, slash(*p))

    a, z = ink(I, "G", 120, 160)
    on(0x1E4, "G", bar(z - 175, z + 75, 140))

    # hooks and tails
    def redrawn(u, base, a, b, new, width=None):
        cs = sc.contours(I.segs(base))
        k = max(range(len(cs)), key=lambda i: abs(sc.area(cs[i])))
        cs[k] = splice(cs[k], a, b, new)
        put(u, R.by[u], width or I.g[base]["w"], (), cs, [p for p in bases(base) if p[0] == "top"])
    redrawn(0x256, "d", (300, 126), (361, 106), [("l", [(294, 99)])] + shift(TAIL, 204))
    redrawn(0x26D, "l", (90, 99), (157, 106), TAIL)
    redrawn(0x273, "n", (336, 99), (403, 106), shift(TAIL, 246))
    redrawn(0x27B, "uni0279", (221, 100), (291, 122), shift(TAIL, 131)[:-1] + [("c", [(264, -60), (269, 13), (291, 122)])])
    redrawn(0x27D, "r", (149, 308), (178, 105), [("l", [(109, 99)])] + shift(TAIL, 20)[:-1] + [("c", [(153, -60), (159, 13), (178, 105)])])
    redrawn(0x271, "m", (608, 264), (673, 260), shift(HOOK, 262) + [("l", [(673, 260)])])
    redrawn(0x272, "n", (144, 308), (167, 78), shift(HOOK, -209) + [("l", [(167, 78)])])

    # the same shape in the Italic
    put(0x283, "uni0283", I.g["longs"]["w"], [("longs", SAME)], (), bases("longs"))
    ii = I.by[0x418]
    put(0x376, "Pamphyliandigamma", I.g[ii]["w"], [(ii, SAME)], (), bases(ii))
    for u, b in ((0x2B6, 0x281), (0x2E0, 0x263), (0x1D4B, 0x25B)):       # like the other raised letters
        put(u, R.by[u], .612 * I.g[I.by[b]]["w"], [(I.by[b], (.612, 0, 0, .612, 0, 366))])
    a, z = ink(I, "longs", 180, 220)
    on(0x1E9D, "longs", bar(*(v + d for v, d in zip(ink(I, "longs", 385, 425), (-75, 75))), 405))
    on(0x1E9C, "longs", slash(a - 75, 130, z + 75, 275))
    a, z = ink(I, "sterling", 200, 230)
    on(0x20A4, "sterling", bar(a - 62, a + 200, 212))

    # Regular's drawing, slanted
    def slanted(n, sx=.897, grow=1.6, sy=1.0):
        cs = sc.move(sc.contours(R.segs(n)), lambda x, y: (x * sx, y * sy))
        return sc.move(sc.grow(cs, grow, .3) if grow else cs, lambda x, y: (x + SLANT * y, y))
    for u in (0x292, 0x294, 0x295, 0x296, 0x370, 0x371, 0x372, 0x373, 0x377):
        n = R.by[u]
        up = u in (0x370, 0x372)
        d = -30 if up else -18
        put(u, n, R.g[n]["w"] * .897, (), sc.move(slanted(n), lambda x, y: (x + d, y)),
            [("top", R.g[n]["w"] * .4485 + (SLANT * 330 if up else SLANT * 215), 656 if up else 430)] if u >= 0x370 else ())
    for u in (0x2208, 0x2282, 0x2C2, 0x2C3, 0x2C4, 0x2C5):
        n = R.by[u]
        b = R.box(n)
        put(u, n, R.g[n]["w"], (), sc.move(slanted(n, 1, 0), lambda x, y: (x - SLANT * (b[1] + b[3]) / 2, y)))
    for u, b in ((0x2209, "element"), (0x2284, "subset")):
        x0, y0, x1, y1 = I.box(b)
        on(u, b, slash((x0 + x1) / 2 - 165, (y0 + y1) / 2 - 262, (x0 + x1) / 2 + 175, (y0 + y1) / 2 + 262))
    for u in (0x31F, 0x33D, 0x33E, 0x347, 0x34C, 0x359):                  # marks: slanted about the point they hang from
        n = R.by[u]
        below = u in (0x31F, 0x347, 0x359)
        name = "bottom" if below else "top"
        ref = next(((x, y) for a, x, y, k in R.g[n]["anchors"] if a == name and k == "mark"), None)
        x0, y0 = ref or ((R.box(n)[0] + R.box(n)[2]) / 2, 0)
        put(u, n, 0, (), sc.move(slanted(n, 1, 0), lambda x, y: (x - SLANT * y0, y)))
        i = I.block[n].index("Flags: W")
        I.read(I.block[n][:i] + "GlyphClass: 4" + I.nl + I.block[n][i:])
        if ref:
            i = I.block[n].index("LayerCount:")
            I.read(I.block[n][:i] + f'AnchorPoint: "{name}" {round(x0)} {round(y0)} mark 0{I.nl}' + I.block[n][i:])

    # upright symbols
    for u in (0x2295, 0x2296, 0x2297, 0x2298, 0x2135, 0x2136, 0x2137, 0x2138):
        n = R.by[u]
        put(u, n, R.g[n]["w"], (), sc.contours(R.segs(n)))
    box = I.box("uni2195")
    mid = (box[0] + box[2]) / 2 - SLANT * 400
    b = bar(mid - 125, mid + 125, -80, 44)
    on(0x21A8, "uni2195", b)

    circled(R, I, put)

    # Ukrainian ghe with upturn
    cap = [("c", [(420, 624), (480, 621), (527, 621)]), ("c", [(531, 640), (541, 662), (553, 692)]), ("l", [(578, 748)]), ("c", [(575, 751), (569, 753), (561, 753)]),
           ("c", [(552, 753), (548, 751), (546, 746)]), ("c", [(519, 672), (485, 659), (427, 659)]), ("l", [(234, 659)])]
    redrawn(0x490, I.by[0x413], (366, 625), (234, 659), cap)
    sm = [("c", [(290, 427), (330, 424), (367, 424)]), ("c", [(370, 437), (377, 454), (386, 477)]), ("l", [(403, 516)]), ("c", [(401, 518), (397, 520), (391, 520)]),
          ("c", [(385, 520), (382, 518), (380, 514)]), ("c", [(362, 463), (335, 452), (298, 452)]), ("l", [(159, 452)])]
    cs = [splice(sc.contours(I.segs("ge-cy.sc"))[0], (251, 427), (159, 452), sm)]
    put(-1, "geupturn-cy.sc", I.g["ge-cy.sc"]["w"], (), cs, bases("ge-cy.sc"))
    tick = [("l", [(215, 384)]), ("c", [(290, 384), (325, 410), (343, 520)]), ("c", [(342, 524), (336, 526), (328, 526)]), ("c", [(320, 526), (315, 524), (313, 520)]),
            ("c", [(303, 452), (270, 435), (215, 435)])]
    on(0x491, I.by[0x433], tick)

    # alef-lamed: the alef, with the lamed's mast on its left arm
    mast = [("c", [(152, 510), (166, 547), (172, 586)]), ("c", [(172, 588), (190, 713), (190, 718)]), ("c", [(198, 770), (170, 797), (121, 800)]),
            ("c", [(115, 800), (106, 794), (103, 772)]), ("c", [(103, 771), (98, 726), (105, 712)]), ("c", [(114, 691), (149, 708), (142, 658)]), ("l", [(119, 499)]), ("l", [(114, 478)]), ("l", [(150, 478)])]
    on(0xFB4F, "uni05D0", mast)

    # small capitals and alternates
    put(-1, "idotless.sc", I.g["i.sc"]["w"], [("i.sc", SAME)], (), bases("i.sc"))
    put(-1, "iogonek.dotless", I.g["iogonek"]["w"], [q for q in I.refs("iogonek") if q[0] != "dotaccentcomb"], (), bases("iogonek"))
    m, t = (next(((x, y) for a, x, y, k in I.g[g]["anchors"] if a in ("bottom", "cedilla") and k == kind), None) for g, kind in (("cedillacomb", "mark"), ("t.sc", "basechar")))
    dx = (t[0] - m[0]) if m and t else 140
    put(-1, "tcedilla.sc", I.g["t.sc"]["w"], [("t.sc", SAME), ("cedillacomb", (1, 0, 0, 1, round(dx), 0))], (), bases("t.sc"))
    ae = slanted("AE.alt")
    put(-1, "AE.alt", R.g["AE.alt"]["w"] * .897, (), sc.move(ae, lambda x, y: (x - 30, y)), bases("AE"))
    q = slanted("Q.alt")
    put(-1, "Q.alt", R.g["Q.alt"]["w"] * .897, (), sc.move(q, lambda x, y: (x - 30, y)), bases("Q"))
    return done


def sheet(I, names, path, size=2.3, cols=16):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as P
    rows = -(-len(names) // cols)
    f, ax = plt.subplots(rows, cols, figsize=(cols * size, rows * size * 1.2), squeeze=False)
    for a in ax.flat:
        a.axis("off")
    for a, n in zip(ax.flat, names):
        v, c = [], []
        for k in sc.contours(I.segs(n)):
            v.append(k[-1][1][-1])
            c.append(P.MOVETO)
            for t, p in k:
                v += p
                c += [P.LINETO] if t == "l" else [P.CURVE4] * 3
        a.add_patch(PathPatch(P(v, c), color="#222", lw=0))
        w = I.g[n]["w"]
        for x in (0, w):
            a.axvline(x, color="b", lw=.4)
        a.axhline(0, color="r", lw=.4)
        a.set_aspect("equal")
        a.set_xlim(-140, max(w, 480) + 120)
        a.set_ylim(-260, 810)
        u = I.g[n]["u"]
        a.set_title(f"{u:04X}" if u > 0 else n, fontsize=9)
    f.tight_layout()
    f.savefig(path, dpi=55)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--sheet", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    R, I = (sc.Master(MASTERS / f"Eruditio{s}.sfd") for s in ("Regular", "Italic"))
    names = make(R, I)
    print(f"{len(names)} glyphs" + ("" if a.write else " (not written; add --write)"))
    if a.sheet:
        sheet(I, names, a.sheet)
    if a.write:
        I.save()


if __name__ == "__main__":
    main()
