#!/usr/bin/env python3
"""lamed_height.py - lower the lamed of Regular and Bold, and draw its short alternate.

USAGE
    python3 lamed_height.py [--write] [STYLE ...]
    python3 lamed_height.py -h

    STYLE      Regular, Bold (default: both)
    --write    change the masters (default: only report)

CHEAT SHEET (from the repository root)
    python3 family/source/masters/glyphs/hebrew/lamed_height.py            what would change
    python3 family/source/masters/glyphs/hebrew/lamed_height.py --write    both masters

WHAT IT DOES
    lamed          its neck is shortened by 79 units and its flag moved down whole. Done once: a lamed that is already lower is left alone.
    lamed.short    uni05DC.short, drawn from the lamed for tight lines: a shorter neck and a flag smaller in proportion. Remade each time.
    with dagesh    uniFB3C.short refers to it. Stylistic set 3 (features/hebrew/short-lamed.fea) puts both in.
The Italic's lamed is as low as the short one already. The SFD is edited as text; FontForge never saves it.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "smallcaps")]
import cyrillic_smallcaps as sc      # noqa: E402

MASTERS = HERE.parent.parent
SHOULDER = 560                                                        # the neck begins here
DROP = 79
#              old height, bottom of the flag before it is lowered, the neck's middle
FORM = {"Regular": (930, 832, 80), "Bold": (940, 838, 80)}
SHORT = {"Regular": 800, "Bold": 815}                                 # the short lamed's height
FLAG = .84                                                            # its flag, against the lamed's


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
    b = m.block[name]
    i = b.index("SplineSet" + m.nl, b.index("Fore")) + len("SplineSet" + m.nl)
    m.read(b[:i] + m.nl.join(sc.spline(cs)) + m.nl + b[b.index("EndSplineSet", i):])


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
        old, flag, mid = FORM[s]
        lamed, dagesh = m.by[0x5DC], m.by[0xFB3C]
        was = m.box(lamed)[3]
        if was > old:
            swap(m, lamed, lower(sc.contours(m.g[lamed]["own"]), flag))
        cs = shorten(sc.contours(m.g[lamed]["own"]), flag - DROP, mid, SHORT[s])
        for name, base in ((lamed + ".short", lamed), (dagesh + ".short", dagesh)):
            g = m.g[base]
            at = [(k, x, y) for k, x, y, _ in g["anchors"]]
            refs = [(name.replace(dagesh, lamed) if r == lamed else r, t) for r, t in m.refs(base)]
            m.put(name, g["w"], refs, cs if base == lamed else (), at)
            m.block[name] = m.block[name].replace("Flags: W", f"GlyphClass: 2{m.nl}Flags: W")
        print(f"{s}: lamed {was:.0f} -> {m.box(lamed)[3]:.0f}, short lamed {m.box(lamed + '.short')[3]:.0f}")
        if a.write:
            m.save()


if __name__ == "__main__":
    main()
