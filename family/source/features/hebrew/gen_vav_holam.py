#!/usr/bin/env python3
"""gen_vav_holam.py - write vav-holam.fea, which moves an accent on a vav clear of the vav's holam.

USAGE
    python3 gen_vav_holam.py OUT.fea BUILT.otf [BUILT.otf ...] [--gap N]
    python3 gen_vav_holam.py -h

    OUT.fea     where to write the feature file (normally this folder's vav-holam.fea)
    BUILT.otf   built fonts to measure: give the Regular and the Bold; a move is made big enough
                for every font given, since both are built with the same feature file
    --gap N     white space to keep between the holam and the accent, in font units (default 25)
    --up-only   only lift the accent (by default it is lifted or moved right, whichever is less)
    --letters HEX,..  the letters to do this for (default 05D5, vav). The Italic also does gimel,
                zayin, yod and nun, which are narrow there: 05D5,05D2,05D6,05D9,05E0
    --side      the old behaviour: move the holam left and leave the accent alone

EXAMPLE (from the repository root)
    fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
    fontforge -lang=py -script family/source/build.py --config family/source/build-config-bold.json
    python3 family/source/features/hebrew/gen_vav_holam.py family/source/features/hebrew/vav-holam.fea \\
        family/build/EruditioRegular.otf family/build/EruditioBold.otf
    then build both again.

    Run it again after moving the holam's anchor on vav, or changing an accent that can sit on top
    of a vav. Running it twice in a row gives the same file.

WHAT IT DOES
    The holam on vav (holam male, and holam haser for vav) sits over the middle of the vav's
    head. Some accents sit on top of the vav too (segolta, zaqef qatan, gershayim, the upper dot
    ...), and these would touch the holam. The holam is a vowel and keeps its place; the accent
    makes room. For every mark that can sit on top of a vav, this script places the holam and the
    mark where the font puts them, and where they come within GAP of each other it moves the
    accent, in steps of 5 units, just far enough: up, or right (beside the holam, as a shin dot
    sits beside it), whichever is the shorter move, up when they are equal. Only in the mkmk
    feature, only on a vav that also carries a holam; everywhere else the accent stays put.
"""
import argparse
import sys
import numpy as np
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen

VAV = 0x05D5
HOLAMS = (0x05B9, 0x05BA)


def parse():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument('out', nargs='?'); ap.add_argument('fonts', nargs='*'); ap.add_argument('--gap', type=float, default=25); ap.add_argument('--side', action='store_true'); ap.add_argument('--up-only', action='store_true')
    ap.add_argument('--letters', default='05D5')
    ap.add_argument('-h', '--help', action='store_true')
    a = ap.parse_args()
    if a.help or not a.fonts: print(__doc__); sys.exit(0 if a.help else 2)
    return a


class Pts(BasePen):
    def __init__(self, gs): super().__init__(gs); self.p = []; self.cur = None
    def _moveTo(self, p): self.cur = p; self.p.append(p)
    def _lineTo(self, p):
        a, b = np.array(self.cur), np.array(p); self.p += [tuple(a + (b - a) * t) for t in np.linspace(0, 1, 12)]; self.cur = p
    def _curveToOne(self, c1, c2, p):
        a, b, c, d = map(np.array, (self.cur, c1, c2, p))
        self.p += [tuple((1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c + t**3*d) for t in np.linspace(0, 1, 24)]; self.cur = p


class Font:
    def __init__(self, path):
        self.tt = TTFont(path); self.gs = self.tt.getGlyphSet(); self.order = self.tt.getGlyphOrder()
        self.cmap = self.tt.getBestCmap(); self.hb = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
        self.cache = {}

    def ink(self, name):
        if name not in self.cache:
            p = Pts(self.gs); self.gs[name].draw(p); self.cache[name] = np.array(p.p) if p.p else np.zeros((0, 2))
        return self.cache[name]

    def placed(self, text, want):
        """ink of the glyph for code point `want`, where the font puts it in `text`"""
        b = hb.Buffer(); b.add_str(text); b.direction = 'rtl'; b.script = 'Hebr'; hb.shape(self.hb, b, {})
        x = 0; name = self.cmap[want]
        for i, p in zip(b.glyph_infos, b.glyph_positions):
            if self.order[i.codepoint] == name: return self.ink(name) + [x + p.x_offset, p.y_offset]
            x += p.x_advance
        return None


def gap(a, b):
    if not len(a) or not len(b): return 1e9
    return float(np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(-1)).min())


def main():
    a = parse(); fonts = [Font(p) for p in a.fonts]; letters = [int(h, 16) for h in a.letters.split(',')]
    texts = [rules_for(a, fonts, u) for u in letters]
    # further letters: the same file text with names of their own, without the opening comment
    for i, u in enumerate(letters):
        if u != VAV: texts[i] = texts[i].replace('HebVavHolam', 'Heb%04XHolam' % u)
        if i: texts[i] = texts[i][texts[i].index('@'):]
    open(a.out, 'w').write('\n'.join(texts)); print('wrote', a.out)


def rules_for(a, fonts, VAV):
    marks = sorted(u for u in range(0x0591, 0x05C8) if all(u in f.cmap for f in fonts) and u not in HOLAMS
                   and u not in (0x05BE, 0x05C0, 0x05C3, 0x05C6))
    moves = {}                                    # mark code point -> move (holam left, or accent (dx, dy))
    up, right = {}, {}
    for u in marks:
        need = 0
        for f in fonts:
            m = f.placed(chr(VAV) + chr(u), u)
            if m is None or not len(m) or m[:, 1].min() < 300: continue      # only marks on top of the vav
            for h in HOLAMS:
                ho = f.placed(chr(VAV) + chr(h), h)
                d = 0
                if a.side:
                    while gap(ho - [d, 0], m) < a.gap and d < 300: d += 5
                    need = max(need, d)
                else:
                    while gap(ho, m + [0, d]) < a.gap and d < 300: d += 5
                    up[u] = max(up.get(u, 0), d); d = 0
                    while gap(ho, m + [d, 0]) < a.gap and d < 300: d += 5
                    right[u] = max(right.get(u, 0), d)
        if a.side and need: moves[u] = need
        if not a.side and up.get(u):
            moves[u] = (0, up[u]) if a.up_only or up[u] <= right[u] else (right[u], 0)
    by = {}
    for u, d in moves.items(): by.setdefault(d, []).append(u)
    name = lambda u: fonts[0].cmap[u]
    holams = ' '.join(name(h) for h in HOLAMS)
    v = name(VAV)
    allm = ' '.join(name(u) for u in sorted(moves))
    out = ['# Generated by gen_vav_holam.py: do not edit by hand; run that script instead.']
    if a.side:
        out += ['# A holam on vav sits over the middle of the head; where an accent on top of the vav would',
                '# come within %g units of it, the holam moves left just far enough.' % a.gap]
    else:
        out += ['# A holam on vav sits over the middle of the head and keeps its place; where an accent on',
                '# top of the vav would come within %g units of it, the accent moves up or right just far enough.' % a.gap]
    out += ['languagesystem DFLT dflt;', 'languagesystem hebr dflt;', '',
            '@HebVavHolam = [%s];' % holams,
            '@HebVavHolamFilter = [%s %s];' % (holams, allm),
            '@HebVavHolamOther = [%s];' % allm]
    tag = lambda d: ('%d' % d) if a.side else ('%d_%d' % d)
    for d in sorted(by): out.append('@HebVavHolamClash_%s = [%s];' % (tag(d), ' '.join(name(u) for u in sorted(by[d]))))
    out.append('')
    if a.side:
        for d in sorted(by): out.append('lookup HebVavHolamMove_%d { pos @HebVavHolam <%d 0 0 0>; } HebVavHolamMove_%d;' % (d, -d, d))
    else:
        for d in sorted(by): out.append('lookup HebVavHolamMove_%s { pos @HebVavHolamClash_%s <%d %d 0 0>; } HebVavHolamMove_%s;' % (tag(d), tag(d), d[0], d[1], tag(d)))
    out += ['', 'lookup HebVavHolam {', '  lookupflag UseMarkFilteringSet @HebVavHolamFilter;']
    o = '@HebVavHolamOther'
    for d in sorted(by, key=lambda d: -(d if a.side else max(d))):  # biggest move first; a second mark may stand between
        H, C, L = '@HebVavHolam', '@HebVavHolamClash_%s' % tag(d), 'HebVavHolamMove_%s' % tag(d)
        if a.side:
            rules = ["%s %s' lookup %s %s" % (v, H, L, C), "%s %s' lookup %s %s %s" % (v, H, L, o, C),
                     "%s %s %s' lookup %s" % (v, C, H, L), "%s %s %s %s' lookup %s" % (v, C, o, H, L),
                     "%s %s %s %s' lookup %s" % (v, o, C, H, L)]
        else:
            rules = ["%s %s %s' lookup %s" % (v, H, C, L), "%s %s %s %s' lookup %s" % (v, H, o, C, L),
                     "%s %s' lookup %s %s" % (v, C, L, H), "%s %s' lookup %s %s %s" % (v, C, L, o, H),
                     "%s %s %s' lookup %s %s" % (v, o, C, L, H)]
        out += ['  pos %s;' % r for r in rules]
    out += ['} HebVavHolam;', '', 'feature mkmk {', '  script hebr;', '  lookup HebVavHolam;', '} mkmk;', '']
    print('U+%04X: %d marks %s (%s)' % (VAV, len(moves), 'move its holam left' if a.side else
          'move clear of its holam', ', '.join('%s by %s' % (name(u), d if a.side else
          ('up %d' % d[1] if d[1] else 'right %d' % d[0])) for u, d in sorted(moves.items()))))
    return '\n'.join(out)


if __name__ == '__main__':
    main()
