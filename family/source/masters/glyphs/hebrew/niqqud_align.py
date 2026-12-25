#!/usr/bin/env python3
"""Hang every Hebrew vowel below the letter from one line: the top of the hiriq.

Each below vowel's outline moves up or down so that its top (the top of its
first row of dots, or of its bar) is level with the top of the hiriq. The
attachment anchors stay where they are, so every vowel's top row lands at the
same height under a given letter.

What else it keeps in step:
  - hataf segol (U+05B1) is built from sheva and segol references: it moves as
    one piece, its two parts keeping their places relative to each other;
  - segolta (U+0592) is an upside-down segol reference: its reference is moved
    back so segolta stays where it was;
  - the presentation forms (yod with hiriq, alef with patah ...) follow their
    vowel, so they match the typed sequence.

It edits the master SFDs as text (line endings kept) and only reports unless
--apply is given. A second run changes nothing.

Cheat sheet:
  python3 family/source/masters/glyphs/hebrew/niqqud_align.py            # report both weights
  python3 family/source/masters/glyphs/hebrew/niqqud_align.py --apply    # move the vowels
  python3 family/source/masters/glyphs/hebrew/niqqud_align.py --weights Regular --apply
  python3 family/source/masters/glyphs/hebrew/niqqud_align.py --target uni05B5   # align to tsere instead

After --apply, rebuild and regenerate the Hebrew feature files that measure
the vowels (below-pairs.fea, ayin-clear.fea), then run the collision checks.
"""
import argparse, os, re
from fontTools.misc.bezierTools import calcCubicBounds

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..'))
VOWELS = ['uni05B0', 'uni05B2', 'uni05B3', 'uni05B4', 'uni05B5', 'uni05B6', 'uni05B7',
          'uni05B8', 'uni05BB', 'uni05C7']
COMPOSITES = ['uni05B1']          # move as a whole; their vowel references are re-offset
COMPENSATE = ['uni0592']          # references that must not move


def blocks(text):
    nl = '\r\n' if '\r\n' in text else '\n'
    out = {}
    for m in re.finditer(r'StartChar: (\S+)' + nl + r'(.*?)EndChar', text, re.S):
        out[m.group(1)] = (m.start(2), m.end(2))
    return nl, out


def gids(text, nl):
    return {m.group(2): m.group(1) for m in
            re.finditer(r'StartChar: (\S+)' + nl + r'Encoding: -?\d+ -?\d+ (\d+)', text)}


def outline_top_bottom(body):
    """(top, bottom) of the Fore SplineSet, from the curves' real bounds."""
    if 'SplineSet' not in body:
        return None
    ss = body[body.index('SplineSet'):body.index('EndSplineSet')]
    ys, cur = [], None
    for ln in ss.split('\n')[1:]:
        p = ln.split()
        if not p:
            continue
        if p[-2] == 'm' or p[-2] == 'l':
            cur = (float(p[0]), float(p[1])); ys.append(cur[1])
        elif p[-2] == 'c':
            v = list(map(float, p[:6]))
            b = calcCubicBounds(cur, (v[0], v[1]), (v[2], v[3]), (v[4], v[5]))
            ys += [b[1], b[3]]; cur = (v[4], v[5])
    return max(ys), min(ys)


def shift_outline(body, dy):
    a = body.index('SplineSet'); e = body.index('EndSplineSet')
    def mv(ln):
        p = ln.split(' ')
        lead = p[0] == ''
        q = [x for x in p if x != '']
        if len(q) < 3 or q[-2] not in ('m', 'l', 'c'):
            return ln
        nums = q[:-2]
        for i in range(1, len(nums), 2):
            v = float(nums[i]) + dy
            nums[i] = ('%d' % v) if v == int(v) else ('%.6f' % v).rstrip('0')
        return (' ' if lead else '') + ' '.join(nums + q[-2:])
    nl = '\r\n' if '\r\n' in body else '\n'
    seg = body[a:e].split(nl)
    return body[:a] + nl.join([seg[0]] + [mv(s) for s in seg[1:]]) + body[e:]


def fmt(v):
    v = round(v, 3)
    return ('%d' % v) if v == int(v) else ('%.3f' % v).rstrip('0')


def run(weight, target, apply):
    path = os.path.join(ROOT, 'family', 'source', 'masters', 'Eruditio%s.sfd' % weight)
    text = open(path, encoding='utf-8', newline='').read()
    nl, bl = blocks(text)
    gid = gids(text, nl)
    body = {n: text[s:e] for n, (s, e) in bl.items()}
    tops = {n: outline_top_bottom(body[n]) for n in VOWELS}
    goal = tops[target][0]
    delta = {n: round(goal - tops[n][0], 3) for n in VOWELS}
    print('%s: target top %s (%s)' % (weight, fmt(goal), target))
    for n in VOWELS:
        print('  %-8s top %7s  move %+g' % (n, fmt(tops[n][0]), delta[n]))
    new = dict(body)
    for n in VOWELS:
        if abs(delta[n]) >= 0.5:
            new[n] = shift_outline(body[n], delta[n])
    refpat = re.compile(r'Refer: (\d+) (-?\d+) (\S) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (\d+)')
    # composites: move whole so their top meets the line
    for c in COMPOSITES:
        refs = refpat.findall(body[c])
        top = max(tops[gid[r[0]]][0] * float(r[6]) + float(r[8]) for r in refs)
        dc = round(goal - top, 3)
        def fix(m):
            g = gid[m.group(1)]; d = delta.get(g, 0)
            y = float(m.group(9)) + dc - d * float(m.group(7))
            return m.group(0)[:m.start(9) - m.start(0)] + fmt(y) + m.group(0)[m.end(9) - m.start(0):]
        new[c] = refpat.sub(fix, body[c])
        print('  %-8s top %7s  move %+g (as one piece)' % (c, fmt(top), dc))
    for c in COMPENSATE:
        def fix(m):
            g = gid[m.group(1)]; d = delta.get(g, 0)
            if not d:
                return m.group(0)
            y = float(m.group(9)) - d * float(m.group(7))
            return m.group(0)[:m.start(9) - m.start(0)] + fmt(y) + m.group(0)[m.end(9) - m.start(0):]
        new[c] = refpat.sub(fix, body[c])
    changed = [n for n in new if new[n] != body[n]]
    print('  glyphs changed:', ' '.join(changed) or 'none')
    if apply and changed:
        out, last = [], 0
        for n, (s, e) in sorted(bl.items(), key=lambda x: x[1][0]):
            out.append(text[last:s]); out.append(new[n]); last = e
        out.append(text[last:])
        open(path, 'w', encoding='utf-8', newline='').write(''.join(out))
        print('  written', os.path.relpath(path, ROOT))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--weights', nargs='+', default=['Regular', 'Bold'], help='masters to change (default: Regular Bold)')
    ap.add_argument('--target', default='uni05B4', help='vowel whose top is the line (default: uni05B4, hiriq)')
    ap.add_argument('--apply', action='store_true', help='write the changes (default: report only)')
    a = ap.parse_args()
    for w in a.weights:
        run(w, a.target, a.apply)


if __name__ == '__main__':
    main()
