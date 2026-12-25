#!/usr/bin/env python3
"""Find white spots where a glyph's overlapping parts cancel each other out.

A glyph built from several parts (references plus its own outline) can have
parts that overlap. If two overlapping parts wind in opposite directions, the
overlap is filled by neither under the nonzero rule, and a hole shows. A font
build that merges overlaps hides this, so this check works on the master SFD,
the way FontForge draws it, and compares:

    the union of every part drawn on its own   (what should be inked)
    minus the glyph drawn as a whole           (what is inked)

Any area left over is a hole.

    python3 overlap_holes.py MASTER.sfd [MASTER.sfd ...] [options]

Options:
    --threshold N      smallest hole area to report, in square font units
                       (default 8; a hairline slit is a few units)
    --exceptions FILE  JSON of glyphs allowed to have a clear overlap
                       (default family/source/overlap-exceptions.json)
    --list             print every flagged glyph, including the excepted ones
    --help             show this text

Exceptions file, one entry per glyph, each with a reason:

    {"all":     {"glyphname": "why it is meant to have a clear overlap"},
     "Regular": {"glyphname": "..."},    # only the Regular master
     "Italic":  {}, "Bold": {}}

Exit status is 1 if any glyph not in the exceptions has a hole, else 0.
Needs FontForge (to read the SFD) and skia-pathops.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_EXCEPTIONS = os.path.join(HERE, "..", "..", "family", "source", "overlap-exceptions.json")


# ---- stage 1: runs inside FontForge's Python, dumps contours to JSON ----
def dump(src, dst):
    import fontforge
    f = fontforge.open(src)

    def xf(m, x, y):
        return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])

    def mul(a, b):
        return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
                a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
                a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])

    def own(g, m):
        return [{"pts": [(*xf(m, p.x, p.y), int(p.on_curve)) for p in c],
                 "q": bool(c.is_quadratic)} for c in g.foreground]

    def flat(g, m):
        out = own(g, m)
        for (n, rm, _s) in g.references:
            out += flat(f[n], mul(rm, m))
        return out

    res = {}
    for g in f.glyphs():
        comps = []
        o = own(g, (1, 0, 0, 1, 0, 0))
        if o:
            comps.append(o)
        for (n, rm, _s) in g.references:
            c = flat(f[n], rm)
            if c:
                comps.append(c)
        if len(comps) > 1:
            res[g.glyphname] = {"u": g.unicode, "comps": comps}
    json.dump(res, open(dst, "w"))


# ---- stage 2: analysis with skia-pathops ----
def contour_path(c):
    from pathops import Path, PathPen
    pts = c["pts"]
    p = Path()
    pen = PathPen(p)
    k = next((i for i, t in enumerate(pts) if t[2]), None)
    if k is None:
        return p
    pts = pts[k:] + pts[:k]
    pen.moveTo(pts[0][:2])
    offs = []
    for t in pts[1:] + [pts[0]]:
        if t[2]:
            if c["q"]:
                if offs:
                    pen.qCurveTo(*offs, t[:2])
                else:
                    pen.lineTo(t[:2])
            elif len(offs) == 2:
                pen.curveTo(offs[0], offs[1], t[:2])
            elif len(offs) == 1:
                pen.qCurveTo(offs[0], t[:2])
            else:
                pen.lineTo(t[:2])
            offs = []
        else:
            offs.append(t[:2])
    pen.closePath()
    return p


def merged(contours):
    from pathops import Path, PathPen
    q = Path()
    pen = PathPen(q)
    for c in contours:
        contour_path(c).draw(pen)
    return q


def hole_area(comps):
    from pathops import PathOp, op
    union = None
    for comp in comps:
        q = merged(comp)
        q.simplify(fix_winding=True, keep_starting_points=False)
        union = q if union is None else op(union, q, PathOp.UNION)
    whole = merged([c for comp in comps for c in comp])
    whole.simplify(fix_winding=False)  # nonzero fill, as FontForge draws it
    try:
        holes = op(union, whole, PathOp.DIFFERENCE)
    except Exception:
        return -1
    return abs(sum(c.area for c in holes.contours)) if list(holes.contours) else 0


def check(sfd, threshold):
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "d.json")
        r = subprocess.run(["fontforge", "-lang=py", "-script", os.path.abspath(__file__),
                            "--dump", sfd, out], capture_output=True, text=True)
        if not os.path.exists(out):
            sys.exit("could not read %s with FontForge:\n%s" % (sfd, r.stderr[-400:]))
        d = json.load(open(out))
    bad = []
    for name, g in d.items():
        a = hole_area(g["comps"])
        if a > threshold or a < 0:
            bad.append((name, round(a), g["u"]))
    return sorted(bad, key=lambda t: -t[1])


def main(argv):
    if "--help" in argv or "-h" in argv or not argv:
        print(__doc__)
        return 0
    threshold, exc_path, listall, masters = 8.0, DEFAULT_EXCEPTIONS, False, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--threshold":
            threshold = float(argv[i + 1]); i += 1
        elif a == "--exceptions":
            exc_path = argv[i + 1]; i += 1
        elif a == "--list":
            listall = True
        else:
            masters.append(a)
        i += 1
    exc = json.load(open(exc_path)) if os.path.exists(exc_path) else {}
    failed = 0
    for sfd in masters:
        style = os.path.basename(sfd).replace("Eruditio", "").replace(".sfd", "")
        allowed = {**exc.get("all", {}), **exc.get(style, {})}
        bad = check(sfd, threshold)
        names = {n for n, _, _ in bad}
        unexpected = [b for b in bad if b[0] not in allowed]
        stale = sorted(set(allowed) - names)
        print("%s: %d glyph(s) with a hole, %d allowed, %d unexpected"
              % (style, len(bad), len(bad) - len(unexpected), len(unexpected)))
        for n, area, u in (bad if listall else unexpected):
            tag = "allowed: " + allowed[n] if n in allowed else "UNEXPECTED"
            print("  %-28s U+%04X  hole %5d sq units  %s" % (n, u if u > 0 else 0, area, tag))
        for n in stale:
            print("  note: exception for %r no longer needed (no hole found)" % n)
        failed += len(unexpected)
    if failed:
        print("\nFix the overlap (usually opposite contour directions between the parts),"
              "\nor add the glyph to the exceptions file with a reason if the gap is intended.")
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--dump":
        dump(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main(sys.argv[1:]))
