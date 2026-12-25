#!/usr/bin/env python3
"""single_story_g.py - the single-story g of the Italic and the Bold Italic, and the two-story g as an alternate.

USAGE
    python3 single_story_g.py [--write]
    python3 single_story_g.py -h

    --write    change family/source/masters/EruditioItalic.sfd (default: only report)

CHEAT SHEET (from the repository root)
    python3 family/source/masters/glyphs/italic/single_story_g.py            what would change
    python3 family/source/masters/glyphs/italic/single_story_g.py --write    draw it in the Italic
    python3 family/source/masters/glyphs/bold/bold_italic.py --write         the Bold Italic takes its g from here
    then build both and make their kerning again: see gen_kern.py -h and bold_italic.py -h

WHAT IT DOES
    g          the bowl and stem of the italic q, with the tail of Regular's single-story g (U+0261),
               narrowed to q's width and slanted. The Bold Italic's is made in the same way from
               its own q and Bold's U+0261; its outline stands here too. The two-story g had been
               standing in for U+0261, U+1D4D and others that refer to g; they follow the new one.
    g.ss02     the two-story g, as it was, and gbreve.ss02 and so on for the accented letters.
               Stylistic set 2 (features/latin/two-story-g.fea) turns them on.
    uni01E5    the bar goes through the stem below the line.
    uni24D6    the g in a circle is centred again.
Running it again changes nothing more. The SFD is edited as text; FontForge never saves it.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "smallcaps")]
import cyrillic_smallcaps as sc      # noqa: E402  (reads and writes masters)
import match_regular as mr           # noqa: E402

MASTERS = HERE.parent.parent
ACCENTED = ["gbreve", "gcircumflex", "gcommaaccent", "gdotaccent", "gmacron", "uni01E7", "uni01F5"]

# style: width, anchors, contours; a contour is its first point and then its segments
G = {
    "Italic": (438, [("bottom", 135, -227), ("top", 325, 430)], [
        [(430, 422),
         ("l", (357.8, 30)), ("c", (331.7, -110), (212.5, -227), (106, -227)), ("c", (48.8, -227), (5.8, -210), (10, -190)),
         ("c", (18.5, -150), (36, -130), (62.4, -130)), ("c", (94.1, -130), (98, -190), (148.4, -189)),
         ("c", (212, -188), (264, -104), (282.2, -7)), ("l", (307, 125)),
         ("c", (270, 62), (205, -5), (159, -5)), ("c", (100, -5), (63, 55), (63, 130)),
         ("c", (63, 278), (214, 435), (350, 435)), ("c", (380, 435), (407, 431), (430, 422))],
        [(189, 53),
         ("c", (241, 53), (317, 179), (336, 274)), ("l", (356, 376)), ("c", (348, 385), (332, 389), (307, 389)),
         ("c", (219, 389), (137, 267), (137, 159)), ("c", (137, 88), (154, 53), (189, 53))]]),
    "BoldItalic": (424, [("bottom", 122, -231), ("top", 335, 430)], [
        [(449, 427),
         ("l", (372.9, 30)), ("c", (342, -130), (226.3, -231), (92.3, -231)), ("c", (9.8, -231), (-33.3, -213), (-28.4, -190)),
         ("c", (-19.2, -147), (5.1, -126), (48.8, -126)), ("c", (101.6, -126), (96.5, -184), (137.1, -184)),
         ("c", (191.2, -184), (232.1, -95), (249.5, -7)), ("l", (264, 66)),
         ("c", (247, 31), (200, -8), (161, -8)), ("c", (86, -8), (42, 50), (42, 134)),
         ("c", (42, 293), (190, 449), (354, 449)), ("c", (391, 449), (422, 442), (449, 427))],
        [(193, 69),
         ("c", (239, 69), (287, 191), (299, 246)), ("l", (326, 377)), ("c", (323, 382), (313, 385), (296, 385)),
         ("c", (223, 385), (165, 216), (165, 128)), ("c", (165, 89), (174, 69), (193, 69))]]),
}


def drawing(style):
    """(contours, width, anchors), the contours running the way the masters' do"""
    width, anchors, cs = G[style]
    return [mr.reverse([(k, list(p)) for k, *p in c[1:]]) for c in cs], width, anchors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("--write", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    a = ap.parse_args()
    M, R = sc.Master(MASTERS / "EruditioItalic.sfd"), sc.Master(MASTERS / "EruditioRegular.sfd")
    u = lambda n: M.g[n]["u"]                                         # noqa: E731
    first = "g.ss02" not in M.g
    if first:                                                         # keep the two-story g before drawing over it
        three = lambda n: [x[:3] for x in M.g[n]["anchors"]]          # noqa: E731
        M.put("g.ss02", M.g["g"]["w"], (), sc.contours(M.g["g"]["own"]), three("g"))
        for n in ACCENTED:
            M.put(n + ".ss02", M.g[n]["w"], [("g.ss02" if r == "g" else r, t) for r, t in M.refs(n)], (), three(n))
    old = {x[0]: x for x in M.g["g"]["anchors"]}
    cs, width, anchors = drawing("Italic")
    M.put("g", width, (), cs, anchors, u("g"))
    dx = {k: x - old[k][1] for k, x, _ in anchors}
    dy = {k: y - old[k][2] for k, _, y in anchors}
    for n in ACCENTED + ["uni0261", "uni01E5"]:
        side = lambda k: "bottom" if k == "bottom" else "top"         # noqa: E731
        at = [(k, x + dx[side(k)], y + dy[side(k)]) for k, x, y, _ in M.g[n]["anchors"]]
        refs = [(r, [*t[:4], t[4] + (dx["top"] if r != "g" else 0), t[5]]) for r, t in M.refs(n)]
        own = sc.contours(M.g[n]["own"])
        if n == "uni01E5" and first:
            own = sc.move(own, lambda x, y: (295 + (x - 252) * .6 + .2126 * (y - 215), y - 262))
        M.put(n, width, refs, own, at, u(n))
    mr.circled(R, M, lambda c, n, *q: M.put(n, *q, (), c) if c == 0x24D6 else None)
    M.put("uni1D4D", round(width * .61), M.refs("uni1D4D"), (), (), 0x1D4D)
    print("drew g; " + ("kept the two-story g as g.ss02, with %d accented letters" % len(ACCENTED) if first else "g.ss02 was there already"))
    if a.write:
        M.save()
        print("wrote EruditioItalic.sfd")
    else:
        print("(nothing written; add --write)")


if __name__ == "__main__":
    main()
