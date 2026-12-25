#!/usr/bin/env python3
"""Put hand-drawn glyphs from .glif files (UFO format) into Eruditio Italic.

Each glyph's outline and advance width are scaled and written into
EruditioItalic.sfd as text (FontForge never saves the .sfd), in place of the
glyph with the same Unicode value.  Anchors, guidelines and any hinting data
in the .glif are left out: only the outline and the width come over.
The glyph is turned so that its outer contour runs counter-clockwise, as in
the rest of the Italic; every contour is turned with it, so counters keep
running the other way and stay open.  Points are rounded to tenths of a unit.

Slant: a Hebrew letter in the .sfd is already slanted and says so ("slant 11" in
its comment).  A .glif drawn from it is taken to be slanted too, and the note is
kept.  For a letter drawn upright, add --upright, then run italic_slant.py --apply.

The glyphs are marked as drawn by hand, so rashi_hebrew.py leaves them alone.

How big:
  --scale S     multiply every coordinate by S (default 0.5, for a 2048-unit
                design brought into the Italic's 1024 units)
  --top Y       instead, scale so the tallest of the glyphs given reaches Y
                (all of them get the same scale)

CHEAT SHEET (plain python3 with fontTools)
  report what would be written, nothing changed:
      python3 family/source/masters/glyphs/italic/import_glif.py bet.glif alef.glif
  write them, half size:
      python3 family/source/masters/glyphs/italic/import_glif.py bet.glif alef.glif --apply
  write them so the tallest is 590 units high (the kotz tips of the Italic's Hebrew):
      python3 family/source/masters/glyphs/italic/import_glif.py --top 590 bet.glif alef.glif --apply
  write a letter drawn upright, then slant it:
      python3 family/source/masters/glyphs/italic/import_glif.py --scale 1 --upright shin.glif --apply
      python3 family/source/masters/glyphs/italic/italic_slant.py --apply
  then rebuild the Italic:
      fontforge -lang=py -script family/source/build.py \\
          --config family/source/build-config-Italic.json
"""
import argparse, os, re, sys

from fontTools.ufoLib.glifLib import readGlyphFromString
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.basePen import BasePen
from fontTools.pens.pointPen import PointToSegmentPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', '..'))
SFD_DEFAULT = os.path.join(ROOT, 'family/source/masters/EruditioItalic.sfd')
MARKER = 'hand drawn'


class SplineSetPen(BasePen):
    """FontForge SplineSet text, to tenths of a unit"""
    def __init__(self):
        super().__init__(None); self.lines = []; self.start = None
    def fmt(self, *pts):
        return ' '.join('%g' % (round(v, 1) + 0) for p in pts for v in p)
    def _moveTo(self, p):
        self.start = p; self.lines.append('%s m 1' % self.fmt(p))
    def _lineTo(self, p):
        self.lines.append(' %s l 1' % self.fmt(p))
    def _curveToOne(self, a, b, c):
        self.lines.append(' %s c 0' % self.fmt(a, b, c))
    def _closePath(self):
        cur = self._getCurrentPoint()
        if cur is not None and self.fmt(cur) != self.fmt(self.start):
            self._lineTo(self.start)
    _endPath = _closePath


class Glyph:
    pass


def read(path):
    g = Glyph(); g.unicodes = []; rec = RecordingPen()
    readGlyphFromString(open(path, encoding='utf-8').read(), g, PointToSegmentPen(rec))
    if not g.unicodes:
        sys.exit('%s: no Unicode value' % path)
    contours, cur = [], None
    for op, args in rec.value:                  # one recording per contour, to turn each round alone
        if op == 'moveTo': cur = RecordingPen(); contours.append(cur)
        cur.value.append((op, args))
    return g, contours


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('glif', nargs='+', help='.glif files')
    ap.add_argument('--sfd', default=SFD_DEFAULT, help='Italic master (default: %(default)s)')
    ap.add_argument('--scale', type=float, default=0.5, help='scale (default: %(default)s)')
    ap.add_argument('--top', type=float, help='scale so the tallest glyph reaches this height instead')
    ap.add_argument('--upright', action='store_true', help='the letters are drawn upright: drop the slant note')
    ap.add_argument('--apply', action='store_true', help='write the glyphs into the .sfd')
    a = ap.parse_args()

    glyphs = [(p,) + read(p) for p in a.glif]
    scale = a.scale
    if a.top is not None:
        tallest = 0
        for _, g, cs in glyphs:
            for c in cs:
                b = BoundsPen(None); c.replay(b); tallest = max(tallest, b.bounds[3])
        scale = a.top / tallest
    print('scale %.4f' % scale)

    out = []
    for path, g, contours in glyphs:
        pen = SplineSetPen()
        areas = []
        for c in contours:
            area = AreaPen(); c.replay(area); areas.append(area.value)
        # turn the whole glyph round if its biggest (outer) contour runs clockwise;
        # counters run against the outer contour and must keep doing so
        turn = bool(areas) and max(areas, key=abs) < 0
        for c in contours:
            target = TransformPen(pen, (scale, 0, 0, scale, 0, 0))
            c.replay(ReverseContourPen(target) if turn else target)
        b = BoundsPen(None)
        for c in contours: c.replay(b)
        u = g.unicodes[0]; width = round(g.width * scale)
        print('  %s U+%04X  width %d  height %.0f to %.0f  %d contours'
              % (chr(u), u, width, b.bounds[1] * scale, b.bounds[3] * scale, len(contours)))
        out.append((u, width, ['SplineSet'] + pen.lines + ['EndSplineSet'], os.path.basename(path)))
    if not a.apply:
        print('add --apply to write them'); return

    text = open(a.sfd, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    m = re.search(r'BeginChars: (\d+) (\d+)', text); encsize, count = int(m.group(1)), int(m.group(2))
    added = []
    for u, width, ss, src in out:
        name = 'uni%04X' % u
        new_lines = lambda gid, note='': nl.join(['StartChar: ' + name, 'Encoding: %d %d %d' % (u, u, gid),
                                         'Width: %d' % width, 'VWidth: 0', 'Flags: W', 'LayerCount: 2', 'Fore']
                                        + ss + ['Comment: "%s, from %s, scale %.4f%s"' % (MARKER, src, scale, note), 'EndChar'])
        old = re.search(r'StartChar: \S+%sEncoding: %d %d (\d+)' % (nl, u, u), text)
        if old:
            a0 = old.start(); a1 = text.index('EndChar', a0) + len('EndChar')
            note = re.search(r'^Comment: ".*?(slant -?[\d.]+)', text[a0:a1], re.M)
            note = '; ' + note.group(1) if note and not a.upright else ''
            text = text[:a0] + new_lines(int(old.group(1)), note) + text[a1:]
        else:
            added.append(new_lines(count)); count += 1
    if added:
        i = text.rindex('EndChars')
        text = text[:i] + nl.join(added) + nl + text[i:]
        text = text.replace(m.group(0), 'BeginChars: %d %d' % (encsize, count), 1)
    open(a.sfd, 'w', encoding='utf-8', newline='').write(text)
    print('wrote ' + ' '.join(chr(u) for u, *_ in out))


if __name__ == '__main__':
    main()
