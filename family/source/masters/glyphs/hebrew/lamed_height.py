#!/usr/bin/env python3
"""lamed_height.py - the three heights of the lamed in Regular and Bold.

USAGE
    python3 lamed_height.py [--write] [STYLE ...]
    python3 lamed_height.py -h

    STYLE      Regular, Bold (default: both)
    --write    change the masters (default: only report)

CHEAT SHEET (from the repository root)
    python3 family/source/masters/glyphs/hebrew/lamed_height.py            what would change
    python3 family/source/masters/glyphs/hebrew/lamed_height.py --write    both masters

WHAT IT DOES
    uni05DC.tall     the lamed as first drawn. Never changed here: to redraw the lamed, redraw this one and run the script again.
    uni05DC          the normal lamed, made from the tall one: 79 units lower, the flag whole, the neck redrawn as even curves.
    uni05DC.short    for tight lines, made from the normal one: lower again, the flag smaller in proportion, the neck redrawn.
    uniFB3C...       the lamed with dagesh refers to these in all three heights.
    The shorter the lamed, the further its neck leans to the right (LEAN).
Stylistic set 3 puts in the short lamed and set 4 the tall one (features/hebrew/lamed-heights.fea).
The Italic's lamed is as low as the short one already. The SFD is edited as text; FontForge never saves it.
"""
import argparse
import sys
from math import hypot, radians, tan
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "smallcaps")]
import cyrillic_smallcaps as sc      # noqa: E402

MASTERS = HERE.parent.parent
SHOULDER = 560                                                        # the neck begins here
DROP = 79
#              bottom of the tall lamed's flag, the neck's middle
FORM = {"Regular": (832, 80), "Bold": (838, 80)}
SHORT = {"Regular": 800, "Bold": 815}                                 # the short lamed's height
LEAN = {"normal": 7, "short": 14}                                      # degrees to the right: the shorter the neck, the more it leans
FOOT = {"Regular": 541, "Bold": 573}                                  # the neck leans from here up
FLAG = .84                                                            # its flag, against the lamed's

# each neck's two sides, two curves each: from the flag's tip to the shoulder, and from the shoulder up to the flag
NORMAL_NECK = {
    "Regular": [[(120, 875), [(105, 838), (96, 792), (96, 738)], [(96, 604), (148, 541), (290, 540)]],
                [(99, 470), [(74, 509), (56, 572), (56, 631)], [(56, 678), (63, 718), (73, 754)]]],
    "Bold": [[(120, 895), [(107, 858), (102, 812), (102, 756)], [(102, 630), (152, 576), (290, 575)]],
             [(82, 480), [(62, 514), (50, 578), (50, 646)], [(50, 690), (57, 732), (69, 770)]]],
}
SHORT_NECK = {
    "Regular": [[(114, 790), [(101, 758), (95, 722), (95, 686)], [(95, 588), (152, 541), (290, 540)]],
                [(99, 470), [(74, 509), (57, 560), (57, 606)], [(57, 638), (63, 666), (74, 688)]]],
    "Bold": [[(114, 810), [(103, 778), (100, 742), (100, 706)], [(100, 612), (156, 571), (290, 570)]],
             [(82, 480), [(62, 514), (50, 570), (50, 620)], [(50, 654), (58, 681), (71, 705)]]],
}


def redraw(cs, runs):
    """put each run of curves in place of the outline between the points nearest to its ends"""
    c = max(cs, key=lambda k: abs(sc.area(k)))
    out = c
    for start, *curves in runs:
        near = lambda q: min(range(len(out)), key=lambda i: hypot(out[i][1][-1][0] - q[0], out[i][1][-1][1] - q[1]))        # noqa: E731
        i, j = near(start), near(curves[-1][-1])
        a, b = out[i][1][-1], out[j][1][-1]
        new = [("c", list(v)) for v in curves]
        new[-1][1][-1] = b
        if hypot(a[0] - start[0], a[1] - start[1]) > 3:
            sys.exit(f"no point near {start}: has the lamed been redrawn?")
        rest = []
        k = (j + 1) % len(out)
        while k != (i + 1) % len(out):
            rest.append(out[k])
            k = (k + 1) % len(out)
        out = new + rest
    return [out if k is c else k for k in cs]


def lean(cs, foot, degrees):
    """tip the neck and flag to the right, from the foot of the neck up"""
    k = tan(radians(degrees))
    return sc.move(cs, lambda x, y: (x + k * max(0, y - foot), y))


def lower(cs, flag):
    def f(x, y):
        if y >= flag:
            return x, y - DROP
        if y > SHOULDER:
            return x, SHOULDER + (y - SHOULDER) * (flag - DROP - SHOULDER) / (flag - SHOULDER)
        return x, y
    return sc.move(cs, f)


def shorten(cs, flag, mid, top):
    high = max(y for c in cs for _, a in c for _, y in a)
    low = top - (high - flag) * FLAG

    def f(x, y):
        t = min(1, max(0, (y - SHOULDER) / (flag - SHOULDER)))
        k = 1 - (1 - FLAG) * t * t                                    # the flag narrows, the foot of the neck does not
        y2 = low + (y - flag) * FLAG if y >= flag else SHOULDER + (y - SHOULDER) * (low - SHOULDER) / (flag - SHOULDER) if y > SHOULDER else y
        return (mid + (x - mid) * k if y > SHOULDER and (x < 45 or y >= flag) else x), y2
    return sc.move(cs, f)


def swap(m, name, cs):
    """new outlines for a letter, changing nothing else about it"""
    b = m.block[name]
    i = b.index("SplineSet" + m.nl, b.index("Fore")) + len("SplineSet" + m.nl)
    m.read(b[:i] + m.nl.join(sc.spline(cs)) + m.nl + b[b.index("EndSplineSet", i):])


def alternate(m, base, end, cs):
    """base with another ending to its name: the same width, anchors and dagesh, other outlines"""
    g, name = m.g[base], base + end
    refs = [(r + end if r == m.by[0x5DC] else r, t) for r, t in m.refs(base)]
    m.put(name, g["w"], refs, cs, [(k, x, y) for k, x, y, _ in g["anchors"]])
    m.block[name] = m.block[name].replace("Flags: W", f"GlyphClass: 2{m.nl}Flags: W")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("style", nargs="*", help=argparse.SUPPRESS)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    for s in a.style or FORM:
        if s not in FORM:
            sys.exit(f"no style {s}: use Regular or Bold (-h for help)")
        m = sc.Master(MASTERS / f"Eruditio{s}.sfd")
        flag, mid = FORM[s]
        lamed, dagesh = m.by[0x5DC], m.by[0xFB3C]
        if lamed + ".tall" not in m.g:
            alternate(m, lamed, ".tall", sc.contours(m.g[lamed]["own"]))
            drawn, b = m.block[lamed], m.block[lamed + ".tall"]          # the outline word for word, not rounded
            part = lambda t: (t.index("SplineSet" + m.nl, t.index("Fore")), t.index("EndSplineSet"))        # noqa: E731
            (i, j), (k, n) = part(drawn), part(b)
            m.read(b[:k] + drawn[i:j] + b[n:])
        tall = sc.contours(m.g[lamed + ".tall"]["own"])
        normal = redraw(lower(tall, flag), NORMAL_NECK[s])
        swap(m, lamed, lean(normal, FOOT[s], LEAN["normal"]))
        short = redraw(shorten(normal, flag - DROP, mid, SHORT[s]), SHORT_NECK[s])
        alternate(m, lamed, ".short", lean(short, FOOT[s], LEAN["short"]))
        for end in (".tall", ".short"):
            alternate(m, dagesh, end, ())
        print(f"{s}: " + ", ".join(f"{w} {m.box(lamed + e)[3]:.0f}" for w, e in (("tall", ".tall"), ("normal", ""), ("short", ".short"))))
        if a.write:
            m.save()


if __name__ == "__main__":
    main()
