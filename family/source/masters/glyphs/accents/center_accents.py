#!/usr/bin/env python3
r"""center_accents.py - move accents that sit left of their letter's centre over it.

USAGE
    python3 center_accents.py FONT.otf SFD --letters LETTERS [--min N] [--max N] [--apply]
    python3 center_accents.py -h

    FONT.otf         the built font of the same style (outlines are measured there)
    SFD              that style's master, e.g. family/source/masters/EruditioRegular.sfd
    --letters L      the base letters to treat, e.g. auz (no separators)
    --min N          treat a letter only if an accent on it sits at least N units left of
                     centre (default 8); its other accents are then centred from N/2 units
    --max N          never move an accent more than N units (default 40)
    --apply          write the master (default: only report)

CHEAT SHEET (from the repository root; build first)
    report where the accents on a, u and z sit in the Regular:
        python3 family/source/masters/glyphs/accents/center_accents.py \
            family/build/EruditioRegular.otf family/source/masters/EruditioRegular.sfd --letters auz
    the settings in use (see SETTINGS IN USE below), applied:
        python3 family/source/masters/glyphs/accents/center_accents.py \
            family/build/EruditioRegular.otf family/source/masters/EruditioRegular.sfd --letters auz --apply
        python3 family/source/masters/glyphs/accents/center_accents.py \
            family/build/EruditioBold.otf family/source/masters/EruditioBold.sfd --letters auz --apply
        python3 family/source/masters/glyphs/accents/center_accents.py \
            family/build/EruditioItalic.otf family/source/masters/EruditioItalic.sfd --letters gmnpuxNV --apply
    then rebuild, and regenerate the kerning (family/source/features/common/gen_kern.py -h).

WHAT IT MEASURES
    For each accented letter whose accent is symmetric (circumflex, dieresis, tilde, macron,
    caron, breve, ring, dot, inverted breve), the centre of the accent against the centre of
    the letter's ink without it. In an italic both are measured with the slant taken out, so
    "centre" means centred along the slant.

WHAT IT CHANGES (only with --apply, only for --letters)
    - A symmetric accent that sits --min or more units left of centre moves right to the
      centre (at most --max units).
    - Every other accent above that letter (acute, grave, double acute, stacked accents)
      moves right by the median of those moves, so it keeps its place relative to the others.
    - The letter's own "top" anchor moves by that median, so an accent typed as a separate
      combining mark lands where the precomposed letter has it; each changed accented letter's
      "top" anchor (where a further accent stacks) moves with its accent.
    Accents below the letter are not touched. Only Refer offsets and anchor x values change;
    the SFD is edited as text, its line endings kept, never saved by FontForge. Accented
    letters drawn as outlines (no Refer) are listed, not changed. Running it again on its
    own output changes nothing.

SETTINGS IN USE
    Regular, Bold: --letters auz.  Italic: --letters gmnpuxNV.
    Letters whose ink box is not a good guide to their optical centre (K R r g in the upright,
    and the Italic capitals with long lower arms: E F D P B) are left as drawn.
"""
import argparse
import math
import os
import re
import statistics
import sys
import unicodedata

import numpy as np
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "features", "common"))
sys.path.insert(0, os.path.join(HERE, "..", "figures"))
import gen_kern  # noqa: E402  (row profiles of outlines)
import figures  # noqa: E402  (an upright view of an italic)

SYMMETRIC = set("\u0302\u0308\u0303\u0304\u030c\u0306\u030a\u0307\u0311")
ROWS = np.arange(gen_kern.NROW) * gen_kern.STEP + gen_kern.Y0


def measure(font_path, letters):
    """{letter: {accented glyph: offset or None}}, letter -> glyph name, and the font."""
    font = TTFont(font_path); cmap = font.getBestCmap()
    outl = gen_kern.Outlines(font)
    t = math.tan(math.radians(font["post"].italicAngle))
    if t:
        outl.gs = figures._Upright(outl.gs, t); outl.cache = {}
    found = {b: {} for b in letters}
    for u, g in cmap.items():
        d = unicodedata.normalize("NFD", chr(u))
        if len(d) < 2 or d[0] not in letters or ord(d[0]) not in cmap:
            continue
        if not all(unicodedata.combining(c) and unicodedata.combining(c) == 230 for c in d[1:]):
            continue   # only accents above
        off = None
        if len(d) == 2 and d[1] in SYMMETRIC:
            top = (660 if d[0].isupper() else 429) + 20
            L, R = outl.profile(g); Lb, Rb = outl.profile(cmap[ord(d[0])]); z = ROWS > top
            if np.isfinite(L[z]).any() and not np.isfinite(Lb[z]).any():
                ac = (np.nanmin(np.where(np.isfinite(L[z]), L[z], np.nan))
                      + np.nanmax(np.where(np.isfinite(R[z]), R[z], np.nan))) / 2
                bc = (Lb[np.isfinite(Lb)].min() + Rb[np.isfinite(Rb)].max()) / 2
                off = ac - bc
        found[d[0]][g] = off
    return found, cmap, font


def plan(found, cmap, lo, hi):
    """{accented glyph: dx} and {letter glyph: dx} (the letter's own "top" anchor)."""
    moves, anchors = {}, {}
    for b, gl in found.items():
        if not any(o is not None and o <= -lo for o in gl.values()):
            continue
        # once a letter qualifies, each of its symmetric accents within half of --min of the
        # threshold is centred too, so its accents stay alike
        own = {g: min(hi, round(-o)) for g, o in gl.items() if o is not None and o <= -lo / 2}
        med = round(statistics.median(own.values()))
        anchors[cmap[ord(b)]] = med
        for g, o in gl.items():
            moves[g] = own[g] if g in own else (med if o is None else 0)
    return {g: d for g, d in moves.items() if d}, anchors


def fmt(v):
    v = round(v, 3)
    return str(int(v)) if v == int(v) else ("%.3f" % v).rstrip("0").rstrip(".")


def apply(sfd, font, moves, anchors, letters, cmap):
    t = open(sfd, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    starts = [(m.group(1), m.start()) for m in re.finditer(r"StartChar: (\S+)" + nl, t)]
    gid = {}
    for name, a in starts:
        e = re.search(r"Encoding: -?\d+ -?\d+ (\d+)", t[a:a + 300])
        gid[int(e.group(1))] = name
    gs = font.getGlyphSet()

    def ymin(name):
        if name not in gs:
            return -1e9
        p = BoundsPen(gs); gs[name].draw(p)
        return p.bounds[1] if p.bounds else -1e9
    letter_like = set()
    for u, g in cmap.items():
        d = unicodedata.normalize("NFD", chr(u))
        if d[0] in letters:
            letter_like.add(g)
    flat, changed = [], 0
    out, last = [], 0
    for i, (name, a) in enumerate(starts):
        b = t.index("EndChar", a)
        if name not in moves and name not in anchors:
            continue
        blk = t[a:b]; lines = blk.split(nl); dx_all = moves.get(name, 0)
        has_ref = any(l.startswith("Refer: ") for l in lines)
        if name in moves and not has_ref:
            flat.append(name); continue
        new = []
        for l in lines:
            if l.startswith("Refer: ") and name in moves:
                p = l.split(" "); ref = gid.get(int(p[1]))
                low = 250 if name.islower() or not name[0].isupper() else 500
                if ref not in letter_like and ymin(ref) + float(p[9]) > low:
                    p[8] = fmt(float(p[8]) + dx_all); l = " ".join(p)
            elif l.startswith('AnchorPoint: "top" '):
                d = anchors.get(name, moves.get(name, 0))
                if d:
                    p = l.split(" "); p[2] = fmt(float(p[2]) + d); l = " ".join(p)
            new.append(l)
        out.append(t[last:a]); out.append(nl.join(new)); last = b; changed += 1
    out.append(t[last:]); t = "".join(out)
    open(sfd, "w", encoding="utf-8", newline="").write(t)
    return changed, flat


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("font"); ap.add_argument("sfd")
    ap.add_argument("--letters", required=True, help="base letters to treat, e.g. auz")
    ap.add_argument("--min", type=int, default=8, help="smallest offset that is corrected (default 8)")
    ap.add_argument("--max", type=int, default=40, help="largest move (default 40)")
    ap.add_argument("--apply", action="store_true", help="write the master (default: only report)")
    a = ap.parse_args()
    found, cmap, font = measure(a.font, set(a.letters))
    moves, anchors = plan(found, cmap, a.min, a.max)
    for b in a.letters:
        gl = found.get(b, {})
        if not gl:
            print(f"  {b}: no accented letters"); continue
        row = " ".join(f"{chr(next(u for u, g2 in cmap.items() if g2 == g))}"
                       f"{'' if o is None else '%+d' % round(o)}->{moves.get(g, 0):+d}" for g, o in sorted(gl.items()))
        print(f"  {b}: letter anchor {anchors.get(cmap[ord(b)], 0):+d};  {row}")
    print("  (each accented letter: accent offset from centre, where measured -> its move)")
    if a.apply:
        n, flat = apply(a.sfd, font, moves, anchors, set(a.letters), cmap)
        print(f"written {a.sfd}: {n} glyphs changed" + (f"; drawn as outlines, not changed: {' '.join(flat)}" if flat else ""))
    else:
        print("(report only; add --apply to write)")


if __name__ == "__main__":
    main()
