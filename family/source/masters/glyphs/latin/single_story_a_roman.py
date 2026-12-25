#!/usr/bin/env python3
"""single_story_a_roman.py - the single-story a (U+0251) of Regular and Bold, and the turned one (U+0252).

USAGE
    python3 single_story_a_roman.py [--write] [STYLE ...]
    python3 single_story_a_roman.py -h

    STYLE      Regular, Bold (default: both)
    --write    change the masters (default: only report)

CHEAT SHEET (from the repository root)
    python3 family/source/masters/glyphs/latin/single_story_a_roman.py                  what would change
    python3 family/source/masters/glyphs/latin/single_story_a_roman.py --write          both masters
    python3 family/source/masters/glyphs/latin/single_story_a_roman.py --write Bold     only Bold

WHAT IT DOES
    U+0251     q's bowl and ear, with the curved foot of the two-story a, which stands below.
    U+0252     a reference to U+0251, turned upside down.
    Run it again after q is redrawn and both follow. The ordinary two-story a is not touched.
The SFD is edited as text; FontForge never saves it.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "italic"), str(HERE.parent / "smallcaps")]
from single_story_g_roman import bi, sc, upright      # noqa: E402
from match_regular import reverse                     # noqa: E402

MASTERS = HERE.parent.parent
AIR = {"Regular": 12, "Bold": 14}                     # to the right of the foot
# from the stem's right side round the foot to where it meets the bowl; x is measured from the stem's right side
FOOT = {
    "Regular": [("l", (0, 93)), ("c", (-1, 66), (8, 46), (31, 46)), ("c", (49, 46), (61, 57), (64, 59)), ("c", (67, 59), (68, 54), (68, 51)),
                ("c", (68, 45), (66, 37), (63, 32)), ("c", (51, 21), (9, -6), (-12, -6)), ("c", (-40, -6), (-64, 10), (-76, 31))],
    "Bold": [("l", (0, 109)), ("c", (-1, 82), (10, 68), (24, 68)), ("c", (38, 68), (48, 76), (52, 78)), ("c", (56, 76), (60, 67), (60, 61)),
             ("c", (60, 54), (58, 51), (56, 46)), ("c", (42, 33), (-6, -6), (-48, -6)), ("c", (-80, -6), (-112, 16), (-124, 38))],
}
MEET = {"Regular": [(-116, 8), (-152, -4)], "Bold": [(-146, 22), (-201, -8)]}      # from there to the bottom of the bowl


def build(q, style):
    """(contours, width): q's contours with the foot in place of its stem"""
    big = max(q, key=lambda c: abs(sc.area(c)))
    sides = upright(big)
    i = sides[max(sides)]
    turned = big[i][1][-1][1] > big[i - 1][1][-1][1]              # the outline runs up the right side: go round the other way
    c = reverse(big) if turned else big
    sides, n = upright(c), len(c)
    left, right = min(sides), max(sides)
    end = [p[-1] for _, p in c]
    low = min((k for k in range(n) if end[k][0] < left - 40), key=lambda k: end[k][1] if end[k][1] > -30 else 999)
    bowl, k = [], low + 1
    while k % n != sides[right]:
        bowl.append(c[k % n])
        k += 1
    at = lambda ps: [(right + x, y) for x, y in ps]               # noqa: E731
    out = bowl + [(t, at(p)) for t, *p in FOOT[style]] + [("c", at(MEET[style]) + [end[low]])]
    reach = max(x for _, p in out for x, _ in p)
    return [(reverse(out) if turned else out) if x is big else x for x in q], round(reach + AIR[style])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("style", nargs="*", help=argparse.SUPPRESS)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    for s in a.style or FOOT:
        if s not in FOOT:
            sys.exit(f"no style {s}: use Regular or Bold (-h for help)")
        m = sc.Master(MASTERS / f"Eruditio{s}.sfd")
        n, t = m.by[0x251], m.by[0x252]
        old, was = m.g[n], m.g[t]["w"]
        cs, w = build(sc.contours(m.segs("q")), s)
        box = bi.ends(cs)
        low, high = round(box[1]), round(box[3])
        marks = {x[0]: x[1:3] for x in m.g["q"]["anchors"]}
        m.put(n, w, (), cs, [("bottom", marks["bottom"][0], low), ("top", *marks["top"])], 0x251)
        m.read(m.block[n].replace(m.nl.join(sc.spline(cs)), m.nl.join(bi.flagged(cs))))
        m.put(t, w, [(n, (-1, 0, 0, -1, w, low + high))], (), [("bottom", w - marks["top"][0], low), ("top", w - marks["bottom"][0], marks["top"][1])], 0x252)
        print(f"{s}: U+0251 width {old['w']} -> {w}, points {len(old['own'])} -> {len(m.g[n]['own'])}; U+0252 width {was} -> {w}, refers to U+0251")
        if a.write:
            m.save()
            print(f"wrote Eruditio{s}.sfd")
    if not a.write:
        print("(nothing written; add --write)")


if __name__ == "__main__":
    main()
