#!/usr/bin/env python3
"""ipa_styles.py - build the phonetic (IPA) letters, signs and accents of Italic, Bold and Bold Italic.

USAGE
    python3 ipa_styles.py [--write] [STYLE ...]
    python3 ipa_styles.py -h

    STYLE      Italic, Bold, BoldItalic (default: all three)
    --write    change the masters (default: only list what would be built)

CHEAT SHEET (from the repository root)
    python3 family/source/masters/glyphs/ipa/ipa_styles.py                 try all three, change nothing
    python3 family/source/masters/glyphs/ipa/ipa_styles.py --write         build them in all three masters
    python3 family/source/masters/glyphs/ipa/ipa_styles.py --write Bold    only the Bold

WHAT IT DOES
    Joined       letters that are other letters with a hook, a tail or a longer stem are cut from the style's own
                 letters: the b of ɓ is the style's b, the hook its f, the tail its ɖ or ŋ.
    References   ligatures, crossed and doubled letters refer to the style's own letters and follow them.
    From Regular the rest is Regular's drawing (ipa_roman.py), made heavier, narrower or slanted to suit.
    Run ipa_roman.py first if Regular's drawings change. Running this again replaces the same glyphs.
    The SFD is edited as text; FontForge never saves it. Needs numpy and matplotlib.
"""
import argparse
import sys
import unicodedata
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "smallcaps"), str(HERE.parent / "bold")]
import cyrillic_smallcaps as sc      # noqa: E402
import embolden as em                # noqa: E402
import ipa_roman as ro               # noqa: E402

MASTERS = HERE.parent.parent
ID = (1, 0, 0, 1)
SLANT = .2126
#         slant, x scale, y scale, gain of upright and of flat strokes, side bearings, the same gains for signs and accents
FORM = {"Italic": (SLANT, .88, .99, 0, 0, .88, 0, 0),
        "Bold": (0, 1, 447 / 436, 54, 3, .86, 24, 12),
        "BoldItalic": (SLANT, .92, 1, 55, 9, .8, 26, 12)}
GAPS = (("ʦ", "t", "s"), ("ʣ", "d", "z"), ("ʧ", "t", "ʃ"), ("ʤ", "d", "ʒ"), ("ʨ", "t", "ɕ"), ("ʥ", "d", "ʑ"), ("ɮ", "l", "ʒ"))
# without the small bends of Regular's stem (ʛ) and tail ends, which show once they are made heavier
SMOOTH = {"ʃ": ("M188 31 l188 475 c188 572,191 656,250 656 c296 656,291 593,320 593 c344 593,356 614,356 656 c341 682,309 695,261 695 "
                 "c162 695,112 578,112 438 l112 -13 c112 -110,119 -194,60 -194 c14 -194,19 -131,-10 -131 c-34 -131,-46 -152,-46 -194 "
                 "c-31 -220,1 -233,49 -233 c148 -233,188 -116,188 31"),
          "ʂ": ("M175 -11 c258 -11,329 48,329 127 c329 153,313 182,287 202 c250 230,184 263,143 295 c126 308,123 323,123 343 c123 382,147 402,195 402 "
                 "c235 402,270 361,277 324 c278 319,283 317,292 317 c301 317,305 319,305 322 c304 359,300 393,293 424 c284 425,269 428,247 432 c224 "
                 "435,206 437,191 437 c114 437,46 387,46 315 c46 274,72 238,124 208 c163 183,179 184,221 151 c240 135,248 116,248 93 c248 49,218 25,175 "
                 "25 c126 25,77 72,69 112 c68 116,63 118,53 118 c50 118,46 116,41 112 c41 10,46 -60,70 -118 c92 -170,134 -214,165 -231 l175 -211 c154 "
                 "-195,138 -176,124 -142 c110 -106,101 -52,99 2 c122 -7,146 -11,175 -11 "),
          "ʐ": ("M49 0 l334 0 c335 -48,346 -86,364 -120 c390 -170,432 -214,463 -231 l473 -211 c452 -195,436 -176,421 -142 c402 -98,394 -44,394 4 c394 "
                 "48,402 84,407 119 c402 127,393 131,378 131 c374 131,371 127,370 120 c355 69,334 40,278 40 l147 40 c139 40,135 42,135 47 c135 50,137 "
                 "54,142 61 l396 402 c396 415,395 423,393 426 c349 421,308 418,271 418 l149 418 c125 418,93 420,54 424 c53 408,50 385,45 357 c40 328,38 "
                 "312,38 309 c38 307,42 306,49 306 c63 306,71 308,73 312 c77 325,82 385,138 385 l287 384 l30 27 c29 26,29 25,29 23 c29 16,36 8,49 0 "),
          "ʛ": "M266 -5 c310 -5,331 -2,366 2 c400 7,440 20,473 39 c464 58,460 84,460 112 c460 138,460 156,464 169 c476 175,495 180,508 183 c511 190,511 202,509 212"
               " c468 209,440 208,426 208 c411 208,378 209,326 212 c323 204,323 192,326 183 c342 182,366 178,379 169 c384 154,386 135,386 114"
               " l386 57 c386 52,384 49,381 47 c363 38,333 33,291 33 c188 33,113 132,113 231 c113 336,183 424,278 424 c363 424,411 394,423 334"
               " c425 332,429 331,434 331 c447 331,453 334,453 341 l453 400 c453 478,470 540,505 540 c535 540,540 494,562 494 c581 494,591 511,591 543"
               " c579 566,555 578,520 578 c456 578,412 522,398 440 c352 453,304 461,272 461 c136 461,28 353,28 222 c28 98,134 -5,266 -5"}
UPRIGHT = "‿"                 # does not slant


# ---- outlines ----
def slanted(cs, k):
    return sc.move(cs, lambda x, y: (x + k * y, y))


def cw(cs):
    """the outer contours clockwise, the holes the other way"""
    big = max(cs, key=lambda c: abs(sc.area(c)))
    return cs if sc.area(big) < 0 else [ro.clockwise(c, sc.area(c) > 0) for c in cs]


def heavier(cs, thick, thin, ref=55, low=20, even=False):
    """thicker strokes; even: thin strokes gain as much as thick ones"""
    if not thick:
        return cs
    segs = [[[np.array(p, float) for p in (c[i - 1][1][-1], *a)] for i, (_, a) in enumerate(c)] for c in cs]
    rule = (lambda t, n: thin / 2 + (thick - thin) / 2 * n[0] ** 2) if even else None
    return [[("l" if len(s) == 2 else "c", [tuple(map(float, v)) for v in s[1:]]) for s in c] for c in em.embolden(segs, thick, thin, 1, ref, low, rule)]


def bounds(cs):
    return em.bounds([[[np.array(p, float) for p in (c[i - 1][1][-1], *a)] for i, (_, a) in enumerate(c)] for c in cs])


def split(p, k, a, t):
    """one segment from p cut at t: the two halves"""
    if k == "l":
        q = tuple(p[i] + (a[0][i] - p[i]) * t for i in (0, 1))
        return (k, [q]), (k, a)
    mix = lambda u, v: tuple(u[i] + (v[i] - u[i]) * t for i in (0, 1))        # noqa: E731
    b, c, d = a
    pb, bc, cd = mix(p, b), mix(b, c), mix(c, d)
    x, y = mix(pb, bc), mix(bc, cd)
    m = mix(x, y)
    return (k, [pb, x, m]), (k, [y, cd, d])


def cut(cs, y, x, up):
    """cut the stem round x at height y -> (the other contours, what stays, what goes); the last two are (start, segments)"""
    for n, c in enumerate(cs):
        found = []
        for i, (k, a) in enumerate(c):
            p = c[i - 1][1][-1]
            v = [q[1] - y for q in (p, *a)]
            roots = [v[0] / (v[0] - v[1])] if k == "l" and v[0] != v[1] else [] if k == "l" else [
                r.real for r in np.roots([v[3] - 3 * v[2] + 3 * v[1] - v[0], 3 * v[2] - 6 * v[1] + 3 * v[0], 3 * (v[1] - v[0]), v[0]]) if abs(r.imag) < 1e-9]
            for t in roots:
                if 0 <= t < 1:
                    q = split(p, k, a, t)[0][1][-1]
                    found.append((q[0], i, t))
        left, right = [f for f in found if f[0] < x], [f for f in found if f[0] > x]
        if not left or not right:
            continue
        a, b = max(left), min(right)
        if not up:                          # clockwise: up the left side, down the right side
            a, b = b, a

        def arc(f, g):
            (_, i, t), (_, j, s) = f, g
            first = split(c[i - 1][1][-1], *c[i], t)
            if i == j and s > t:
                return first[0][1][-1], [split(first[0][1][-1], *first[1], (s - t) / (1 - t))[0]]
            segs = [first[1]]
            i = (i + 1) % len(c)
            while i != j:
                segs.append(c[i])
                i = (i + 1) % len(c)
            return first[0][1][-1], segs + [split(c[j - 1][1][-1], *c[j], s)[0]]
        return cs[:n] + cs[n + 1:], arc(b, a), arc(a, b)
    raise ValueError("no stem there")


def graft(cs, y, x, up, part, reach=1.0):
    """cut that stem off and join another letter's part on, its two edges moved to meet the stem's"""
    rest, (start, stay), (gone, went) = cut(cs, y, x, up)
    if (part[0][1] - y) * (1 if up else -1) < -.5:
        raise ValueError(f"the part starts on the wrong side of {y}: the outline would turn back")
    if abs(went[-1][1][-1][0] - gone[0]) > 200 or any(abs(q[0] - x) > 200 for _, a in went for q in a):
        raise ValueError(f"the cut at {y} takes more than the stem")
    p0, segs = part
    p1 = segs[-1][1][-1]
    e0, e1 = gone, start
    n = len(segs)
    inner = max(p0[0], p1[0])
    out = [("l", [(e0[0], p0[1])])] if abs(p0[1] - e0[1]) > .5 else []
    for i, (k, a) in enumerate(segs):
        new = []
        for j, (px, py) in enumerate(a):
            s = i / n if k == "c" and j == 0 else (i + 1) / n
            s = 0 if i == 0 and j == 0 and k == "c" else s
            wide = inner + (px - inner) * reach if px > inner else px
            new.append((wide + (e0[0] - p0[0]) * (1 - s) + (e1[0] - p1[0]) * s, py))
        out.append((k, new))
    if abs(p1[1] - e1[1]) > .5:
        out.append(("l", [e1]))
    new, at = [], start
    for k, a in stay + out:                   # cut where a point was already: no empty piece
        if any(max(abs(q[0] - at[0]), abs(q[1] - at[1])) > .6 for q in a):
            new.append((k, a))
            at = a[-1]
    return rest + [new]


def legged(cs, donor):
    """ɯ with the leg of ɥ: the two share their last stem point for point, so the outline passes from one to the other"""
    (w,), (h,) = cs, donor
    dx = mid_stem(cs, 300) - mid_stem(donor, 300)
    h = sc.move([h], lambda x, y: (x + dx, y))[0]
    at = lambda c: [a[-1] for _, a in c]        # noqa: E731
    near = lambda p: next((i for i, q in enumerate(at(w)) if abs(p[0] - q[0]) < 6 and abs(p[1] - q[1]) < 6), None)        # noqa: E731
    same, n = [near(p) for p in at(h)], len(h)
    a = b = min(range(n), key=lambda i: at(h)[i][1])
    while same[a] is None:
        a = (a - 1) % n
    while same[b] is None:
        b = (b + 1) % n
    leg = [h[i % n] for i in range(a + 1, (b if b > a else b + n) + 1)]
    i, k, m = same[a], same[b], len(w)
    return [[w[q % m] for q in range(k + 1, (i if i > k else i + m) + 1)] + leg]


def mid_stem(cs, y, right=True, skip=0):
    """the middle of the last (or first) stem at height y"""
    e = edges(cs, y)
    return (e[-1 - 2 * skip] + e[-2 - 2 * skip]) / 2 if right else (e[0 + 2 * skip] + e[1 + 2 * skip]) / 2


def edges(cs, y):
    out = []
    for c in cs:
        p = c[-1][1][-1]
        for k, a in c:
            q = [np.array(v, float) for v in (p, *a)]
            pts = [em.bez(q, t) for t in np.linspace(0, 1, 40 if k == "c" else 2)]
            out += [u[0] + (v[0] - u[0]) * (y - u[1]) / (v[1] - u[1]) for u, v in zip(pts, pts[1:]) if (u[1] > y) != (v[1] > y)]
            p = a[-1]
    return sorted(float(v) for v in out)


def gap(a, b):
    """the smallest white between two letters set at the same origin"""
    return min(edges(b, y)[0] - edges(a, y)[-1] for y in range(-20, 700, 8) if edges(a, y) and edges(b, y))


class Style:
    def __init__(self, style, regular):
        self.m, self.r = sc.Master(MASTERS / f"Eruditio{style}.sfd"), regular
        self.style = style
        self.slant, self.kx, self.ky, self.thick, self.thin, self.bear, self.thick2, self.thin2 = FORM[style]
        self.g, self.way = {}, {}

    # everything below is worked out upright; put() slants it
    def own(self, c):
        """a letter of this style, upright"""
        if c in self.g:
            w, refs, cs = self.g[c]
            return cw([k for ch, x, y, t in refs for k in sc.move(self.own(ch), lambda p, q: (t[0] * p + x, t[3] * q + y))] + cs)      # noqa: B023
        return cw(slanted(sc.contours(self.m.segs(self.m.by[ord(c)])), -self.slant))

    def width(self, c):
        return self.g[c][0] if c in self.g else self.m.g[self.m.by[ord(c)]]["w"]

    def regular(self, c, own=False):
        g = self.r.g[self.r.by[ord(c)]]
        return cw(sc.contours(g["own"] if own else self.r.segs(self.r.by[ord(c)]))), g["w"]

    def made(self, cs, sign=False):
        cs = sc.move(cs, lambda x, y: (x * self.kx, y * self.ky))
        return heavier(cs, self.thick2, self.thin2, even=True) if sign else heavier(cs, self.thick, self.thin)

    def drawn(self, c, sign=False):
        """Regular's drawing, in this style's weight, width and spacing"""
        old, w = self.regular(c)
        old = [ro.P(SMOOTH[c])] if c in SMOOTH else old
        new = self.made(old, sign)
        (l, _, r, _), (nl, _, nr, _) = bounds(old), bounds(new)
        b = 1 if sign else self.bear
        new = sc.move(new, lambda x, y: (x + l * b - nl, y))
        self.g[c] = (round(l * b + nr - nl + (w - r) * b), [], new)

    def part(self, c, y, up, right=True, x=None):
        cs = self.own(c)
        return cut(cs, y, mid_stem(cs, y, right) if x is None else x, up)[2]

    def joined(self, c, cs, like, more=0):
        """a letter with new parts: the bearings of the letter it is made from, whatever hangs out of it"""
        self.g[c] = (self.width(like) + more, [], cs)

    def added(self, c, base, sign=False, y=None):
        """the style's base letter with Regular's additions; they keep their place on the letter"""
        (rb, _), own = self.regular(base), self.own(base)
        extra, _ = self.regular(c, own=True)
        rw, w = self.r.g[self.r.by[ord(c)]]["w"], self.width(base)
        ra, a = (bounds(rb), bounds(own)) if y is None else ([edges(rb, y)[-1]] * 3, [edges(own, y)[-1]] * 3)
        new = self.made(extra, sign)
        eb = bounds(extra)
        k = (a[2] - a[0]) / (ra[2] - ra[0]) if y is None else 1
        mid = (eb[0] + eb[2]) / 2 if y is None else ra[0]
        to = a[0] + (mid - ra[0]) * k if y is None else a[0]
        nb = bounds(new)
        was = (nb[0] + nb[2]) / 2 if y is None else mid * self.kx
        new = sc.move(new, lambda p, q: (p + to - was, q))
        if y is None:
            w += round((rw - self.r.g[self.r.by[ord(base)]]["w"]) * self.kx)
        else:                               # the same white to the right of the addition as in Regular
            w = round(bounds(new)[2] + (rw - eb[2]) * self.bear)
        self.g[c] = (w, [(base, 0, 0, ID)], new)

    def own_letters(self, tail):
        """the Bold Italic's hooked and tailed letters, which were Italic's made heavier: on its own d l m n r instead"""
        for c, base, y, up in (("ɖ", "d", 480, True), ("ɭ", "l", 400, True)):
            old, own = self.own(c), self.own(base)
            self.joined(c, graft(old, y, mid_stem(old, y), True, cut(own, y, mid_stem(own, y), True)[2]), base)
        for c, base, donor, right in (("ɳ", "n", "ɳ", True), ("ɱ", "m", "ŋ", True), ("ɲ", "n", "ɲ", False)):
            cs = self.own(base)
            self.joined(c, graft(cs, 200, mid_stem(cs, 200, right), False, self.part(donor, 200, False, right)), base)
        cs = self.own("r")
        self.joined("ɽ", graft(cs, 200, mid_stem(cs, 200, False), False, self.part("ɽ", 200, False, False)), "r")
        cs = self.own("ɹ")
        self.joined("ɻ", graft(cs, 146, mid_stem(cs, 146), False, tail), "ɹ")

    def hooked_g(self):
        """the bolds' ʛ: their own ɢ, its upper end drawn out into a hook"""
        old = self.width("ʛ") - bounds(self.own("ʛ"))[2]
        cs = self.own("ɢ")
        c = max(cs, key=lambda q: abs(sc.area(q)))
        ends = [a[-1] for _, a in c]
        top = max(range(len(c)), key=lambda i: ends[i][1])
        low = max((i for i in range(len(c)) if 400 < ends[i][1] < 430), key=lambda i: ends[i][1])        # the bowl's inner top
        end = max(p[0] for p in ends if 325 < p[1] < 345)
        k, (tx, ty), (bx, by) = self.kx, ends[top], ends[low]
        X = end - 8
        q = lambda *v: ("c", [(X + x * k, y) for x, y in v])        # noqa: E731
        jx = X - 82 * k
        hook = [("c", [(tx + (jx - tx) * .4, ty), (tx + (jx - tx) * .75, ty - 4), (jx, ty - 12)]),
                q((-66, 540), (-4, 594), (68, 594)), q((106, 594), (132, 580), (146, 554)), q((146, 520), (134, 500), (110, 500)),
                q((88, 500), (84, 548), (56, 548)), q((20, 548), (0, 482), (0, 402)), ("l", [(X, 343)]),
                q((0, 335), (-7, 332), (-20, 332)), q((-26, 332), (-30, 333), (-32, 336)),
                ("c", [(X - 44 * k, 396), (bx + 70 * k, by), (bx, by)])]
        n = len(c)
        keep = [c[(low + 1 + i) % n] for i in range((top - low) % n)]
        new = [keep + hook]
        self.g["ʛ"] = (round(bounds(new)[2] + old), [], new)

    def barred(self):
        """Bold's barred letters: its own i, u and o with an even bar"""
        for c, base in (("ɨ", "i"), ("ʉ", "u"), ("ɵ", "o")):
            e = edges(self.own(c), 208)
            dx, by = (self.width(c) - self.width(base)) / 2, {n: chr(g["u"]) for n, g in self.m.g.items() if g["u"] > 0}
            parts = [(by[n], t[4] + dx, t[5], t[:4]) for n, t in self.m.refs(self.m.by[ord(base)])] or [(base, dx, 0, ID)]
            self.g[c] = (self.width(c), parts, [ro.box(e[0], 183, e[-1], 233)])

    def build(self):
        italic, g = bool(self.slant), self.g
        f = self.own("f")
        hook = cut(f, 480, mid_stem(f, 480), True)[2]        # above the place where it joins: the outline must not turn back
        tail = self.part("ɖ", 60, False, x=mid_stem(self.own("ɖ"), 0))
        if self.style == "BoldItalic":
            self.own_letters(tail)
        if self.style == "Bold":
            self.barred()
        for c, base, right in (("ɓ", "b", False), ("ɗ", "d", True), ("ɦ", "h", False), ("ɧ", "h", False)):
            cs = self.own(base)
            cs = graft(cs, 464, mid_stem(cs, 464, right), True, hook, .84)
            if c == "ɧ":
                cs = graft(cs, 190, mid_stem(cs, 190), False, self.part("ŋ", 190, False))
            self.joined(c, cs, base, 45 if c == "ɗ" else 0)       # its hook hangs far out
        t = self.own("t")
        self.joined("ʈ", graft(t, 170, mid_stem(t, 170), False, tail), "t")
        for c in "ʂʐɠʛⱱɾɤɞɕʑ" + "ʃ" * (self.style == "Bold"):
            self.drawn(c)
        if self.thick:
            self.hooked_g()
        self.drawn("ʊ")
        self.joined("ɰ", legged(self.own("ɯ"), self.own("ɥ")), "ɯ")
        r = self.own("ɹ")
        self.joined("ɺ", graft(r, 330, mid_stem(r, 330), True, self.part("l", 330, True)), "ɹ")
        j = self.own("ȷ")
        if italic:
            bar = self.made([ro.box(0, 130, 230, 172)], True)
            x = mid_stem(j, 150) - 115 * self.kx
            g["ɟ"] = (self.width("ȷ"), [("ȷ", 0, 0, ID)], sc.move(bar, lambda p, q: (p + x, q)))
        else:
            g["ɟ"] = (self.width("f"), [("f", self.width("f"), 433, (-1, 0, 0, -1))], [])
        # ʝ: the j ends flat inside the loop's start, which is as thick as the stem
        rest, (start, stay), _ = cut(j, 90, mid_stem(j, 90), False)
        x, k, e = mid_stem(j, 90), self.kx, edges(j, 90)
        w = [e[-1] - e[-2]] + [v * k + self.thick2 * .5 for v in (44, 38, 22)]
        loop = ro.stroke([(x, 100), ((x, -40), (x - 18 * k, -236), (x - 88 * k, -236)), ((x - 142 * k, -236), (x - 150 * k, -166), (x - 96 * k, -152)),
                          ((x - 38 * k, -138), (x + 46 * k, -132), (x + 108 * k, -70))], w)
        dot = [q for q in self.own("j") if bounds([q])[1] > 480]
        g["ʝ"] = (self.width("ȷ") + 20, [], rest + [stay + [("l", [start])]] + [loop] + dot)
        g["ʋ"] = (self.width("υ"), [("υ", 0, 0, ID)], [])
        self.added("ʄ", "ʃ", True)
        # ɬ: the loop is as far outside the stem as Regular's
        x, wide = mid_stem(self.own("l"), 330), edges(self.own("l"), 330)
        k = (84 * self.kx + (wide[-1] - wide[-2] - 77 * self.kx) / 2) / 84 * 1.04
        n = [(x + (p - 146) * k, q) for p, q in ((280, 372), (262, 318), (222, 292), (150, 292), (70, 292), (18, 312), (18, 352), (18, 386), (52, 396), (84, 378),
                                                 (112, 362), (134, 330), (146, 290))]
        loop = ro.stroke([n[0], n[1:4], n[4:7], n[7:10], n[10:]], [v * self.kx + self.thick2 * f for v, f in ((24, .4), (40, .5), (42, .5), (36, .4), (30, .4))])
        room = round(20 * self.kx)
        g["ɬ"] = (self.width("l") + 2 * room, [("l", room, 0, ID)], sc.move([loop], lambda p, q: (p + room, q)))
        self.added("ʡ", "ʔ", True)
        self.added("ʢ", "ʕ", True)
        self.added("ɚ", "ə", y=218)
        self.added("ɝ", "ɜ", y=214)
        self.drawn("˞", True)
        if self.thick:                      # its thin start does not take the weight well: drawn anew
            k = self.kx
            new = ro.stroke([(18 * k, 238), ((32 * k, 196), (80 * k, 184), (106 * k, 232)), ((124 * k, 264), (136 * k, 292), (172 * k, 296))], [22, 60, 34])
            self.g["˞"] = (self.g["˞"][0], [], [new])
        l, tilde = bounds(self.own("l")), bounds(self.own("\u0334"))
        lm = mid_stem(self.own("l"), 330)
        g["ɫ"] = (self.width("l"), [("l", 0, 0, ID), ("\u0334", lm - (tilde[0] + tilde[2]) / 2, 330 - (tilde[1] + tilde[3]) / 2, ID)], [])
        for c, a, b in GAPS:
            ra, rb = self.regular(a)[0], self.regular(b)[0]
            rx = next(t[4] for n, t in self.r.refs(self.r.by[ord(c)]) if n == self.r.by[ord(b)] and t[4])
            want = (gap(ra, rb) + rx) * self.kx - (self.thick and 6)
            x = round(want - gap(self.own(a), self.own(b)))
            g[c] = (x + self.width(b), [(a, 0, 0, ID), (b, x, 0, ID)], [])
        # signs
        O, dot = bounds(self.own("O")), bounds(self.own("."))
        g["ʘ"] = (self.width("O"), [("O", 0, 0, ID), (".", (O[0] + O[2] - dot[0] - dot[2]) / 2, (O[1] + O[3] - dot[1] - dot[3]) / 2, ID)], [])
        for c in "ǀǂˈˌːˑ˥˦˧˨˩‿":
            self.drawn(c, True)
        step = 140 + (12 if self.thick else 0)
        g["ǁ"] = (self.width("ǀ") + step, [("ǀ", 0, 0, ID), ("ǀ", step, 0, ID)], [])
        g["ǃ"] = (self.width("!"), [("!", 0, 0, ID)], [])
        g["‖"] = (self.width("|") + step, [("|", 0, 0, ID), ("|", step, 0, ID)], [])
        k = .62
        top = max(bounds(self.own("↑"))[3], bounds(self.own("↓"))[3])
        for c, a in (("ꜛ", "↑"), ("ꜜ", "↓")):
            g[c] = (round(self.width(a) * k), [(a, 0, 720 - k * top, (k, 0, 0, k))], [])
        for c, a in (("ˤ", "ʕ"), ("ʵ", "ɻ")):
            g[c] = (round(self.width(a) * .61), [(a, 0, 366, (.61, 0, 0, .61))], [])
        return g

    def put(self):
        m = self.m
        name = lambda c: m.by.get(ord(c)) or f"uni{ord(c):04X}"        # noqa: E731
        way = {}

        def turn(c, t):
            return way[c] if c in way else ro.turn(m, name(c), (*t, 0, 0))
        for _, a, b in GAPS:                 # letters that run the other way from t, d or l: turned round, they look the same
            if b not in self.g and turn(a, ID) != turn(b, ID):
                ro.reverse_in_place(m, name(b))
        order = sorted(self.g, key=lambda c: any(r[0] in self.g for r in self.g[c][1]))
        flip = {b: turn(a, ID) for _, a, b in GAPS if b in self.g}           # ɕ and ʑ run the way t and d do
        for c in order:
            w, refs, cs = self.g[c]
            if cs:
                like = turn(refs[0][0], refs[0][3]) if refs else flip.get(c, True)
                cs = cs if like else [ro.clockwise(k, sc.area(k) > 0) for k in cs]
                way[c] = like
            else:
                way[c] = turn(refs[0][0], refs[0][3])
            if len({turn(r[0], r[3]) for r in refs}) > 1 and c != "ʘ":
                sys.exit(f"{self.style} {c}: the joined letters run opposite ways, so their overlap would turn white")
            k = 0 if c in UPRIGHT else self.slant
            at = []
            if unicodedata.category(c) == "Ll":
                b = bounds(self.own(self.base(c)))
                x, high = (b[0] + b[2]) / 2, (700 if c in ro.TALL + "ʃɖɭ" else 430)
                low = ro.foot(bounds(self.own(c))[1])
                at = [("top", x + k * high, high), ("bottom", x + k * low, low)]
            m.put(name(c), w, [(name(r), (*t, x + k * y, y)) for r, x, y, t in refs], slanted(cs, k), at, ord(c))
        self.marks()
        ro.attach(m, k_slant=self.slant)

    @staticmethod
    def base(c):
        """the letter whose middle carries the accents"""
        return dict(zip("ɓɗɦɧʈɰɺʝɟɚɝɖɭɳɱɲɽɻ", "bdhhtɯɹȷȷəɜdlnmnrɹ")).get(c, c)

    def marks(self):
        m = self.m
        kinds = set(k for k, *_ in m.g[m.by[0x323]]["anchors"] + m.g["acutecomb"]["anchors"])
        for u, (cs, where) in ro.marks(self.r).items():
            cs = heavier(cw(cs), self.thick2 * .8, self.thin2 * .8, 34, 10)
            y = bounds(cs)
            k = self.slant
            lines = ["GlyphClass: 4", "Flags: HW"]
            for a, end in ((where, "basechar"), (where + "_mk", "basemark")):
                if where and a in kinds:
                    at = 0 if where == "bottom" else 430
                    to = round(y[1]) if where == "bottom" else round(y[3]) - 60
                    lines += [f'AnchorPoint: "{a}" {round(k * at)} {at} mark 0', f'AnchorPoint: "{a}" {round(k * to)} {to} {end} 0']
            name = m.by.get(u) or f"uni{u:04X}"
            m.put(name, 0, cs=slanted(cs, k), u=u)
            m.block[name] = m.block[name].replace("Flags: W", m.nl.join(lines), 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("styles", nargs="*", help=argparse.SUPPRESS)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    for s in a.styles:
        if s not in FORM:
            ap.error(f"{s}: choose from {', '.join(FORM)}")
    regular = sc.Master(ro.MASTER)
    for s in a.styles or FORM:
        st = Style(s, regular)
        g = st.build()
        st.put()
        lack = set(ro.build(regular)) - set(g)
        if lack:
            sys.exit(f"{s}: not made: {''.join(lack)}")
        print(f"{s}: {len(g)} letters and signs, {len(ro.marks(regular))} accents")
        if a.write:
            st.m.save()
            print(f"written to {st.m.path.name}")


if __name__ == "__main__":
    main()
