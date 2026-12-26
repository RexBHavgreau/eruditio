#!/usr/bin/env python3
"""case_partners.py - the capitals of phonetic letters, and two lowercase letters, that complete a pair.

USAGE
    python3 case_partners.py [--write]
    python3 case_partners.py -h

    --write    change the four masters (without it, only say what would be made)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/latin/case_partners.py            list the letters
    python3 sources/masters/glyphs/latin/case_partners.py --write    make them
    then run more_smallcaps.py --write (their small capitals follow), rebuild, regenerate the kerning

HOW EACH LETTER IS MADE
    Same shape   \u01a9 \u01a6 \ua7ae \u037f refer to \u03a3 R I J; \u04d8 \u04da to \u018f.
    Crossed      \u019f \ua792 \ua7ad \u1d7d are O C L p with a bar or belt.
    Hooked       \u0181 \u018a \ua7aa \u019d \u01ae \u2c64 \ua7b2 are B D H N T R J with a hook or tail joined on.
    Enlarged     \u018f \u0190 \u0193 \ua7cb \u0196 \u01b1 \u01b2 are the lowercase at capital height, its strokes brought back to a capital's;
                 \u0194 \ua78d \u01b7 are the lowercase with its tail, set on the baseline.
                 The italics slant and narrow the upright ones, as their other capitals do.
    Running it again replaces the same glyphs. The SFDs are edited as text; FontForge never saves them.
    Needs numpy, matplotlib and skia-pathops.
"""
import sys
from pathlib import Path

import pathops

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / p) for p in ("ipa", "smallcaps", "bold")]
import cyrillic_smallcaps as sc      # noqa: E402
import ipa_roman as ro               # noqa: E402
import ipa_styles as st              # noqa: E402

MASTERS = HERE.parent.parent
ID = (1, 0, 0, 1)
SLANT = {"Regular": 0, "Bold": 0, "Italic": .2126, "BoldItalic": .2126}
UPRIGHT = {"Italic": "Regular", "BoldItalic": "Bold"}
#         bar, top of a hook, its end, narrowing and change of weight against the upright
FORM = {"Regular": (44, 42, 70, 1, 0), "Bold": (52, 48, 104, 1, 0), "Italic": (38, 38, 62, .92, -3), "BoldItalic": (46, 46, 92, .92, -4)}
# x scale, and how much each side of the upright and of the flat strokes is taken off after enlarging
ENLARGED = {"\u018f": ("\u0259", 1.42, 15, 7), "\u0190": ("\u025b", 1.42, 14, 6), "\u0193": ("\u029b", 1.42, 12, 6), "\ua7cb": ("\u0264", 1.42, 13, 5),
            "\u0196": ("\u0269", 1.35, 12, 5), "\u01b1": ("\u028a", 1.32, 14, 6), "\u01b2": ("\u028b", 1.36, 14, 6),
            "\u0194": ("\u0263", 1.08, -2, -1), "\ua78d": ("\u0265", 1.12, -1, -1), "\u01b7": ("\u0292", 1.1, -2, -1)}


# ---- outlines ----
def path(cs):
    p = pathops.Path()
    pen = p.getPen()
    for c in cs:
        pen.moveTo(c[-1][1][-1])
        for k, a in c:
            (pen.lineTo if k == "l" else pen.curveTo)(*a)
        pen.closePath()
    return p


def back(p):
    out, at = [], None
    for k, a in p.segments:
        if k == "moveTo":
            out.append([])
            start = at = a[0]
        elif k == "closePath":
            if max(abs(at[0] - start[0]), abs(at[1] - start[1])) > .01:
                out[-1].append(("l", [start]))
        elif k == "qCurveTo":
            for i, q in enumerate(a[:-1]):
                e = a[-1] if i == len(a) - 2 else tuple((q[j] + a[i + 1][j]) / 2 for j in (0, 1))
                out[-1].append(("c", [tuple(at[j] + (q[j] - at[j]) * 2 / 3 for j in (0, 1)), tuple(e[j] + (q[j] - e[j]) * 2 / 3 for j in (0, 1)), e]))
                at = e
        else:
            out[-1].append(("l" if k == "lineTo" else "c", [tuple(q) for q in a]))
            at = a[-1]
    return [c for c in out if len(c) > 1 and abs(sc.area(c)) > 60]


def united(*parts, less=()):
    """the parts as one outline, less a region taken off the first"""
    first = path(parts[0])
    if less:
        first = pathops.op(first, path(less), pathops.PathOp.DIFFERENCE)
    for p in parts[1:]:
        first = pathops.op(first, path(p), pathops.PathOp.UNION)
    return st.cw(back(first))


class Maker:
    def __init__(self, m, upright=None):
        self.m, self.up, self.k = m, upright, SLANT[m.style]
        self.bar, self.thin, self.end, self.kx, self.dw = FORM[m.style]
        self.cap = m.box("H")[3]
        self.made, self.drawn = [], {}

    def own(self, c):
        return st.cw(st.slanted(sc.contours(self.m.segs(self.m.by[ord(c)])), -self.k))

    def width(self, c):
        return self.m.g[self.m.by[ord(c)]]["w"]

    def put(self, c, width, cs=(), refs=()):
        """cs is upright; refs are [(character, x, y)]"""
        m, name = self.m, self.m.by.get(ord(c)) or f"uni{ord(c):04X}"
        r = [(m.by[ord(ch)], (*ID, x, y)) for ch, x, y in refs]
        cs = list(cs)
        self.drawn[c] = (width, cs, refs)
        slanted = st.slanted(cs, self.k)
        if r and slanted:                         # run the same way round as the letter it lies on
            slanted = [ro.clockwise(x, ro.turn(m, r[0][0], r[0][1])) for x in slanted]
        m.put(name, width, r, slanted, u=ord(c))
        x0, y0, x1, y1 = m.box(cs=st.slanted(sc.contours(m.segs(name)), -self.k))
        mid = (self.body[0] + self.body[1]) / 2 if self.body else (x0 + x1) / 2
        self.body = None
        top = 430 if c.islower() else max(self.cap - 4, y1 - 20 if y1 > self.cap + 40 else 0)
        low = y0 if y0 < -60 else 0
        m.put(name, width, r, slanted, [("top", mid + self.k * top, top), ("bottom", mid + self.k * low, low)], u=ord(c))
        self.made.append(c)

    body = None                                   # left and right of the letter without its hook

    # ---- the kinds ----
    def same(self, c, like):
        n = self.m.by[ord(like)]
        self.put(c, self.width(like), refs=[(like, 0, 0)])
        at = [(a, x, y) for a, x, y, k in self.m.g[n]["anchors"] if a in ("top", "bottom") and k == "basechar"]
        if len(at) == 2:
            self.m.put(self.m.by[ord(c)], self.width(like), [(n, (*ID, 0, 0))], (), at, u=ord(c))

    def crossed(self, c, like, y, x0, x1):
        """x0, x1: how far the bar goes, from the left of the letter to its right (0 to 1), and how much further"""
        b = st.bounds(self.own(like))
        self.body = b[0], b[2]
        at = [b[0] + (b[2] - b[0]) * f + d for f, d in (x0, x1)]
        self.put(c, self.width(like), [ro.box(at[0], y - self.bar / 2, at[1], y + self.bar / 2)], [(like, 0, 0)])

    def top_hook(self, c, like):
        """a hook to the left in place of the serif at the top of the first stem"""
        cs, t, e = self.own(like), self.thin, self.end
        x, r = st.edges(cs, 520)[:2]
        H = st.bounds(cs)[3] - 2
        left = -78 - e * .72
        q = lambda *v: "c" + " ".join(f"{x + a} {b}," for a, b in v)[:-1] + " "        # noqa: E731
        hook = ro.P(f"M{r - 6} {H} l{x + 10} {H} " + q((-12, H + 5), (-34, H + 4), (-52, H - 1)) + q((left + 38, H - 20), (left, H - 78), (left, H - 138))
                    + q((left, H - 160), (left + e * .22, H - 172), (left + e * .5, H - 172)) + q((left + e * .85, H - 172), (left + e, H - 150), (left + e, H - 122))
                    + q((left + e, H - 78), (-34, H - t), (10, H - t)) + f"l{r - 6} {H - t}")
        new = united(cs, [hook], less=[ro.box(x - 150, 540, x + .5, 720)])
        b = st.bounds(cs)
        dx = max(0, b[0] - 9 - st.bounds(new)[0])
        self.body = b[0] + dx, b[2] + dx
        self.put(c, self.width(like) + dx, ro.shift(new, dx))

    def tailed_n(self):
        cs = self.own("N")
        e = st.edges(cs, 250)
        w, f = e[1] - e[0], .8
        fat = self.end / 70                       # the bolds end in a rounder drop
        q = lambda *v: ("c", [(a * f if a < 0 else w, b) for a, b in v])        # noqa: E731
        low = lambda y: -227 + (y + 227) * fat        # noqa: E731
        part = ((w, 85), [q((1, -91), (-22, -227), (-163, -227)), q((-205, -227), (-227, low(-206)), (-227, low(-174))),
                          q((-227, low(-145)), (-200, low(-126)), (-165, low(-126))), q((-130, low(-126)), (-118, -170), (-89, -170)),
                          ("c", [(-55 * f, -170), (0, -110), (0, 60)])])
        new = st.graft(cs, 120, (e[0] + e[1]) / 2, False, part)
        b, dx = st.bounds(cs), max(0, st.bounds(cs)[0] - 45 - st.bounds(new)[0])
        self.body = b[0] + dx, b[2] + dx
        self.put("\u019d", self.width("N") + dx, ro.shift(new, dx))

    def grafted(self, c, like, donor, y, reach):
        """the foot of the letter's stem replaced by the donor's tail"""
        cs, d = self.own(like), self.own(donor)
        if like == "J":                           # its own tail goes first
            cs = united(cs, less=[ro.box(-400, -400, 600, y - 12)])
        at = lambda k: st.mid_stem(k, y, False) if like != "J" else st.mid_stem(k, 300, False)        # noqa: E731
        low = [ro.clockwise(k) for k in d if st.bounds([k])[3] < 0]
        if low:                                   # drawn as a piece of its own: open it at its flat top
            k = low[0]
            i = next(i for i, (_, v) in enumerate(k) if abs(v[-1][1] - k[i - 1][1][-1][1]) < 1 and v[-1][1] > -30)
            part = k[i][1][-1], k[i + 1:] + k[:i]
        else:
            part = st.cut(d, y - 2, at(d), False)[2]
        new = st.graft(cs, y, at(cs), False, part, reach)
        b = st.bounds(cs)
        self.body = b[0], b[2]
        dx = max(0, -60 - st.bounds(new)[0])
        self.put(c, self.width(like) + dx, ro.shift(new, dx))

    def tailed_r(self):
        cs, y = self.own("R"), 120
        b = st.bounds(cs)
        x0, x1 = st.edges(cs, y)[-2:]             # the leg, which runs on into the tail
        s = (x1 - st.edges(cs, y + 50)[-1]) / 50
        w = self.end * 1.25
        r, l = x1 + s * 62, x1 + s * 62 - w
        q = lambda *v: "c" + " ".join(f"{p} {u}," for p, u in v)[:-1] + " "        # noqa: E731
        tail = ro.P(f"M{x0} {y + 2} l{x1 - s * 2} {y + 2} " + q((x1 + s * 45, y - 45), (r, 20), (r + 6, -50)) + q((r + 13, -120), (r + 42, -178), (r + 84, -202))
                    + q((r + 90, -208), (r + 86, -228), (r + 78, -231)) + q((l + 62, -214), (l, -130), (l, -20)) + q((l, 30), (x0 + s * 40, y - 40), (x0, y + 2)))
        new = united(cs, [tail], less=[ro.box((b[0] + x0) / 2 + 60, -20, b[2] + 50, y)])
        self.body = b[0], b[2]
        self.put("\u2c64", max(self.width("R") - 30, round(st.bounds(new)[2] - 10)), new)

    def belted(self):
        cs = self.own("L")
        e = st.edges(cs, 330)
        le = st.edges(self.own("l"), 200)
        n = self.m.by[0x26C]
        belt = st.slanted(sc.contours(self.m.g[n]["own"]), -self.k)
        off = self.m.refs(n)[0][1][4]
        belt = st.cw(sc.move(belt, lambda x, y: ((x - off - (le[0] + le[1]) / 2) * 1.12 + (e[0] + e[1]) / 2, y + 108)))
        b = st.bounds(cs)
        dx = max(0, b[0] - 20 - st.bounds(belt)[0])
        self.body = b[0] + dx, b[2] + dx
        self.put("\ua7ad", self.width("L") + dx, ro.shift(belt, dx), [("L", dx, 0)])

    def enlarged(self, c):
        like, sx, dx, dy = ENLARGED[c]
        cs = self.own(like)
        b = st.bounds(cs)
        tall = c in "\u0194\ua78d\u01b7"
        y0, y1 = (b[1], b[3]) if tall else (0, 440 if c == "\u0193" else b[3])
        f = (self.cap + 2 * dy) / (y1 - y0)
        cs = sc.move(cs, lambda x, y: (x * sx, (y - y0) * f - dy))
        if c == "\u0193":                         # the hook rises less than the letter grows
            cs = sc.move(cs, lambda x, y: (x, y if y < self.cap else self.cap + (y - self.cap) * .75))
        cs = sc.grow(cs, -dx, -dy)
        n = st.bounds(cs)
        left, right = min(b[0] * 1.15, 60), (self.width(like) - b[2]) * 1.15
        self.put(c, left + n[2] - n[0] + right, ro.shift(cs, left - n[0]))

    def slanted(self, c):
        """an italic's: the upright style's, narrower"""
        w, cs, _ = self.up.drawn[c]
        cs = sc.grow(sc.move(cs, lambda x, y: (x * self.kx, y * self.cap / self.up.cap)), self.dw, min(0, self.dw + 2))
        self.put(c, w * self.kx, ro.shift(cs, -self.k * 300 * .62))

    def build(self):
        for c in ENLARGED:
            self.slanted(c) if self.up else self.enlarged(c)
        for c, like in zip("\u01a9\u01a6\ua7ae\u037f\u04d8", "\u03a3RIJ\u018f"):
            self.same(c, like)
        n = self.m.by
        o, dots = self.m.g[n[0x18F]], n[0x308]
        t = next((x, y) for a, x, y, k in o["anchors"] if a == "top")
        d = next((x, y) for a, x, y, k in self.m.g[dots]["anchors"] if a == "top" and k == "mark")
        w = self.width("\u018f")
        self.m.put("uni04DA", w, [(n[0x4D8], (*ID, 0, 0)), (dots, (*ID, t[0] - d[0], t[1] - d[1]))], (),
                   [("top", t[0] + self.k * 190, t[1] + 190), ("bottom", w / 2, 0)], u=0x4DA)
        self.made.append("\u04da")
        self.crossed("\u019f", "O", 329, (0, -30), (1, 30))
        self.crossed("\ua792", "C", 329, (0, -30), (.62, 0))
        self.crossed("\u1d7d", "p", 215, (0, 0), (1, 34))
        self.belted()
        for c, like in zip("\u0181\u018a\ua7aa", "BDH"):
            self.top_hook(c, like)
        self.tailed_n()
        self.grafted("\u01ae", "T", "\u0288", 100, 1.15)
        self.grafted("\ua7b2", "J", "\u029d", 90, 1.1)
        self.tailed_r()
        return self


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return 0
    done = {}
    for style in SLANT:
        m = sc.Master(MASTERS / f"Eruditio{style}.sfd")
        done[style] = Maker(m, done.get(UPRIGHT.get(style))).build()
        print(f"{style}: {len(set(done[style].made))} letters  " + " ".join(sorted(done[style].made)))
        if "--write" in sys.argv:
            m.save()
    print("written; now run more_smallcaps.py --write, rebuild and regenerate the kerning" if "--write" in sys.argv else "nothing changed; --write makes them")
    return 0


if __name__ == "__main__":
    sys.exit(main())
