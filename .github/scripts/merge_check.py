#!/usr/bin/env python3
"""merge_check.py - find white gaps in the finished fonts where the parts of a letter overlap.

USAGE
    python3 merge_check.py STYLE [STYLE ...] [--min N] [--otf]
    python3 merge_check.py -h

    STYLE      Regular, Italic, Bold or BoldItalic; or "all"
    --min N    smallest gap to report, in square font units (default 10), more than a unit wide
    --otf      check fonts/otf as well as fonts/ttf

CHEAT SHEET (from the repository root, after sources/build.sh)
    python3 .github/scripts/merge_check.py all            every style
    python3 .github/scripts/merge_check.py Bold --otf     Bold, both formats

The sources keep a letter and its tail or stroke as separate, overlapping parts, and the build merges
them into one outline.  White slivers come from parts that run in opposite directions, which cancel
where they overlap, and from merges that go wrong where two edges nearly coincide.  This check draws
each part on its own from sources/ufo, lays them over each other, and reports what is black there and
white in the finished font.  overlap_holes.py works on the sources with exact geometry, but can miss a
thin sliver (as in a with ogonek).  Exit status 1 if there is any gap.  Needs fontTools, freetype-py
and numpy.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from fontTools.pens.freetypePen import FreeTypePen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont
from fontTools.ufoLib import UFOReader

ROOT = Path(__file__).resolve().parents[2]
STYLES = ("Regular", "Italic", "Bold", "BoldItalic")
SCALE = 1                                               # pixels to a font unit


class Parts:
    """a glyph's own outline and each letter it refers to, one drawing per part"""
    def __init__(self, glyphset, name):
        self.own, self.others = RecordingPen(), []
        glyphset[name].draw(self)
    def addComponent(self, name, transform, **kw):
        self.others.append((name, transform))
    def __getattr__(self, name):
        return getattr(self.own, name)


def pixels(glyphset, box, *draws):
    """the darkest of several drawings, as an array"""
    x0, y0, x1, y1 = box
    out = None
    for draw in draws:
        pen = FreeTypePen(glyphset)
        draw(pen)
        a = pen.array(width=int((x1 - x0) * SCALE), height=int((y1 - y0) * SCALE),
                      transform=(SCALE, 0, 0, SCALE, -x0 * SCALE, -y0 * SCALE), contain=False)
        out = a if out is None else np.maximum(out, a)
    return out


def bounds(glyphset, name):
    from fontTools.pens.boundsPen import ControlBoundsPen
    pen = ControlBoundsPen(glyphset)
    glyphset[name].draw(pen)
    return pen.bounds


def gaps(style, path, smallest):
    source = UFOReader(ROOT / "sources" / "ufo" / f"Eruditio-{style}.ufo").getGlyphSet()
    font = TTFont(path)
    built = font.getGlyphSet()
    found = []
    for name in font.getGlyphOrder():
        box = bounds(source, name) if name in source else None
        if not box:
            continue
        parts = Parts(source, name)
        draws = [lambda pen, c=c: pen.addComponent(*c) for c in parts.others]
        if parts.own.value:
            draws.append(parts.own.replay)
        box = (int(box[0]) - 4, int(box[1]) - 4, int(box[2]) + 5, int(box[3]) + 5)
        lost = np.clip(pixels(source, box, *draws) - pixels(built, box, built[name].draw), 0, 1)
        # the build rounds points to whole units, which leaves strips one unit wide: count only what is wider
        gone = lost > 0.5
        block = gone[1:, 1:] & gone[1:, :-1] & gone[:-1, 1:] & gone[:-1, :-1]
        area = block.sum() / SCALE ** 2
        if area >= smallest:
            found.append((name, int(area)))
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("style", nargs="+", choices=STYLES + ("all",), metavar="STYLE")
    ap.add_argument("--min", type=float, default=10, metavar="N")
    ap.add_argument("--otf", action="store_true")
    a = ap.parse_args()
    bad = 0
    for style in STYLES if "all" in a.style else a.style:
        for kind in ("ttf", "otf") if a.otf else ("ttf",):
            found = gaps(style, ROOT / "fonts" / kind / f"Eruditio-{style}.{kind}", a.min)
            print(f"{style} {kind}: {len(found)} letter(s) with a gap")
            for name, area in sorted(found, key=lambda f: -f[1]):
                print(f"  {name:28} {area:5} sq units")
            bad += len(found)
    if bad:
        print("\nMake the parts run in the same direction, or redraw the join so that one part ends well inside the other.")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
