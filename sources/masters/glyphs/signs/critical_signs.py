#!/usr/bin/env python3
"""critical_signs.py - build the text-critical signs and the raised signs for all-capital text, in every style.

USAGE
    python3 critical_signs.py --donor FOLDER [--write]
    python3 critical_signs.py -h

    --donor FOLDER   where GentiumPlus-Regular.ttf, -Italic, -Bold and -BoldItalic are (version 6.200;
                     Debian and Ubuntu: package fonts-sil-gentiumplus)
    --write          change the four masters (default: only list what would be built)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/signs/critical_signs.py --donor donor-fonts/gentium            list them
    python3 sources/masters/glyphs/signs/critical_signs.py --donor donor-fonts/gentium --write    build them

WHAT IT BUILDS
    From Gentium Plus   the New Testament editorial signs U+2E00-2E0D, the half brackets U+2E22-2E25 and
                        the sigla U+1D50A 1D510 1D513 1D516 (G M P S in black letter), scaled to
                        Eruditio's capitals. The sigla stand upright and keep one weight, as in BHS.
    From Eruditio       double brackets U+27E6 27E7: two of its own brackets, overlapping (they follow them).
    Drawn               angle brackets U+27E8 27E9, ceilings and floors U+2308-230B, as high as its brackets.
    Raised (.case)      dashes, quotation marks « ‹ › », ¿ ¡ @ and dots, centered on the capitals:
                        the case feature (All Caps in page layout programs) uses them.
    Running it again replaces the same glyphs. The SFD is edited as text; FontForge never saves it.
"""
import argparse
import sys
from math import hypot
from pathlib import Path

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "smallcaps")]
import cyrillic_smallcaps as sc      # noqa: E402

SCALE = 662 / 1260                   # Eruditio's capitals on Gentium's
RAISED = [*range(0x2E00, 0x2E0E)]
HALF = [*range(0x2E22, 0x2E26)]
SIGLA = [0x1D50A, 0x1D510, 0x1D513, 0x1D516]
CASE = [*map(ord, "-\u00ad\u2011\u2012\u2013\u2014\u2015\u2e3a\u2e3b\u00ab\u00bb\u2039\u203a\u00bf\u00a1@\u2022\u00b7")]
STYLES = {"Regular": (55, 0), "Italic": (55, .194), "Bold": (75, 0), "BoldItalic": (75, .194)}     # stroke, slant
TOP, BOTTOM = 749, -114              # of the brackets


class Cubic(BasePen):
    """a glyph's outline as [(kind, points)], quadratic curves turned into cubic ones"""
    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.segs = []

    def _moveTo(self, p):
        self.segs.append(("m", [p]))

    def _lineTo(self, p):
        self.segs.append(("l", [p]))

    def _curveToOne(self, a, b, c):
        self.segs.append(("c", [a, b, c]))


def donor(font, u):
    glyphs = font.getGlyphSet()
    name = font.getBestCmap()[u]
    pen = Cubic(glyphs)
    glyphs[name].draw(pen)
    return sc.contours(pen.segs), glyphs[name].width


def polygon(points, slant):
    c = [("l", [(x + slant * y, y)]) for x, y in points]
    return c if sc.area(c) < 0 else c[::-1]


def angle(stroke, left):
    """one angle bracket: a stroke that bends once, cut level at its ends"""
    depth, mid = 170, (TOP + BOTTOM) / 2
    run = stroke * hypot(depth, TOP - mid) / (TOP - mid)              # the stroke's width, measured level
    pts = [(depth, TOP), (0, mid), (depth, BOTTOM), (depth + run, BOTTOM), (run, mid), (depth + run, TOP)]
    if not left:
        pts = [(depth + run - x, y) for x, y in pts]
    return pts, depth + run


def corner(stroke, u):
    """ceiling or floor: a stem as high as the brackets with one arm"""
    arm, thin = 190, stroke * .8
    pts = [(0, BOTTOM), (0, TOP), (arm, TOP), (arm, TOP - thin), (stroke, TOP - thin), (stroke, BOTTOM)]
    if u in (0x230A, 0x230B):
        pts = [(x, TOP + BOTTOM - y) for x, y in pts]
    if u in (0x2309, 0x230B):
        pts = [(arm - x, y) for x, y in pts]
    return pts, arm


def build(m, font):
    stroke, slant = STYLES[m.style]
    name = lambda u: m.by.get(u) or ("uni%04X" % u if u < 0x10000 else "u%X" % u)
    made = []

    def put(u, width, **k):
        made.append(name(u))
        m.put(name(u), width, u=u, **k)

    for u in RAISED + HALF + SIGLA:
        cs, w = donor(font, u)
        kx, ky, dy = SCALE, SCALE, 0
        if u in HALF:
            ky = (TOP - BOTTOM) / (1600 + 335)
            kx, dy = ky, TOP - 1600 * ky
            if slant:                                                 # Gentium's italic half brackets stand upright
                cs = sc.move(cs, lambda x, y: (x + slant * (y - 400), y))
        air = 28 if slant and u in RAISED else 0                      # Gentium's italic signs touch the next letter
        put(u, w * kx + air, cs=sc.move(cs, lambda x, y: (x * kx - air / 2, y * ky + dy)))
    x0, _, x1, _ = m.box(m.by[0x5B])
    step = round(stroke * (2.4 if stroke > 60 else 1.9))
    for u, b in ((0x27E6, 0x5B), (0x27E7, 0x5D)):
        b = m.by[b]
        put(u, m.g[b]["w"] + step, refs=[(b, (1, 0, 0, 1, d, 0)) for d in (0, step)])
    for u in (0x27E8, 0x27E9, 0x2308, 0x2309, 0x230A, 0x230B):
        pts, w = angle(stroke * .9, u == 0x27E8) if u > 0x27E0 else corner(stroke, u)
        inner = 45 if u > 0x27E0 else 70                              # the side bearings: toward the text, away from it
        left = 60 if u in (0x27E8, 0x2308, 0x230A) else inner
        put(u, w + 60 + inner, cs=[polygon([(x + left - slant * 300, y) for x, y in pts], slant)])
    cap = m.box("H")[3]
    for u in CASE:
        g = m.by.get(u)
        if not g:
            continue
        _, y0, _, y1 = m.box(g)
        dy = round((cap - y0 - y1) / 2)
        made.append(g + ".case")
        m.put(g + ".case", m.g[g]["w"], refs=[(g, (1, 0, 0, 1, round(slant * dy), dy))])
    return made


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--donor", required=True, metavar="FOLDER", help="the folder with the four Gentium Plus fonts")
    ap.add_argument("--write", action="store_true", help="change the masters")
    a = ap.parse_args()
    for style in STYLES:
        path = Path(a.donor) / f"GentiumPlus-{style}.ttf"
        if not path.exists():
            sys.exit(f"critical_signs.py: {path} is missing (see -h).")
        m = sc.Master(HERE.parent.parent / f"Eruditio{style}.sfd")
        made = build(m, TTFont(path))
        print(style, len(made), "glyphs:", " ".join(made))
        if a.write:
            m.save()


if __name__ == "__main__":
    main()
