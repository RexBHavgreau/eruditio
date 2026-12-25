#!/usr/bin/env python3
"""Lighten (or check) the Hebrew letters of an Eruditio SFD, stroke by stroke.

Every outline point of a Hebrew letter moves inward by half the amount its
stroke loses, so a stroke stays centred where it was. How much a stroke loses
depends on how thick it is:

    new = thin + (old - thin) * r

  thin   the glyph's own thinnest strokes (the 10th percentile of the stroke
         widths across its edges, stroke ends left out), as first drawn: the
         first --apply records each letter's in hebrew_weight_floors.json, and
         later runs use that, so lightening again cannot go under it. A stroke at or under it does not change, so no stroke
         ends up thinner than the thinnest one the letter already has.
  Where a stroke would still come out under that floor (where two strokes
  meet, say), the points near it move half as far, as often as needed.

  r      chosen so the letter's thick strokes (95th percentile) come out at
         --thick, scaled by how thick this letter's strokes are against the
         others: the letters keep their differences.

Stroke ends (a bar's end, a tail's tip) do not move, so letters keep their
length and width; only stroke thickness changes. Glyphs built from references
(presentation forms, the alef symbols, the Yiddish ligatures) follow their
letters. Marks (niqqud, te'amim) are not touched.

The SFD is changed by rewriting only the outline lines of each glyph; nothing
else in the file changes, and the line endings are kept.

USAGE
    hebrew_weight.py SFD                      report each letter's strokes now
    hebrew_weight.py SFD --thick 110          report what --thick 110 would do
    hebrew_weight.py SFD --thick 110 --apply  write it to the SFD
    hebrew_weight.py SFD --thick 110 --apply --out lighter.sfd
                                              write a copy instead

OPTIONS
    --thick UNITS   new thickness for the median letter's thick strokes
    --only L,L...   letters to change (characters or glyph names); default: all
    --apply         write the result (otherwise only report)
    --out SFD       where to write (default: the input SFD)

EXAMPLES
    hebrew_weight.py family/source/masters/EruditioRegular.sfd
    hebrew_weight.py family/source/masters/EruditioRegular.sfd --thick 110 --only ה,ח
    hebrew_weight.py family/source/masters/EruditioRegular.sfd --thick 110 --apply

AFTER APPLYING
    Keep the letters' advance widths: the space between letters grows by what
    the strokes lose, and every mark keeps its place. (Respacing to the same
    ink gaps narrows each letter by 10-20 units while the marks stay their
    size, and about 130 MAM words then crowd, mostly a shin dot against a holam
    on the lamed before.) Then regenerate the Hebrew feature files to
    convergence, rebuild and run the collision checks.

APPLIED
    --thick 110 (from 145), widths kept, so the Hebrew matches the Latin and
    Greek. To go lighter, run it again with a smaller --thick: it measures the
    outlines as they are, and each letter's floor stays the thinnest stroke
    it had as first drawn (hebrew_weight_floors.json).

MEASURE
    Stroke thickness is twice the distance from the stroke's centre line to its
    edge, read on a 4-per-unit raster of the outline. For a point, the stroke
    is the one its inward normal crosses; a normal that runs along a stroke
    instead (the end of a bar) marks a stroke end, which does not move.
"""
import argparse
import re
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage

S = 4                      # raster pixels per font unit
FLOORS = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),
                                    "hebrew_weight_floors.json")
NUM = r"-?\d+(?:\.\d+)?(?:[eE]-?\d+)?"
POINT = re.compile(r"^(\s*)((?:%s\s+)+)([mlc])(\s+\S+)?$" % NUM)


# -- the SFD ---------------------------------------------------------------------
def hebrew_names(text):
    names = re.findall(r"StartChar: (\S+)\r?\n", text)
    return [n for n in names if re.match(r"uni05(D[0-9A-F]|E[0-9A])(\.\w+)?$", n) or n == "uniFB4F"]


def glyph_span(text, name):
    i = text.index("StartChar: %s\n" % name if "\r\n" not in text else "StartChar: %s\r\n" % name)
    return i, text.index("EndChar", i)


def outline_span(text, name):
    """Character offsets of the front layer's SplineSet body, or None."""
    i, j = glyph_span(text, name)
    k = text.find("\nFore", i, j)
    if k < 0:
        return None
    a = text.find("SplineSet", k, j)
    if a < 0:
        return None
    a = text.index("\n", a) + 1
    b = text.index("EndSplineSet", a)
    return a, b


def parse(body):
    """Contours as lists of commands: (kind, [points], flags, indent)."""
    contours, cur = [], None
    nl = "\r\n" if "\r\n" in body else "\n"
    for line in body.split(nl):
        if not line.strip():
            continue
        m = POINT.match(line)
        if not m:
            raise ValueError("unexpected outline line: %r" % line)
        nums = [float(v) for v in m.group(2).split()]
        pts = [(nums[k], nums[k + 1]) for k in range(0, len(nums), 2)]
        cmd = [m.group(3), pts, m.group(4) or "", m.group(1)]
        if cmd[0] == "m":
            cur = [cmd]
            contours.append(cur)
        else:
            cur.append(cmd)
    return contours, nl


def fmt(v):
    v = round(v, 3)
    return str(int(v)) if v == int(v) else ("%.3f" % v).rstrip("0").rstrip(".")


def write(contours, nl):
    out = []
    for c in contours:
        for kind, pts, flags, ind in c:
            out.append(ind + " ".join(fmt(v) for p in pts for v in p) + " " + kind + flags)
    return nl.join(out) + nl


# -- geometry --------------------------------------------------------------------
def bez(p0, p1, p2, p3, t):
    u = 1 - t
    return (u ** 3 * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t ** 3 * p3)


def dbez(p0, p1, p2, p3, t):
    u = 1 - t
    return 3 * u * u * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * t * t * (p3 - p2)


def segments(contour):
    """(start, c1, c2, end) arrays per segment; a line has its ends as handles."""
    segs, last = [], np.array(contour[0][1][0])
    for kind, pts, _, _ in contour[1:]:
        if kind == "l":
            e = np.array(pts[0])
            segs.append((last, last + (e - last) / 3, last + 2 * (e - last) / 3, e))
        else:
            segs.append((last, np.array(pts[0]), np.array(pts[1]), np.array(pts[2])))
        last = segs[-1][3]
    first = np.array(contour[0][1][0])
    if np.hypot(*(last - first)) > 1e-6:       # open end: close it with a line
        segs.append((last, last + (first - last) / 3, last + 2 * (first - last) / 3, first))
    return segs


class Raster:
    def __init__(self, contours):
        polys = []
        for c in contours:
            poly = []
            for seg in segments(c):
                for t in np.linspace(0, 1, 25)[:-1]:
                    poly.append(bez(*seg, t))
            polys.append(poly)
        allp = np.array([p for q in polys for p in q])
        self.x0, self.y0 = allp.min(0) - 8
        w, h = (allp.max(0) - (self.x0, self.y0) + 16) * S
        self.w, self.h = int(w), int(h)
        im = Image.new("1", (self.w, self.h), 0)
        for q in polys:
            m = Image.new("1", (self.w, self.h), 0)
            ImageDraw.Draw(m).polygon([self.px(p) for p in q], fill=1)
            im = ImageChops.logical_xor(im, m)
        self.ink = np.array(im)
        self.dt = ndimage.distance_transform_edt(self.ink) / S

    def px(self, p):
        return ((p[0] - self.x0) * S, self.h - (p[1] - self.y0) * S)

    def at(self, p, grid=None):
        x, y = self.px(p)
        i, j = int(round(y)), int(round(x))
        if not (0 <= i < self.h and 0 <= j < self.w):
            return 0.0
        return float((self.dt if grid is None else grid)[i, j])

    def stroke(self, p, n):
        """Thickness of the stroke the inward normal n crosses from edge point p,
        or None where n runs along a stroke (a stroke end)."""
        best, best_at = 0.0, None
        for k in np.arange(0.5, 400, 0.5):
            q = p + n * k
            d = self.at(q)
            if d <= 0 and k > 3:
                break
            if d > best * 1.0 + 1e-9 and d >= best + 0.05:
                best, best_at = d, q
        if best_at is None or best < 1:
            return None
        k = max(2.0, best * 0.5)
        perp = np.array((-n[1], n[0]))
        along = best - (self.at(best_at + n * k) + self.at(best_at - n * k)) / 2
        across = best - (self.at(best_at + perp * k) + self.at(best_at - perp * k)) / 2
        if along < across * 0.8:              # the ridge runs along n: a stroke end
            return None
        return 2 * best

    def ridge(self):
        mx = ndimage.maximum_filter(self.dt, size=3)
        r = (self.dt >= mx) & (self.dt > 1.5)
        return 2 * self.dt[r]


# -- the change ------------------------------------------------------------------
def inward(r, p, tangent):
    t = tangent / (np.hypot(*tangent) or 1)
    n = np.array((-t[1], t[0]))
    return n if r.at(p + n * 1.5, r.ink) else -n


def widths(contours, r):
    """Stroke width across each side of each node (None at stroke ends), in a fixed order."""
    out = []
    for c in contours:
        segs = segments(c)
        for i in range(len(segs)):
            for seg, t in ((segs[i - 1], 0.85), (segs[i], 0.15)):
                tan = dbez(*seg, t)
                if np.hypot(*tan) < 1e-6:
                    out.append(None)
                    continue
                p = bez(*seg, t)
                out.append(r.stroke(p, inward(r, p, tan)))
    return out


def node_tangent(seg, t):
    d = dbez(*seg, t)
    if np.hypot(*d) < 1e-6:                      # a handle on its node: use the chord
        d = seg[3] - seg[0]
    return d / (np.hypot(*d) or 1)


def orient(n, like):
    """n, flipped if need be to point the same side as like."""
    return n if float(np.dot(n, like)) >= 0 else -n


def node_flag(contour, i):
    """The SFD point type of node i: 0 curve, 1 corner, 2 tangent."""
    flags = contour[i][2].split() if i < len(contour) else []
    try:
        return int(flags[0].split(",")[0]) & 3 if flags else 0
    except ValueError:
        return 0


def side_cut(r, seg, t, thin, ratio):
    """What the stroke at parameter t of seg loses on this side: (inward normal, amount)."""
    tan = dbez(*seg, t)
    if np.hypot(*tan) < 1e-6:
        return None, 0.0
    p = bez(*seg, t)
    n = inward(r, p, tan)
    w = r.stroke(p, n)
    return n, (0.0 if w is None or w <= thin else (w - thin) * (1 - ratio) / 2)


def contour_moves(contour, r, thin, ratio):
    """Displacements for one contour: (node vectors, [(c1 vector, c2 vector) per segment])."""
    segs = segments(contour)
    m = len(segs)
    curve = [i + 1 < len(contour) and contour[i + 1][0] == "c" for i in range(m)]
    near = [(side_cut(r, sg, 0.15, thin, ratio), side_cut(r, sg, 0.85, thin, ratio)) for sg in segs]
    mid = [(side_cut(r, sg, 0.25, thin, ratio), side_cut(r, sg, 0.75, thin, ratio)) if curve[i]
           else (None, None) for i, sg in enumerate(segs)]

    nodes, normals = [], []
    for i in range(m):
        sin, sout = segs[i - 1], segs[i]
        t1, t2 = node_tangent(sin, 1.0), node_tangent(sout, 0.0)
        (n1, d1), (n2, d2) = near[i - 1][1], near[i][0]
        ref = n1 if n1 is not None else n2
        if ref is None:
            nodes.append(np.zeros(2))
            normals.append((None, None))
            continue
        P = sin[3]
        m1 = inward(r, P - t1 * 2.0, t1)          # each side's inside, tested on that side
        m2 = inward(r, P + t2 * 2.0, t2)
        normals.append((m1, m2))
        corner = node_flag(contour, i) == 1 or float(np.dot(t1, t2)) < 0.985
        if not corner:
            # the node sits on the line through its two moved handles, so the curve stays smooth
            a = mid[i - 1][1][1] if curve[i - 1] else d1
            b = mid[i][0][1] if curve[i] else d2
            la = np.hypot(*(sin[3] - sin[2])) if curve[i - 1] else np.hypot(*(sin[3] - sin[0])) / 3
            lb = np.hypot(*(sout[1] - sout[0])) if curve[i] else np.hypot(*(sout[3] - sout[0])) / 3
            d = (a * lb + b * la) / (la + lb) if la + lb > 1e-6 else (a + b) / 2
            n = (m1 + m2) / (np.hypot(*(m1 + m2)) or 1)
            nodes.append(n * d)
            continue
        b_ = (m1 + m2) / (np.hypot(*(m1 + m2)) or 1)
        big = max(d1, d2)
        try:
            v = np.linalg.solve(np.array([m1, m2]), np.array([d1, d2]))
        except np.linalg.LinAlgError:
            v = b_ * big
        if float(np.dot(t2, m1)) > 0:            # outer corner: it may only move inward
            if float(np.dot(t1, t2)) < -0.5 or float(np.dot(v, b_)) < 0:   # a sharp tip
                v = b_ * min(d1, d2)
        if np.hypot(*v) > 1.5 * big:
            v = v / np.hypot(*v) * 1.5 * big
        nodes.append(v)

    handles = []
    for i in range(m):
        if not curve[i]:
            handles.append((None, None))
            continue
        j = (i + 1) % m
        start_n = normals[i][1] if normals[i][1] is not None else np.zeros(2)
        end_n = normals[j][0] if normals[j][0] is not None else np.zeros(2)
        h1 = start_n * mid[i][0][1]
        h2 = end_n * mid[i][1][1]
        handles.append((h1, h2))
    return nodes, handles


def node_moves(contours, r, thin, ratio):
    return [contour_moves(c, r, thin, ratio) for c in contours]


def apply_moves(contours, moves):
    for c, (nodes, handles) in zip(contours, moves):
        m = len(nodes)
        for ci, cmd in enumerate(c):
            end_node = ci % m
            kind, pts = cmd[0], cmd[1]
            if kind in ("m", "l"):
                cmd[1] = [tuple(np.array(pts[0]) + nodes[end_node])]
            else:
                h1, h2 = handles[ci - 1]
                cmd[1] = [tuple(np.array(pts[0]) + h1), tuple(np.array(pts[1]) + h2),
                          tuple(np.array(pts[2]) + nodes[end_node])]


def measure(contours):
    r = Raster(contours)
    w = [v for v in widths(contours, r) if v is not None]
    return r, float(np.percentile(w, 10)), float(np.percentile(r.ridge(), 95))


def floor_check(old, new, thin, tol=2.0):
    """Along the new strokes' centre lines, where a stroke is thinner than both
    the floor and what it was at the same place. Returns (length in units, spots)."""
    mx = ndimage.maximum_filter(new.dt, size=3)
    ridge = (new.dt >= mx) & (new.dt > 1.0)
    ii, jj = np.nonzero(ridge)
    bad = []
    for i, j in zip(ii, jj):
        x, y = j / S + new.x0, (new.h - i) / S + new.y0
        w_new = 2 * new.dt[i, j]
        w_old = 2 * old.at((x, y))
        if w_new < min(thin, w_old) - tol:
            bad.append((round(x), round(y)))
    spots = sorted(set((x // 20 * 20, y // 20 * 20) for x, y in bad))
    return len(bad) / S, " ".join("%d,%d" % p for p in spots[:6]), bad


def lighten(contours, r, thin, ratio, passes=6):
    """The lightened outline. Where a stroke still comes out under the floor, the
    points near it move half as far, again, until none does."""
    import copy
    moves = node_moves(contours, r, thin, ratio)
    reach = max(40.0, thin) / 1.5
    for _ in range(passes):
        c = copy.deepcopy(contours)
        apply_moves(c, moves)
        _, _, bad = floor_check(r, Raster(c), thin)
        if not bad:
            return c
        bad = np.array(bad, dtype=float)
        reach *= 1.5

        def near(p):
            return bool((np.hypot(*(bad - np.asarray(p)).T) < reach).any())

        for contour, (nodes, handles) in zip(contours, moves):
            segs = segments(contour)
            for i, sg in enumerate(segs):
                if near(sg[0]):
                    nodes[i] = nodes[i] * 0.5
                h1, h2 = handles[i]
                if h1 is not None:
                    handles[i] = (h1 * 0.5 if near(sg[1]) else h1, h2 * 0.5 if near(sg[2]) else h2)
    c = copy.deepcopy(contours)
    apply_moves(c, moves)
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 usage="%(prog)s SFD [--thick UNITS] [--only L,L...] [--apply] [--out SFD]")
    ap.add_argument("sfd")
    ap.add_argument("--thick", type=float, help="new thickness of the median letter's thick strokes")
    ap.add_argument("--only", help="letters to change, comma-separated (characters or glyph names)")
    ap.add_argument("--apply", action="store_true", help="write the result")
    ap.add_argument("--out", help="SFD to write (default: the input)")
    a = ap.parse_args()

    text = open(a.sfd, encoding="utf-8", newline="").read()
    names = hebrew_names(text)
    thick_all = []                       # the median is over every letter, whatever --only says
    for n in names:
        span = outline_span(text, n)
        if span is not None:
            thick_all.append(float(np.percentile(Raster(parse(text[span[0]:span[1]])[0]).ridge(), 95)))
    if a.only:
        want = set()
        for item in a.only.split(","):
            item = item.strip()
            want.add(item if item.startswith("uni") else "uni%04X" % ord(item))
        missing = want - set(names)
        if missing:
            sys.exit("not Hebrew letters with outlines here: %s" % ", ".join(sorted(missing)))
        names = [n for n in names if n in want]

    import json, os
    floors = json.load(open(FLOORS, encoding="utf-8")) if os.path.exists(FLOORS) else {}
    found = {}
    for n in names:
        span = outline_span(text, n)
        if span is None:
            continue
        contours, nl = parse(text[span[0]:span[1]])
        r, thin, thick = measure(contours)
        thin = floors.get(n, thin)       # the floor measured on the letter as first drawn
        floors.setdefault(n, round(thin, 1))
        found[n] = (span, contours, nl, r, thin, thick)
    if not found:
        sys.exit("no Hebrew letters with outlines")
    median = float(np.median(thick_all))
    print("Hebrew letters: %d of %d; median thick stroke %.0f units" % (len(found), len(thick_all), median))
    print("%-16s %6s %6s" % ("glyph", "thin", "thick") + ("   ->  %6s %6s   %s" % ("thin", "thick", "strokes under the floor") if a.thick else ""))

    edits = []
    for n, (span, contours, nl, r, thin, thick) in found.items():
        ch = chr(int(n[3:7], 16))
        line = "%s %-14s %6.0f %6.0f" % (ch, n, thin, thick)
        if a.thick:
            target = a.thick * thick / median
            if target >= thick:
                ratio = 1.0
            else:
                ratio = max(0.0, (target - thin) / (thick - thin))
            new = lighten(contours, r, thin, ratio)
            r2, _, thick2 = measure(new)
            if thick2 > target + 1 and thick > thin:   # one correction toward the target
                ratio = max(0.0, ratio - (thick2 - target) / (thick - thin))
                new = lighten(contours, r, thin, ratio)
                r2, _, thick2 = measure(new)
            under, spots, _ = floor_check(r, r2, thin)
            pairs = [(b, a) for b, a in zip(widths(contours, r), widths(new, r2))
                     if b is not None and a is not None]
            thin2 = float(np.percentile([a for _, a in pairs], 10))
            line += "   ->  %6.0f %6.0f   %s" % (thin2, thick2, "%d units below the floor, at %s" % (under, spots) if under else "ok")
            contours = new
            edits.append((span, write(contours, nl)))
        print(line)

    if a.apply and a.thick:
        for (s0, s1), body in sorted(edits, reverse=True):
            text = text[:s0] + body + text[s1:]
        out = a.out or a.sfd
        open(out, "w", encoding="utf-8", newline="").write(text)
        if not a.out:                    # keep the floors of the letters as first drawn
            json.dump(dict(sorted(floors.items())), open(FLOORS, "w", encoding="utf-8"), indent=1)
        print("Wrote %s: %d glyphs. Keep the widths; regenerate the Hebrew features, rebuild."
              % (out, len(edits)))
    elif a.thick:
        print("Report only: add --apply to write it.")


if __name__ == "__main__":
    main()
