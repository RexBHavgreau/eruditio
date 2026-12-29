#!/usr/bin/env python3
"""quotation_marks.py - build the curly quotation marks and the comma from one drawing, in every style.

USAGE
    python3 quotation_marks.py [--write] [--master FILE.sfd ...]
    python3 quotation_marks.py -h

    --write             change the masters (default: only list what would be built)
    --master FILE.sfd   a master to work on, once per file (default: the four in sources/masters)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/signs/quotation_marks.py            list the glyphs and widths
    python3 sources/masters/glyphs/signs/quotation_marks.py --write    build them
    then run the draft build, gen_kern.py for each style, and the full build (see gen_kern.py -h)

WHAT IT BUILDS
    comma ,             holds the drawing (DRAWING below)
    quotesinglbase and quoteright  refer to the comma; the second is raised
    quoteleft           refers to the comma, turned upside down
    quotereversed       refers to the comma, mirrored (leaning with the style in the italics)
    the double marks    refer to the comma twice
    semicolon ; and the Greek question mark  the comma under the period
    uni0149 (n with apostrophe)              the right mark and n
    Bold is the drawing made heavier; the italics lean 11 degrees and are 4 percent narrower.
    To redesign them all, change DRAWING and run it again. The SFD is edited as text; only the
    widths and outlines of these glyphs change.

SPACING
    The side bearings in STYLES suit most lowercase letters without kerning. gen_kern.py fits
    every letter beside the quotation marks from the outlines.
"""
import argparse
import re
import sys
from math import hypot, radians, tan
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "smallcaps")]
import cyrillic_smallcaps as sc      # noqa: E402

# the right single mark, in half units (as drawn, on an em of 2048)
DRAWING = [("c", [(230, 1100), (263, 1045.04), (263, 996)]), ("c", [(263, 922.603), (217, 864), (75, 813.421)]),
           ("l", [(98, 755.974)]), ("c", [(306, 796), (386.95, 929.395), (386.95, 1039.06)]),
           ("c", [(386.95, 1193.18), (299.701, 1271.89), (207.643, 1271.89)]),
           ("c", [(62.2471, 1271.89), (82.8571, 1122.13), (114.075, 1117.44)])]
HIGH, LOW = 708, 128        # the tops of the raised and the low marks
APART = 45                  # between the two halves of a double mark
# grow: added all around. (left, right) side bearings: comma; right mark; left mark; low mark
STYLES = {
    "Regular":    dict(grow=0, slant=0, comma=(46, 42), right=(8, 10), left=(37, 27), low=(37, 36)),
    "Bold":       dict(grow=8, slant=0, comma=(28, 44), right=(10, 12), left=(37, 33), low=(37, 35)),
    "Italic":     dict(grow=0, slant=11, comma=(36, 66), right=(-9, 35), left=(37, 40), low=(37, 42)),
    "BoldItalic": dict(grow=8, slant=11, comma=(34, 66), right=(2, 62), left=(37, 49), low=(37, 51)),
}
# the right side bearing of the double right mark, which mostly has a space after it: more in the
# italics, where the mark leans over the space
CLOSE = {0: 38, 11: 82}


def flat(c, n=24):
    cur, out = c[-1][1][-1], []
    for k, a in c:
        p = [cur, *a] if k == "c" else [cur, cur, a[0], a[0]]
        out += [tuple((1 - t) ** 3 * p[0][j] + 3 * (1 - t) ** 2 * t * p[1][j] + 3 * (1 - t) * t * t * p[2][j] + t ** 3 * p[3][j]
                      for j in (0, 1)) for t in (i / n for i in range(1, n + 1))]
        cur = a[-1]
    return out


def box(c):
    p = flat(c)
    return min(x for x, _ in p), min(y for _, y in p), max(x for x, _ in p), max(y for _, y in p)


def clockwise(c):
    p = flat(c)
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) < 0


def reverse(c):
    """the same outline, running the other way"""
    pts = [c[-1][1][-1], *(p for _, a in c for p in a)][::-1]
    out, i = [], 1
    for k, a in c[::-1]:
        out.append((k, pts[i:i + len(a)]))
        i += len(a)
    return out


def heavier(c, d):
    """every point moved outward by d, square to the outline"""
    pts = [p for _, a in c for p in a]
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % len(pts)]
        n = []
        for (x0, y0), (x1, y1) in ((a, p), (p, b)):           # the outline runs clockwise: outward is left
            h = hypot(x1 - x0, y1 - y0)
            n.append((-(y1 - y0) / h, (x1 - x0) / h))
        m = (n[0][0] + n[1][0], n[0][1] + n[1][1])
        h = hypot(*m)
        m = (m[0] / h, m[1] / h)
        s = d / max(.6, m[0] * n[0][0] + m[1] * n[0][1])
        out.append((p[0] + m[0] * s, p[1] + m[1] * s))
    it = iter(out)
    return [(k, [next(it) for _ in a]) for k, a in c]


def drawing(st):
    """the comma, upright, its left edge at 0 and its top at LOW"""
    c = [(k, [(x / 2, y / 2) for x, y in a]) for k, a in DRAWING]
    c = c if clockwise(c) else reverse(c)
    if st["grow"]:
        c = heavier(c, st["grow"])
    if st["slant"]:
        c = [(k, [(.96 * x, y) for x, y in a]) for k, a in c]
    x0, _, _, y1 = box(c)
    return [(k, [(x - x0, y - y1 + LOW) for x, y in a]) for k, a in c]


def step(c):
    """how far apart the halves of a double mark stand, for APART units of white between them"""
    p = [q for q in flat(c)]
    best = 0
    for x, y in p:
        for u, v in p:
            if abs(v - y) < APART:
                best = max(best, x - u + (APART ** 2 - (v - y) ** 2) ** .5)
    return round(best)


def glyphs(m, st):
    """{name: (width, contours, references)}"""
    k = tan(radians(st["slant"]))
    up = drawing(st)
    w, bottom = box(up)[2], box(up)[1]
    s = step(up)
    cl, cr = st["comma"]
    com = [(q, [(x + cl + k * y, y) for x, y in a]) for q, a in up]
    rise = HIGH - LOW
    rl, rr = st["right"]
    ll, lr = st["left"]
    right = [1, 0, 0, 1, rl - cl + k * rise, rise]
    bl, br = st["low"]
    low = [1, 0, 0, 1, bl - cl, 0]
    # upside down: (x, y) -> (-x, -y); the bottom of the drawing comes to HIGH
    ty = HIGH + bottom
    left = [-1, 0, 0, -1, ll + w + cl + k * ty, ty]
    # mirrored left to right; in the italics the lean is put back
    rev = [-1, 0, 2 * k, 1, ll + w + cl + k * rise, rise]
    far = lambda t: t[:4] + [t[4] + s, t[5]]
    one = lambda t: [("comma", t)]
    two = lambda t: [("comma", t), ("comma", far(t))]
    out = {
        "comma": (cl + w + cr, [com], []),
        "quotesinglbase": (bl + w + br, [], one(low)),
        "quotedblbase": (bl + w + s + br, [], two(low)),
        "quoteright": (rl + w + rr, [], one(right)),
        "quotedblright": (rl + w + s + CLOSE[st["slant"]], [], two(right)),
        "quoteleft": (ll + w + lr, [], one(left)),
        "quotedblleft": (ll + w + s + lr, [], two(left)),
        "quotereversed": (ll + w + lr, [], one(rev)),
        "uni201F": (ll + w + s + lr, [], two(rev)),
    }
    # the period stands over the comma's middle
    px = [x - k * y for x, y in flat(sc.contours(m.segs("period"))[0])]
    for n in ("semicolon", "questiongreek", "semicolon.sc"):
        old = dict(m.refs(n))
        if "comma" not in old:
            continue                                    # the italic small capitals' semicolon refers to the semicolon
        cy, py = old["comma"][5], old["period"][5]
        out[n] = (cl + w + cr, [], [("comma", [1, 0, 0, 1, k * cy, cy]),
                                    ("period", [1, 0, 0, 1, cl + w / 2 + 6 - (min(px) + max(px)) / 2 + k * py, py])])
    if "uni0149" in m.g:
        out["uni0149"] = (rl + w + rr + m.g["n"]["w"], [], [("quoteright", [1, 0, 0, 1, 0, 0]), ("n", [1, 0, 0, 1, rl + w + rr, 0])])
    if "semicolon.sc" in m.g and "semicolon.sc" not in out:
        out["semicolon.sc"] = (out["semicolon"][0] + 7, [], [("semicolon", m.refs("semicolon.sc")[0][1])])
    return out


def replace(m, name, width, cs, refs):
    """the glyph's width and foreground; all else in its block stays"""
    b = m.block[name].replace("\r\n", "\n")
    num = lambda v: f"{round(v, 4):g}"
    lines = ["SplineSet", *sc.spline(cs), "EndSplineSet"] if cs else []
    for r, t in refs:
        g = m.g[r]
        lines.append(f"Refer: {g['id']} {g['u']} N {' '.join(num(v) for v in t[:4])} {round(t[4])} {round(t[5])} 2")
    b = re.sub(r"^Width: .*$", f"Width: {round(width)}", b, count=1, flags=re.M)
    b, n = re.subn(r"^Fore\n(?:SplineSet\n.*?^EndSplineSet\n|Refer: [^\n]*\n)+", "Fore\n" + "\n".join(lines) + "\n", b,
                   count=1, flags=re.M | re.S)
    if n != 1:
        sys.exit(f"quotation_marks.py: could not find the outline of {name} in {m.path.name}.")
    b = re.sub(r"^(?:HStem|VStem|DStem2): .*\n", "", b, flags=re.M)        # hints of the old outline
    m.block[name] = b.replace("\n", m.nl)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--master", action="append", metavar="FILE.sfd", help="a master (default: all four)")
    ap.add_argument("--write", action="store_true", help="change the masters")
    a = ap.parse_args()
    for path in a.master or [HERE.parent.parent / f"Eruditio{s}.sfd" for s in STYLES]:
        m = sc.Master(path)
        if m.style not in STYLES:
            sys.exit(f"quotation_marks.py: {path} is not one of the four masters.")
        made = glyphs(m, STYLES[m.style])
        for n, (w, cs, refs) in made.items():
            replace(m, n, w, cs, refs)
        print(m.style, "  ".join(f"{n} {round(v[0])}" for n, v in made.items()))
        if a.write:
            m.save()


if __name__ == "__main__":
    main()
