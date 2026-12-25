"""Compare a thinned font's outlines with the original and flag defects.

    python outline_check.py ORIGINAL.ttf NEW.ttf

Flags: segments that collapsed (shorter than 6 units now, not before),
segments that flipped direction vertically, and self-intersections.
"""
import sys
import pathops
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen


def ons(rec):
    return [p[-1] for op, p in rec.value if p and p[-1] is not None]


def main():
    if len(sys.argv) < 3:
        print(__doc__); return
    o, u = TTFont(sys.argv[1]), TTFont(sys.argv[2])
    go, gu = o.getGlyphSet(), u.getGlyphSet()
    issues = []
    for g in u.getGlyphOrder():
        gl = u["glyf"][g]
        if gl.isComposite() or gl.numberOfContours <= 0 or g not in go:
            continue
        a = RecordingPen(); go[g].draw(a)
        b = RecordingPen(); gu[g].draw(b)
        A, B = ons(a), ons(b)
        if len(A) == len(B):
            for k in range(1, len(A)):
                da = ((A[k][0] - A[k-1][0]) ** 2 + (A[k][1] - A[k-1][1]) ** 2) ** .5
                db = ((B[k][0] - B[k-1][0]) ** 2 + (B[k][1] - B[k-1][1]) ** 2) ** .5
                if db < 6 <= da:
                    issues.append((g, "collapsed", tuple(map(round, B[k-1])), tuple(map(round, B[k]))))
                ya, yb = A[k][1] - A[k-1][1], B[k][1] - B[k-1][1]
                if abs(ya) >= 4 and ya * yb < 0:
                    issues.append((g, "flipped", tuple(map(round, B[k-1])), tuple(map(round, B[k]))))
        q = pathops.Path(); gu[g].draw(q.getPen()); a0 = abs(q.area); q.simplify()
        if a0 and abs(abs(q.area) - a0) / a0 > 0.001:
            issues.append((g, "self-intersection"))
    print(f"{len(issues)} possible defects")
    for i in issues:
        print("  ", i)


if __name__ == "__main__":
    main()
