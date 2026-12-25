#!/usr/bin/env python3
"""Give the Hebrew letters with a horn the horn of qof, at qof's height.

The horn is the raised left end of the roof of
    bet dalet he het kaf final-kaf samekh pe final-pe qof resh tav
(ב ד ה ח כ ך ס פ ף ק ר ת).  For each letter (qof itself is the model and is
left as drawn) this tool

  1. raises or lowers the letter's top so that its roof meets qof's roof where
     the horn ends.  Everything above the roof's underside moves by the same
     amount; the stems below are stretched to follow, down to y=150, and
     nothing lower moves.  So the letters end up the same height.
  2. cuts the outline on the left side of the roof at qof's height for that
     cut (y=484) and on the top of the roof where qof's horn ends, and puts
     qof's horn in between, moved sideways to sit on the letter's own left side.

Pe and final pe (פ ף) are not done by default: their horn and tongue are
drawn differently from the others and are left to be redrawn by hand.  Name
them with --letters to include them anyway.

Each weight uses its own qof: the Regular's letters get the Regular qof's
horn, the Bold's the Bold's.  Anchors below the roof (dagesh and the like)
follow the stretch; marks above the letter keep their place.

The SFD is edited as text, so nothing else in it changes.  Without --apply it
only reports what it would do.  Running it again on letters it has already done
changes nothing, since their horn and roof already match qof's.

Cheat sheet
-----------
  report for both weights:
      python3 family/source/masters/glyphs/hebrew/hebrew_horns.py
  write the changes into both masters:
      python3 family/source/masters/glyphs/hebrew/hebrew_horns.py --apply
  only some letters, only the Bold:
      python3 family/source/masters/glyphs/hebrew/hebrew_horns.py --letters "ב ס" --weights Bold --apply
  then rebuild:
      fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
      fontforge -lang=py -script family/source/build.py --config family/source/build-config-bold.json
"""
import argparse, math, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', '..'))
LETTERS = 'בדהחכךספףקרת'
DEFAULT = 'בדהחכךסקרת'    # pe and final pe are left to be redrawn by hand
MODEL = 'ק'
CUT_Y = 484            # left-side cut: qof has an on-curve point here in both weights
NOTCH_CLEAR = 0       # a cut above a notch is made this far above its bottom-left
STRETCH_FROM = 150     # nothing below this moves
STRETCH_TO = 404       # everything above this moves by the full amount


# --------------------------------------------------------------------------
# SFD contours: a contour is a list of segments (p0, c1, c2, p3, kind, flags)
# --------------------------------------------------------------------------
def parse_splineset(text):
    contours, cur, last = [], None, None
    for line in text.split('\n'):
        tok = line.split()
        if not tok: continue
        k = next((i for i, s in enumerate(tok) if s in ('m', 'l', 'c')), None)
        if k is None: continue
        nums = [float(v) for v in tok[:k]]; kind = tok[k]; flags = ' '.join(tok[k+1:])
        if kind == 'm':
            cur = {'start': np.array(nums), 'sflags': flags, 'segs': []}; contours.append(cur)
            last = np.array(nums)
        elif kind == 'l':
            p = np.array(nums); cur['segs'].append([last, last.copy(), p.copy(), p, 'l', flags]); last = p
        else:
            c1, c2, p = np.array(nums[0:2]), np.array(nums[2:4]), np.array(nums[4:6])
            cur['segs'].append([last, c1, c2, p, 'c', flags]); last = p
    for c in contours:      # drop the closing duplicate of the start point, if any
        segs = c['segs']
        if segs and np.allclose(segs[-1][3], c['start']): pass
        else: segs.append([segs[-1][3], segs[-1][3].copy(), c['start'].copy(), c['start'].copy(), 'l', '1'])
    return [c['segs'] for c in contours]

def fmt(v):
    s = ('%.3f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s

def write_splineset(contours):
    out = ['SplineSet']
    for segs in contours:
        out.append('%s %s m %s' % (fmt(segs[0][0][0]), fmt(segs[0][0][1]), segs[-1][5] or '0'))
        for p0, c1, c2, p3, kind, flags in segs:
            if kind == 'l': out.append(' %s %s l %s' % (fmt(p3[0]), fmt(p3[1]), flags or '0'))
            else: out.append(' %s %s %s %s %s %s c %s' % tuple([fmt(v) for v in (*c1, *c2, *p3)] + [flags or '0']))
    out.append('EndSplineSet')
    return '\n'.join(out)

def bez(seg, t):
    p0, c1, c2, p3 = seg[:4]; u = 1 - t
    return u**3*p0 + 3*u*u*t*c1 + 3*u*t*t*c2 + t**3*p3

def split(seg, t):
    p0, c1, c2, p3, kind, flags = seg
    if kind == 'l':
        m = p0 + (p3 - p0) * t
        return [p0, p0.copy(), m.copy(), m, 'l', '0'], [m, m.copy(), p3.copy(), p3, 'l', flags]
    a = p0 + (c1 - p0)*t; b = c1 + (c2 - c1)*t; c = c2 + (p3 - c2)*t
    d = a + (b - a)*t; e = b + (c - b)*t; m = d + (e - d)*t
    return [p0, a, d, m, 'c', '0'], [m, e, c, p3, 'c', flags]

def crossings(seg, axis, v):
    """parameters t in (0,1] where the segment's coordinate `axis` equals v"""
    p0, c1, c2, p3 = [s[axis] for s in seg[:4]]
    if seg[4] == 'l':
        if p3 == p0: return []
        t = (v - p0) / (p3 - p0); return [t] if 0 < t <= 1 else []
    co = [-p0 + 3*c1 - 3*c2 + p3, 3*p0 - 6*c1 + 3*c2, -3*p0 + 3*c1, p0 - v]
    r = np.roots(co) if abs(co[0]) > 1e-9 else (np.roots(co[1:]) if abs(co[1]) > 1e-9 else np.roots(co[2:]))
    return sorted(float(x.real) for x in r if abs(x.imag) < 1e-7 and 1e-9 < x.real <= 1 + 1e-9)

def reverse(segs):
    return [[p3, c2, c1, p0, kind, '0'] for p0, c1, c2, p3, kind, _ in reversed(segs)]

def mapped(segs, f):
    return [[f(p0), f(c1), f(c2), f(p3), kind, flags] for p0, c1, c2, p3, kind, flags in segs]

def stretch(dy):
    def f(p):
        y = p[1]
        if y <= STRETCH_FROM: k = 0
        elif y >= STRETCH_TO: k = 1
        else: k = (y - STRETCH_FROM) / (STRETCH_TO - STRETCH_FROM)
        return np.array([p[0], y + dy * k])
    return f


# --------------------------------------------------------------------------
# finding the horn
# --------------------------------------------------------------------------
def horn_contour(contours, width):
    """(index, segment, t) of the highest point in the left 45% of the glyph"""
    best = None
    for ci, segs in enumerate(contours):
        for si, seg in enumerate(segs):
            for t in np.linspace(0, 1, 41):
                p = bez(seg, t)
                if p[0] < 0.45 * width and (best is None or p[1] > best[0]): best = (p[1], ci, si, t)
    return best[1:]

def forward_goes_right(segs, si, t):
    """does the contour, followed forward from the tip, head right (along the roof)?"""
    tip = bez(segs[si], t); n = len(segs)
    for k in range(n):
        p = segs[(si + k) % n][3]
        if abs(p[0] - tip[0]) > 40: return p[0] > tip[0]
    return True

def find(segs, si, t, axis, v, step):
    """walk from (si, t) along the contour (step +1 forward, -1 backward) to the
    first point where coordinate `axis` == v; returns (segment, t)"""
    n = len(segs)
    for k in range(n + 1):
        i = (si + step * k) % n
        ts = crossings(segs[i], axis, v)
        if k == 0: ts = [x for x in ts if (x > t + 1e-6 if step > 0 else x < t - 1e-6)]
        if ts: return i, (min(ts) if step > 0 else max(ts))
    raise ValueError('no crossing at %s=%s' % ('xy'[axis], v))

def model_piece(contours, width):
    """qof's horn: from its on-curve point at y=CUT_Y on the left side, over the
    tip, to the first on-curve point where the roof starts"""
    ci, si, t = horn_contour(contours, width); segs = contours[ci]
    if not forward_goes_right(segs, si, t): raise SystemExit('qof contour runs the other way')
    n = len(segs); tip = bez(segs[si], t)
    i = si
    while not abs(segs[i][0][1] - CUT_Y) < 0.5: i = (i - 1) % n
    start = i
    j = si
    while not (segs[j][3][0] > tip[0] + 90): j = (j + 1) % n
    piece = [segs[(start + k) % n] for k in range((j - start) % n + 1)]
    return [[s[0].copy(), s[1].copy(), s[2].copy(), s[3].copy(), s[4], s[5]] for s in piece], tip


def notch(segs, si, t, y):
    """None if the left side of the horn runs down to height y; otherwise the
    height of the horn's bottom-left, where the outline turns back in under the
    horn (samekh and pe: the horn overhangs the bowl there)"""
    n = len(segs); left = None
    for k in range(n):
        i = (si - k) % n
        for u in np.linspace(t if k == 0 else 1, 0, 25):
            p = bez(segs[i], u)
            if p[1] <= y: return None if p[0] < left[0] + 8 else left[1]
            if left is None or p[0] < left[0]: left = p
    return None

def cut_piece(piece, y):
    """qof's horn from the point on its left side at height y"""
    for i, seg in enumerate(piece):
        ts = crossings(seg, 1, y)
        if ts:
            if ts[0] >= 1 - 1e-9: return [list(s) for s in piece[i + 1:]]
            return [split(seg, ts[0])[1]] + [list(s) for s in piece[i + 1:]]
        if seg[0][1] >= y - 1e-9 and i == 0: return [list(s) for s in piece]
    raise ValueError('qof horn does not reach y=%s' % y)

def splice(contours, width, piece):
    """returns (new contours, dy, dx, report)"""
    L0 = piece[0][0]; T0 = piece[-1][3]
    dy = 0.0
    for _ in range(12):
        cs = [mapped(s, stretch(dy)) for s in contours]
        ci, si, t = horn_contour(cs, width); segs = cs[ci]
        flip = not forward_goes_right(segs, si, t)
        if flip:
            segs = reverse(segs); ci2, si, t = horn_contour([segs], width)
        nt = notch(segs, si, t, L0[1])
        yc = L0[1] if nt is None else nt + NOTCH_CLEAR
        pc = cut_piece(piece, yc)
        iL, tL = find(segs, si, t, 1, yc, -1)
        dx = bez(segs[iL], tL)[0] - pc[0][0][0]
        iT, tT = find(segs, si, t, 0, T0[0] + dx, +1)
        yT = bez(segs[iT], tT)[1]
        if abs(T0[1] - yT) < 0.01: break
        dy += T0[1] - yT
    n = len(segs)
    before_L, _ = split(segs[iL], tL)
    _, after_T = split(segs[iT], tT)
    mid = []
    k = (iT + 1) % n
    while k != iL: mid.append(segs[k]); k = (k + 1) % n
    if iT == iL: raise ValueError('cut points on one segment')
    moved = mapped(pc, lambda p: p + np.array([dx, 0]))
    moved[0][0] = before_L[3].copy(); moved[-1][3] = after_T[0].copy()
    # make both joins smooth: the handles on either side of a join are turned to
    # the average of their two directions, keeping their lengths
    def smooth(point, h_in, h_out):
        a = point - h_in; b = h_out - point
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        if la < 1e-6 or lb < 1e-6: return h_in, h_out
        d = a / la + b / lb; d /= np.linalg.norm(d)
        return point - d * la, point + d * lb
    if before_L[4] == 'c' and moved[0][4] == 'c':
        before_L[2], moved[0][1] = smooth(before_L[3], before_L[2], moved[0][1])
    if moved[-1][4] == 'c' and after_T[4] == 'c':
        moved[-1][2], after_T[1] = smooth(after_T[0], moved[-1][2], after_T[1])
    new = [after_T] + mid + [before_L] + moved
    for a, b in zip(new, new[1:] + new[:1]): b[0] = a[3]
    new = [s for s in new if not (np.allclose(s[0], s[3]) and np.allclose(s[1], s[0]) and np.allclose(s[2], s[3]))]
    if flip: new = reverse(new)
    cs[ci] = new
    return cs, dy, dx, yc


# --------------------------------------------------------------------------
def glyph_blocks(text):
    for m in re.finditer(r'StartChar: (\S+)\r?\nEncoding: (\d+) .*?EndChar', text, re.S):
        yield int(m.group(2)), m

def fore_splineset(block):
    nl = '\r\n' if '\r\n' in block else '\n'
    i = block.index(nl + 'Fore' + nl)
    a = block.index('SplineSet', i); b = block.index('EndSplineSet', a) + len('EndSplineSet')
    return a, b, nl

def run(weight, letters, apply):
    path = os.path.join(ROOT, 'family/source/masters/Eruditio%s.sfd' % weight)
    raw = open(path, encoding='utf-8', newline='').read()
    blocks = {u: m for u, m in glyph_blocks(raw)}
    def get(u):
        blk = blocks[u].group(0); a, b, nl = fore_splineset(blk)
        w = int(re.search(r'Width: (-?\d+)', blk).group(1))
        return blk, a, b, nl, w, parse_splineset(blk[a:b].replace('\r', ''))
    blk, a, b, nl, w, cs = get(ord(MODEL))
    piece, tip = model_piece(cs, w)
    print('%s: qof horn from (%s, %s) over the tip at (%s, %s) to (%s, %s)' % (
        weight, fmt(piece[0][0][0]), fmt(piece[0][0][1]), fmt(tip[0]), fmt(tip[1]), fmt(piece[-1][3][0]), fmt(piece[-1][3][1])))
    edits = []
    for ch in letters:
        if ch == MODEL: continue
        u = ord(ch); m = blocks[u]
        blk, a, b, nl, w, cs = get(u)
        new, dy, dx, yc = splice(cs, w, piece)
        # already done if the top did not move and qof's horn is already in the outline
        # (compared by the points of qof's horn above its roof, lined up by the tips)
        ci, si, t = horn_contour(cs, w); dxt = bez(cs[ci][si], t)[0] - tip[0]
        have = [seg[3] for c in cs for seg in c]
        ends = [seg[3] + np.array([dxt, 0]) for seg in piece if seg[3][1] > piece[-1][3][1] + 2]
        changed = abs(dy) > 1 or not all(min(np.linalg.norm(e - h) for h in have) < 1.5 for e in ends)
        print('  %s %-8s top %+5.1f, horn moved %+5.1f across from where qof has it, cut at y=%d%s' % (
            ch, 'U+%04X' % u, dy, dx, yc, '' if changed else '  (already matches; left alone)'))
        if not changed: continue
        nb = blk[:a] + write_splineset(new).replace('\n', nl) + blk[b:]
        f = stretch(dy)
        def anc(mm):
            x, y = float(mm.group(2)), float(mm.group(3))
            if y >= STRETCH_TO + 60: return mm.group(0)      # marks above the letter keep their place
            return '%s%s %s%s' % (mm.group(1), fmt(x), fmt(round(f(np.array([x, y]))[1])), mm.group(4))
        nb = re.sub(r'(AnchorPoint: "[^"]*" )(-?[\d.]+) (-?[\d.]+)( \w+ \d+)', anc, nb)
        edits.append((m.start(), m.end(), nb))
    if apply and edits:
        for s, e, nb in sorted(edits, reverse=True): raw = raw[:s] + nb + raw[e:]
        open(path, 'w', encoding='utf-8', newline='').write(raw)
        print('  wrote %d letters into %s' % (len(edits), os.path.relpath(path, ROOT)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--weights', nargs='+', default=['Regular', 'Bold'], help='masters to change (default: Regular Bold)')
    ap.add_argument('--letters', default=DEFAULT, help='letters to change, e.g. "ב ס" (default: all but pe and final pe)')
    ap.add_argument('--apply', action='store_true', help='write the changes (default: only report)')
    a = ap.parse_args()
    letters = [c for c in a.letters if c in LETTERS]
    if not letters: sys.exit('none of those letters has a horn; choose from ' + ' '.join(LETTERS))
    for w in a.weights: run(w, letters, a.apply)
    if not a.apply: print('report only; add --apply to write the changes')

if __name__ == '__main__':
    main()
