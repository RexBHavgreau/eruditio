#!/usr/bin/env python3
"""Build the Cyrillic small capitals of an Eruditio master from its own letters.

    а е о р с х ѕ і ј в м н т  refer to the Latin small capital they look like
    other letters, upright     the lowercase letter, which already has the small
                               capital's shape and stems, brought to its height
    б у ф ђ ћ ѣ ѵ, and all     the capital, reduced, with its strokes brought
    others in Italic           back to the weight of the small capitals
    й ё ў and other accents    refer to the small capital, with the accent

Run it again after redrawing a Cyrillic letter or a Latin small capital: it
replaces the glyphs it made before and leaves every other glyph alone.

    python3 cyrillic_smallcaps.py MASTER.sfd [MASTER.sfd ...] [options]

Options:
    --write      change the masters (without it, only say what would be made)
    -h, --help   show this text

Example, from the repository's top folder:
    python3 family/source/masters/glyphs/smallcaps/cyrillic_smallcaps.py \\
        family/source/masters/Eruditio{Regular,Bold,Italic}.sfd --write

The features smcp and c2sc reach these glyphs through
family/source/features/latin/substitutions.fea and substitutions-italic.fea.
"""
import re
import sys
import unicodedata
from math import hypot
from pathlib import Path

LATIN = dict(zip("аеорсхѕіјвмнт", "a e o p c x s i j b m h t".split()))
FROM_CAPITAL = "буфђћѣѵ"

# How each master's own small capitals relate to its letters, measured on H, н and h.sc:
# (x scale, middle of the left stem after, and before, added width, stem and bar growth per side).
# The added width is the middle value over all Latin small capitals; h.sc alone is spaced wider.
CAPITAL = {"Regular": (.734, 89 + 38.5, 111 + 43.5, 34, 6.6, 4.4), "Bold": (.774, 88 + 65, 110 + 70, 26, 10.8, 6.0),
           "Italic": (.694, 60 + 34.5, 100 + 40.5, 56, 6.2, .6)}
LOWER = {"Regular": (1.063, 90 + 38.5, 106 + 38.5, -48, -2.2, -.4), "Bold": (1.093, 90 + 65, 106 + 64, -64, -5.0, -1.2),
         "Italic": (1.03, 0, 0, 0, 0, 0)}
HEIGHT = {"Regular": (662, 429, 458), "Bold": (662, 433, 454), "Italic": (658, 435, 451)}   # capital, lowercase, small capital


# ---- outlines ----
def contours(segs):
    """[(kind, points)] -> closed contours, each [(kind, points)] starting after its move"""
    out = []
    for k, a in segs:
        if k == "m":
            out.append([a[0], []])
        else:
            out[-1][1].append((k, list(a)))
    done = []
    for start, body in out:
        if body and hypot(body[-1][1][-1][0] - start[0], body[-1][1][-1][1] - start[1]) > .01:
            body.append(("l", [start]))
        body = [s for i, s in enumerate(body) if s[0] == "c" or hypot(*(p - q for p, q in zip(s[1][-1], body[i - 1][1][-1]))) > .01]
        if body:
            done.append(body)
    return done


def area(c):
    p = [q for _, a in c for q in a]
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2


def grow(cs, dx, dy):
    """move the outline outward by dx sideways and dy up and down, keeping its points"""
    if not cs:
        return cs
    sign = -1 if area(max(cs, key=lambda c: abs(area(c)))) > 0 else 1
    out = []
    for c in cs:
        n = len(c)
        at = [c[i][1][-1] for i in range(n)]

        def tangent(i, end):
            pts = [at[i - 1]] + c[i][1]
            pts = pts[::-1] if end else pts
            for q in pts[1:]:
                v = (q[0] - pts[0][0], q[1] - pts[0][1])
                if hypot(*v) > .3:
                    v = (v[0] / hypot(*v), v[1] / hypot(*v))
                    return (-v[0], -v[1]) if end else v
            return (1, 0)

        def normal(t):
            return (-t[1] * sign, t[0] * sign)

        new = []
        for i in range(n):
            a, b = normal(tangent(i, True)), normal(tangent((i + 1) % n, False))
            ha, hb = (hypot(dx * m[0], dy * m[1]) for m in (a, b))
            det = a[0] * b[1] - a[1] * b[0]
            if abs(det) > .35:
                d = ((ha * b[1] - hb * a[1]) / det, (a[0] * hb - b[0] * ha) / det)
                top = 1.6 * max(abs(dx), abs(dy))
                if hypot(*d) > top:
                    d = (d[0] * top / hypot(*d), d[1] * top / hypot(*d))
            else:
                m = (a[0] + b[0], a[1] + b[1])
                l = hypot(*m) or 1
                m = (m[0] / l, m[1] / l)
                h = hypot(dx * m[0], dy * m[1]) or 1
                d = (dx * dx * m[0] / h, dy * dy * m[1] / h)
            s = -1 if dx < 0 else 1
            d = (d[0] * s, d[1] * s)
            new.append((at[i][0] + d[0], at[i][1] + d[1]))
        body = []
        for i in range(n):
            k, a = c[i]
            A, B, A2, B2 = at[i - 1], at[i], new[i - 1], new[i]
            if k == "l":
                body.append((k, [B2]))
                continue
            chord = hypot(B2[0] - A2[0], B2[1] - A2[1]) / (hypot(B[0] - A[0], B[1] - A[1]) or 1)
            r = [(B2[j] - A2[j]) / (B[j] - A[j]) if abs(B[j] - A[j]) > 12 else chord for j in (0, 1)]

            def handle(p, q, q2):
                u = (p[0] - q[0], p[1] - q[1])
                t = abs(u[0]) + abs(u[1])
                f = (r[0] * abs(u[0]) + r[1] * abs(u[1])) / t if t else 1
                return (q2[0] + u[0] * f, q2[1] + u[1] * f)
            body.append((k, [handle(a[0], A, A2), handle(a[1], B, B2), B2]))
        out.append(body)
    return out


def move(cs, f):
    return [[(k, [f(*p) for p in a]) for k, a in c] for c in cs]


def spline(cs):
    num = lambda v: f"{round(v, 1):g}"
    out = []
    for c in cs:
        out.append(" ".join(map(num, c[-1][1][-1])) + " m 1")
        out += [" " + " ".join(num(v) for p in a for v in p) + f" {k} 1" for k, a in c]
    return out


# ---- the master, edited as text so that nothing else in it changes ----
class Master:
    def __init__(self, path):
        self.path = Path(path)
        self.style = self.path.stem.replace("Eruditio", "").strip("-")
        self.text = self.path.read_bytes().decode("latin-1")
        self.nl = "\r\n" if "\r\n" in self.text else "\n"
        self.g, self.ids, self.by, self.block, self.added = {}, {}, {}, {}, []
        self.read(self.text)

    def read(self, text):
        """take in the glyphs in text: the whole master, or one new glyph"""
        for m in re.finditer(r"^StartChar: (\S+)\r?\nEncoding: (-?\d+) (-?\d+) (\d+)\r?\n(.*?)^EndChar\r?\n", text, re.M | re.S):
            body = m[5].replace("\r\n", "\n")
            fore = body.split("Fore\n")[-1]
            own = re.search(r"^SplineSet\n(.*?)^EndSplineSet", fore, re.M | re.S)
            segs = []
            for l in (own[1].split("\n") if own else ()):
                v = l.split()
                k = next((i for i, x in enumerate(v) if x in ("m", "l", "c")), 0)
                if k:
                    segs.append((v[k], [(float(v[i]), float(v[i + 1])) for i in range(0, k, 2)]))
            self.g[m[1]] = {"slot": int(m[2]), "u": int(m[3]), "id": int(m[4]), "w": int(re.search(r"^Width: (-?\d+)", body, re.M)[1]),
                            "refs": [(r.split()[0], [float(x) for x in r.split()[3:9]]) for r in re.findall(r"^Refer: (.*)", fore, re.M)],
                            "own": segs,
                            "anchors": [(a, float(x), float(y), k) for a, x, y, k in
                                        re.findall(r'^AnchorPoint: "(\S+)" (\S+) (\S+) (\S+)', body, re.M)]}
            self.ids[m[4]] = m[1]
            if int(m[3]) > 0:
                self.by[int(m[3])] = m[1]
            self.block[m[1]] = m[0]

    def refs(self, n):
        return [(self.ids[i], t) for i, t in self.g[n]["refs"]]

    def segs(self, n, t=(1, 0, 0, 1, 0, 0)):
        out = [(k, [(t[0] * x + t[2] * y + t[4], t[1] * x + t[3] * y + t[5]) for x, y in a]) for k, a in self.g[n]["own"]]
        for r, q in self.refs(n):
            out += [(k, [(t[0] * x + t[2] * y + t[4], t[1] * x + t[3] * y + t[5]) for x, y in a]) for k, a in self.segs(r, q)]
        return out

    def box(self, n=None, cs=None):
        p = [q for _, a in self.segs(n) for q in a] if n else [q for c in cs for _, a in c for q in a]
        return min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p)

    def put(self, name, width, refs=(), cs=(), anchors=(), u=-1):
        """add the glyph, or replace it if it is there"""
        old = self.g.get(name)
        if old:
            slot, gid = old["slot"], old["id"]
        else:
            gid = max(g["id"] for g in self.g.values()) + 1
            slot = u if u > 0 else max(0x110000, max(g["slot"] for g in self.g.values())) + 1
        num = lambda v: f"{round(v, 4):g}"
        lines = [f"StartChar: {name}", f"Encoding: {slot} {u} {gid}", f"Width: {round(width)}", "VWidth: 0", "Flags: W"]
        lines += [f'AnchorPoint: "{a}" {round(x)} {round(y)} basechar 0' for a, x, y in anchors]
        lines += ["LayerCount: 2", "Fore"]
        if cs:
            lines += ["SplineSet"] + spline(cs) + ["EndSplineSet"]
        for r, t in refs:
            g = self.g[r]
            lines.append(f"Refer: {g['id']} {g['u']} N {' '.join(num(v) for v in t)} 2")
        block = self.nl.join(lines + ["EndChar", ""])
        if not old:
            self.added.append(name)
        self.read(block)

    def anchor(self, name, anchor, x, y):
        """add an anchor point to a glyph that stays otherwise as it is"""
        b = self.block[name]
        i = b.index("LayerCount:")
        self.read(b[:i] + f'AnchorPoint: "{anchor}" {round(x)} {round(y)} basechar 0{self.nl}' + b[i:])

    def save(self):
        text = re.sub(r"^StartChar: (\S+)\r?\n.*?^EndChar\r?\n", lambda m: self.block[m[1]], self.text, flags=re.M | re.S)
        end = text.rindex("EndChars")
        text = text[:end] + "".join(self.block[n] + self.nl for n in self.added) + text[end:]
        m = re.search(r"^BeginChars: (\d+) (\d+)", text, re.M)
        size = max(int(m[1]), *(g["slot"] + 1 for g in self.g.values()))
        text = text[:m.start()] + f"BeginChars: {size} {int(m[2]) + len(self.added)}" + text[m.end():]
        self.path.write_bytes(text.encode("latin-1"))
        self.text, self.added = text, []


def small(m, letter, frm):
    """(contours, width) of a small capital made from the capital or the lowercase"""
    sx, to, at, more, dx, dy = (CAPITAL if frm == "capital" else LOWER)[m.style]
    cap, low, sc = HEIGHT[m.style]
    n = m.by[ord(letter.upper() if frm == "capital" else letter)]
    sy = (sc - 2 * dy) / (cap if frm == "capital" else low)
    cs = move(contours(m.segs(n)), lambda x, y: ((x - at) * sx + to, y * sy + dy))
    return grow(cs, dx, dy), m.g[n]["w"] * sx + more


def build(m):
    made, slant = [], .2126 if m.style == "Italic" else 0
    top = next((y for a, _, y, k in m.g["acutecomb"]["anchors"] if a == "top" and k == "mark"), 430)
    lift = 18 if m.style == "Italic" else 0        # as over the Latin small capitals
    letters = [chr(u) for u in sorted(m.by) if 0x430 <= u < 0x530 and unicodedata.category(chr(u)) == "Ll"]
    plain = [c for c in letters if len(unicodedata.normalize("NFD", c)) == 1]
    for c in plain:
        name = m.by[ord(c)] + ".sc"
        if c in LATIN:
            r = LATIN[c] + ".sc"
            cs, refs, w = [], [(r, (1, 0, 0, 1, 0, 0))], m.g[r]["w"]
            b = m.box(r)
        else:
            capital = m.by.get(ord(c.upper())) and (c in FROM_CAPITAL or slant)
            cs, w = small(m, c, "capital" if capital else "lowercase")
            refs, b = [], m.box(cs=cs)
        mid = (b[0] + b[2]) / 2 + slant * (top + lift - (b[1] + b[3]) / 2)
        m.put(name, w, refs, cs, [("top", mid, top + lift), ("bottom", (b[0] + b[2]) / 2 - slant * (b[1] + b[3]) / 2, 0)])
        made.append(name)
    for c in letters:
        d = unicodedata.normalize("NFD", c)
        if len(d) == 1:
            continue
        n, base = m.by[ord(c)], m.by[ord(d[0])] + ".sc"
        latin = LATIN.get(d[0])
        twin = m.by.get(ord(unicodedata.normalize("NFC", (latin or "") + d[1:]))) if latin and len(unicodedata.normalize("NFC", latin + d[1:])) == 1 else None
        if twin and twin + ".sc" in m.g:
            m.put(n + ".sc", m.g[twin + ".sc"]["w"], [(twin + ".sc", (1, 0, 0, 1, 0, 0))])
        else:
            x = m.g[base]["anchors"][0][1]
            marks = [(r, t) for r, t in m.refs(n) if any(k == "mark" for *_, k in m.g[r]["anchors"])]
            refs = [(base, (1, 0, 0, 1, 0, 0))]
            cs = []
            for r, t in marks:
                a = next((q for q in m.g[r]["anchors"] if q[0] == "top" and q[3] == "mark"), None)
                refs.append((r, (*t[:4], x - a[1], lift + top - a[2]) if a else t))
            if not marks:                   # the Cyrillic breve is drawn in the letter itself
                own = contours(m.g[n]["own"])
                low = min(m.box(m.by[ord(d[0])])[3], 480) - 20
                own = [k for k in own if m.box(cs=[k])[1] > low]
                b = m.box(cs=own)
                shift = x + slant * ((b[1] + b[3]) / 2 + lift - top - lift) - (b[0] + b[2]) / 2
                cs = move(own, lambda px, py: (px + shift, py + lift))
            m.put(n + ".sc", m.g[base]["w"], refs, cs)
        made.append(n + ".sc")
    return made


def main():
    args = sys.argv[1:]
    if not args or {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    for p in [a for a in args if a != "--write"]:
        m = Master(p)
        made = build(m)
        print(f"{m.style}: {len(made)} small capitals" + (": written" if "--write" in args else " (not written; add --write)"))
        print("  " + " ".join(made))
        if "--write" in args:
            m.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
