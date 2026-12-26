#!/usr/bin/env python3
"""more_smallcaps.py - small capitals for every letter that has none of its own.

USAGE
    python3 more_smallcaps.py [--write]
    python3 more_smallcaps.py -h

    --write    change the four masters and the two feature files
               (without it, only say what would be made)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/smallcaps/more_smallcaps.py            list the letters
    python3 sources/masters/glyphs/smallcaps/more_smallcaps.py --write    make them
    then rebuild, and regenerate the kerning (sources/features/common/gen_kern.py -h)

WHAT EACH LETTER GETS
    accented Latin     the small capital of its base letter, with the accents, by reference
    Greek              its capital, reduced; no accents or breathings, as in Greek set in capitals,
                       but the dialytika stays and iota subscript becomes a full iota
    ligatures, digraphs (fi, dz)   their letters' small capitals side by side
    a capital in the font (Ɔ, Ɖ)   that capital, reduced, or its parts' small capitals
    phonetic letters without one (ɒ ɜ)   their own shape at small-capital size, so that no sound sign
                                   turns into another; ɢ ʀ and the like share g, r
    µ (micro)          its own shape: a unit must not turn into M

    Letters that sources/features already covers are left alone. Running it again replaces the
    glyphs it made: do so after redrawing a capital, a small capital or an accent. A phonetic
    letter follows its capital as soon as the font has one.

WRITES
    glyphs in sources/masters/Eruditio*.sfd (edited as text; FontForge never saves them)
    sources/features/latin/smallcaps-more.fea, smallcaps-more-italic.fea
"""
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cyrillic_smallcaps as sc      # noqa: E402

SOURCES = HERE.parent.parent.parent
SLANT = {"Regular": 0, "Italic": .2126, "Bold": 0, "BoldItalic": .2126}
# as in cyrillic_smallcaps.py; Bold Italic's measured the same way
sc.CAPITAL["BoldItalic"] = (.701, 93.3, 147.1, 34, 8.9, 3)
sc.HEIGHT["BoldItalic"] = (662, 449, 454)
RAISE = {"Regular": (1.063, -2.2, -.4), "Bold": (1.05, -4, -1), "Italic": (1.03, 0, 0), "BoldItalic": (1.02, 0, 0)}
SAME = dict(zip("ɢɪɴʀʏʙʜʟ", "ginrybhl"))
PARTS = {"ŉ": "ʼn", "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "ǆ": "dž", "ǉ": "lj", "ǌ": "nj", "ǳ": "dz",
         "ɶ": "œ", "ẛ": "ṡ"}
SYMBOL = dict(zip("ϐϑϕϖϰϱϵςϳ", "βθφπκρεσj"))
ID = (1, 0, 0, 1)
nfd, nfc = (lambda c: unicodedata.normalize("NFD", c)), (lambda c: unicodedata.normalize("NFC", c))


# ɤ and its capital, a pair too new for the Unicode data of older Pythons
NEW = {"\u0264": "\ua7cb"}


def kind(c):
    return "Lu" if c in NEW.values() else unicodedata.category(c)


def upper(c):
    return NEW.get(c) or c.upper()


def lower(c):
    return next((a for a, b in NEW.items() if b == c), c.lower())


def covered(style):
    """{letter's glyph: small capital's glyph} for smcp and c2sc, from the other feature files"""
    tail = "-italic" if "Italic" in style else ""
    out = {}
    for p in (f"cyrillic/smallcaps{tail}.fea", f"latin/substitutions{tail}.fea"):
        text = re.sub(r"#.*", "", (SOURCES / "features" / p).read_text(encoding="utf-8"))
        cls = {k: v.split() for k, v in re.findall(r"(@[\w.]+)\s*=\s*\[([^\]]*)\]", text)}
        for body in re.findall(r"feature (?:smcp|c2sc) \{(.*?)\} (?:smcp|c2sc);", text, re.S):
            for a, b in re.findall(r"sub (\S+)\s+by (\S+);", body):
                out.update(zip(cls.get(a, [a]), cls.get(b, [b])))
    return out


def turned(c):
    """the same contour, run the other way"""
    end = [a[-1] for _, a in c]
    return [(k, a[-2::-1] + [end[i - 1]]) for i, (k, a) in reversed(list(enumerate(c)))]


class Maker:
    def __init__(self, m):
        self.m, self.k, self.have = m, SLANT[m.style], covered(m.style)
        self.made, self.how = {}, {}
        self.top = next(y for a, _, y, k in m.g["h.sc"]["anchors"] if a == "top" and k == "basechar")

    # ---- helpers ----
    def glyph(self, c):
        return self.m.by.get(ord(c)) if len(c) == 1 else None

    def upright(self, cs):
        return self.m.box(cs=sc.move(cs, lambda x, y: (x - self.k * y, y)))

    def put(self, name, width, refs=(), cs=(), top=None, bottom=None):
        """top, bottom: where the next accent goes, if not on the letter itself"""
        m = self.m
        cs = [c for c in cs if abs(sc.area(c)) > 60]          # specks left in some capitals
        if cs and not refs and sc.area(max(cs, key=lambda c: abs(sc.area(c)))) > 0:           # outside runs clockwise
            cs = [turned(c) for c in cs]
        m.put(name, width, refs, cs)
        x0, y0, x1, y1 = self.upright(sc.contours(m.segs(name)))
        mid = (x0 + x1) / 2
        top = top or (mid + self.k * self.top, max(self.top, y1 - 28))
        if top[1] < y1 - 50:                                  # clear of the highest accent
            top = (top[0] + self.k * (y1 - 50 - top[1]), y1 - 50)
        low = y0 if y0 < -60 else 0
        bottom = bottom or (mid + self.k * low, low)
        m.put(name, width, refs, cs, [("top", *top), ("bottom", *bottom)])
        return name

    # ---- the kinds of small capital ----
    def side_by_side(self, name, parts):
        x, refs = 0, []
        for p in parts:
            refs.append((p, (*ID, x, 0)))
            x += self.m.g[p]["w"]
        return self.put(name, x, refs)

    def accented(self, name, base, marks):
        m, g = self.m, self.m.g
        at = {a: (x, y) for a, x, y, k in g[base]["anchors"] if k == "basechar"}
        if not self.k:                              # one height over all letters
            at["top"] = (at["top"][0], self.top)
        refs, cs, marks = [(base, (*ID, 0, 0))], [], [ord(x) for x in marks]
        while marks:
            n = m.by[marks[0]]
            if len(marks) > 1 and f"{n}_{m.by[marks[1]]}" in g:            # drawn together
                n, marks = f"{n}_{m.by[marks[1]]}", marks[1:]
            u, marks = marks[0], marks[1:]
            if u in (0x31B, 0x328):                                         # horn, ogonek: as on the lowercase letter
                low = m.by[ord(nfc(base[0] + chr(u)))]
                b, s = m.box(base[0]), m.box(base)
                own = sc.contours(g[low]["own"])
                parts = [t for r, t in m.refs(low) if r == n]
                if u == 0x31B:
                    dx, dy = s[2] - b[2], s[3] - b[3]
                else:
                    dx, dy = (s[0] + s[2] - b[0] - b[2]) / 2, 0
                refs += [(n, (*t[:4], t[4] + dx, t[5] + dy)) for t in parts]
                cs += sc.move(own, lambda x, y: (x + dx, y + dy)) if not parts else []
                if u == 0x328:                              # an accent below goes under the ogonek
                    y = min(m.box(cs=cs)[1] if cs else 0, *(m.box(cs=sc.contours(m.segs(n, r[1])))[1] for r in refs[1:]), 0)
                    at["bottom"] = (at["bottom"][0] + self.k * (y - at["bottom"][1]), y)
                continue
            mark = [(a, x, y, k) for a, x, y, k in g[n]["anchors"]]
            a, x, y = next((a, x, y) for a, x, y, k in mark if k == "mark" and not a.endswith("_mk") and a in at)
            dx, dy = at[a][0] - x, at[a][1] - y
            refs.append((n, (*ID, dx, dy)))
            at.update({b: (p + dx, q + dy) for b, p, q, k in mark if k == "basechar"})
            at.update({b[:-3]: (p + dx, q + dy) for b, p, q, k in mark if k == "basemark"})       # where a second accent goes
        return self.put(name, g[base]["w"], refs, cs, at.get("top"), at.get("bottom"))

    def capital(self, name, cap):
        """the capital reduced; one made from others is made from their small capitals"""
        m, g = self.m, self.m.g
        sx, to, at, more, dx, dy = sc.CAPITAL[m.style]
        high, _, low = sc.HEIGHT[m.style]
        sy = (low - 2 * dy) / high
        fx = lambda x: (x - at) * sx + to        # noqa: E731
        parts = [(self.small(r), r, t) for r, t in m.refs(cap)]
        if not parts or any(p is None for p, *_ in parts):
            cs = sc.grow(sc.move(sc.contours(m.segs(cap)), lambda x, y: (fx(x), y * sy + dy)), dx, dy)
            w = g[cap]["w"] * sx + more
            x0, _, x1, _ = self.upright(cs)
            if not self.k and unicodedata.name(chr(g[cap]["u"]), "LATIN").startswith("LATIN"):       # a bar stays within its letter's width
                left = max(0, 14 - x0)
                cs, w = sc.move(cs, lambda x, y: (x + left, y)), max(w, x1 + 14) + left
            return self.put(name, w, cs=cs)
        if len(parts) == 1 and not g[cap]["own"] and abs(parts[0][2][4]) < 12 and tuple(parts[0][2][:4]) == ID:
            return parts[0][0]
        refs = []
        for p, r, t in parts:
            if tuple(t[:4]) == ID:
                x = 0 if abs(t[4]) < 12 else t[4] * sx
                refs.append((p, (*ID, x, t[5] * sy)))
            else:                                   # turned round: where the letter itself stands
                x0, y0, x1, y1 = self.upright(sc.contours(m.segs(p, (*t[:4], 0, 0))))
                a0, b0, a1, _ = self.upright(sc.contours(m.segs(p)))
                refs.append((p, (*t[:4], (a0 + a1 - x0 - x1) / 2 + self.k * (b0 - y0), b0 - y0)))
        p, r = parts[0][:2]
        a, b = m.box(r), m.box(p)
        f = (b[2] - b[0]) / (a[2] - a[0])
        bar = [c for c in sc.move(sc.contours(g[cap]["own"]), lambda x, y: ((x - a[0]) * f + b[0], y * sy + dy))]
        bar = sc.grow(bar, dy, dy) if bar else []
        w = max(g[p]["w"], self.upright(bar)[2] + 14) if bar and not self.k else g[p]["w"]
        return self.put(name, w, refs, bar)

    def raised(self, name, n):
        sx, dx, dy = RAISE[self.m.style]
        _, low, high = sc.HEIGHT[self.m.style]
        cs = sc.move(sc.contours(self.m.segs(n)), lambda x, y: (x * sx, y * (high - 2 * dy) / low + dy))
        return self.put(name, self.m.g[n]["w"] * sx, cs=sc.grow(cs, dx, dy) if dx else cs)

    # ---- which kind ----
    def small(self, n):
        """the small capital of a glyph, made if need be; None if it is no letter"""
        if n in self.have:
            return self.have[n]
        if n not in self.made:
            u = self.m.g[n]["u"]
            c = chr(u) if u > 0 else ""
            if not c or kind(c) not in ("Ll", "Lu", "Lt"):
                return None
            self.made[n] = self.make(c, n)
        return self.made[n]

    def of(self, c):
        return self.small(self.glyph(c))

    def make(self, c, n):
        low = lower(c) if len(lower(c)) == 1 else c
        if low != c and self.glyph(low):            # a capital shares its lowercase letter's
            return self.of(low)
        name = n + ".sc"
        self.how[name] = c
        if c == "µ":
            return self.raised(name, n)
        if c in SAME:
            return self.of(SAME[c])
        if c in SYMBOL:
            return self.of(SYMBOL[c])
        if c == "ʁ" and not self.k:                 # ʀ upside down; the italics raise their own
            r = self.have["r"]
            _, y0, _, y1 = self.m.box(r)
            return self.put(name, self.m.g[r]["w"], [(r, (1, 0, 0, -1, 0, y0 + y1))])
        if c in PARTS:
            p = [self.glyph(x) if x == "ʼ" else self.of(x) for x in PARTS[c]]
            return p[0] if len(p) == 1 else self.side_by_side(name, p)
        d = nfd(c)
        greek = unicodedata.name(c).startswith("GREEK")
        if greek and len(d) > 1:
            base = self.of(d[0])
            if "\u0345" in d:
                plain = nfc(d[0] + "\u0345")
                return self.of(plain) if plain != c else self.side_by_side(name, [base, self.of("ι")])
            if "\u0308" in d:
                plain = nfc(d[0] + "\u0308")
                return self.of(plain) if plain != c else self.accented(name, base, "\u0308")
            return base
        if len(d) > 1:
            return self.accented(name, self.of(d[0]), d[1:])
        cap = self.glyph(upper(c)) if len(upper(c)) == 1 and upper(c) != c else n if kind(c) == "Lu" else None
        return self.capital(name, cap) if cap else self.raised(name, n)

    def build(self):
        for u in sorted(self.m.by):
            if kind(chr(u)) in ("Ll", "Lu", "Lt"):
                self.small(self.m.by[u])
        for n in ("f_f", "f_f_i", "f_f_l"):         # ﬀ ﬃ ﬄ, which the masters know only by name
            if self.m.g[n]["u"] < 0:
                self.how[n + ".sc"] = n.replace("_", "")
                self.made[n] = self.side_by_side(n + ".sc", [self.of(c) for c in n.split("_")])
        return self.made


HEAD = """# Small capitals beyond Crimson's: accented Latin, Greek, phonetic letters, ligatures.
#
# GENERATED by masters/glyphs/smallcaps/more_smallcaps.py, which also makes the glyphs.
# It is listed before the ligatures in sources/family.json.

include(../common/languagesystems.fea);

"""


def main():
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        return 0
    rules = {}
    for style in SLANT:
        m = sc.Master(SOURCES / "masters" / f"Eruditio{style}.sfd")
        k = Maker(m)
        made = k.build()
        new = sorted(set(made.values()) & set(k.how))
        print(f"{style}: {len(made)} letters get a small capital, {len(new)} of them drawn or built here")
        if style == "Regular":
            print("  " + " ".join(k.how[n] for n in new))
        text = HEAD
        for tag, kinds in (("c2sc", ("Lu", "Lt")), ("smcp", ("Ll",))):
            text += f"feature {tag} {{\n" + "".join(f"\tsub {n} by {made[n]};\n" for n in sorted(made)
                                                      if (kind(chr(m.g[n]["u"])) if m.g[n]["u"] > 0 else "Ll") in kinds) + f"}} {tag};\n\n"
        tail = "-italic" if "Italic" in style else ""
        if rules.setdefault(tail, text) != text:
            a, b = (set(x.split("\n")) for x in (rules[tail], text))
            sys.exit(f"{style} needs other rules than its lighter style: {sorted(a ^ b)[:10]}")
        if "--write" in sys.argv:
            m.save()
    if "--write" in sys.argv:
        for tail, text in rules.items():
            (SOURCES / "features/latin" / f"smallcaps-more{tail}.fea").write_text(text.rstrip() + "\n", encoding="utf-8")
        print("written; now rebuild and regenerate the kerning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
