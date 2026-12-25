#!/usr/bin/env fontforge -lang=py -script
"""Make the Hebrew vowel points (niqqud) heavier, so they read at body sizes.

Every outline of each point grows outward by the same amount on every side,
as if traced with a round pen: a dot 53 units across with +8 becomes 69, the
patah bar 29 thick becomes 45.  Each dot and bar keeps its centre, and the
anchors are not touched, so every point stays exactly where the positioning
puts it; it only gets bigger around that place.

The amount is a total, kept per master in niqqud_weight.json next to this
script.  Asking for a new total grows (or, with a smaller total, shrinks) the
points by the difference, so you can try 6, 8, 11 ... without starting over.
The SFD is edited as text: only the outlines of these glyphs change.

Points changed: sheva, the three hatafs (hataf segol is built from sheva and
segol and follows them), hiriq, tsere, segol, patah, qamats, qamats qatan,
holam, holam haser for vav, qubuts, dagesh/mapiq, shin and sin dots, meteg,
rafe, upper and lower dots.  Cantillation marks are left alone: rebia is drawn
as a rhombus at its final weight, and zaqef qatan, zaqef gadol and tevir use
references to the hiriq, so they follow it.

The json keeps each point's own total, so a point added to the list later is
grown up to the total the others already have.

Cheat sheet
-----------
  report what is set now:
      fontforge -lang=py -script family/source/masters/glyphs/hebrew/niqqud_weight.py
  make the points +8 heavier than drawn, both weights:
      fontforge -lang=py -script family/source/masters/glyphs/hebrew/niqqud_weight.py --total 8 --apply
  only the Bold, +10:
      fontforge -lang=py -script family/source/masters/glyphs/hebrew/niqqud_weight.py --total 10 --weights Bold --apply
  back to the points as drawn:
      fontforge -lang=py -script family/source/masters/glyphs/hebrew/niqqud_weight.py --total 0 --apply
  then rebuild, and run the Hebrew collision check (see .github/workflows/font-preview.yml)
"""
import argparse, json, os, re, sys, tempfile
import fontforge

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', '..'))
STATE = os.path.join(HERE, 'niqqud_weight.json')
POINTS = ['uni05B0', 'uni05B2', 'uni05B3', 'uni05B4', 'uni05B5', 'uni05B6', 'uni05B7', 'uni05B8',
          'uni05B9', 'uni05BA', 'uni05BB', 'uni05BC', 'uni05BD', 'uni05BF', 'uni05C1', 'uni05C2',
          'uni05C4', 'uni05C5', 'uni05C7']
# points that were in POINTS when niqqud_weight.json still held one number per master
FIRST = POINTS[:19]


def grow(g, d):
    """grow (d > 0) or shrink (d < 0) every outline of g by d units on all sides"""
    if not d: return
    fill = g.foreground.dup()
    ring = g.foreground.dup(); ring.stroke('circular', 2 * abs(d), 'round', 'round')
    if d > 0:
        g.foreground = fill + ring; g.removeOverlap()        # fill plus the ring around its edge
    else:
        g.foreground = fill; g.exclude(ring)                 # fill less the ring inside its edge
    g.simplify(0.5, ('mergelines', 'smoothcurves')); g.addExtrema(); g.round(); g.correctDirection()


def splineset(g, path):
    """the glyph's SplineSet text, via a throwaway one-glyph font"""
    t = fontforge.font(); t.encoding = 'UnicodeFull'
    n = t.createChar(-1, 'x'); n.foreground = g.foreground; n.width = g.width
    t.save(path); t.close()
    s = open(path, encoding='utf-8').read()
    return s[s.index('SplineSet'):s.index('EndSplineSet') + len('EndSplineSet')]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--total', type=float, help='how much heavier than drawn, in font units (e.g. 8)')
    ap.add_argument('--weights', nargs='+', default=['Regular', 'Bold'], help='masters (default: Regular Bold)')
    ap.add_argument('--apply', action='store_true', help='write the change (default: only report)')
    a = ap.parse_args()
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    for w in a.weights:
        got = state.get(w, {})
        if not isinstance(got, dict):
            got = {n: got for n in FIRST}
        now = {n: float(got.get(n, 0)) for n in POINTS}
        if a.total is None:
            for v in sorted(set(now.values())):
                print('%s: +%g heavier than drawn: %s' % (w, v, ' '.join(n for n in POINTS if now[n] == v)))
            continue
        todo = {n: a.total - now[n] for n in POINTS if a.total != now[n]}
        print('%s: +%g asked: %s' % (w, a.total, 'nothing to do' if not todo else
              ', '.join('%s %+g' % (n, d) for n, d in todo.items())))
        if not todo or not a.apply: continue
        path = os.path.join(ROOT, 'family/source/masters/Eruditio%s.sfd' % w)
        f = fontforge.open(path)
        text = open(path, encoding='utf-8', newline='').read()
        nl = '\r\n' if '\r\n' in text else '\n'
        tmp = os.path.join(tempfile.mkdtemp(), 'one.sfd')
        for n, d in todo.items():
            now[n] = a.total
            if n not in f or not len(f[n].foreground): continue
            g = f[n]; b0 = g.boundingBox(); grow(g, d); b1 = g.boundingBox()
            ss = splineset(g, tmp).replace('\r\n', '\n').replace('\n', nl)
            m = re.search(r'StartChar: %s%s' % (re.escape(n), nl), text)
            s0 = m.start(); s1 = text.index('EndChar', s0)
            blk = text[s0:s1]; i = blk.index(nl + 'Fore' + nl)
            p = blk.index('SplineSet', i); q = blk.index('EndSplineSet', p) + len('EndSplineSet')
            text = text[:s0] + blk[:p] + ss + blk[q:] + text[s1:]
            print('  %-8s %3.0f x %3.0f  ->  %3.0f x %3.0f' % (n, b0[2] - b0[0], b0[3] - b0[1], b1[2] - b1[0], b1[3] - b1[1]))
        f.close()
        open(path, 'w', encoding='utf-8', newline='').write(text)
        state[w] = now
        json.dump(state, open(STATE, 'w'), indent=2, sort_keys=True); open(STATE, 'a').write('\n')
        print('  wrote %s' % os.path.relpath(path, ROOT))
    if a.total is not None and not a.apply: print('report only; add --apply to write the change')


if __name__ == '__main__':
    main()
