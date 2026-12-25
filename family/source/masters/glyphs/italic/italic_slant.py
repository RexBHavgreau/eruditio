#!/usr/bin/env python3
"""italic_slant.py - slant the Italic's Hebrew letters, each by its own angle.

CHEAT SHEET
    python3 italic_slant.py -h                 this help
    python3 italic_slant.py --list             each letter's slant now, and the slant in the table
    python3 italic_slant.py --apply            bring every letter to the slant in the table
    python3 italic_slant.py --set א=9 --apply  give one letter another slant (repeat --set for more)

EXAMPLES (from the repository root)
    # final kaf leans too much: 11 degrees down to 8
    python3 family/source/masters/glyphs/italic/italic_slant.py --set ך=8 --apply

    # an upright letter was imported from a glif: slant it like the others
    python3 family/source/masters/glyphs/italic/italic_slant.py --apply

    Then run italic_marks.py --apply and regenerate the mark rules: see "The Italic" in
    family/source/features/hebrew/README.md. To keep a --set angle for good, change SLANT below too.

WHAT IT DOES
    The Latin italic leans 11 degrees. The Hebrew letters' strokes already lean by different amounts
    (resh's leg about 12 degrees, the stem of a final letter none), so each letter is slanted only by
    what it lacks. A letter is sheared about the middle of its height, so it stays where it stood in
    its width; its anchors move with it. The angle is noted in the glyph's comment ("slant 11"), and
    only the difference is applied, so running this twice changes nothing. A glyph with no such note
    counts as upright: a letter redrawn from an already slanted one must keep the note.
"""
import math
import os
import re
import sys

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "EruditioItalic.sfd")
PIVOT = 270
MARK_SLANT = 11                                         # the vowels and accents (italic_marks.py)
SLANT = dict(zip("אבגדהוזחטיךכלםמןנסעףפץצקרשתװױײ",
                 (11, 10, 11, 11, 7, 7, 11, 9, 10, 6, 11, 8, 8, 11, 9, 10, 8, 11, 7, 11, 8, 11, 10, 11, 5, 7, 8, 7, 7, 7)))


def tan(d): return math.tan(math.radians(d))


def now(block):
    m = re.search(r'^Comment: ".*?slant (-?[\d.]+)', block, re.M)
    return float(m[1]) if m else 0.0


def fmt(v, n=1): return ("%.*f" % (n, v)).rstrip("0").rstrip(".").replace("-0", "0") if abs(v) < .05 else ("%.*f" % (n, v)).rstrip("0").rstrip(".")


def shear_outline(b, k, pivot):
    """b with every point of its outline sheared by k (= tan of the angle) about the height pivot"""
    def line(l):
        q = re.match(r"^( ?)((?:-?[\d.]+(?:e-?\d+)? )+)([mlc] .*)$", l)
        if not q: return l
        v = list(map(float, q[2].split()))
        return q[1] + " ".join("%s %s" % (fmt(v[i] + k * (v[i+1] - pivot)), fmt(v[i+1], 3)) for i in range(0, len(v), 2)) + " " + q[3]
    if "SplineSet\n" not in b: return b
    i, j = b.index("SplineSet\n"), b.index("EndSplineSet")
    return b[:i] + "\n".join(map(line, b[i:j].split("\n"))) + b[j:]


def slant(b, want):
    k = tan(want) - tan(now(b))
    b = shear_outline(b, k, PIVOT)
    b = re.sub(r'^(AnchorPoint: "hb_\w+" )(\S+) (\S+)', lambda m: "%s%s %s" % (m[1], fmt(float(m[2]) + k * (float(m[3]) - PIVOT)), m[3]), b, flags=re.M)
    note = "slant %s" % fmt(want)
    if re.search(r'^Comment: ".*slant', b, re.M): return re.sub(r'^(Comment: ".*?)slant -?[\d.]+', r"\1" + note, b, flags=re.M)
    if re.search(r'^Comment: "', b, re.M): return re.sub(r'^(Comment: ".*)"$', r'\1; ' + note + '"', b, count=1, flags=re.M)
    return b.replace("EndChar", 'Comment: "%s"\nEndChar' % note)


def main():
    a = sys.argv[1:]
    if not a or "-h" in a or "--help" in a: print(__doc__); return 0 if a else 2
    want = dict(SLANT)
    while "--set" in a:
        i = a.index("--set"); m = re.match(r"^([\u05D0-\u05EA\u05F0-\u05F2])=(-?[\d.]+)$", a[i+1] if i + 1 < len(a) else "")
        if not m: print("--set takes a letter and an angle, as in --set א=9"); return 2
        want[m[1]] = float(m[2]); del a[i:i+2]
    if set(a) - {"--list", "--apply"}: print("Unknown option:", *(set(a) - {"--list", "--apply"})); print(__doc__); return 2
    t = open(PATH, encoding="utf-8", newline="").read(); n = 0
    for m in reversed(list(re.finditer(r"^StartChar: .*?^EndChar\n", t, re.S | re.M))):
        u = int(re.search(r"^Encoding: -?\d+ (-?\d+)", m[0], re.M)[1])
        c = chr(u) if u > 0 else ""
        if c not in want: continue
        if "--list" in a: print("%s  now %-4s table %s" % (c, fmt(now(m[0])), want[c]))
        if abs(now(m[0]) - want[c]) > .01: t = t[:m.start()] + slant(m[0], want[c]) + t[m.end():]; n += 1
    print("%d letters change" % n)
    if "--apply" in a and n: open(PATH, "w", encoding="utf-8", newline="").write(t); print("wrote", os.path.normpath(PATH))
    return 0


if __name__ == "__main__": sys.exit(main())
