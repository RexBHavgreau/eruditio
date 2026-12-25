#!/usr/bin/env python3
"""Make Eruditio Italic's missing small figures 5-9 from its full-size figures.

The Italic has drawn small figures (five.dnom etc., used for fractions,
superiors and inferiors) only for 0-4.  This script makes 5-9 from the
proportional lining figures (five.prop ...):

  1. scale them to the height of the drawn 0-4,
  2. widen them along the slant to the drawn 0-4's proportions,
  3. thicken the strokes (FontForge's Change Weight), resizing so the height
     still matches,
  4. space them like the drawn 0-4.

How much to widen is measured from the drawn 0-4.  The thickening (--weight,
in font units) was chosen so the ink of 0-4 made this way matches the drawn
0-4: 8 gives 99.7% of their ink.

The results are outlines, not references, because references cannot be
thickened.  They are written into EruditioItalic.sfd as text: FontForge never
saves the .sfd.  Then build_from_refs.py --apply makes the superiors,
inferiors, numerators and fractions (1/5 ... 7/8) from them by reference.

CHEAT SHEET (run with FontForge's Python)
  report widths, nothing written:
      fontforge -lang=py -script small_figures.py
  write five.dnom ... nine.dnom into EruditioItalic.sfd:
      fontforge -lang=py -script small_figures.py --apply
  heavier or lighter (default 8):
      fontforge -lang=py -script small_figures.py --weight 12 --apply
  more or less space on the left of some figures (default five=23,eight=37,nine=26):
      fontforge -lang=py -script small_figures.py --extra five=30,eight=37,nine=26 --apply
  then build everything made from them, and rebuild the font:
      python3 build_from_refs.py --apply
      fontforge -lang=py -script family/source/build.py \\
          --config family/source/build-config-Italic.json

Running it again replaces the figures it wrote before.  A figure that was not
written by this script (for example one drawn by hand) is left alone.
"""
import argparse, math, os, re, sys, tempfile
import fontforge, psMat

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', '..'))
SFD_DEFAULT = os.path.join(ROOT, 'family/source/masters/EruditioItalic.sfd')
T = math.tan(math.radians(11))
DRAWN = 'zero one two three four'.split()
MAKE = 'five six seven eight nine'.split()
MARKER = 'small_figures'
# extra left space, in font units, for figures that otherwise sit too close to
# what comes before them (the fraction slash, or a full-size figure before a
# superior).  Chosen so the mean white space between the slash and each figure
# comes to about 225, like the drawn 0 2 4 6 7.
EXTRA_LEFT = {'five': 23, 'eight': 37, 'nine': 26}
UPRIGHT, SLANT = (1, 0, -T, 1, 0, 0), (1, 0, T, 1, 0, 0)


def flat(f, name):
    """the glyph's contours with references resolved"""
    layer = f[name].foreground.dup()
    for r in f[name].references:
        x = flat(f, r[0]); x.transform(r[1]); layer += x
    return layer

def ub(layer):
    """upright bounds (measured along the slant)"""
    u = layer.dup(); u.transform(UPRIGHT); return u.boundingBox()


def make(f, weight, extra):
    h = lambda l: ub(l)[3] - ub(l)[1]
    w = lambda l: ub(l)[2] - ub(l)[0]
    ratio = sum(h(flat(f, d + '.dnom')) / h(flat(f, d + '.prop')) for d in DRAWN) / len(DRAWN)
    stretch = sum(w(flat(f, d + '.dnom')) / (w(flat(f, d + '.prop')) * ratio) for d in DRAWN) / len(DRAWN)
    lsb = sum(ub(flat(f, d + '.dnom'))[0] for d in DRAWN) / len(DRAWN)
    rsb = sum(f[d + '.dnom'].width - ub(flat(f, d + '.dnom'))[2] for d in DRAWN) / len(DRAWN)
    base = sum(ub(flat(f, d + '.dnom'))[1] for d in DRAWN) / len(DRAWN)
    out = {}
    for d in MAKE:
        g = f.createChar(-1, d + '.dnom.new'); g.clear()
        H = h(flat(f, d + '.prop')); s = ratio
        for _ in range(5):                     # thickening shrinks the figure: resize until it fits
            l = flat(f, d + '.prop'); l.transform(psMat.scale(s))
            l.transform(UPRIGHT); l.transform(psMat.scale(stretch, 1)); l.transform(SLANT)
            g.foreground = l
            if weight: g.changeWeight(-weight, 'LCG', 0, 0, 'auto')   # negative thickens these contours
            s *= H * ratio / h(g.foreground)
        g.removeOverlap(); g.correctDirection()
        b = ub(g.foreground); bot = ub(flat(f, d + '.prop'))[1] * ratio
        g.transform(psMat.translate(lsb - b[0] + T * (bot - b[1]), bot - b[1]))
        g.transform(psMat.translate(extra.get(d, 0), 0))
        g.round()
        g.width = int(round(ub(g.foreground)[2] + rsb))
        out[d] = g
    return ratio, stretch, out


def splineset(g, path):
    """the glyph's SplineSet text, via a throwaway one-glyph font"""
    t = fontforge.font(); t.encoding = 'UnicodeFull'
    n = t.createChar(-1, 'x'); n.foreground = g.foreground; n.width = g.width
    t.save(path); t.close()
    s = open(path, encoding='utf-8').read()
    return s[s.index('SplineSet'):s.index('EndSplineSet') + len('EndSplineSet')]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sfd', default=SFD_DEFAULT, help='Italic master (default: %(default)s)')
    ap.add_argument('--weight', type=float, default=8, help='thickening in font units (default: %(default)s)')
    ap.add_argument('--extra', default=','.join('%s=%d' % kv for kv in EXTRA_LEFT.items()),
                    help='extra left space per figure, e.g. five=23,eight=37 (default: %(default)s)')
    ap.add_argument('--apply', action='store_true', help='write the figures into the .sfd')
    a = ap.parse_args()

    f = fontforge.open(a.sfd)
    extra = {k: float(v) for k, v in (kv.split('=') for kv in a.extra.split(',') if kv)}
    ratio, stretch, figs = make(f, a.weight, extra)
    print('scale %.3f, widened %.3f, thickened %g' % (ratio, stretch, a.weight))
    for d in MAKE: print('  %-10s width %d  extra left %g' % (d + '.dnom', figs[d].width, extra.get(d, 0)))
    if not a.apply:
        print('add --apply to write them'); return

    text = open(a.sfd, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    m = re.search(r'BeginChars: (\d+) (\d+)', text); encsize, count = int(m.group(1)), int(m.group(2))
    tmp = os.path.join(tempfile.mkdtemp(), 'one.sfd'); added = []
    for d in MAKE:
        name = d + '.dnom'
        ss = splineset(figs[d], tmp).replace('\r\n', '\n').replace('\n', nl)
        old = re.search(r'StartChar: %s%sEncoding: (-?\d+) (-?\d+) (\d+)' % (re.escape(name), nl), text)
        if old:
            a0 = old.start(); a1 = text.index('EndChar', a0) + len('EndChar'); blk = text[a0:a1]
            if MARKER not in blk:
                print('left alone (not written by this script):', name); continue
            enc, gid = int(old.group(1)), int(old.group(3))
        else:
            enc, gid = encsize, count; encsize += 1; count += 1
        new = nl.join(['StartChar: ' + name, 'Encoding: %d -1 %d' % (enc, gid), 'Width: %d' % figs[d].width,
                       'VWidth: 0', 'Flags: W', 'LayerCount: 2', 'Fore', ss,
                       'Comment: "%s weight %g"' % (MARKER, a.weight), 'EndChar'])
        if old: text = text[:a0] + new + text[a1:]
        else: added.append(new)
    if added:
        i = text.rindex('EndChars')
        text = text[:i] + nl.join(added) + nl + text[i:]
        text = text.replace(m.group(0), 'BeginChars: %d %d' % (encsize, count), 1)
    open(a.sfd, 'w', encoding='utf-8', newline='').write(text)
    print('wrote %s' % ', '.join(d + '.dnom' for d in MAKE))


if __name__ == '__main__':
    main()
