#!/usr/bin/env python3
"""bold_italic.py - build EruditioBoldItalic.sfd from the Italic, the Bold and Crimson's Bold Italic.

USAGE
    python3 bold_italic.py [--write] [--sheet FILE.png] [--list] [--keep NAME,NAME ...]
    python3 bold_italic.py -h

    --write          write family/source/masters/EruditioBoldItalic.sfd (default: only report)
    --sheet FILE     draw Italic above Bold Italic for every glyph with an outline of its own
    --list           say which way each glyph was made
    --only A,B,...   with --sheet or --list: only these glyphs
    --keep A,B,...   leave these glyphs as EruditioBoldItalic.sfd has them now (drawn by hand)

CHEAT SHEET (from the repository root)
    look before writing:
        python3 family/source/masters/glyphs/bold/bold_italic.py --sheet /tmp/bi.png --only a,b,uni0431
    build it, keeping a bold italic g drawn by hand:
        python3 family/source/masters/glyphs/bold/bold_italic.py --write --keep g
    after --write, from the repository root (build again after each step):
        build() { fontforge -lang=py -script family/source/build.py --config family/source/build-config-BoldItalic.json; }
        F=family/build/EruditioBoldItalic.otf; C=family/source/features/common; build
        python3 family/source/masters/glyphs/figures/figures.py $F family/source/masters/EruditioBoldItalic.sfd --width 460 --oldstyle-room 12 --apply; build
        the three Hebrew commands in family/source/features/hebrew/README.md (The Italic); build
        python3 $C/fit_italic.py family/build/EruditioBold.otf $F --regular-kern kern-bold.fea --out $C/kern-bolditalic-fitted.fea
        python3 $C/gen_kern.py $F --source kern-stored-italic.fea --source kern-italic-added.fea \\
            --source kern-bolditalic-fitted.fea --clearance 45 --letters-like family/build/EruditioItalic.otf --out $C/kern-bolditalic.fea; build
        python3 .github/scripts/reference_check.py family/source/masters/EruditioBoldItalic.sfd --update

    CAREFUL: --write makes the whole master again. Name every glyph redrawn by hand in --keep, or add
    it to KEEP below, or its drawing is lost.

HOW EACH GLYPH IS MADE
    crimson   the outline of Crimson Text Bold Italic (donor-fonts/crimson/sources/CrimsonText-Italic
              .glyphs), whose Regular Italic is the drawing Eruditio's Italic uses. It is moved right,
              because Crimson's bold sits further left on its width than its Italic does: letters
              together by LETTERS units, every other sign to the middle of the difference.
    heavier   Eruditio's Italic outline made heavier, for what Crimson lacks (Greek, Cyrillic, small
              capitals, Hebrew, other letters). Upright strokes gain what Crimson's do, 80 to 130 in
              capitals and 66 to 116 in lowercase; thin and flat strokes gain 13. The space
              beside a letter shrinks by as much as beside Crimson's. Hebrew letters gain a
              third in every stroke and keep their widths, as in Eruditio Bold.
    slanted   Eruditio Bold's outline, slanted as the Italic's is from Regular's: Hebrew points and
              accents, combining marks, mathematical signs.
    single_story_g.py   the g, drawn there for both italics; the two-story g.ss02 is Crimson's.
    built     references to other glyphs, as in the Italic. Accents move with the anchors of the
              letter and of the accent; letters side by side move with the widths. An anchor moves as
              the part of the letter beside it does (Crimson's own bold anchors are not used: several
              are far off, such as the one for the ogonek of i).

The masters are read as text and FontForge never saves them.
"""
import argparse
import math
import re
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MASTERS = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "smallcaps"), str(HERE.parent / "italic")]
import cyrillic_smallcaps as sc      # noqa: E402  (reads and writes masters)
import embolden as em                # noqa: E402
import match_regular as mr           # noqa: E402
import single_story_g                # noqa: E402

DONOR = MASTERS.parents[2] / "donor-fonts/crimson/sources/CrimsonText-Italic.glyphs"
OUT = MASTERS / "EruditioBoldItalic.sfd"
SLANT = .2126
SAME = [1, 0, 0, 1, 0, 0]
LETTERS = 34                 # how far Crimson's bold letters move right
# Crimson's bold is another design than Eruditio's Italic (one.osf is a small I), or lacks a part: made heavier instead
REDRAWN = ("mu", "one.osf", "circumflexcomb_hookabovecomb")
# Hebrew anchors that have to move as the letter gets heavier: {glyph: {anchor: (dx, dy)}}
CLEAR = {"uni05DC": {"hb_above": (12, 0)}}          # an accent beside lamed's mast
KEEP = []                    # glyphs drawn by hand in the Bold Italic
# kind: (x scale first, gain of upright strokes, gain of thin ones, left and right bearing change)
KIND = {"capital": (.975, 50, 13, -2, -16), "lower": (1.05, 47, 13, -27, -14), "small": (1.03, 47, 9, -8, -8),
        "figure": (1.02, 44, 12, 0, 0), "sign": (1, 26, 12, 0, 0)}


# ---- Crimson's .glyphs file -------------------------------------------------

def parse(text):
    tok = re.compile(r'\s*(?:([{}();=,])|"((?:[^"\\]|\\.)*)"|([^\s{}();=,"]+))', re.S)
    toks = [(m[1], None) if m[1] else (None, m[2] if m[2] is not None else m[3]) for m in tok.finditer(text)]
    at = 0

    def value():
        nonlocal at
        c, s = toks[at]
        at += 1
        if c == "{":
            d = {}
            while toks[at][0] != "}":
                k = toks[at][1]
                at += 2
                d[k] = value()
                at += 1
            at += 1
            return d
        if c == "(":
            a = []
            while toks[at][0] != ")":
                a.append(value())
                at += toks[at][0] == ","
            at += 1
            return a
        return s
    return value()


class Crimson:
    def __init__(self, path):
        d = parse(path.read_text(encoding="utf-8"))
        ids = {m.get("weight", "Regular"): m["id"] for m in d["fontMaster"]}
        self.g, self.by = {}, {}
        for g in d["glyphs"]:
            self.g[g["glyphname"]] = [next(x for x in g["layers"] if x["layerId"] == ids[w]) for w in ("Regular", "Bold")]
            for u in filter(None, str(g.get("unicode", "")).split(",")):
                self.by[int(u, 16)] = g["glyphname"]

    @staticmethod
    def outline(layer):
        out = []
        for p in layer.get("paths", []):
            n = [(float(x), float(y), t == "OFFCURVE") for x, y, t in (q.split()[:3] for q in p["nodes"])]
            last = max(i for i, q in enumerate(n) if not q[2])
            c, buf = [], []
            for x, y, off in n[last + 1:] + n[:last + 1]:
                buf.append((x, y))
                if not off:
                    c.append(("l" if len(buf) == 1 else "c", buf))
                    buf = []
            out.append(c)
        return out


# ---- making an outline heavier ------------------------------------------------

def slanted(cs, t):
    return sc.move(cs, lambda x, y: (x + t * y, y))


def shifted(cs, dx, dy=0):
    return sc.move(cs, lambda x, y: (x + dx, y + dy))


def heavier(cs, thick, thin, kx=1, rule=None, ref=62, low=30):
    """cs with its strokes thicker, worked out upright and slanted back"""
    up = sc.move(slanted(cs, -SLANT), lambda x, y: (x * kx, y))
    segs = [[[np.array(p, float) for p in (c[i - 1][1][-1], *a)] for i, (_, a) in enumerate(c)] for c in up]
    new = em.embolden(segs, thick, thin, 1, ref, low, rule)
    return slanted([[("l" if len(s) == 2 else "c", [tuple(float(v) for v in p) for p in s[1:]]) for s in c] for c in new], SLANT)


def ends(cs):
    """left and right edges, as if upright, and bottom and top of the curves themselves"""
    segs = [[[np.array(p, float) for p in (c[i - 1][1][-1], *a)] for i, (_, a) in enumerate(c)] for c in slanted(cs, -SLANT)]
    return em.bounds(segs)                     # left, bottom, right, top


def white(cs, width):
    """the mean white between two of the same letter side by side, over the height they share"""
    y = np.arange(-240, 900, 10)
    left, right = np.full(len(y), np.inf), np.full(len(y), -np.inf)
    for c in slanted(cs, -SLANT):
        p = c[-1][1][-1]
        for _, a in c:
            q = [np.array(v, float) for v in (p, *a)]
            pts = [em.bez(q, u) for u in np.linspace(0, 1, 25)]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                i = (y >= min(y0, y1) - 5) & (y <= max(y0, y1) + 5)
                left[i] = np.minimum(left[i], min(x0, x1))
                right[i] = np.maximum(right[i], max(x0, x1))
            p = a[-1]
    z = np.isfinite(left) & (y >= -20)
    return float(np.minimum(width - right[z] + left[z], 260).mean()) if z.any() else 260


def hebrew_rule(t, nv):
    return min(max(t, 30), 125) * .165


def flagged(cs):
    """the outline as SFD lines, smooth points marked as smooth so that FontForge keeps them so"""
    out = []
    for c in cs:
        lines, start = sc.spline([c]), c[-1][1][-1]
        body = [i for i, v in enumerate(lines) if re.search(r" [lc] \d$", v)]
        for q, (_, a) in enumerate(c):
            if q >= len(body):
                break
            p, nxt = (c[q - 1][1][-1] if q else start), c[(q + 1) % len(c)]
            here = a[-1]
            before = next((v for v in (*a[:-1][::-1], p) if math.dist(v, here) > .5), p)
            after = next((v for v in nxt[1] if math.dist(v, here) > .5), here)
            t0 = math.atan2(here[1] - before[1], here[0] - before[0])
            t1 = math.atan2(after[1] - here[1], after[0] - here[0])
            turn = abs((t1 - t0 + math.pi) % (2 * math.pi) - math.pi)
            if turn < math.radians(3) and "c" in (c[q][0], nxt[0]):
                flag = 0 if c[q][0] == nxt[0] else 2
                lines[body[q]] = lines[body[q]][:-1] + str(flag)
        out += lines
    return out


def is_hebrew(m, n):
    return 0x590 <= m.g[n]["u"] < 0x600 or m.g[n]["u"] in range(0xFB1D, 0xFB50)


def kind(m, n):
    u = m.g[n]["u"]
    if ".sc" in n:
        return "small"
    if re.search(r"\.(osf|tosf|dnom|numr|prop)$", n) or 0x30 <= u <= 0x39:
        return "figure"
    if u < 0:
        base = n.split(".")[0].split("_")[0]
        if base not in m.g or n == ".notdef":
            return "sign"
        u = m.g[base]["u"]
    cat = unicodedata.category(chr(u)) if u > 0 else "So"
    return {"Lu": "capital", "Lt": "capital", "Ll": "lower", "Lo": "lower"}.get(cat, "sign")


def fit(job):
    """one 'heavier' glyph: (name, contours, width, change of the left and right bearing)"""
    n, k, cs, w, hebrew = job
    l0, b0, r0, t0 = ends(cs)
    if hebrew:
        new = heavier(cs, 0, 0, 1, hebrew_rule)
        l, b, r, t = ends(new)
        ky = (t0 - b0) / (t - b)
        new = sc.move(new, lambda x, y: (x, (y - b) * ky + b0))
        l, b, r, t = ends(new)
        return n, shifted(new, (l0 + r0 - l - r) / 2), w
    kx, thick, thin, dl, dr = KIND[k]
    new = heavier(cs, thick, thin, kx)
    l, b, r, t = ends(new)
    if k == "lower":
        new = shifted(new, 0, 4.5)
    else:
        top, bottom = (t0 + 4, b0 - 1) if k == "capital" else (t0 + 2, b0 - 1)
        ky = (top - bottom) / (t - b)
        new = sc.move(new, lambda x, y: (x + SLANT * ((y - b) * ky + bottom - y), (y - b) * ky + bottom))
    l, b, r, t = ends(new)
    new = shifted(new, l0 + dl - l)
    return n, new, w + dl + dr + (r - l) - (r0 - l0)


# ---- the master ---------------------------------------------------------------

HEADER = (("FontName: Eruditio-Italic", "FontName: Eruditio-BoldItalic"), ("FullName: Eruditio Italic", "FullName: Eruditio Bold Italic"),
          ("Weight: Regular", "Weight: Bold"), ("StyleMap: 0x0001", "StyleMap: 0x0021\nMacStyle: 3"), ("TTFWeight: 400", "TTFWeight: 700"))


class Build:
    def __init__(self):
        self.I, self.R, self.B = (sc.Master(MASTERS / f"Eruditio{s}.sfd") for s in ("Italic", "Regular", "Bold"))
        self.C = Crimson(DONOR)
        self.how, self.new = {}, {}             # name -> way made; name -> (contours, width, refs)
        self.at = {}                            # name -> anchors [(name, x, y, kind)]

    def crimson(self, n):
        u = self.I.g[n]["u"]
        a = self.C.by.get(u) if u > 0 else "g" if n == "g.ss02" else n      # Crimson's g is the two-story one
        return self.C.g.get(a)

    def mark(self, n):
        return any(k == "mark" for *_, k in self.I.g[n]["anchors"]) or (self.I.g[n]["w"] == 0 and unicodedata.category(chr(max(self.I.g[n]["u"], 0)))[0] == "M")

    def affine(self, n):
        """the matrix that makes the Italic's outline from Regular's, if one does"""
        if n not in self.R.g or n not in self.B.g or not self.R.g[n]["own"]:
            return None
        a, b = ([p for _, q in m.g[n]["own"] for p in q] for m in (self.R, self.I))
        if len(a) != len(b) or len(a) < 4:
            return None
        X, Y = np.array([(*p, 1) for p in a]), np.array(b)
        M, *_ = np.linalg.lstsq(X, Y, rcond=None)
        return M if np.abs(X @ M - Y).max() < 2.5 else None

    def outlines(self, workers=4):
        I, jobs = self.I, []
        for n, g in I.g.items():
            if not g["own"]:
                continue
            cs, k, heb = sc.contours(g["own"]), kind(I, n), is_hebrew(I, n)
            c = self.crimson(n)
            M = self.affine(n)
            if n == "g":
                self.how[n] = "single_story_g.py"
                self.new[n] = single_story_g.drawing("BoldItalic")[:2]
            elif g["refs"]:
                self.how[n] = "built, with strokes of its own"
                self.new[n] = (cs, g["w"])
            elif c and c[1].get("paths") and n not in REDRAWN:
                self.how[n] = "crimson"
                new, w0, w1 = self.C.outline(c[1]), float(c[0]["width"]), float(c[1]["width"])
                if self.mark(n) or g["w"] == 0:
                    self.new[n] = (new, g["w"], 0)
                    continue
                a, b = ends(self.C.outline(c[0])), ends(new)
                dl, dr = b[0] - a[0], (w1 - b[2]) - (w0 - a[2])
                d = LETTERS if k in ("capital", "lower") else (dr - dl) / 2
                own = ends(cs)[0] - a[0]                      # Eruditio's own change to the left bearing
                self.new[n] = (shifted(new, d + own), g["w"] + w1 - w0, d + own)
            elif M is not None and (heb or self.mark(n) or k == "sign") and self.B.g[n]["own"]:
                self.how[n] = "slanted"
                f = lambda x, y: (M[0][0] * x + M[1][0] * y + M[2][0], M[0][1] * x + M[1][1] * y + M[2][1])   # noqa: E731,B023
                new = sc.move(sc.contours(self.B.g[n]["own"]), f)
                big = lambda c: sc.area(max(c, key=lambda k: abs(sc.area(k))))                                # noqa: E731
                if big(new) * big(cs) < 0:                        # Bold's outlines may run the other way
                    new = [mr.reverse(c) for c in new]
                self.new[n] = (new, g["w"] + self.B.g[n]["w"] - self.R.g[n]["w"])
            elif n == ".notdef":
                self.how[n], self.new[n] = "as in the Italic", (cs, g["w"])
            else:
                self.how[n] = "heavier"
                jobs.append((n, k, cs, g["w"], heb))
        with ProcessPoolExecutor(workers) as ex:
            for n, cs, w in ex.map(fit, jobs, chunksize=8):
                self.new[n] = (cs, w)
        # space the heavier letters: each loses as much white as Crimson's letters of its kind do
        def lost(n):
            n = "g.ss02" if n == "g" else n
            return white(self.new[n][0], self.new[n][1]) - white(sc.contours(I.g[n]["own"]), I.g[n]["w"])
        less = {k: float(np.median([lost(I.by[ord(c)]) for c in ab])) for k, ab in (("capital", "BDEFGHIKLMNOPRSTUZ"), ("lower", "abcdeghklmnopqstuvxyz"))}
        less["small"] = less["lower"]
        print("white lost between letters: capitals %.0f, lowercase %.0f" % (-less["capital"], -less["lower"]))
        for n, k, _, _, heb in jobs:
            if k in less and not heb:
                d = less[k] - lost(n)
                self.new[n] = (shifted(self.new[n][0], d / 2), self.new[n][1] + d)

    def anchors(self):
        """every letter's anchors, moved as its outline moved"""
        for n, g in self.I.g.items():
            if not g["own"] or n not in self.new:
                continue
            if n == "g":
                self.at[n] = [(*q, "basechar") for q in single_story_g.drawing("BoldItalic")[2]]
                continue
            a, b = ends(sc.contours(g["own"])), ends(self.new[n][0])
            out = []
            for name, x, y, k in g["anchors"]:
                if is_hebrew(self.I, n):
                    dx, dy = CLEAR.get(n, {}).get(name, (0, 0))
                elif k == "mark" or self.mark(n):                 # with the middle, and the edge that meets the letter
                    dx = (b[0] + b[2] - a[0] - a[2]) / 2
                    dy = b[3] - a[3] if (a[1] + a[3]) / 2 < 0 else b[1] - a[1]
                else:
                    f = min(max((x - SLANT * y - a[0]) / max(a[2] - a[0], 1), 0), 1)       # how far across the letter
                    dx, dy = (b[0] - a[0]) * (1 - f) + (b[2] - a[2]) * f, 0
                out.append((name, x + dx, y + dy, k))
            self.at[n] = out

    # ---- glyphs built of others ----
    def built(self, n):
        g = self.I.g[n]
        refs = [(r, list(t)) for r, t in self.I.refs(n)]
        W = lambda r: self.width[r] - self.I.g[r]["w"]                    # noqa: E731
        marks = [i for i, (r, _) in enumerate(refs) if self.mark(r)]
        bases = [i for i in range(len(refs)) if i not in marks]
        width, out = g["w"], [None] * len(refs)
        if len(bases) == 1 and not (g["w"] == 0):
            i = bases[0]
            r, t = refs[i]
            s = abs(t[0])
            e0, e1 = self.edge(self.I, r), self.edge(self.M, r)
            new = t[:]
            if t[:4] != SAME[:4]:
                if t[3] < 0:
                    up = {"lower": 12, "capital": 3}.get(kind(self.I, r), 0)
                    new[5] += up * abs(t[3])
                lsb, rsb = e1[0] - e0[0], (self.width[r] - e1[2]) - (self.I.g[r]["w"] - e0[2])
                a = ends(self.apply(self.I, r, t))
                b = ends(self.apply(self.M, r, new))
                new[4] += a[0] + s * (lsb if t[0] > 0 else rsb) - b[0]
            out[i] = (r, new)
            width = round(g["w"] + s * W(r))
        else:
            run, seen = 0, sorted(bases, key=lambda i: refs[i][1][4] + (0 if refs[i][1][0] > 0 else -self.I.g[refs[i][0]]["w"]))
            for i in seen:
                r, t = refs[i]
                new = t[:]
                new[4] += run + (abs(t[0]) * W(r) if t[0] < 0 else 0)
                run += abs(t[0]) * W(r)
                out[i] = (r, new)
            if g["w"]:
                width = round(g["w"] + run)
        for i in marks:
            r, t = refs[i]
            new = t[:]
            if bases:
                j = min(bases, key=lambda j: abs(refs[j][1][4] + self.I.g[refs[j][0]]["w"] / 2 - t[4] - self.mid(self.I, r)))
                base, bt, nt = refs[j][0], refs[j][1], out[j][1]
                old = [a for a in self.I.g[base]["anchors"] if a[3] == "basechar"]
                now = {a[0]: a for a in self.at.get(base, ())}
                mold = {a[0]: a for a in self.I.g[r]["anchors"] if a[3] == "mark"}
                mnow = {a[0]: a for a in self.at.get(r, ()) if a[3] == "mark"}
                best = None
                for a in old:                                   # the anchor pair that explains where the accent sits
                    if a[0] in now:
                        for q in mold:
                            miss = abs(a[1] + bt[4] - mold[q][1] - t[4]) + abs(a[2] + bt[5] - mold[q][2] - t[5]) + (0 if q == a[0] else 25)
                            if q in mnow and (best is None or miss < best[0]):
                                best = (miss, a, now[a[0]], mold[q], mnow[q])
                low = self.edge(self.I, r)[3] * t[3] + t[5] < 60 and "bottom" in now      # hangs below the letter
                if best and best[0] > 45 and low and any(a[0] == "bottom" for a in old):
                    # an accent drawn for above the letter, set below it: its middle follows the letter's
                    # lower anchor, its top edge stays where it was
                    a = next(a for a in old if a[0] == "bottom")
                    new[4] += now["bottom"][1] - a[1] - (self.mid(self.M, r) - self.mid(self.I, r)) * t[0] + nt[4] - bt[4]
                    new[5] += now["bottom"][2] - a[2] - (self.edge(self.M, r)[3] - self.edge(self.I, r)[3]) * t[3]
                elif best:
                    _, a, b, c, d = best
                    new[4] += b[1] - a[1] - (d[1] - c[1]) * t[0] + nt[4] - bt[4]
                    new[5] += b[2] - a[2] - (d[2] - c[2]) * t[3] + nt[5] - bt[5]
                else:
                    e0, e1 = self.edge(self.I, base), self.edge(self.M, base)
                    new[4] += (e1[0] + e1[2] - e0[0] - e0[2]) / 2 + nt[4] - bt[4] - (self.mid(self.M, r) - self.mid(self.I, r)) * t[0]
            out[i] = (r, new)
        return out, width

    @staticmethod
    def apply(m, r, t):
        return [[(k, [(t[0] * x + t[2] * y + t[4], t[1] * x + t[3] * y + t[5]) for x, y in a]) for k, a in c] for c in sc.contours(m.segs(r))]

    def edge(self, m, n):
        key = (id(m), n)
        if key not in self.edges:
            cs = sc.contours(m.segs(n))
            self.edges[key] = ends(cs) if cs else (0, 0, m.g[n]["w"], 0)
        return self.edges[key]

    def mid(self, m, n):
        e = self.edge(m, n)
        return (e[0] + e[2]) / 2 + SLANT * (e[1] + e[3]) / 2

    def strokes(self, n, cs):
        """bars, slashes, horns and breves added to a letter: heavier, and moved with it"""
        g, heb = self.I.g[n], is_hebrew(self.I, n)
        c = self.crimson(n)
        if c and c[1].get("paths") and c[1].get("components") and n not in ("Acircumflexhookabove", "Ecircumflexhookabove"):
            base = self.I.refs(n)[0][0]
            return shifted(self.C.outline(c[1]), self.new[base][2] if len(self.new.get(base, ())) > 2 else 0)
        if 0x2460 <= g["u"] < 0x24EB:
            return cs
        out = []
        base = next((r for r, _ in self.I.refs(n) if not self.mark(r)), None)
        for k in cs:
            l, b, r, t = ends([k])
            flat = t - b < 75 and r - l > 90                      # a crossbar
            steep = r - l > 150 and not flat
            new = heavier([k], 22 if steep else 18, 26 if flat else 12, 1, hebrew_rule if heb else None)
            if base and not heb:
                e0, e1 = self.reach(self.I, base, b, t), self.reach(self.M, base, b, t)
                l2, b2, r2, t2 = ends(new)
                if e0 and e1:
                    f = min(max(((l + r) / 2 - e0[0]) / max(e0[1] - e0[0], 1), 0), 1)
                    d = (e1[0] - e0[0]) * (1 - f) + (e1[1] - e0[1]) * f
                else:
                    e0, e1 = self.edge(self.I, base), self.edge(self.M, base)
                    d = (e1[0] + e1[2] - e0[0] - e0[2]) / 2
                new = shifted(new, d + (l + r - l2 - r2) / 2)
                if flat and e0 and e1:                            # as far past the letter as before
                    grow = (e1[1] - e1[0]) - (e0[1] - e0[0])
                    mid = (l + r) / 2 + d
                    new = sc.move(new, lambda x, y: (x + (grow / 2 if x - SLANT * y > mid else -grow / 2), y))   # noqa: B023
            out += new
        return out

    @staticmethod
    def reach(m, n, y0, y1):
        xs = []
        for c in sc.contours(m.segs(n)):
            p = c[-1][1][-1]
            for _, a in c:
                s = [np.array(q, float) for q in (p, *a)]
                for u in np.linspace(0, 1, 17):
                    x, y = em.bez(s, u)
                    if y0 <= y <= y1:
                        xs.append(x - SLANT * y)
                p = a[-1]
        return (min(xs), max(xs)) if xs else None

    def master(self, keep=()):
        text = (MASTERS / "EruditioItalic.sfd").read_bytes().decode("latin-1")
        head, rest = text[:text.index("BeginChars:")], text[text.index("BeginChars:"):]
        for a, b in HEADER:
            assert a in head, a
            head = head.replace(a, b, 1)
        head = re.sub(r"^FontLog: .*$", 'FontLog: "Built by glyphs/bold/bold_italic.py from EruditioItalic.sfd, EruditioBold.sfd and the Bold master of donor-fonts/crimson/sources/CrimsonText-Italic.glyphs."', head, flags=re.M)
        now = sc.Master(OUT) if keep else None
        M = sc.Master(MASTERS / "EruditioItalic.sfd")
        self.M, self.edges, self.width = M, {}, {}
        M.path, M.text, M.style = OUT, head + rest, "BoldItalic"
        self.anchors()
        done = set()

        def make(n):
            if n in done:
                return
            done.add(n)
            for r, _ in self.I.refs(n):
                make(r)
            g, block = self.I.g[n], M.block[n]
            if n in keep:
                old = {i: k for k, i in ((k, str(v["id"])) for k, v in now.g.items())}
                block = re.sub(r"^Refer: (\d+)", lambda m: f"Refer: {self.I.g[old[m[1]]]['id']}", now.block[n], flags=re.M)
                block = re.sub(r"^(Encoding: -?\d+ -?\d+) \d+", rf"\1 {g['id']}", block, flags=re.M)
                M.read(block)
                self.width[n], self.at[n] = M.g[n]["w"], M.g[n]["anchors"]
                return
            w = self.new[n][1] if n in self.new else g["w"]
            refs = []
            if g["refs"]:
                refs, w = self.built(n)
                self.how.setdefault(n, "built")
                if n not in self.at or g["refs"]:
                    first = next((i for i, (r, _) in enumerate(self.I.refs(n)) if not self.mark(r)), 0)
                    r0, t0 = self.I.refs(n)[first]
                    a0 = {a[0]: a for a in self.I.g[r0]["anchors"]}
                    a1 = {a[0]: a for a in self.at.get(r0, ())}
                    e0, e1 = self.edge(self.I, r0), self.edge(M, r0)
                    slide = refs[first][1][4] - t0[4]
                    half = (e1[0] + e1[2] - e0[0] - e0[2]) / 2
                    self.at[n] = [(a, x + (a1[a][1] - a0[a][1] if a in a0 and a in a1 and t0[:4] == SAME[:4] else half) + slide,
                                   y + (a1[a][2] - a0[a][2] if a in a0 and a in a1 and t0[:4] == SAME[:4] else 0), k) for a, x, y, k in g["anchors"]]
                    if is_hebrew(self.I, n):
                        far = CLEAR.get(r0, {})
                        self.at[n] = [(a, x + far.get(a, (0, 0))[0], y + far.get(a, (0, 0))[1], k) for a, x, y, k in g["anchors"]]
            cs = self.new[n][0] if n in self.new else None
            if cs and g["refs"]:
                cs = self.strokes(n, cs)
            num = lambda v: f"{round(v, 4):g}"                                      # noqa: E731
            if cs:
                block = re.sub(r"(Fore\n(?:.*\n)*?SplineSet\n)(?:.*\n)*?(?=EndSplineSet)", lambda m: m[1] + "".join(s + "\n" for s in flagged(cs)), block, count=1)
            block = re.sub(r"^Width: -?\d+", f"Width: {round(w)}", block, count=1, flags=re.M)
            it = iter(refs)
            block = re.sub(r"^(Refer: \S+ \S+ \S+) \S+ \S+ \S+ \S+ \S+ \S+", lambda m: m[1] + " " + " ".join(map(num, next(it)[1])), block, flags=re.M)
            at = iter(self.at.get(n, g["anchors"]))
            def anchor(m):
                a, x, y, k = next(at)
                return f'AnchorPoint: "{a}" {round(x)} {round(y)} {k}'
            block = re.sub(r'^AnchorPoint: "\S+" \S+ \S+ \S+', anchor, block, flags=re.M)
            M.read(block)
            self.width[n] = M.g[n]["w"]
        for n in list(self.I.g):
            make(n)
        old = {n: M.block[n] for n in self.I.g if 0x2460 <= self.I.g[n]["u"] < 0x24EB}
        mr.circled(self.B, M, lambda u, n, width, refs=(), cs=(), anchors=(): M.put(n, width, refs, cs, anchors, u))
        assert all(n in M.g for n in old)
        return M


def sheet(I, M, names, path, cols=24):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as P
    rows = -(-len(names) // cols)
    f, ax = plt.subplots(rows * 2, cols, figsize=(cols * 1.25, rows * 3), squeeze=False)
    for a in ax.flat:
        a.axis("off")
    for i, n in enumerate(names):
        for j, m in enumerate((I, M)):
            a, v, c = ax[i // cols * 2 + j][i % cols], [], []
            for k in sc.contours(m.segs(n)):
                v.append(k[-1][1][-1])
                c.append(P.MOVETO)
                for t, p in k:
                    v += p
                    c += [P.LINETO] if t == "l" else [P.CURVE4] * 3
            if v:
                a.add_patch(PathPatch(P(v, c), color="#222", lw=0))
            w = m.g[n]["w"]
            for x in (0, w):
                a.axvline(x, color="b", lw=.4)
            a.set_aspect("equal")
            a.set_xlim(-120, max(w, 460) + 120)
            a.set_ylim(-260, 820)
            if j == 0:
                a.set_title(n[:16], fontsize=7)
    f.subplots_adjust(0, 0, 1, .99, 0, .05)
    f.savefig(path, dpi=60)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--sheet", help=argparse.SUPPRESS)
    ap.add_argument("--list", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--only", default="", help=argparse.SUPPRESS)
    ap.add_argument("--keep", default="", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    b = Build()
    b.outlines()
    M = b.master(set(filter(None, a.keep.split(","))) | set(KEEP))
    names = [n for n in a.only.split(",") if n in M.g] or [n for n in M.g if n in b.new]
    count = {}
    for n in M.g:
        count[b.how.get(n, "empty")] = count.get(b.how.get(n, "empty"), 0) + 1
    print(", ".join(f"{v} {k}" for k, v in sorted(count.items(), key=lambda q: -q[1])))
    if a.list:
        for n in names:
            print(f"  {n:28} {b.how.get(n, 'empty'):32} width {b.I.g[n]['w']} -> {M.g[n]['w']}")
    if a.sheet:
        sheet(b.I, M, names, a.sheet)
    if a.write:
        M.save()
        print("wrote", OUT.name)
    else:
        print("(nothing written; add --write)")


if __name__ == "__main__":
    main()
