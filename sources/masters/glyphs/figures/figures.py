#!/usr/bin/env python3
r"""figures.py - space Eruditio's figures and make the tabular oldstyle set.

USAGE
    python3 figures.py FONT.otf SFD [--width N] [--apply]
    python3 figures.py -h

    FONT.otf   the built font of the same weight (outlines and widths are measured there)
    SFD        that weight's master, e.g. sources/masters/EruditioRegular.sfd
    --width N  the tabular width (default: the width most tabular figures already have)
    --apply    write the master (default: only print what would change)

CHEAT SHEET (from the repository root)
    see what would change in the Regular:
        python3 sources/masters/glyphs/figures/figures.py fonts/draft/Eruditio-Regular.otf \
            sources/masters/EruditioRegular.sfd
    apply it, to the Regular, the Bold and the Italic:
        python3 sources/masters/glyphs/figures/figures.py fonts/draft/Eruditio-Regular.otf \
            sources/masters/EruditioRegular.sfd --apply
        python3 sources/masters/glyphs/figures/figures.py fonts/draft/Eruditio-Bold.otf \
            sources/masters/EruditioBold.sfd --apply
        python3 sources/masters/glyphs/figures/figures.py fonts/draft/Eruditio-Italic.otf \
            sources/masters/EruditioItalic.sfd --apply
    then rebuild, and regenerate the kerning (sources/features/common/gen_kern.py -h).

THE FOUR FIGURE SETS               glyphs              feature that selects them
    proportional lining (default)  zero ... nine       lnum, pnum
    tabular lining                 zero.tab ...        tnum
    proportional oldstyle          zero.osf ...        onum
    tabular oldstyle               zero.tosf ...       onum + tnum
    (The zero feature's zeros, zero.zero and zero.tab.zero, are spaced like the zeros they come from.)

WHAT IT DOES
    Tabular figures (the .tab set, zero.tab.zero and the .tosf set) are centred in one width.
    Proportional figures (the default set, .osf) get the sidebearings the font's own letters would give
    a side of that shape: for each weight, the sidebearings of the capitals (for the default set, over
    the cap height) or of the lowercase (for .osf, over the x-height) are fitted against how
    far each side is hollowed out, and that fit is applied to each figure's sides. A round or
    open side thus gets less room than a flat one, as O does beside H.
    The .tosf glyphs are made where a weight has none: each refers to its .osf glyph, moved
    to the centre of the width. (The Italic has its own, drawn as glyphs of their own.)
    In an italic (the font's italic angle is not 0), every measurement is taken with the
    slant taken out, so a figure is centred, and its sides judged, along the slant.
    Glyphs built from figures (the parenthesised numbers, Bold's oldstyle figures that refer
    to the lining ones, zero.zero) are kept where they were, or move with the figure where
    they are figures themselves.
    Only Width, outline coordinates and Refer offsets change; the SFD is edited as text, CRLF
    kept (CRLF or plain, as the master has them), never saved by FontForge. Running it again on its own output changes nothing.
"""
import argparse
import math
import os
import re
import sys
from collections import Counter

import numpy as np
from fontTools.ttLib import TTFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "features", "common"))
import gen_kern  # noqa: E402  (its row profiles of glyph outlines)

DIGITS = "zero one two three four five six seven eight nine".split()
CAPS = "BCDEFGHIKLMNOPRSUZ"
LOWER = "bcdehilmnopqu"
CAP_BAND, X_BAND = (0, 660), (0, 429)
DEPTH = 120          # how far into a side its hollowness is counted


# -- measuring -------------------------------------------------------------------------
def side_shape(outl, g, band):
    """(left hollowness, right hollowness, lsb, rsb, ink width) over the band."""
    L, R = outl.profile(g)
    rows = np.arange(gen_kern.NROW) * gen_kern.STEP + gen_kern.Y0
    m = (rows >= band[0]) & (rows <= band[1])
    l, r = L[m], R[m]
    if not np.isfinite(l).any():
        return None
    lmin, rmax = l[np.isfinite(l)].min(), r[np.isfinite(r)].max()
    il = np.minimum(np.where(np.isfinite(l), l - lmin, DEPTH), DEPTH).mean()
    ir = np.minimum(np.where(np.isfinite(r), rmax - r, DEPTH), DEPTH).mean()
    allL, allR = bounds(outl, g)
    return il, ir, allL, outl.width(g) - allR, allR - allL


def bounds(outl, g):
    from fontTools.pens.boundsPen import BoundsPen
    pen = BoundsPen(outl.gs); outl.gs[g].draw(pen)
    return pen.bounds[0], pen.bounds[2]


def fit(outl, letters, cmap, band, italic=False):
    """sidebearing = a + b x hollowness, fitted on the given letters; returns (a, b).
    In an italic the letters sit off-centre once the slant is taken out, so each side gets
    its own a in the fit, and the figures take the mean of the two: like the italic's own
    tabular figures, they sit centred along the slant."""
    rows, ys = [], []
    for c in letters:
        il, ir, lsb, rsb, _ = side_shape(outl, cmap[ord(c)], band)
        rows += [(1, 0, il), (0, 1, ir)] if italic else [(1, il), (1, ir)]; ys += [lsb, rsb]
    sol, *_ = np.linalg.lstsq(np.array(rows, float), np.array(ys, float), rcond=None)
    return ((sol[0] + sol[1]) / 2, sol[2]) if italic else (sol[0], sol[1])


class _Upright:
    """a glyph set drawn with the italic slant taken out (x + y*tan(italicAngle))."""
    def __init__(self, gs, t):
        self.gs, self.t = gs, t

    def __getitem__(self, g):
        from fontTools.pens.transformPen import TransformPen
        glyph, t = self.gs[g], self.t

        class G:
            width = glyph.width

            def draw(self, pen):
                glyph.draw(TransformPen(pen, (1, 0, t, 1, 0, 0)))
        return G()


def plan(font_path, width=None, room=0):
    """{glyph: (new lsb, new width, ink lsb now)}, the tabular width, and the two fits.
    In an italic, everything is measured with the slant taken out, so sides and centring
    are judged as they look along the slant."""
    font = TTFont(font_path); outl = gen_kern.Outlines(font); cmap = font.getBestCmap()
    angle = font["post"].italicAngle
    if angle:
        outl.gs = _Upright(outl.gs, math.tan(math.radians(angle))); outl.cache = {}
    names = set(font.getGlyphOrder())
    if width is None:
        width = Counter(outl.width(d + ".tab") for d in DIGITS).most_common(1)[0][0]
    caps = fit(outl, CAPS, cmap, CAP_BAND, bool(angle)); lower = fit(outl, LOWER, cmap, X_BAND, bool(angle))
    out = {}
    for d in DIGITS:
        for g, kind in ((d + ".tab", "tab"), (d, "caps"), (d + ".osf", "lower"), (d + ".tosf", "tabosf")):
            src = d + ".osf" if kind == "tabosf" and g not in names else g
            if src not in names:
                continue
            band = CAP_BAND if kind in ("tab", "caps") else X_BAND
            il, ir, lsb, rsb, ink = side_shape(outl, src, band)
            if kind in ("tab", "tabosf"):
                nl = round((width - ink) / 2); nw = width
            else:
                a_, b = caps if kind == "caps" else (lower[0] + room, lower[1])
                nl = round(a_ + b * il); nr = round(a_ + b * ir); nw = round(ink + nl + nr)
            out[g] = (nl, nw, None if src != g else lsb)
    if "zero.tab.zero" in names:
        il, ir, lsb, rsb, ink = side_shape(outl, "zero.tab.zero", CAP_BAND)
        out["zero.tab.zero"] = (round((width - ink) / 2), width, lsb)
    if "zero.zero" in names:
        out["zero.zero"] = out["zero"]
    return out, width, caps, lower, outl


# -- the SFD ---------------------------------------------------------------------------
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def fmt(v):
    v = round(v, 3)
    return str(int(v)) if v == int(v) else ("%.3f" % v).rstrip("0").rstrip(".")


def blocks(t):
    """{name: (start, end)} of each StartChar ... EndChar block."""
    out = {}
    for m in re.finditer(r"StartChar: (\S+)\r\n", t):
        out[m.group(1)] = (m.start(), t.index("EndChar\r\n", m.start()) + len("EndChar\r\n"))
    return out


def gid_of(block):
    return int(re.search(r"Encoding: -?\d+ -?\d+ (\d+)", block).group(1))


def shift_block(block, own, refshift, width=None):
    """move the block's own outlines by own; each Refer to gid g by refshift(g)."""
    lines = block.split("\r\n"); out = []; in_spl = False
    for line in lines:
        if line == "SplineSet":
            in_spl = True
        elif line == "EndSplineSet":
            in_spl = False
        elif in_spl and own:
            m = re.match(r"^(\s*)([-\d. ]+?)\s+([mlc])(.*)$", line)
            if m:
                nums = [float(v) for v in m.group(2).split()]
                nums = [v + own if i % 2 == 0 else v for i, v in enumerate(nums)]
                line = m.group(1) + " ".join(fmt(v) for v in nums) + " " + m.group(3) + m.group(4)
        elif line.startswith("Refer: "):
            p = line.split(" ")
            # Refer: gid unicode N a b c d e f 2
            d = refshift(int(p[1]))
            if d:
                p[8] = fmt(float(p[8]) + d); line = " ".join(p)
        elif line.startswith("Width: ") and width is not None:
            line = "Width: %d" % width
        out.append(line)
    return "\r\n".join(out)


def apply(sfd, pl):
    t = open(sfd, encoding="utf-8", newline="").read()
    lf = "\r\n" not in t          # the Italic master has plain newlines; work in CRLF, write back as found
    if lf:
        t = t.replace("\n", "\r\n")
    bl = blocks(t)
    gid = {n: gid_of(t[a:b]) for n, (a, b) in bl.items()}
    name_of = {v: k for k, v in gid.items()}
    shift = {g: nl - old for g, (nl, nw, old) in pl.items() if old is not None and g in bl}
    width = {g: nw for g, (nl, nw, old) in pl.items() if g in bl}
    def refshift_for(owner):
        return lambda r: shift.get(owner, 0) - shift.get(name_of.get(r), 0)
    pieces, last = [], 0
    for n, (a, b) in sorted(bl.items(), key=lambda kv: kv[1][0]):
        blk = t[a:b]
        refs = [int(x) for x in re.findall(r"\r\nRefer: (\d+) ", blk)]
        moved = n in shift or n in width or any(name_of.get(r) in shift for r in refs)
        if moved:
            blk = shift_block(blk, shift.get(n, 0), refshift_for(n), width.get(n))
        pieces.append(t[last:a]); pieces.append(blk); last = b
    pieces.append(t[last:]); t = "".join(pieces)
    # the tabular oldstyle figures, new glyphs referring to the .osf ones
    m = re.search(r"BeginChars: (\d+) (\d+)", t); nenc, nglyph = int(m.group(1)), int(m.group(2))
    new = []
    for d in DIGITS:
        g = d + ".tosf"
        if g in bl or g not in pl:
            continue
        osf = d + ".osf"; nl, nw, _ = pl[g]; osf_nl = pl[osf][0]
        new.append("StartChar: %s\r\nEncoding: %d -1 %d\r\nGlifName: %s\r\nWidth: %d\r\nFlags: W\r\n"
                   "LayerCount: 2\r\nFore\r\nRefer: %d -1 N 1 0 0 1 %s 0 2\r\nEndChar\r\n"
                   % (g, nenc, nglyph, g, nw, gid[osf], fmt(nl - osf_nl)))
        nenc += 1; nglyph += 1
    if new:
        t = t.replace(m.group(0), "BeginChars: %d %d" % (nenc, nglyph), 1)
        k = t.index("EndChars\r\n")
        t = t[:k] + "\r\n" + "\r\n".join(new) + t[k:]
    if lf:
        t = t.replace("\r\n", "\n")
    open(sfd, "w", encoding="utf-8", newline="").write(t)
    return len(shift), len(new)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("font", help="the built font of the same weight")
    ap.add_argument("sfd", help="that weight's master")
    ap.add_argument("--width", type=int, help="tabular width (default: the commonest tabular-figure width)")
    ap.add_argument("--oldstyle-room", type=int, default=0, help="units more on each side of the proportional oldstyle figures (Bold Italic: 12)")
    ap.add_argument("--apply", action="store_true", help="write the master (default: only report)")
    a = ap.parse_args()
    pl, width, caps, lower, outl = plan(a.font, a.width, a.oldstyle_room)
    print("tabular width %d; proportional lining: sb = %.1f %+.2f x hollowness (capitals); "
          "oldstyle: sb = %.1f %+.2f x hollowness (lowercase)" % ((width,) + tuple(caps) + tuple(lower)))
    font = TTFont(a.font); hm = font["hmtx"]; names = set(font.getGlyphOrder())
    for suf in ("", ".tab", ".osf", ".tosf"):
        row = []
        for d in DIGITS:
            g = d + suf
            if g not in pl:
                continue
            nl, nw, _ = pl[g]
            if g in names:
                lsb, xmax = bounds(outl, g); rsb = hm[g][0] - xmax
                row.append("%s %d|%d|%d -> %d|%d|%d" % (d[:3], round(lsb), hm[g][0], round(rsb), nl, nw, nw - nl - round(xmax - lsb)))
            else:
                row.append("%s new %d|%d" % (d[:3], nl, nw))
        print("  %-8s %s" % (suf or "default", "   ".join(row)))
    print("  (lsb|width|rsb now -> after)")
    if a.apply:
        n, k = apply(a.sfd, pl)
        print("written %s: %d glyphs moved, %d tabular oldstyle figures added" % (a.sfd, n, k))
    else:
        print("(report only; add --apply to write)")


if __name__ == "__main__":
    main()
