#!/usr/bin/env python3
"""fit_italic.py - write kern-italic-fitted.fea: Italic pairs that only Regular's kerning had.

USAGE
    python3 fit_italic.py REGULAR.otf ITALIC.otf [--regular-kern FILE.fea] [--out FILE.fea] [--report]
    python3 fit_italic.py -h

    REGULAR.otf   the built Regular: its letters' names and kern-regular.fea say which pairs to look at
    ITALIC.otf    the built Italic: its outlines say how much white each pair has
    --regular-kern FILE  the upright font's generated kerning (default: kern-regular.fea in this folder)
    --out FILE    where to write (default: kern-italic-fitted.fea in this folder)
    --report      print the number of pairs and a sample of each kind

CHEAT SHEET (from the repository root, after building both styles)
    python3 family/source/features/common/fit_italic.py family/build/EruditioRegular.otf family/build/EruditioItalic.otf --report
    the Bold Italic, from the Bold:
        python3 family/source/features/common/fit_italic.py family/build/EruditioBold.otf family/build/EruditioBoldItalic.otf \
            --regular-kern kern-bold.fea --out family/source/features/common/kern-bolditalic-fitted.fea --report
    then write kern-italic.fea from the three Italic sources: see gen_kern.py -h

WHAT IT DOES
    The Italic's own kerning (kern-stored-italic.fea, kern-italic-added.fea) covers mostly Latin
    capitals. This file adds, for the pairs Regular kerns closer and the Italic does not kern:

        the white the Italic pair has beyond an ordinary pair of its kind,
        but no more than 0.72 of Regular's value (the median ratio of the Italic's own
        kerning to Regular's).

    White is the mean distance between the two outlines at each height they share, counted up to
    60 units more than an ordinary pair has. An ordinary pair is H H for capitals, n n for lowercase and small-cap H H for small
    capitals; a capital before a lowercase letter, and a letter beside punctuation, go a little
    closer, as the Italic's own To and Va do. So a pair that already sits close in the Italic (v
    and a period) gets nothing, whatever Regular does. Pairs under 10 units are left out.

    Pairs the Italic's own sources kern are never touched. Accented letters are left to
    gen_kern.py, which gives them their base letter's pairs.
"""
import argparse
import os
import unicodedata
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
RATIO, BEYOND, LEAST = .72, 60, 10
OWN = ["kern-stored-italic.fea", "kern-italic-added.fea"]


class White:
    """the white between two glyphs"""
    def __init__(self, font):
        import numpy as np
        self.np, self.gs, self.seen = np, font.getGlyphSet(), {}
        self.y = np.arange(-240, 900, 10)

    def edges(self, g):
        if g in self.seen:
            return self.seen[g]
        from fontTools.pens.recordingPen import DecomposingRecordingPen
        np, y = self.np, self.y
        pen = DecomposingRecordingPen(self.gs)
        self.gs[g].draw(pen)
        left, right = np.full(len(y), np.inf), np.full(len(y), -np.inf)
        t = np.linspace(0, 1, 40)[:, None]
        at = start = None
        for op, a in pen.value:
            if op == "moveTo":
                at = start = a[0]
                continue
            if op in ("closePath", "endPath"):
                a = (start,)
                if at == start:
                    continue
            p = [np.array(q, float) for q in (at, *a)]
            q = p[0] * (1 - t) + p[1] * t if len(p) == 2 else \
                p[0] * (1 - t) ** 3 + 3 * p[1] * t * (1 - t) ** 2 + 3 * p[2] * t * t * (1 - t) + p[3] * t ** 3
            for (x0, y0), (x1, y1) in zip(q[:-1], q[1:]):
                i = np.where((y >= min(y0, y1) - 5) & (y <= max(y0, y1) + 5))[0]
                left[i] = np.minimum(left[i], min(x0, x1))
                right[i] = np.maximum(right[i], max(x0, x1))
            at = a[-1]
        self.seen[g] = left, right, self.gs[g].width
        return self.seen[g]

    def __call__(self, l, r, far=220):
        np, y = self.np, self.y
        (_, a, w), (b, _, _) = self.edges(l), self.edges(r)
        ya, yb = np.isfinite(a), np.isfinite(b)
        if not ya.any() or not yb.any():
            return 0
        lo, hi = max(y[ya].min(), y[yb].min(), -20), min(y[ya].max(), y[yb].max())
        z = (y >= lo) & (y <= hi)
        if not z.any():
            return far
        return float(np.minimum(np.where(ya, w - a, far) + np.where(yb, b, far), far)[z].mean())


def kinds(font):
    """glyph -> capital, lower, small or mark, for the letters and punctuation without accents"""
    out = {}
    names = set(font.getGlyphOrder())
    for u, g in font.getBestCmap().items():
        c = chr(u)
        cat = unicodedata.category(c)
        if len(unicodedata.normalize("NFD", c)) > 1:
            continue
        if cat[0] == "L" and unicodedata.name(c, "").split(" ")[0] in ("LATIN", "GREEK", "CYRILLIC"):
            out[g] = "capital" if cat == "Lu" else "lower"
            if g + ".sc" in names:
                out[g + ".sc"] = "small"
        elif cat[0] == "P" and u < 0x2100:
            out[g] = "mark"
    return out


def fit(regular, italic, own, white):
    kind = kinds(italic)
    ordinary = {"capital": white("H", "H"), "lower": white("n", "n"), "small": white("h.sc", "h.sc", 300)}
    out = {}
    for (l, r), v in regular.items():
        if v > -LEAST or own.get((l, r)) or l not in kind or r not in kind:
            continue
        a, b = kind[l], kind[r]
        if a == b == "mark":
            continue
        usual = min(ordinary[k] for k in (a, b) if k != "mark")
        room = usual - 14 if a != b else usual
        k = -round(min(-v * RATIO, white(l, r, usual + BEYOND) - room))
        if k <= -LEAST:
            out[l, r] = k
    return out, kind


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("regular", help="the built Regular")
    ap.add_argument("italic", help="the built Italic")
    ap.add_argument("--regular-kern", default="kern-regular.fea", help="the upright font's generated kerning")
    ap.add_argument("--out", default=os.path.join(HERE, "kern-italic-fitted.fea"), help="the .fea file to write")
    ap.add_argument("--report", action="store_true", help="print counts and samples")
    a = ap.parse_args()
    from fontTools.ttLib import TTFont
    import gen_kern
    italic = TTFont(a.italic)
    pairs, kind = fit(gen_kern.source_pairs(a.regular, [a.regular_kern]), italic, gen_kern.source_pairs(a.italic, OWN), White(italic))
    rows = defaultdict(lambda: defaultdict(list))
    for (l, r), v in pairs.items():
        rows[l][v].append(r)
    order = {g: i for i, g in enumerate(italic.getGlyphOrder())}
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Written by fit_italic.py: do not edit (see its -h). Italic pairs for what Regular kerns and the\n"
                "# Italic's own kerning does not, fitted to the Italic's outlines. A source for gen_kern.py.\n\n"
                "lookup italic_fitted_kerning {\n")
        for l in sorted(rows, key=order.get):
            for v in sorted(rows[l]):
                for r in sorted(rows[l][v], key=order.get):
                    f.write(f"    pos {l} {r} {v};\n")
        f.write("} italic_fitted_kerning;\n\nfeature kern {\n    lookup italic_fitted_kerning;\n} kern;\n")
    print("wrote %s: %d pairs" % (os.path.basename(a.out), len(pairs)))
    if a.report:
        by = defaultdict(list)
        for (l, r), v in pairs.items():
            by[kind[l], kind[r]].append((v, l, r))
        for k, v in sorted(by.items()):
            v.sort()
            print("  %-8s %-8s %5d  %s" % (*k, len(v), "  ".join("%s %s %d" % (l, r, n) for n, l, r in v[:: max(1, len(v) // 9)][:9])))


if __name__ == "__main__":
    main()
