#!/usr/bin/env python3
"""Bold Italic letters of upright build, made from Bold instead of from Italic.

The small capitals, the glottal stops and most Cyrillic capitals are slanted roman letters in the italics.
Making Italic's heavier bends their short stems; Bold's are already heavy and straight.
Each letter here is Bold's drawing, narrowed to the width the Bold Italic letter has, and slanted.
The advance width, the attachment points and everything else stay as they are.

usage:  bold_italic_upright.py [--write] [NAME ...]

  NAME      glyph names; without any: all small capitals (*.sc), ʔ ʕ ʖ ʁ, and the Cyrillic
            and Greek capitals that have no Latin twin (except Э Ф Ѳ and the round ones)
  --write   save the result to EruditioBoldItalic.sfd; without it, only list what would change
  -h        this help

cheat sheet
  bold_italic_upright.py                    list the letters and how much Bold is narrowed
  bold_italic_upright.py --write            redraw all of them
  bold_italic_upright.py --write h.sc r.sc  redraw two
Afterwards: glyphs/ipa/ipa_styles.py --write BoldItalic (ʛ uses the small capital G), then build.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "smallcaps"), str(HERE.parent / "ipa")]
import cyrillic_smallcaps as sc      # noqa: E402
import ipa_roman as ro               # noqa: E402
import ipa_styles as st              # noqa: E402

SLANT = st.FORM["BoldItalic"][0]
ALSO = {0x294, 0x295, 0x296, 0x281} | {ord(c) for c in "БГДЖИКЛНПЦЧШЩЪЫЬЮЯЂЉЊЋЏѢΓΞΠΨ"}


def args_named(args):
    return any(not a.startswith("-") for a in args)


def main():
    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        sys.exit(print(__doc__))
    names = [a for a in args if not a.startswith("-")]
    masters = HERE.parents[1]
    bold, it = (sc.Master(masters / f"Eruditio{s}.sfd") for s in ("Bold", "BoldItalic"))
    names = names or [n for n in it.g if n.endswith(".sc") or it.g[n]["u"] in ALSO]
    for n in names[:]:
        if n in it.g and n not in bold.g and n.endswith(".sc") and not args_named(args):
            names.remove(n)                   # Bold has none of its own
        elif n not in it.g or n not in bold.g:
            sys.exit(f"{n}: not in both Bold and Bold Italic")
    for n in names:
        if not it.g[n]["own"] or it.refs(n) or not bold.segs(n):
            continue                          # built from other letters
        old = st.slanted(sc.contours(it.g[n]["own"]), -SLANT)
        new = st.cw(sc.contours(bold.segs(n)))
        (a, _, b, _), (c, _, d, _) = st.bounds(old), st.bounds(new)
        k = (b - a) / (d - c)
        new = sc.move(new, lambda x, y: (a + (x - c) * k + SLANT * y, y))      # noqa: B023
        big = lambda cs: sc.area(max(cs, key=lambda q: abs(sc.area(q)))) > 0      # noqa: E731
        if big(new) != big(old):              # it runs the way the old one did: other letters are joined to it
            new = [ro.clockwise(q, sc.area(q) > 0) for q in new]
        lines = it.nl.join(["SplineSet", *sc.spline(new), "EndSplineSet"])
        it.read(re.sub(r"^SplineSet\r?\n.*?^EndSplineSet", lambda m: lines, it.block[n], count=1, flags=re.M | re.S))
        print(f"{n}: {k:.2f}", end="  ")
    print()
    if "--write" in args:
        it.save()
        print(f"written to {it.path.name}")


if __name__ == "__main__":
    main()
