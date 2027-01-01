#!/usr/bin/env python3
r"""gen_kern.py - write the kerning a weight of Eruditio uses, from its kerning sources.

USAGE
    python3 gen_kern.py --style STYLE [--out FILE.fea] [options]
    python3 gen_kern.py FONT.otf --out FILE.fea [--source FILE ...] [--letters-like FONT] [options]
    python3 gen_kern.py -h

    --style STYLE    Regular, Italic, Bold or BoldItalic: reads fonts/draft/Eruditio-STYLE.otf and the
                     style's sources, and writes kern-STYLE.fea in this folder (or --out)
    FONT.otf         a built font to kern (only its outlines and advance widths are read;
                     whatever kerning it already has is ignored)
    --out FILE.fea   where to write the kerning
    --source FILE    a kerning source in this folder, once per file (default: the style's, or
                     kern.fea, kern-stored.fea and kern-spacing.fea)
    --clearance N    the closest two kerned letters may come, in font units (default 45)
    --min N          drop pairs smaller than N units (default 10)
    --punct F        how far punctuation tucks under T V W Y P F, 0 to 1 (default 0.5)
    --separate N     the closest a letter may come to a bracket, quote, ? ! or * (default 30)
    --letters-like FONT  kern apart letters that touch here but not in FONT, the lighter weight
                     (--style BoldItalic uses the Italic)
    --letters N      the closest two phonetic letters may come, and with --letters-like any two (default 15)
    --figures N      the closest a proportional figure may come to another, a sign or a lowercase letter (default 20)
    --report         also print the pairs the clearance and separation changed most, and a summary

CHEAT SHEET (from the repository root)
    after changing a kerning source or an outline:
        sources/build.sh --draft
        for s in Regular Italic Bold BoldItalic; do
            python3 sources/features/common/gen_kern.py --style $s
        done
        sources/build.sh
    try another clearance without touching the sources:
        python3 sources/features/common/gen_kern.py --style Regular --clearance 60 --out /tmp/kern-test.fea --report

SOURCES (edit these, never the generated files)
    kern.fea                 pair kerning from Crimson's feature file (Latin, Greek, Cyrillic)
    kern-stored.fea          the class kerning that was stored in the Regular and Bold masters
    kern-spacing.fea         stem-to-round lowercase pairs (no, he, on, bo), which the long foot
                             serifs leave loose; uses kern-stored.fea's classes
    kern-stored-italic.fea   the class kerning that was stored in the Italic master
    kern-italic-added.fea    Italic pairs for L, F and P, which the Italic's own kerning lacks
    kern-italic-fitted.fea   the other pairs Regular kerns and the Italic did not, fitted to the Italic's
                             outlines; written by fit_italic.py (run that again rather than edit it)
    kern-bolditalic-fitted.fea  the same, for the Bold Italic
    kern-optical-STYLE.fea   corrections of lowercase pairs that stand out as loose or tight (au, ly, co),
                             one file per style; {a c} in them means a and c with all their accents
    Every pair gets the sum of its style's sources: see STYLES in this file.

WHAT IT DOES, IN ORDER
    1. Adds the sources together, pair by pair, reading each the way HarfBuzz applies it
       (in a lookup, the first subtable that covers the left glyph decides).
    2. Accented letters that have no kerning on one side (often those named by code, such as
       oogonek or uni022B) take their base letter's kerning on that side (kerning after a
       slash does not count).  The two- and
       three-em dashes, whose ends and side bearings are the em dash's, take its kerning.
       Greek and Cyrillic letters drawn exactly like a Latin letter (found by comparing the
       outlines and widths) take the Latin pair's value whenever both letters of the pair
       have such a twin: Cyrillic To is spaced like Latin To.
       Cyrillic and Greek small capitals, and Latin ones the sources do not kern, take the
       kerning of the Latin small capital they are drawn like, or else their capitals'
       kerning at 0.7 of its size. The capital eszett takes B's.
    3. Tabular figures (.tab, .tosf and zero.tab.zero) get no kerning, so columns of figures
       line up.
    4. A period, comma or ellipsis after T V W Y P F (and Greek Γ Τ Υ Ρ, Cyrillic Г Т Р У)
       moves toward the place where it would come as close to the letter as it comes to H with
       no kerning: --punct of the way (0.5 by default: halfway).
    5. Clearance: a pair whose outlines would come closer than N units is kerned less, just
       enough to keep N units between them (never more than it was kerned before, and a pair
       never gains positive kerning this way). This is what keeps accents clear of T, V, W
       and Y, and what fits the Bold to its own heavier letters.
    6. Drops every pair kerned by less than --min units (default 10, about 1% of the em:
       under a pixel at text sizes); a pair the clearance brings under it gets no kerning,
       except that two lowercase Latin letters keep what is left down to 6 units (wa, va).
    7. Separation: a letter (Latin, Greek or Cyrillic, accented ones and ligatures such as
       f_f included) followed by ) ] } ? ! * ' " ' or ", or preceded by ( [ { ¿ ¡ ' " ' or ",
       whose outlines would come closer than --separate units (default 30) is kerned apart,
       just enough to keep that distance: this is what keeps f) f? f" Q) (J and the like from
       touching, above all in the Italic. A push under --min units is left out unless the two
       would touch.
       With --letters-like FONT (the Bold Italic, against the Italic), letters of one script
       (and small capitals, and oldstyle figures) that come closer than --letters units
       (default 15) are kerned apart too, unless FONT sets the pair as close itself.
       Phonetic letters and signs (IPA) next to each other, a lowercase letter, a bracket or a
       slash are kerned apart to --letters units (default 15) in every style: their hooks and
       tails reach over the letter beside them.
       Proportional figures, lining and old-style, are kerned apart to --figures units (default 20)
       from each other, from signs such as ( - % and from lowercase letters: 7) 3. 12b.
    8. Comma: it takes the period's kerning after a letter (before step 4), and its tail is kept
       --clearance units from the tails of letters such as j and y.
    9. Quotation marks: the kerning of the curly marks with letters, figures, signs, period, comma
       and each other is worked out from the outlines alone; what the sources say about them is not
       used. The distances are the QUOTE_ values in this file: letters stand closer to the right
       single mark, which is also the apostrophe, than to the other marks. After a redesign of the
       marks (sources/masters/glyphs/signs/quotation_marks.py) run this again; nothing else is needed.
       The straight marks still follow the sources.
    10. Joins dashes: an em, two-em or three-em dash next to another is kerned until their
       ends overlap in one unbroken line. The liga feature already turns two or three em
       dashes into the long dashes; this closes longer runs, and programs with ligatures off.
    11. Writes one lookup for the letters and two for the quotation marks: glyph classes for the shared values, and single-glyph exceptions
       where steps 5 to 10 changed a pair. (fontTools then packs the table.)

The generated files are compiled by fontTools (sources/family.json lists them); the
outlines do not depend on them, so one regeneration after a build is enough.
"""
import argparse
import copy
import math
import os
import re
import sys
import unicodedata
from collections import defaultdict

import numpy as np
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
STEP = 4.0                       # profile row height, font units
Y0, Y1 = -400.0, 1200.0
NROW = int((Y1 - Y0) / STEP)
PUNCT_LEFT = ["T", "V", "W", "Y", "P", "F", "Gamma", "Tau", "Upsilon", "Rho",
              0x0413, 0x0422, 0x0420, 0x0423]          # Cyrillic by code: Г Т Р У
PUNCT_RIGHT = ["period", "comma", "ellipsis"]


# -- reading the two sources --------------------------------------------------------------
DEFAULT_SOURCES = ["kern.fea", "kern-stored.fea", "kern-spacing.fea"]
ITALIC = ["kern-stored-italic.fea", "kern-italic-added.fea"]
STYLES = {"Regular": DEFAULT_SOURCES + ["kern-optical-regular.fea"],
          "Bold": DEFAULT_SOURCES + ["kern-optical-bold.fea"],
          "Italic": ITALIC + ["kern-italic-fitted.fea", "kern-optical-italic.fea"],
          "BoldItalic": ITALIC + ["kern-bolditalic-fitted.fea", "kern-optical-bolditalic.fea"]}


def source_pairs(font_path, sources=DEFAULT_SOURCES):
    """{(left, right): value}: the sum of the source files (by default kern.fea,
    kern-stored.fea and kern-spacing.fea), as HarfBuzz applies them."""
    font = TTFont(font_path)
    if "GPOS" in font:
        del font["GPOS"]
    text = "\n".join(open(os.path.join(HERE, f), encoding="utf-8").read() for f in sources) + "\n"
    if "kern-stored.fea" in sources:
        text += "feature kern { lookup stored_kerning; } kern;\n"
    # FontForge accepts uniXXXX for a glyph with another name (the font has U-cy for U+0423);
    # fontTools does not, so such names are replaced by the font's own.
    names, cmap = set(font.getGlyphOrder()), font.getBestCmap()
    def family(m):                    # {c d}: c, d and their accented forms
        return "[" + " ".join(sorted(g for u, g in cmap.items() if unicodedata.normalize("NFD", chr(u))[0] in m.group(1).split())) + "]"
    text = re.sub(r"(?<=\s)\{((?:[A-Za-z] )*[A-Za-z])\}(?=\s)", family, text)
    def own(m):
        g = m.group(0)
        return g if g in names else cmap.get(int(m.group(1), 16), g)
    text = re.sub(r"(?<![\w.@])uni([0-9A-F]{4,6})(?![\w.])", own, text)
    addOpenTypeFeaturesFromString(font, text, filename=os.path.join(HERE, "kern.fea"), tables=["GPOS"])
    gpos = font["GPOS"].table
    lookups = set()
    for fr in gpos.FeatureList.FeatureRecord:
        if fr.FeatureTag == "kern":
            lookups |= set(fr.Feature.LookupListIndex)
    total = defaultdict(int)
    for li in sorted(lookups):
        for pair, v in lookup_pairs(gpos.LookupList.Lookup[li]).items():
            total[pair] += v
    return {k: v for k, v in total.items() if v}


def lookup_pairs(lookup):
    seen, blocked = {}, set()
    for st in lookup.SubTable:
        if lookup.LookupType == 9:
            st = st.ExtSubTable
        if st.Format == 1:
            for i, first in enumerate(st.Coverage.glyphs):
                if first in blocked:
                    continue
                for rec in st.PairSet[i].PairValueRecord:
                    v = getattr(rec.Value1, "XAdvance", 0) or 0
                    seen.setdefault((first, rec.SecondGlyph), v)
        else:
            c1, c2 = st.ClassDef1.classDefs, st.ClassDef2.classDefs
            by2 = defaultdict(list)
            for g, c in c2.items():
                by2[c].append(g)
            for first in st.Coverage.glyphs:
                if first in blocked:
                    continue
                row = st.Class1Record[c1.get(first, 0)].Class2Record
                for c, rec in enumerate(row):
                    v = getattr(rec.Value1, "XAdvance", 0) or 0
                    if c and v:
                        for second in by2[c]:
                            seen.setdefault((first, second), v)
                blocked.add(first)          # a covered left glyph stops the search here
    return {k: v for k, v in seen.items() if v}


# -- outlines --------------------------------------------------------------------------
class Flat(BasePen):
    def __init__(self, gs):
        super().__init__(gs); self.segs = []; self.cur = self.start = None

    def _moveTo(self, p): self.cur = self.start = p

    def _lineTo(self, p): self.segs.append((self.cur, p)); self.cur = p

    def _curveToOne(self, a, b, c):
        p0, A, B, C = map(np.array, (self.cur, a, b, c)); last = self.cur
        for t in np.linspace(0, 1, 17)[1:]:
            q = tuple((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * A + 3 * (1 - t) * t * t * B + t ** 3 * C)
            self.segs.append((last, q)); last = q
        self.cur = c

    def _closePath(self):
        if self.cur != self.start:
            self.segs.append((self.cur, self.start))


class Outlines:
    """Leftmost and rightmost ink of each glyph, per STEP-unit row."""
    def __init__(self, font):
        self.gs = font.getGlyphSet(); self.cache = {}

    def width(self, g): return self.gs[g].width

    def profile(self, g):
        if g not in self.cache:
            pen = Flat(self.gs); self.gs[g].draw(pen)
            L = np.full(NROW, np.inf); R = np.full(NROW, -np.inf)
            for (x0, y0), (x1, y1) in pen.segs:
                lo, hi = sorted((y0, y1))
                r0 = max(0, int((lo - Y0) // STEP)); r1 = min(NROW - 1, int((hi - Y0) // STEP))
                for r in range(r0, r1 + 1):
                    a, b = Y0 + r * STEP, Y0 + (r + 1) * STEP
                    if hi - lo < 1e-9:
                        xs = (x0, x1)
                    else:
                        ta = (max(a, lo) - y0) / (y1 - y0); tb = (min(b, hi) - y0) / (y1 - y0)
                        xs = (x0 + (x1 - x0) * ta, x0 + (x1 - x0) * tb)
                    L[r] = min(L[r], *xs); R[r] = max(R[r], *xs)
            self.cache[g] = (L, R)
        return self.cache[g]

    def grown_right(self, g, c):
        """rightmost ink, pushed out by c in every direction (a disc of radius c)."""
        key = (g, "D", c)
        if key not in self.cache:
            L, R = self.profile(g); D = np.full(NROW, -np.inf); m = int(math.ceil(c / STEP))
            for j in range(-m, m + 1):
                dy = j * STEP
                if abs(dy) > c:
                    continue
                sh = np.full(NROW, -np.inf)
                if j >= 0:
                    sh[:NROW - j] = R[j:]
                else:
                    sh[-j:] = R[:NROW + j]
                D = np.maximum(D, sh + math.sqrt(c * c - dy * dy))
            self.cache[key] = D
        return self.cache[key]

    def kern_for(self, left, right, c):
        """the kern at which the two outlines are c apart (None if they share no rows)."""
        D = self.grown_right(left, c); L, _ = self.profile(right)
        d = D - L
        d = d[np.isfinite(d)]
        return None if not len(d) else float(d.max()) - self.width(left)

    def gap(self, left, right, kern=0):
        """closest approach of the two outlines (approximate, by rows)."""
        lo, hi = 0.0, 400.0
        for _ in range(25):
            m = (lo + hi) / 2; k = self.kern_for(left, right, m)
            if k is None:
                return None
            if k <= kern:
                lo = m
            else:
                hi = m
        return lo


# -- steps 2 and 3 ------------------------------------------------------------------------
def accent_bases(font):
    cmap = font.getBestCmap(); out = {}
    for u, g in cmap.items():
        d = unicodedata.normalize("NFD", chr(u))
        if len(d) > 1 and ord(d[0]) in cmap and cmap[ord(d[0])] != g:
            out[g] = cmap[ord(d[0])]
    names = set(font.getGlyphOrder())
    for g, b in list(out.items()):
        if g + ".sc" in names and b + ".sc" in names and unicodedata.name(chr(next(u for u in cmap if cmap[u] == g)), "").startswith("LATIN"):
            out[g + ".sc"] = b + ".sc"
    return out


LONG_DASHES = {"uni2E3A": "emdash", "uni2E3B": "emdash"}


def inherit(pairs, bases):
    lefts = defaultdict(dict); rights = defaultdict(dict)
    for (l, r), v in pairs.items():
        lefts[l][r] = v; rights[r][l] = v
    kerned = {r for l, r in pairs if l != "slash"}   # the slash's own rules name every accented letter
    out = dict(pairs); added = 0
    for g, b in bases.items():
        if g not in lefts and b in lefts:
            for r, v in lefts[b].items():
                out.setdefault((g, r), v); added += 1
        if g not in kerned and b in rights:
            for l, v in rights[b].items():
                out.setdefault((l, g), v); added += 1
    # pairs of two accented letters whose bases are kerned
    for gl, bl in bases.items():
        if gl in lefts:
            continue
        for gr, br in bases.items():
            if gr not in kerned and (bl, br) in pairs:
                out.setdefault((gl, gr), pairs[(bl, br)]); added += 1
    return out, added


def twins(font):
    """{Greek or Cyrillic glyph: the Latin glyph with the same outline and width}"""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    gs = font.getGlyphSet(); latin = defaultdict(list); other = []
    for u, g in sorted(font.getBestCmap().items()):
        script = unicodedata.name(chr(u), "").split(" ")[0]
        if u in PHONETIC:                      # ʋ is drawn as υ, but has no kerning of its own to give it
            continue
        if script not in ("LATIN", "GREEK", "CYRILLIC") or not unicodedata.category(chr(u)).startswith("L"):
            continue
        pen = DecomposingRecordingPen(gs); gs[g].draw(pen)
        pts = np.array([p for _, a in pen.value for p in a])
        if not len(pts):
            continue
        sig = np.array([np.sort(pts[:, 0]), np.sort(pts[:, 1])]); key = (gs[g].width, len(pts))
        if script == "LATIN":
            latin[key].append((g, sig))
        else:
            other.append((g, key, sig))
    out = {}
    for g, key, sig in other:
        for l, s2 in latin[key]:
            if l != g and np.abs(sig - s2).max() < 0.1:
                out[g] = l; break
    return out


SMALL = 0.7   # a small capital's size beside its capital

def small_capitals(pairs, font):
    """kerning for the Cyrillic and Greek small capitals, and for Latin ones without any: that of the Latin small capitals they are
    drawn like, else their capitals' kerning at the small capitals' size"""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    cmap = font.getBestCmap(); names = set(font.getGlyphOrder()); gs = font.getGlyphSet()
    def drawing(g):
        pen = DecomposingRecordingPen(gs); gs[g].draw(pen); return (gs[g].width, str(pen.value))
    latin, other = {}, {}
    kerned = {g for pair in pairs for g in pair}
    for u, g in cmap.items():
        sc = g + ".sc"
        if sc not in names:
            continue
        kind = unicodedata.name(chr(u), "").split(" ")[0]
        if kind == "LATIN" and sc in kerned:
            latin.setdefault(drawing(sc), sc)
        elif chr(u).islower():
            other[sc] = cmap.get(ord(chr(u).upper())) if len(chr(u).upper()) == 1 else None
    twin = {sc: latin[d] for sc in other for d in [drawing(sc)] if d in latin}
    out = dict(pairs)
    caps = {g for u, g in cmap.items() if chr(u).isupper()}
    lat = defaultdict(list); cap = defaultdict(list)
    for sc, t in twin.items(): lat[t].append(sc)
    for sc, c in other.items():
        if c: cap[c].append(sc)
    for (l, r), v in pairs.items():         # both sides with a Latin twin, or a twin beside another glyph
        for a in lat.get(l, []) + [l]:
            for b in lat.get(r, []) + [r]:
                if (a, b) != (l, r):
                    out[a, b] = v
    for (l, r), v in pairs.items():         # the capitals' pairs
        if l not in cap and r not in cap or (l not in caps and l not in cap) or (r not in caps and r not in cap):
            continue
        w = int(round(v * SMALL))
        for a in cap.get(l, []) + [l]:
            for b in cap.get(r, []) + [r]:
                if (a, b) != (l, r) and not (a in twin and b in twin):
                    out.setdefault((a, b), w)
    return out, len(out) - len(pairs), len(twin), len(other)


def like_twins(pairs, twin):
    """a pair of two such letters gets exactly the kerning of the Latin pair"""
    out = dict(pairs); changed = 0
    for l, tl in twin.items():
        for r, tr in twin.items():
            v, old = pairs.get((tl, tr), 0), out.get((l, r), 0)
            if v != old:
                changed += 1
                if v:
                    out[(l, r)] = v
                else:
                    del out[(l, r)]
    return out, changed


DIGITS = "zero one two three four five six seven eight nine".split()


def figures(pairs, names):
    """tabular figures get no kerning, so that columns stay in line"""
    tab = {d + s for d in DIGITS for s in (".tab", ".tosf")} | {"zero.tab.zero"}
    out = {k: v for k, v in pairs.items() if k[0] not in tab and k[1] not in tab}
    return out, len(pairs) - len(out)


def punctuation(pairs, outl, font, bases, strength=0.5):
    names = set(font.getGlyphOrder())
    rights = [p for p in PUNCT_RIGHT if p in names]
    cmap = font.getBestCmap()
    lefts = [cmap.get(g) if isinstance(g, int) else g for g in PUNCT_LEFT]
    lefts = [g for g in lefts if g in names]
    lefts += [g for g, b in bases.items() if b in lefts]
    out = dict(pairs); changed = 0
    for p in rights:
        target = outl.gap("H", p)
        for l in lefts:
            k = outl.kern_for(l, p, target)
            if k is None:
                continue
            old = out.get((l, p), 0)
            k = round(old + strength * (k - old))
            if k < old:
                out[(l, p)] = k; changed += 1
    return out, changed


# -- step 4 ------------------------------------------------------------------------------
KEEP = 6            # what the clearance leaves of a lowercase pair is kept down to this many units


def clear(pairs, outl, c):
    out = {}
    for (l, r), v in pairs.items():
        if v >= 0:
            out[(l, r)] = v; continue
        k = outl.kern_for(l, r, c)
        out[(l, r)] = v if k is None else int(max(v, min(math.ceil(k), 0)))
    return out


# -- step 6: separation -------------------------------------------------------------------
CLOSERS = ["parenright", "bracketright", "braceright", "question", "exclam", "asterisk",
           "quotesingle", "quotedbl", "quoteright", "quotedblright"]
OPENERS = ["parenleft", "bracketleft", "braceleft", "questiondown", "exclamdown",
           "quotesingle", "quotedbl", "quoteleft", "quotedblleft"]


def letter_glyphs(font):
    """Latin, Greek and Cyrillic letters (accented ones included), and ligatures made of them"""
    import unicodedata
    out = set()
    for u, g in font.getBestCmap().items():
        c = chr(u)
        if unicodedata.category(c).startswith("L") and unicodedata.name(c, "").split(" ")[0] in ("LATIN", "GREEK", "CYRILLIC"):
            out.add(g)
    names = set(font.getGlyphOrder())
    for g in names:
        parts = g.split(".")[0].split("_")
        if len(parts) > 1 and all(q in out for q in parts):
            out.add(g)
    return out


def separate(final, outl, font, c, minimum):
    """letters next to brackets, quotes, ? ! and *: kern apart any pair closer than c units"""
    names = set(font.getGlyphOrder()); letters = letter_glyphs(font)
    pairs = [(l, p) for p in CLOSERS if p in names for l in letters] + \
            [(p, r) for p in OPENERS if p in names for r in letters]
    out = dict(final); changed = {}
    for l, r in pairs:
        k = outl.kern_for(l, r, c)
        if k is None:
            continue
        v = out.get((l, r), 0); k = int(math.ceil(k))
        if k <= v:
            continue
        overlap = outl.kern_for(l, r, 0.01)
        if k - v < minimum and not (overlap is not None and overlap > v):
            continue                       # under --min, and the two do not touch: leave it
        out[(l, r)] = k; changed[(l, r)] = (v, k)
    return out, changed


def separate_letters(final, outl, font, like, c, minimum, bases):
    """letter pairs of one script closer than c units: kerned apart to c, or, where the font `like`
    sets the pair closer than that itself, to as close as it is there. Accented letters take their
    base letters' value, so that the pairs still make classes"""
    import unicodedata
    other = Outlines(like); names = set(like.getGlyphOrder()) & set(font.getGlyphOrder()); group = defaultdict(set)
    for u, g in font.getBestCmap().items():
        if g in names and unicodedata.category(chr(u))[0] == "L":
            script = unicodedata.name(chr(u), "").split(" ")[0]
            if script in ("LATIN", "GREEK", "CYRILLIC"):
                group[script].add(g)
    letters = set().union(*group.values())
    small = {g for g in names if g.endswith(".sc") and g[:-3] in letters}
    family = defaultdict(list)
    for g in letters | small:
        family[bases.get(g, g)].append(g)
    group = defaultdict(set, {k: {g for g in v if g not in bases} for k, v in group.items()})
    group["small"] = {g for g in small if g not in bases}
    group["oldstyle"] = {g for g in names if g.endswith(".osf")}
    def need(o, l, rights):                    # the kern that leaves c units, for every right glyph at once
        d = (o.grown_right(l, c)[None, :] - rights); d = np.where(np.isfinite(d), d, -np.inf)
        return d.max(axis=1) - o.width(l)
    out = dict(final); changed = {}
    for gs in group.values():
        gs = sorted(gs)
        if not gs:
            continue
        R, Q = (np.array([o.profile(g)[0] for g in gs]) for o in (outl, other))
        for l in gs:
            k = np.ceil(need(outl, l, R) - np.maximum(need(other, l, Q), 0))
            for i in np.nonzero(k > 0)[0]:
                if k[i] - out.get((l, gs[i]), 0) >= minimum:
                    for pair in ((x, y) for x in family.get(l, [l]) for y in family.get(gs[i], [gs[i]])):
                        v = out.get(pair, 0)
                        if k[i] > v:
                            out[pair] = int(k[i]); changed[pair] = (v, int(k[i]))
    return out, changed


# the letters and signs only phonetic writing uses, and those it shares with other writing
PHONETIC = [*range(0x250, 0x2B0), *range(0x2B0, 0x2B9), *range(0x2C8, 0x2CD), 0x2D0, 0x2D1, 0x2DE, *range(0x2E0, 0x2E5),
            *range(0x1C0, 0x1C4), 0x2C71]
SHARED = [*map(ord, "ðħŋβθχ")]
BESIDE = [*range(0x61, 0x7B), *map(ord, "æçøœ()[]/")]


def separate_phonetic(final, outl, font, c, minimum=4):
    """phonetic letters closer than c units to each other, a lowercase letter, a bracket or a slash: kerned apart"""
    cmap = font.getBestCmap()
    own = {cmap[u] for u in PHONETIC if u in cmap}
    own |= {cmap[u] for u in SHARED if u in cmap}
    greek = {cmap[u] for u in SHARED if u > 0x370 and u in cmap}
    gs = sorted(own | {cmap[u] for u in BESIDE if u in cmap})
    R = np.array([outl.profile(g)[0] for g in gs])
    out = dict(final); n = 0
    for l in gs:
        d = outl.grown_right(l, c)[None, :] - R
        k = np.ceil(np.where(np.isfinite(d), d, -np.inf).max(axis=1) - outl.width(l))
        for i in np.nonzero(k > 0)[0]:
            r = gs[i]
            if (l in own or r in own) and not (l in greek and r in greek) and k[i] - out.get((l, r), 0) >= minimum:
                out[(l, r)] = int(k[i]); n += 1
    return out, n


# what stands beside a figure: signs, and the letters of 2nd, 12b, 14v
BY_FIGURES = [*map(ord, "()[]{}/*%?!-'\""), *map(ord, "\u2013\u2014\u2018\u2019\u201c\u201d$\u20ac\u00a3\u00a7\u00b6\u2020\u2021\u00b0"),
              *map(ord, ".,:;"), *range(0x61, 0x7B)]


def separate_figures(final, outl, font, c, minimum=4):
    """proportional figures closer than c units to each other, a sign or a lowercase letter: kerned apart"""
    cmap = font.getBestCmap(); names = set(font.getGlyphOrder())
    beside = [cmap[u] for u in BY_FIGURES if u in cmap]
    out = dict(final); n = 0
    for style in ("", ".osf"):
        figs = [d + style for d in DIGITS if d + style in names]
        for l, r in [(a, b) for a in figs for b in figs + beside] + [(a, b) for a in beside for b in figs]:
            k = outl.kern_for(l, r, c)
            if k is not None and math.ceil(k) - out.get((l, r), 0) >= minimum:
                out[(l, r)] = int(math.ceil(k)); n += 1
    return out, n


# -- quotation marks ----------------------------------------------------------------------
# glyph: (which kind, raised). The right single mark is also the apostrophe.
QUOTES = {"quoteright": "apostrophe", "quoteleft": "single", "quotereversed": "single", "quotesinglbase": "single",
          "quotedblright": "double", "quotedblleft": "double", "uni201F": "double", "quotedblbase": "double"}
QUOTE_NEAR = {"apostrophe": 51, "single": 70, "double": 70}      # the closest a letter comes to the mark
QUOTE_SIDE = {"apostrophe": 23, "single": 43, "double": 43}      # and the least room between their outer edges
QUOTE_TUCK = {"A": 87, "J": 87, "Alpha": 87, "Lambda": 87, "Delta": 87, "Alpha-cy": 87}   # less room: leaves space beside its top
QUOTE_OPEN = {"L": 15, "R": 15, "K": 15, "Q": 15}                # the same, for a mark after the letter
QUOTE_POINT = -30                                                # a period or comma and a raised mark tuck together
QUOTE_NEST = 143                                                 # a single mark beside a double one
QUOTE_HALF = 45                                                  # two single marks typed as a double one
QUOTE_ACCENT = 40                                                # the closest an accent comes to a mark
QUOTE_SIGNS = [*map(ord, "()[]{}/!?:;-*&"), 0xBF, 0xA1, *range(0x2010, 0x2016), 0x2E3A, 0x2E3B]


def quotation(pairs, outl, font, bases, twin):
    """the curly quotation marks: every pair with a letter, figure, sign or another mark is set from the
    outlines, whatever the sources say. Distances are measured with the italics stood upright."""
    names = set(font.getGlyphOrder()); cmap = font.getBestCmap(); quotes = [q for q in QUOTES if q in names]
    lean = math.tan(math.radians(-font["post"].italicAngle))
    mid = Y0 + (np.arange(NROW) + .5) * STEP
    up = {}
    def upright(g):
        if g not in up:
            L, R = outl.profile(g); up[g] = (L - lean * mid, R - lean * mid)
        return up[g]
    def grown(R, c):
        D = np.full(NROW, -np.inf); m = int(c // STEP)
        for j in range(-m, m + 1):
            sh = np.full(NROW, -np.inf)
            sh[max(0, -j):NROW - max(0, j)] = R[max(0, j):NROW - max(0, -j)]
            D = np.maximum(D, sh + math.sqrt(c * c - (j * STEP) ** 2))
        return D
    near = {}
    def shift(l, r, c):                       # how far right of l's origin r must start to stay c away
        if (l, c) not in near:
            near[l, c] = grown(upright(l)[1], c) if l in quotes else upright(l)[1]
        if (r, c, 1) not in near:
            near[r, c, 1] = upright(r)[0] if l in quotes else -grown(-upright(r)[0], c)
        d = near[l, c] - near[r, c, 1]; d = d[np.isfinite(d)]
        return float(d.max()) if len(d) else -np.inf
    def edges(l, r):
        return float(upright(l)[1].max() - upright(r)[0].min())
    def plain(g):                             # the letter without its accents, or the Latin letter it is drawn like
        sc = g.endswith(".sc"); g = g[:-3] if sc else g
        g = bases.get(g, g); return twin.get(g, g), .7 if sc else 1
    letters = letter_glyphs(font); letters |= {g + ".sc" for g in letters if g + ".sc" in names}
    letters |= {g for g in names if "." in g and g.split(".")[0] in letters and not g.endswith(".sc")}
    others = letters | {d + s for d in DIGITS for s in ("", ".osf") if d + s in names} | {cmap[u] for u in QUOTE_SIGNS if u in cmap}
    base = {}
    for g in others:
        b = bases.get(g, g); base[g] = b if b in names else g
    points = [p for p in PUNCT_RIGHT if p in names]
    low = {"quotesinglbase", "quotedblbase"}
    def side(l, r, q, g, table):
        name, size = plain(g)
        return QUOTE_SIDE[QUOTES[q]] - size * (table.get(name, 0))
    fits = {}
    for q in quotes:
        near.clear(); c, kind = QUOTE_NEAR[QUOTES[q]], QUOTES[q]
        for g in others:
            b = base[g]
            for l, r, lb, rb in ((g, q, b, q), (q, g, q, b)):
                tuck = {} if q in low else {**QUOTE_TUCK, **(QUOTE_OPEN if g == l else {})}
                k = max(shift(lb, rb, c), edges(lb, rb) + side(l, r, q, g, tuck))
                if b != g:
                    # the accented letter stands as its base does (its accent may reach toward the mark, not touch it)
                    k += (outl.width(g) - outl.width(b)) if g == l and outl.width(g) != outl.width(b) else 0
                    k = max(k, shift(l, r, QUOTE_ACCENT))
                fits[l, r] = k
        for p in points:
            if q not in low:
                fits[p, q] = edges(p, q) + QUOTE_POINT; fits[q, p] = edges(q, p) + QUOTE_POINT
        for p in quotes:
            alike = p == q and kind != "double"
            fits[q, p] = shift(q, p, QUOTE_HALF if alike else QUOTE_NEST) if (p in low) == (q in low) else -np.inf
    out = {(l, r): v for (l, r), v in pairs.items() if l not in quotes and r not in quotes}
    n = 0
    for (l, r), k in fits.items():
        if np.isfinite(k):
            v = 5 * round((k - outl.width(l)) / 5)                # in fives, so that the pairs make classes
            if abs(v) >= 10:
                out[l, r] = v; n += 1
    return out, n


def comma_like_period(pairs):
    """a comma stands after a letter as a period does"""
    out = {k: v for k, v in pairs.items() if k[1] != "comma"}
    out.update({(l, "comma"): v for (l, r), v in pairs.items() if r == "period"})
    return out


def clear_comma(final, outl, font, c):
    """the comma's tail hangs below the line: keep it c units from tails such as j and y have"""
    out = dict(final); n = 0
    for l in letter_glyphs(font):
        for r in ("comma", "semicolon"):
            k = outl.kern_for(l, r, c)
            if k is not None and math.ceil(k) > out.get((l, r), 0):
                out[l, r] = int(math.ceil(k)); n += 1
    return out, n


def join_dashes(final, outl, font):
    """dashes next to each other: overlap the slanted ends, so the line has no gap or notch"""
    names = set(font.getGlyphOrder())
    dashes = [g for g in ["emdash"] + sorted(LONG_DASHES) if g in names]
    out = dict(final); straight = {}
    for g in dashes:                          # where the top and bottom edges are both straight
        pen = Flat(outl.gs); outl.gs[g].draw(pen)
        ys = [y for seg in pen.segs for _, y in seg]
        edges = [[x for seg in pen.segs for x, y in seg if abs(y - e) < 0.5] for e in (min(ys), max(ys))]
        straight[g] = max(min(e) for e in edges), min(max(e) for e in edges)
    for l in dashes:
        for r in dashes:
            out[(l, r)] = int(math.floor(straight[l][1] - straight[r][0])) - outl.width(l)
    return out, len(dashes) ** 2


# -- writing the lookup ------------------------------------------------------------------
def classes(pairs):
    rows = defaultdict(dict); cols = defaultdict(dict)
    for (l, r), v in pairs.items():
        rows[l][r] = v; cols[r][l] = v
    def group(d):
        by = defaultdict(list)
        for g, row in d.items():
            by[frozenset(row.items())].append(g)
        return sorted(sorted(v) for v in by.values())
    return group(rows), group(cols)


def lookup(name, letter, base, final):
    """one lookup: its classes, then the single pairs that differ from them, then the class pairs"""
    L, R = classes(base)
    lname = {g: "@%sL%d" % (letter, i) for i, gs in enumerate(L) for g in gs}
    rname = {g: "@%sR%d" % (letter, i) for i, gs in enumerate(R) for g in gs}
    cls = {}
    for (l, r), v in base.items():
        cls[(lname[l], rname[r])] = v
    exc = sorted((k, v) for k, v in final.items() if base.get(k) != v)
    out = ["%s = [%s];" % (lname[gs[0]], " ".join(gs)) for gs in L]
    out += ["%s = [%s];" % (rname[gs[0]], " ".join(gs)) for gs in R]
    out += ["", "lookup %s {" % name]
    if exc:
        out += ["    # pairs the clearance changed"] + ["    pos %s %s %d;" % (l, r, v) for (l, r), v in exc] + ["    subtable;"]
    out += ["    # class pairs"]
    out += ["    pos %s %s %d;" % (a, b, v) for (a, b), v in sorted(cls.items(), key=lambda kv: (int(kv[0][0][3:]), int(kv[0][1][3:])))]
    return out + ["} %s;" % name, ""], (len(L), len(R), len(cls), len(exc))


def write(path, base, final, clearance, font_name, separation=30):
    """the curly quotation marks get a lookup of their own, so that they do not split the letters' classes"""
    curly = lambda d, yes: {k: v for k, v in d.items() if (k[0] in QUOTES or k[1] in QUOTES) == yes}
    out = ["# GENERATED by gen_kern.py from its kerning sources for %s," % font_name,
           "# clearance %d units, separation %d. Do not edit: change the sources and run gen_kern.py again." % (clearance, separation),
           "", "include(../common/languagesystems.fea);", ""]
    a, count = lookup("eruditio_kern", "k", curly(base, False), curly(final, False))
    marks = curly(final, True)
    b, count2 = lookup("eruditio_quotes_after", "p", {k: v for k, v in marks.items() if k[1] in QUOTES}, {})
    c, count3 = lookup("eruditio_quotes_before", "q", {k: v for k, v in marks.items() if k[1] not in QUOTES}, {})
    out += a + b + c + ["feature kern {", "    lookup eruditio_kern;", "    lookup eruditio_quotes_after;",
                        "    lookup eruditio_quotes_before;", "} kern;", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return count


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("font", nargs="?", help="a built font to kern (not with --style)")
    ap.add_argument("--style", choices=STYLES, help="kern this style's draft with its own sources")
    ap.add_argument("--out", help="the .fea file to write (with --style: kern-STYLE.fea)")
    ap.add_argument("--clearance", type=int, default=45, help="closest approach of kerned outlines, font units (default 45)")
    ap.add_argument("--min", type=int, default=10,
                    help="drop pairs kerned by less than this many units, which contribute "
                         "practically nothing (default 10, about 1%% of the em)")
    ap.add_argument("--punct", type=float, default=0.5,
                    help="how far a period or comma moves toward its tightest place under T V W Y P F: "
                         "0 = as the sources have it, 1 = as close as it comes to H (default 0.5)")
    ap.add_argument("--source", action="append", metavar="FILE",
                    help="a kerning source in this folder; give it once per file (default: kern.fea, "
                         "kern-stored.fea and kern-spacing.fea; the Italic uses kern-stored-italic.fea, kern-italic-added.fea and kern-italic-fitted.fea)")
    ap.add_argument("--separate", type=int, default=30,
                    help="the closest a letter may come to a bracket, quote, ? ! or *, font units (default 30)")
    ap.add_argument("--letters-like", metavar="FONT", help="also kern apart letters that touch here but not in this lighter font")
    ap.add_argument("--letters", type=int, default=15, help="the closest two phonetic letters may come, and with --letters-like any two letters (default 15)")
    ap.add_argument("--figures", type=int, default=20,
                    help="the closest a proportional figure may come to another, a sign or a lowercase letter (default 20)")
    ap.add_argument("--report", action="store_true", help="print the pairs the clearance and separation changed most")
    a = ap.parse_args()
    if bool(a.font) == bool(a.style) or not (a.out or a.style):
        ap.error("give --style STYLE, or a font and --out (see -h)")
    if a.style:
        draft = os.path.join(HERE, "..", "..", "..", "fonts", "draft", "Eruditio-%s.otf")
        a.font = draft % a.style
        a.out = a.out or os.path.join(HERE, "kern-%s.fea" % a.style.lower())
        a.source = a.source or STYLES[a.style]
        if a.style == "BoldItalic":
            a.letters_like = a.letters_like or draft % "Italic"
    font = TTFont(a.font); outl = Outlines(font)
    pairs = source_pairs(a.font, a.source or DEFAULT_SOURCES)
    print("sources: %d pairs" % len(pairs))
    bases = accent_bases(font)
    pairs = comma_like_period(pairs)
    pairs, n = inherit(pairs, bases); print("accented letters: %d pairs added from their base letters" % n)
    names = set(font.getGlyphOrder())
    pairs, n = inherit(pairs, {g: b for g, b in LONG_DASHES.items() if g in names})
    print("long dashes: %d pairs added from the em dash" % n)
    twin = twins(font); pairs, n = like_twins(pairs, twin)
    print("look-alikes: %d Greek and Cyrillic letters match a Latin one; %d of their pairs changed to the Latin value" % (len(twin), n))
    alt = {g: g[:-5] for g in names if g.endswith(".ss02") and g[:-5] in names}
    pairs, n = inherit(pairs, alt)
    if alt:
        print("stylistic set 2: %d pairs added from the default letters" % n)
    if "uni1E9E" in names:
        pairs, n = inherit(pairs, {"uni1E9E": "B"}); print("capital eszett: %d pairs added from B" % n)
    pairs, n, t, k = small_capitals(pairs, font)
    print("small capitals: %d pairs added; %d of the %d letters match a Latin small capital" % (n, t, k))
    pairs, n = figures(pairs, names)
    print("figures: %d tabular-figure pairs removed" % n)
    pairs, n = punctuation(pairs, outl, font, bases, a.punct); print("punctuation: %d pairs tightened" % n)
    small = sum(1 for v in pairs.values() if abs(v) < a.min)
    pairs = {k: v for k, v in pairs.items() if abs(v) >= a.min}
    print("dropped %d pairs under %d units" % (small, a.min))
    if a.letters_like:
        pairs, apart = separate_letters(pairs, outl, font, TTFont(a.letters_like), a.letters, 8, bases)
        print("letters %d: %d letter pairs kerned apart" % (a.letters, len(apart)))
    final = clear(pairs, outl, a.clearance)
    latin = {g for u, g in font.getBestCmap().items() if unicodedata.normalize("NFD", chr(u))[0] in "abcdefghijklmnopqrstuvwxyz"}
    final = {(l, r): (v if abs(v) >= (min(a.min, KEEP) if v < 0 and l in latin and r in latin else a.min) else 0)
             for (l, r), v in final.items()}
    changed = {k: (pairs[k], v) for k, v in final.items() if v != pairs[k]}
    print("clearance %d: %d of %d pairs kerned less" % (a.clearance, len(changed), len(final)))
    final, sep = separate(final, outl, font, a.separate, a.min)
    print("separation %d: %d letter-punctuation pairs kerned apart" % (a.separate, len(sep)))
    final, n = separate_phonetic(final, outl, font, a.letters)
    print("phonetic letters %d: %d pairs kerned apart" % (a.letters, n))
    final, n = separate_figures(final, outl, font, a.figures)
    print("figures %d: %d pairs kerned apart" % (a.figures, n))
    final, n = clear_comma(final, outl, font, a.clearance); print("comma %d: %d pairs kerned apart" % (a.clearance, n))
    final, n = quotation(final, outl, font, bases, twin); print("quotation marks: %d pairs set from the outlines" % n)
    final, n = join_dashes(final, outl, font); print("dashes: %d pairs joined" % n)
    nl, nr, nc, ne = write(a.out, pairs, final, a.clearance, os.path.basename(a.font), a.separate)
    print("wrote %s: %d left and %d right classes, %d class pairs, %d single pairs" % (a.out, nl, nr, nc, ne))
    if a.report:
        for (l, r), (v, w) in sorted(changed.items(), key=lambda kv: kv[1][1] - kv[1][0], reverse=True)[:40]:
            print("    %-16s %-16s %5d -> %5d" % (l, r, v, w))
        print("  separation, largest:")
        for (l, r), (v, w) in sorted(sep.items(), key=lambda kv: kv[1][1] - kv[1][0], reverse=True)[:40]:
            print("    %-16s %-16s %5d -> %5d" % (l, r, v, w))


if __name__ == "__main__":
    main()
