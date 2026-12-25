#!/usr/bin/env python3
"""gen_ayin_clear.py - write ayin-clear.fea, which moves the vowels next to an ayin out of the way of its tail.

USAGE
    python3 gen_ayin_clear.py BUILT.otf OUT.fea [--gap N]
    python3 gen_ayin_clear.py -h

    BUILT.otf   a font built from EruditioRegular.sfd (its outlines and its mark placement are read)
    OUT.fea     where to write the feature file (normally this folder's ayin-clear.fea)
    --gap N     white space to keep between the ayin and the moved mark, in font units (default 40)

EXAMPLE (from the repository root)
    fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
    python3 family/source/features/hebrew/gen_ayin_clear.py \\
        family/build/EruditioRegular.otf family/source/features/hebrew/ayin-clear.fea
    fontforge -lang=py -script family/source/build.py --config family/source/build-config.json

    Run it again after changing the ayin, its spacing (hebrew_spacing.py), a letter that can follow
    it, or below-pairs.fea. Running it twice in a row gives the same file.

WHAT IT DOES
    The consonants are set first and the vowels make room for them, as in the Bomberg Bibles.
    Ayin's tail reaches below the line toward the next letter, so with ayin set close, a vowel or
    below accent under a narrow next letter (gimel, vav, zayin, yod, nun, qof ...) would touch it.
    For every letter and every one or two below marks on it, this script measures the marks where
    below-pairs.fea leaves them and, where they come within GAP of the tail, moves them left just
    far enough, in the mkmk feature, only after an ayin. Marks under wider letters are not moved.
    A move never takes a mark into its own letter's descender: where a vowel and an accent cannot
    stand side by side between the tail and qof's descender, the vowel keeps the place it has when
    it is alone and the accent goes centred below it, as under the narrow letters.

    The short ayin (uni05E2.short, the designer's alternate with a shorter foot, as in the Bomberg and
    Plantin Bibles) is the ayin before another letter wherever the text is pointed: ccmp puts it in
    when a letter follows (skipping marks), and puts the regular ayin back when neither the ayin nor
    that letter carries a mark, so unpointed text keeps the long tail throughout. The long tail also
    stays at the end of a word (before a space, maqaf or sof pasuq). The moves are generated for the
    short ayin only: the regular one is never followed by a letter with marks. ss01 and salt put the
    short ayin in everywhere, by hand.

    It also moves a holam on the ayin to the right where it would touch a mark on top of the next
    letter (a shin dot, a zinor or another accent): the holam is a vowel, the shin dot belongs to
    the consonant.
"""
import argparse
import sys
from itertools import permutations


def parse():
    if len(sys.argv) == 1 or sys.argv[1] in ("-h", "--help"):
        print(__doc__); sys.exit(0 if len(sys.argv) > 1 else 2)
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("font"); ap.add_argument("out"); ap.add_argument("--gap", type=int, default=40)
    return ap.parse_args()


a = parse()
import numpy as np
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation

tt = TTFont(a.font); gs = tt.getGlyphSet(); cmap = tt.getBestCmap()
hbfont = hb.Font(hb.Face(hb.Blob.from_file_path(a.font)))
STACK_GAP = 30                             # between a vowel and an accent set below it
SC = 0.25                                  # pixels per font unit for the measurements
AYIN, HOLAM = cmap[0x05E2], cmap[0x05B9]
SHORT = "uni05E2.short"                    # the alternate ayin with a shorter foot
BELOW = [cmap[u] for u in (0x05B0, 0x05B1, 0x05B2, 0x05B3, 0x05B4, 0x05B5, 0x05B6, 0x05B7, 0x05B8,
                           0x05BB, 0x05C7, 0x05C5, 0x0591, 0x05A2, 0x0596, 0x059B, 0x05A3, 0x05A4, 0x05A5, 0x05A6,
                           0x05A7, 0x05AA, 0x05BD) if u in cmap]
ABOVE = [cmap[u] for u in list(range(0x0592, 0x05AF)) + [0x05C1, 0x05C2, 0x05C4]
         if u in cmap and cmap[u] not in BELOW and u not in (0x059A, 0x05AD)]   # yetiv, dehi: below, placed by below-pairs.fea
LETTERS = [u for u in list(range(0x05D0, 0x05EB)) + list(range(0x05F0, 0x05F3)) + list(range(0xFB1D, 0xFB50))
           if u in cmap and u != 0xFB1E]
CHAR = {g: chr(u) for u, g in cmap.items()}


class Poly(BasePen):
    def __init__(self):
        super().__init__(gs); self.polys = []; self.cur = []
    def _moveTo(self, p): self.cur = [p]
    def _lineTo(self, p): self.cur.append(p)
    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for t in np.linspace(0, 1, 16)[1:]:
            self.cur.append(tuple((1-t)**3*np.array(p0) + 3*(1-t)**2*t*np.array(p1)
                                  + 3*(1-t)*t*t*np.array(p2) + t**3*np.array(p3)))
    def _closePath(self): self.polys.append(self.cur); self.cur = []
    _endPath = _closePath


_prof = {}
def profile(g, dilate=0):
    """Per row of the glyph (keyed by y in units, SC-pixel rows): (leftmost x, rightmost x) of its ink."""
    if (g, dilate) in _prof:
        return _prof[(g, dilate)]
    p = Poly(); gs[g].draw(p)
    OX, OY, W, H = 1200, 1200, 3200, 2400
    im = Image.new("1", (int(W*SC), int(H*SC)), 0); d = ImageDraw.Draw(im)
    for poly in p.polys:
        if len(poly) > 2:
            d.polygon([((OX+x)*SC, (OY-y)*SC) for x, y in poly], fill=1)
    m = np.array(im)
    if dilate:
        r = int(round(dilate*SC)); yy, xx = np.mgrid[-r:r+1, -r:r+1]
        m = binary_dilation(m, structure=(xx*xx + yy*yy) <= r*r)
    out = {}
    for row in np.where(m.any(1))[0]:
        xs = np.where(m[row])[0]
        out[int(round(OY - row/SC))] = (xs[0]/SC - OX, xs[-1]/SC - OX)
    _prof[(g, dilate)] = out
    return out


def shape(text):
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); hb.shape(hbfont, b)
    x = 0; out = []
    for i, p in zip(b.glyph_infos, b.glyph_positions):
        out.append((tt.getGlyphName(i.codepoint), x + p.x_offset, p.y_offset)); x += p.x_advance
    return out, x


def row(y):
    """The profile row nearest y: rows are 1/SC units apart, so a mark offset by a y that is not
    a multiple of that (the shin dot at -30) still meets the rows of the other glyph."""
    return int(round(y * SC) / SC)


def overlap(right_g, rx, ry, left_g, lx, ly, gap):
    """How far left_g (placed at lx,ly) must move left to keep gap units from right_g (at rx,ry)."""
    R = profile(right_g, gap); L = profile(left_g); need = 0
    for y, (lo, hi) in L.items():
        r = R.get(row(y + ly - ry))
        if r is not None:
            need = max(need, (lx + hi) - (rx + r[0]) + 1)
    return int(np.ceil(need / 5.0) * 5) if need > 0 else 0


def room(base_g, bx, g, x, y, gap):
    """How far mark g (at x,y) can move left before it comes within gap of a part of its letter
    to its left (qof's descender); a large number if nothing is there."""
    B = profile(base_g, gap); M = profile(g); free = 10**6
    for yy, (lo, hi) in M.items():
        b = B.get(row(yy + y))
        if b is not None and b[1] < x + lo + gap:          # the letter's ink is left of the mark
            free = min(free, (x + lo) - (bx + b[1]))
    return max(0, int(free // 5 * 5))


# ---- below marks of the next letter vs ayin's tail -------------------------------------------
VOWELS = {cmap[u] for u in (0x05B0, 0x05B1, 0x05B2, 0x05B3, 0x05B4, 0x05B5, 0x05B6, 0x05B7, 0x05B8,
                            0x05BB, 0x05C7, 0x05C5) if u in cmap}
DOUBLE = {(cmap[x], cmap[y]) for x, y in permutations((0x05B8, 0x05B7, 0x05B4, 0x05B0), 2)}


def possible(ms):
    """One vowel with a meteg or below accent, two accents, or a double vowel (see gen_double_vowels.py)."""
    v = [m for m in ms if m in VOWELS]
    return len(v) <= 1 or tuple(ms) in DOUBLE


def bounds(g):
    pen = BoundsPen(gs); gs[g].draw(pen); return pen.bounds


def base_anchor(base, mark):
    """(x, y) of base's attachment point for mark, from the font's mark-to-base lookups."""
    for lk in tt["GPOS"].table.LookupList.Lookup:
        for st in lk.SubTable:
            st = st.ExtSubTable if lk.LookupType == 9 else st
            if getattr(st, "LookupType", lk.LookupType) != 4 or not hasattr(st, "MarkCoverage"):
                continue
            if mark in st.MarkCoverage.glyphs and base in st.BaseCoverage.glyphs:
                cls = st.MarkArray.MarkRecord[st.MarkCoverage.glyphs.index(mark)].Class
                anc = st.BaseArray.BaseRecord[st.BaseCoverage.glyphs.index(base)].BaseAnchor[cls]
                return anc.XCoordinate, anc.YCoordinate
    return None


def below_moves(ayin):
    """(base, marks in order) -> {mark: (dx, dy)} for the letter after this ayin; and the set of
    keys where an accent had to go below the vowel."""
    rules, stacked = {}, set()
    for u in LETTERS:
        for n in (1, 2):
            for ms in filter(possible, permutations(BELOW, n)):
                out, w = shape(chr(u) + "".join(CHAR[m] for m in ms))
                base = [g for g, _, _ in out if g not in BELOW]
                marks = [(g, x, y) for g, x, y in out if g in BELOW]
                if len(base) != 1 or len(marks) != n:
                    continue
                need = max(overlap(ayin, w, 0, g, x, y, a.gap) for g, x, y in marks)
                if not need:
                    continue
                bx = [x for g, x, y in out if g == base[0]][0]
                s = min(need, min(room(base[0], bx, g, x, y, a.gap // 2) for g, x, y in marks))
                moves = {g: (-s, 0) for g, _, _ in marks}
                key = (base[0], tuple(g for g, _, _ in marks))
                touch = s < need and max(overlap(ayin, w, 0, g, x - s, y, 10) for g, x, y in marks) > 0
                if touch and n == 2 and key[1] not in DOUBLE:
                    # no room side by side between the tail and the letter's descender (qof): the vowel
                    # (or the first accent) stays where it stands alone, the other goes centred below it
                    up = next((m for m in marks if m[0] in VOWELS), marks[0]); lo = [m for m in marks if m is not up][0]
                    o1, w1 = shape(chr(u) + CHAR[up[0]])
                    ux, uy = [(x, y) for g, x, y in o1 if g == up[0]][0]
                    ux -= min(overlap(ayin, w1, 0, up[0], ux, uy, a.gap), room(base[0], bx, up[0], ux, uy, a.gap // 2))
                    U, L = bounds(up[0]), bounds(lo[0])
                    lx = ux + (U[0] + U[2]) / 2 - (L[0] + L[2]) / 2
                    ly = uy + U[1] - STACK_GAP - L[3]
                    moves = {up[0]: (ux - up[1], uy - up[2]), lo[0]: (round(lx - lo[1]), round(ly - lo[2]))}
                    stacked |= {key, (key[0], key[1][::-1])}
                if any(mv != (0, 0) for mv in moves.values()):
                    for order in (key[1], key[1][::-1]):           # Word keeps the typed order: both
                        rules[(key[0], order)] = moves
    return rules, stacked


def holam_moves(ayin):
    """(base, above mark) -> how far right a holam on this ayin must move."""
    out, _ = shape("\u05E2\u05B9")
    hx, hy = [(x, y) for g, x, y in out if g == HOLAM][0]
    ax = [x for g, x, y in out if g == AYIN][0]
    if ayin != AYIN:                                   # same mark, the other ayin's attachment point
        (x0, y0), (x1, y1) = base_anchor(AYIN, HOLAM), base_anchor(ayin, HOLAM)
        hx, hy = hx + x1 - x0, hy + y1 - y0
    rules = {}
    for u in LETTERS:
        for m in ABOVE:
            out, w = shape(chr(u) + CHAR[m])
            base = [g for g, _, _ in out if g not in ABOVE]
            mk = [(g, x, y) for g, x, y in out if g == m]
            if len(base) != 1 or not mk:
                continue
            g, x, y = mk[0]
            # the next letter sits to the left of the ayin: its origin is w units left of the ayin's
            s = overlap(HOLAM, hx - ax, hy, g, x - w, y, a.gap)
            if s:
                rules[(base[0], m)] = max(rules.get((base[0], m), 0), s)
    return rules


# the ayin that can stand before a pointed letter: the short one, where the font has it
AYINS = [SHORT] if SHORT in tt.getGlyphOrder() else [AYIN]
BELOW_R, HOLAM_R, STACKED = {}, {}, {}
for ay in AYINS:
    BELOW_R[ay], STACKED[ay] = below_moves(ay)
    HOLAM_R[ay] = holam_moves(ay)

def factor(items, dims):
    """Rules that take the same moves, as few rules over glyph classes as cover exactly them.
    items: tuples of glyph names, one per position; dims: the order in which positions are merged.
    Tuples that differ only in one position become one, with a class there; the classes' products
    never overlap, so no text is matched by two of the rules."""
    groups = {tuple(frozenset([g]) for g in t) for t in items}
    for d in dims + dims:
        merged = {}
        for t in groups:
            merged.setdefault(t[:d] + t[d + 1:], []).append(t[d])
        groups = {k[:d] + (frozenset().union(*v),) + k[d:] for k, v in merged.items()}
    return sorted(groups, key=lambda t: [sorted(c) for c in t])


def cls(names):
    return next(iter(names)) if len(names) == 1 else "[" + " ".join(sorted(names)) + "]"


# ---- write -----------------------------------------------------------------------------------
o = ["# Generated by gen_ayin_clear.py: do not edit by hand; run that script instead.",
     "# After an ayin: below marks of the next letter move left, clear of the ayin's tail;",
     "# a holam on the ayin moves right, clear of a mark on top of the next letter.",
     "# The short ayin replaces the ayin only where nothing else leaves the marks side by side.",
     "languagesystem DFLT dflt;", "languagesystem hebr dflt;", "",
     "@HebAyinBelow = [" + " ".join(BELOW) + "];",
     "@HebAyinAbove = [" + " ".join([HOLAM] + ABOVE) + "];",
     "@HebAyinAboveOther = [" + " ".join(ABOVE) + "];",
     "@HebAyins = [" + " ".join(AYINS) + "];", ""]
if SHORT in AYINS:
    MARKS = [cmap[u] for u in list(range(0x0591, 0x05C8)) + [0xFB1E] if u in cmap and u not in (0x05BE, 0x05C0, 0x05C3, 0x05C6)]
    PLAIN = [cmap[u] for u in list(range(0x05D0, 0x05EB)) + list(range(0x05F0, 0x05F3)) + list(range(0xFB20, 0xFB2A)) if u in cmap] + [SHORT]
    POINTED = [cmap[u] for u in [0xFB1D, 0xFB1F] + list(range(0xFB2A, 0xFB4F)) if u in cmap]   # letters with a point built in
    o += ["@HebAyinPlainLetters = [" + " ".join(PLAIN) + "];",
          "@HebAyinNextLetters = [@HebAyinPlainLetters " + " ".join(POINTED) + "];",
          "@HebAyinPointing = [" + " ".join(MARKS) + "];", "",
          f"lookup HebAyinToShort {{ sub {AYIN} by {SHORT}; }} HebAyinToShort;",
          f"lookup HebAyinToLong {{ sub {SHORT} by {AYIN}; }} HebAyinToLong;", "",
          "# before another letter, whatever marks come between: the short ayin",
          "lookup HebAyinBeforeLetter {", "  lookupflag IgnoreMarks;",
          f"  sub {AYIN}' lookup HebAyinToShort @HebAyinNextLetters;", "} HebAyinBeforeLetter;", "",
          "# unless neither the ayin nor that letter is pointed (unpointed text): the regular ayin again",
          "lookup HebAyinUnpointed {",
          f"  ignore sub {SHORT}' @HebAyinPlainLetters @HebAyinPointing;",
          f"  sub {SHORT}' lookup HebAyinToLong @HebAyinPlainLetters;", "} HebAyinUnpointed;", "",
          "feature ccmp {", "  script DFLT;", "  lookup HebAyinBeforeLetter;", "  lookup HebAyinUnpointed;",
          "  script hebr;", "  lookup HebAyinBeforeLetter;", "  lookup HebAyinUnpointed;", "} ccmp;", "",
          "# the short ayin everywhere, by hand: Word, Font > Advanced > Stylistic sets 1 (or a program's",
          "# stylistic alternates). Its own lookup, after the ccmp ones, so they cannot undo it.",
          f"lookup HebAyinShortByHand {{ sub {AYIN} by {SHORT}; }} HebAyinShortByHand;",
          "feature ss01 {", "  script DFLT;", "  lookup HebAyinShortByHand;", "  script hebr;", "  lookup HebAyinShortByHand;", "} ss01;",
          "feature salt {", "  script DFLT;", "  lookup HebAyinShortByHand;", "  script hebr;", "  lookup HebAyinShortByHand;", "} salt;", ""]
MOVES = sorted({mv for ay in AYINS for d in BELOW_R[ay].values() for mv in d.values()})
nm = lambda mv: f"HebAyinMove_{mv[0]}_{mv[1]}".replace("-", "m")
for mv in MOVES:
    o.append(f"lookup {nm(mv)} {{ pos @HebAyinBelow <{mv[0]} {mv[1]} 0 0>; }} {nm(mv)};")
for s in sorted({v for ay in AYINS for v in HOLAM_R[ay].values()}):
    o.append(f"lookup HebAyinHolamRight_{s} {{ pos {HOLAM} <{s} 0 0 0>; }} HebAyinHolamRight_{s};")
# One lookup for the marks after either ayin: a rule matches only with as many of the ayin's own
# below marks between as it names (k), and rules with two marks come before those with one.
o += ["", "lookup HebAyinNext {", "  lookupflag UseMarkFilteringSet @HebAyinBelow;"]
for k in (2, 1, 0):                                # the ayin's own below marks, if any, come between
    own = " @HebAyinBelow" * k
    for n in (2, 1):
        bymove = {}                                # moves -> (ayin, letter, marks...)
        for ay in AYINS:
            for (base, ms), mv in BELOW_R[ay].items():
                if len(ms) == n:
                    for b in ([base, SHORT] if base == AYIN and SHORT in AYINS else [base]):   # a next ayin may be short
                        bymove.setdefault(tuple(mv[m] for m in ms), []).append((ay, b) + ms)
        for mvs, items in sorted(bymove.items()):
            for t in factor(items, list(range(n + 1, -1, -1))):
                marked = " ".join(f"{cls(c)}' lookup {nm(v)}" if v != (0, 0) else f"{cls(c)}'"
                                  for c, v in zip(t[2:], mvs))
                o.append(f"  pos {cls(t[0])}{own} {cls(t[1])} {marked};")
o += ["} HebAyinNext;", "", "lookup HebAyinHolam {", "  lookupflag UseMarkFilteringSet @HebAyinAbove;"]
byshift = {}                                       # move -> (ayin, letter, mark on the letter)
for ay in AYINS:
    for (base, m), sh in HOLAM_R[ay].items():
        for b in ([base, SHORT] if base == AYIN and SHORT in AYINS else [base]):
            byshift.setdefault(sh, []).append((ay, b, m))
for sh, items in sorted(byshift.items()):
    for ay, base, m in [tuple(cls(c) for c in t) for t in factor(items, [2, 1, 0])]:
        for pre, post in (("", ""), ("", " @HebAyinAboveOther"), (" @HebAyinAboveOther", "")):
            o.append(f"  pos {ay}{pre} {HOLAM}' lookup HebAyinHolamRight_{sh}{post} {base} {m};")
            if not pre and not post:
                o.append(f"  pos {ay} {HOLAM}' lookup HebAyinHolamRight_{sh} {base} @HebAyinAboveOther {m};")
o += ["} HebAyinHolam;", "", "feature mkmk {", "  script hebr;", "  lookup HebAyinNext;",
      "  lookup HebAyinHolam;", "} mkmk;", ""]
open(a.out, "w").write("\n".join(o))
print(f"below-mark rules {sum(len(BELOW_R[ay]) for ay in AYINS)}, holam rules {sum(len(HOLAM_R[ay]) for ay in AYINS)}")
