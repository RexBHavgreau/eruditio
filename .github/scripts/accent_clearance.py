#!/usr/bin/env python3
"""Check that an accent typed after a letter sits on the letter and clear of it.  Exit 1 if any does not.

  accent_clearance.py FONT.otf                      check a built font
  accent_clearance.py FONT.otf --fix MASTER.sfd     move the letters' accent points in the master, then rebuild
  accent_clearance.py -h                            this help

Example, after adding letters:
  python3 .github/scripts/accent_clearance.py family/build/EruditioItalic.otf \\
      --fix family/source/masters/EruditioItalic.sfd

Every Latin, Greek and Cyrillic letter is shaped with common accents above and below, as capitals and
small letters and as small capitals, and with two accents above or two below on a few letters.  Where the accent overlaps the letter, --fix raises (or lowers) the
letter's "top" (or "bottom") point until the accent clears it by MARGIN units.  Where the letter has no
point, or the accent floats more than FAR units away, --fix sets the point at the letter's edge; run the
check again after the rebuild, since such an accent may then need raising.
"""
import itertools
import math
import re
import sys
import unicodedata
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

ABOVE = (0x300, 0x301, 0x302, 0x303, 0x304, 0x306, 0x307, 0x308, 0x30A, 0x30C, 0x305)
BELOW = (0x323, 0x324, 0x325, 0x32D, 0x32E, 0x330, 0x331)
STACKED = "axɛəoAΘж"
BIN, MARGIN, TOUCH, FAR = 4, 30, 3, 200


class Edge(BasePen):
    """the highest and lowest ink in each narrow column"""
    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.hi, self.lo = {}, {}

    def _put(self, x, y):
        c = round(x / BIN)
        self.hi[c] = max(self.hi.get(c, -9999), y)
        self.lo[c] = min(self.lo.get(c, 9999), y)

    def _moveTo(self, p):
        self.start = p
        self._put(*p)

    def _lineTo(self, p):
        a = self._getCurrentPoint()
        n = int(max(abs(p[0] - a[0]), 1) / 2) + 1
        for i in range(n + 1):
            self._put(a[0] + (p[0] - a[0]) * i / n, a[1] + (p[1] - a[1]) * i / n)

    def _closePath(self):
        self._lineTo(self.start)

    def _curveToOne(self, b, c, d):
        a = self._getCurrentPoint()
        n = int(sum(abs(q[0] - p[0]) + abs(q[1] - p[1]) for p, q in ((a, b), (b, c), (c, d))) / 3) + 2
        for i in range(n + 1):
            t, u = i / n, 1 - i / n
            self._put(*(u**3 * a[k] + 3 * u * u * t * b[k] + 3 * u * t * t * c[k] + t**3 * d[k] for k in (0, 1)))


def attachments(tt):
    """{accent glyph: the letters it can attach to}"""
    out = {}
    for lookup in tt["GPOS"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if sub.LookupType != 4:
                continue
            for mark, rec in zip(sub.MarkCoverage.glyphs, sub.MarkArray.MarkRecord):
                out.setdefault(mark, set()).update(
                    g for g, b in zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord) if b.BaseAnchor[rec.Class])
    return out


def clashes(path):
    """{(glyph, "top" or "bottom"): (how far the accent must move away, or None to set the point anew, [what was typed])}"""
    tt = TTFont(path)
    cmap, order, glyphs, edges = tt.getBestCmap(), tt.getGlyphOrder(), tt.getGlyphSet(), {}
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))

    def edge(g):
        if g not in edges:
            edges[g] = Edge(glyphs)
            glyphs[g].draw(edges[g])
        return edges[g]

    attach = attachments(tt)
    accents = {cmap[c]: c for c in cmap if 0x300 <= c < 0x370}
    found = {}
    letters = [c for c in cmap if 0x41 <= c < 0x2000 and unicodedata.category(chr(c)) in ("Lu", "Ll")]
    for features in ({}, {"smcp": True}, {"c2sc": True}):
        for c in letters:
            for m in ABOVE + BELOW:
                buf = hb.Buffer()
                buf.add_str(chr(c) + chr(m))
                buf.guess_segment_properties()
                hb.shape(font, buf, features)
                if len(buf.glyph_infos) != 2:
                    continue
                g, a = (order[i.codepoint] for i in buf.glyph_infos)
                p, q = buf.glyph_positions
                # programs join what they can: ụ + ´ arrives as ú + the dot below
                above = unicodedata.combining(chr(accents.get(a.split(".")[0], m))) == 230
                dx = round((p.x_advance + q.x_offset - p.x_offset) / BIN)
                L, A, dy = edge(g), edge(a), q.y_offset - p.y_offset
                if above:
                    over = max((L.hi[x + dx] - y - dy for x, y in A.lo.items() if x + dx in L.hi), default=-999)
                else:
                    over = max((y + dy - L.lo[x + dx] for x, y in A.hi.items() if x + dx in L.lo), default=-999)
                if not L.hi:
                    continue
                gap = min(A.lo.values()) + dy - max(L.hi.values()) if above else min(L.lo.values()) - max(A.hi.values()) - dy
                reset = g not in attach.get(a, ()) or gap > FAR
                if over > TOUCH or reset:
                    key = g, "top" if above else "bottom"
                    far, typed = found.get(key, (0, []))
                    found[key] = None if reset or far is None else max(far, over), typed + [chr(c) + chr(m)]
    # a second accent stands clear of the first
    for c in STACKED:
        for marks in (ABOVE, BELOW):
            for m, n in itertools.permutations(marks, 2):
                buf = hb.Buffer()
                buf.add_str(c + chr(m) + chr(n))
                buf.guess_segment_properties()
                hb.shape(font, buf)
                if len(buf.glyph_infos) != 3:
                    continue
                _, a, b = (order[i.codepoint] for i in buf.glyph_infos)
                p, q = buf.glyph_positions[1:]
                dx, dy = round((p.x_advance + q.x_offset - p.x_offset) / BIN), q.y_offset - p.y_offset
                first, second = edge(a), edge(b)
                if marks is ABOVE:
                    over = max((first.hi[x + dx] - y - dy for x, y in second.lo.items() if x + dx in first.hi), default=-999)
                else:
                    over = max((y + dy - first.lo[x + dx] for x, y in second.hi.items() if x + dx in first.lo), default=-999)
                if over > TOUCH:
                    key = a, "top_mk" if marks is ABOVE else "bottom_mk"
                    far, typed = found.get(key, (0, []))
                    found[key] = max(far, over), typed + [c + chr(m) + chr(n)]
    return found


def fix(found, master):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "family/source/masters/glyphs/smallcaps"))
    import cyrillic_smallcaps as sc
    m = sc.Master(master)
    angle = re.search(r"^ItalicAngle: (\S+)", m.text, re.M)
    slant = math.tan(math.radians(-float(angle[1]))) if angle else 0
    moved, left = 0, []
    for (g, side), (far, typed) in sorted(found.items()):
        if g not in m.g:
            left.append(f"{g} ({side})")
            continue
        if side.endswith("_mk"):             # the point on an accent where the next one stands
            d = (far + MARGIN) * (1 if side == "top_mk" else -1)
            new, n = re.subn(rf'^AnchorPoint: "{side}" (\S+) (\S+) basemark',
                             lambda k: f'AnchorPoint: "{side}" {round(float(k[1]) + slant * d)} {round(float(k[2]) + d)} basemark',
                             m.block[g], flags=re.M)
            m.read(new)
            moved += n
            continue
        point = [(x, y) for a, x, y, kind in m.g[g]["anchors"] if a == side and kind == "basechar"]
        if far is None or not point:
            x0, y0, x1, y1 = m.box(cs=sc.move(sc.contours(m.segs(g)), lambda x, y: (x - slant * y, y)))
            y = y1 if side == "top" else y0
            x = (x0 + x1) / 2 + slant * y
        else:
            d = (far + MARGIN) * (1 if side == "top" else -1)
            x, y = point[0][0] + slant * d, point[0][1] + d
        m.read(re.sub(rf'^AnchorPoint: "{side}" \S+ \S+ basechar.*\r?\n', "", m.block[g], flags=re.M))
        m.anchor(g, side, x, y)
        moved += 1
    m.save()
    print(f"{Path(master).stem}: moved {moved} accent points" + (f"; not in the master: {' '.join(left)}" if left else ""))


def main(args):
    if not args or args[0] in ("-h", "--help") or len(args) not in (1, 3) or (len(args) == 3 and args[1] != "--fix"):
        sys.exit(print(__doc__))
    found = clashes(args[0])
    if len(args) == 3:
        return fix(found, args[2])
    for (g, side), (far, typed) in sorted(found.items()):
        print(f"  {g}, {side}: {' '.join(typed[:8])} " + ("attach nowhere, or too far away" if far is None else f"overlap by up to {far:.0f} units"))
    print(f"{Path(args[0]).stem}: {len(found)} letters with a misplaced accent")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
