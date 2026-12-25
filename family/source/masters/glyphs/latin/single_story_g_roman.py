#!/usr/bin/env python3
"""single_story_g_roman.py - the phonetic single-story g (U+0261) of Regular and Bold, built on q's bowl.

USAGE
    python3 single_story_g_roman.py [--write] [STYLE ...]
    python3 single_story_g_roman.py -h

    STYLE      Regular, Bold (default: both)
    --write    change the masters (default: only report)

CHEAT SHEET (from the repository root)
    python3 family/source/masters/glyphs/latin/single_story_g_roman.py                  what would change
    python3 family/source/masters/glyphs/latin/single_story_g_roman.py --write          both masters
    python3 family/source/masters/glyphs/latin/single_story_g_roman.py --write Bold     only Bold

WHAT IT DOES
    U+0261 gets q's bowl, ear, width and top anchor, and keeps its own tail, which stands below.
    Run it again after q is redrawn and the g follows. The ordinary two-story g is not touched.
    For the g of the Italic and Bold Italic see ../italic/single_story_g.py.
The SFD is edited as text; FontForge never saves it.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "bold")]
import bold_italic as bi             # noqa: E402  (smooth points, and the module that reads masters)

sc = bi.sc
MASTERS = HERE.parent.parent
JOIN = 30, -7                                    # where the stem's right and left sides turn into the tail
# from the stem's right side round the tail and back to its left side; x is measured from the stem's left side
TAIL = {
    "Regular": [((77, -110), (-26, -227), (-147, -227)), ((-212, -227), (-265, -210), (-265, -190)), ((-265, -150), (-250, -130), (-220, -130)),
                ((-184, -130), (-165, -190), (-108, -189)), ((-36, -188), (0, -104), (0, -7))],
    "Bold": [((130, -130), (27, -231), (-123, -231)), ((-216, -231), (-269, -213), (-269, -190)), ((-269, -147), (-247, -126), (-198, -126)),
             ((-138, -126), (-130, -184), (-84, -184)), ((-23, -184), (0, -95), (0, -7))],
}


def upright(c):
    """the sides of q's stem: {x: index of the segment that draws it}"""
    end = lambda k: c[k][1][-1]                  # noqa: E731
    return {end(k)[0]: k for k in range(len(c)) if c[k][0] == "l" and abs(end(k)[0] - end(k - 1)[0]) < 1 and abs(end(k)[1] - end(k - 1)[1]) > 80}


def build(q, tail):
    """q's contours with the foot replaced by the tail"""
    big = max(q, key=lambda c: abs(sc.area(c)))
    sides = upright(big)
    left, right = min(sides), max(sides)
    i, j, n = sides[right], sides[left], len(big)
    tail = [("c", [(left + x, y) for x, y in p]) for p in tail]
    up = big[i][1][-1][1] > big[i - 1][1][-1][1]                  # does the outline run up the right side?
    k, last = (i + 1, j) if up else (j + 1, i)
    bowl = []
    while k % n != last:
        bowl.append(big[k % n])
        k += 1
    top, foot = (right, JOIN[0]), (left, JOIN[1])
    if up:
        at = [top] + [p[-1] for _, p in tail]
        back = [("c", [tail[a][1][1], tail[a][1][0], at[a]]) for a in range(len(tail) - 1, -1, -1)]
        out = bowl + [("l", [foot])] + back + [("l", [big[i][1][-1]])]
    else:
        out = bowl + [("l", [top])] + tail + [("l", [big[j][1][-1]])]
    return [out if c is big else c for c in q]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("style", nargs="*", help=argparse.SUPPRESS)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    for s in a.style or TAIL:
        if s not in TAIL:
            sys.exit(f"no style {s}: use Regular or Bold (-h for help)")
        m = sc.Master(MASTERS / f"Eruditio{s}.sfd")
        old, n = m.g["uni0261"], "uni0261"
        cs = build(sc.contours(m.segs("q")), TAIL[s])
        top = next(x[:3] for x in m.g["q"]["anchors"] if x[0] == "top")
        bottom = next(x[:3] for x in old["anchors"] if x[0] == "bottom")
        m.put(n, m.g["q"]["w"], (), cs, [bottom, top], 0x261)
        rows = m.nl.join(sc.spline(cs))
        m.read(m.block[n].replace(rows, m.nl.join(bi.flagged(cs))))
        print(f"{s}: width {old['w']} -> {m.g[n]['w']}, points {len(old['own'])} -> {len(m.g[n]['own'])}")
        if a.write:
            m.save()
            print(f"wrote Eruditio{s}.sfd")
    if not a.write:
        print("(nothing written; add --write)")


if __name__ == "__main__":
    main()
