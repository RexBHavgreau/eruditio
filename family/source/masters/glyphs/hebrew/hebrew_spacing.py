#!/usr/bin/env python3
"""hebrew_spacing.py - measure and set the side spacing of the Hebrew letters in the SFD.

USAGE
    python3 hebrew_spacing.py BUILT.otf SFD                       report only (changes nothing)
    python3 hebrew_spacing.py BUILT.otf SFD --apply [options]     rewrite the SFD
    python3 hebrew_spacing.py -h

    BUILT.otf   a font built from the SFD (its outlines are measured)
    SFD         family/source/masters/EruditioRegular.sfd

OPTIONS
    --left N        white space to leave on each letter's left at body height (default 50)
    --right N       white space to leave on each letter's right at body height (default 30)
    --set L=l,r     a letter's own left and right, e.g. --set ל=40,30 or --set uni05DC=40,30
                    (also the short ayin, an unencoded alternate: --set uni05E2.short=110,)
                    (either may be left out: --set ע=60, keeps the default right); repeatable
    --band LO,HI    the heights measured as "body height" (default 40,560: above the baseline,
                    below the tops, so lamed's flag and the descenders do not count)
    --only L,L...   change only these letters (and the composites built on them); the others keep
                    the spacing they have, e.g. --only ע,uni05E2.short
    --apply         write the SFD (otherwise only the report is printed)

EXAMPLES (from the repository root)
    python3 family/source/masters/glyphs/hebrew/hebrew_spacing.py \\
        family/build/EruditioRegular.otf family/source/masters/EruditioRegular.sfd
    python3 family/source/masters/glyphs/hebrew/hebrew_spacing.py \\
        family/build/EruditioRegular.otf family/source/masters/EruditioRegular.sfd \\
        --apply --left 50 --right 30 --set ע=70,
    python3 family/source/masters/glyphs/hebrew/hebrew_spacing.py \\
        family/build/EruditioRegular.otf family/source/masters/EruditioRegular.sfd \\
        --apply --only ע,uni05E2.short --set ע=60, --set uni05E2.short=60,
    Then rebuild, regenerate below-pairs.fea (its moves follow the anchors), rebuild, regenerate
    ayin-clear.fea (it follows ayin's spacing and below-pairs.fea) and rebuild again:
        fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
        python3 family/source/features/hebrew/gen_below_pairs.py \\
            family/build/EruditioRegular.otf family/source/features/hebrew/below-pairs.fea
        fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
        python3 family/source/features/hebrew/gen_ayin_clear.py \\
            family/build/EruditioRegular.otf family/source/features/hebrew/ayin-clear.fea
        fontforge -lang=py -script family/source/build.py --config family/source/build-config.json

SETTINGS IN USE
    --set uni05D0=55,21 --set uni05D1=45,8  --set uni05D2=45,29 --set uni05D3=52,24 --set uni05D4=57,33
    --set uni05D5=51,45 --set uni05D6=53,18 --set uni05D7=57,33 --set uni05D8=53,36 --set uni05D9=47,15
    --set uni05DA=51,24 --set uni05DB=44,42 --set uni05DC=60,29 --set uni05DD=58,40 --set uni05DE=50,39
    --set uni05DF=52,19 --set uni05E0=42,17 --set uni05E1=56,33 --set uni05E2=50,9  --set uni05E3=52,41
    --set uni05E4=50,41 --set uni05E5=49,12 --set uni05E6=44,8  --set uni05E7=52,32 --set uni05E8=51,40
    --set uni05E9=49,50 --set uni05EA=45,44 --set uni05E2.short=50,9
    Every letter is set by eye-space, not by a common number. The short ayin's left side at 50 is
    the tightest the pointing allows (at 40 one word in MAM, עִקַּ֤ר, comes within 20 units of qof's
    patah), so it is the guide: each letter's left side is given the same optical space as that
    ayin, and each right side the median optical space the letters had before. Optical space here
    is the mean gap from the ink to the edge of the advance over the body (y 40-560, every 10
    units), with any gap deeper than 60 units counted as 60, so open mouths (ayin's tail, tsadi,
    bet, kaf) do not count for their full depth. Closed letters (het, he, final mem, samekh, qof)
    come out looser than the old 40/24, open ones tighter. Ayin keeps 50 on both forms, so the
    line does not move when one replaces the other. Floors: lamed keeps 60 on its left (any tighter
    and its flag runs into a zinor on the next letter) and shin keeps 50 on its right (its shin dot
    must clear a holam on the letter before). Checked: no collision in MAM, the one in UXLC is a
    geresh muqdam and revia on the same pe, and none in MAM with its points removed.
    Letters the designer redraws keep their spacing: change one letter with --only.

WHAT IT DOES
    For each Hebrew letter (U+05D0-05EA) it finds the ink nearest each side at body height and
    moves the letter, its anchors and its background image so that exactly --left units are left
    on that side, and sets the width so that --right units are left on the other. Parts outside
    the body (lamed's flag, ayin's tail, descenders) may then reach past the letter's edges, as
    they do in print. Measuring the body, not the outline's outer box, is what closes the gap
    after lamed and ayin.
    The composites follow their letters: the dagesh, shin/sin-dot, rafe and vowel forms
    (U+FB1D-FB4E) keep their marks over the same point of the letter, and the double letters
    (U+05F0-05F2, FB1F) and alef-lamed (U+FB4F) keep their inner spacing.
    Running it again with the same options changes nothing.
"""
import argparse
import re
import sys

LETTERS = list(range(0x05D0, 0x05EB))
EXTRA = ["uni05E2.short"]                 # unencoded alternates, spaced like letters


def parse():
    if len(sys.argv) == 1:
        print(__doc__); sys.exit(2)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 usage=argparse.SUPPRESS, add_help=False)
    ap.add_argument("-h", "--help", action="store_true")
    ap.add_argument("font", nargs="?"); ap.add_argument("sfd", nargs="?")
    ap.add_argument("--left", type=int, default=50); ap.add_argument("--right", type=int, default=30)
    ap.add_argument("--set", action="append", default=[]); ap.add_argument("--band", default="40,560")
    ap.add_argument("--only", default=""); ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if a.help or not a.sfd:
        print(__doc__); sys.exit(0 if a.help else 2)
    return a


def measure(font, names, band):
    from fontTools.ttLib import TTFont
    from fontTools.pens.pointInsidePen import PointInsidePen
    t = TTFont(font); gs = t.getGlyphSet(); hm = t["hmtx"]
    lo, hi = band; out = {}
    for n in names:
        w = hm[n][0]; L = R = None
        for y in range(lo, hi + 1, 20):
            for x in range(-200, w + 200, 2):
                p = PointInsidePen(gs, (x, y)); gs[n].draw(p)
                if p.getResult():
                    L = x if L is None else min(L, x); break
            for x in range(w + 200, -200, -2):
                p = PointInsidePen(gs, (x, y)); gs[n].draw(p)
                if p.getResult():
                    R = w - x if R is None else min(R, w - x); break
        out[n] = (w, L, R)
    return out


def shift_block(blk, dx, width=None):
    """Move a glyph block's outlines, anchors and background image dx units; set its width."""
    def spl(m):
        toks = m.group(1).split()
        nums = [float(v) for v in toks]
        for i in range(0, len(nums), 2):
            nums[i] += dx
        return m.group(0).replace(m.group(1), " ".join(fmt(v) for v in nums) + " ", 1)
    out = []
    inset = False
    for line in blk.split("\r\n"):
        if line == "SplineSet":
            inset = True
        elif line == "EndSplineSet":
            inset = False
        elif inset:
            line = re.sub(r"^\s*((?:-?[\d.]+(?:e-?\d+)?\s+)+)(?=[mlc]\s)", spl, line)
        elif line.startswith("AnchorPoint:"):
            line = re.sub(r'^(AnchorPoint: "[^"]+" )(-?[\d.]+)', lambda m: m.group(1) + fmt(float(m.group(2)) + dx), line)
        elif line.startswith("Image2:"):
            p = line.split(" "); p[3] = fmt(float(p[3]) + dx); line = " ".join(p)
        elif line.startswith("Width:") and width is not None:
            line = f"Width: {width}"
        out.append(line)
    return "\r\n".join(out)


def fmt(v):
    v = round(v, 3)
    return str(int(v)) if v == int(v) else repr(v)


def main():
    a = parse()
    raw = open(a.sfd, "rb").read().decode("latin-1")
    blocks = {m.group(1): (m.start(), m.end()) for m in re.finditer(r"StartChar: (\S+)\r\n.*?EndChar", raw, re.S)}
    enc = {m.group(2): m.group(1) for m in re.finditer(r"StartChar: (\S+)\r\nEncoding: -?\d+ -?\d+ (\d+)", raw)}
    names = ["uni%04X" % u for u in LETTERS] + [n for n in EXTRA if n in blocks]
    by_char = {chr(u): "uni%04X" % u for u in LETTERS}
    own = {}
    for s in a.set:
        k, _, v = s.partition("=")
        n = by_char.get(k, k)
        l, _, r = v.partition(",")
        own[n] = (int(l) if l else None, int(r) if r else None)
    if a.only:
        names = [n for n in names if n in {by_char.get(k, k) for k in a.only.split(",")}]
    m = measure(a.font, names, tuple(int(v) for v in a.band.split(",")))
    delta = {}
    print("letter  width  body-left body-right ->  left right  new width   move")
    for n in names:
        w, L, R = m[n]
        tl, tr = own.get(n, (None, None)); tl = a.left if tl is None else tl; tr = a.right if tr is None else tr
        dl, dr = L - tl, R - tr
        delta[n] = (dl, dr)
        print(f"{chr(int(n[3:7], 16))} {n:13s} {w:5d}  {L:8d} {R:10d}  -> {tl:5d} {tr:5d}  {w - dl - dr:9d}  {-dl:5d}")
    if not a.apply:
        print("\nReport only: add --apply to write the SFD."); return
    edits = []
    for n in names:
        s0, e0 = blocks[n]; dl, dr = delta[n]
        w = int(re.search(r"Width: (\d+)", raw[s0:e0]).group(1))
        edits.append((s0, e0, shift_block(raw[s0:e0], -dl, w - dl - dr)))
    for name, (s0, e0) in blocks.items():
        blk = raw[s0:e0]
        refs = [(m.start(), m.end(), enc[m.group(1)], float(m.group(2)))
                for m in re.finditer(r"Refer: (\d+) -?\d+ \S+ \S+ \S+ \S+ \S+ (\S+) \S+", blk)]
        bases = [r for r in refs if r[2] in delta]
        if not bases or name in delta:
            continue
        if any(r[2] not in delta and r[2] in {"uni%04X" % u for u in LETTERS} for r in refs):
            continue                                       # built on a letter --only leaves as it is
        bases.sort(key=lambda r: r[3])
        left, right = bases[0], bases[-1]
        new = blk
        for st, en, ref, x in sorted(refs, key=lambda r: -r[0]):
            line = blk[st:en]; p = line.split(" ")
            if ref in delta and (st, en) == (left[0], left[1]):
                continue                                   # the letter at the origin moves itself
            if ref in delta:                               # second letter of a double letter
                nx = x + delta[ref][0] - delta[left[2]][0]
            else:                                          # a mark: over the same point of its letter
                under = min(bases, key=lambda b: abs(b[3] - x) if b[3] <= x else 1e9)
                nx = x - delta[under[2]][0]
            p[8] = fmt(nx); new = new[:st] + " ".join(p) + new[en:]
        w = int(re.search(r"Width: (\d+)", blk).group(1))
        nw = w - delta[left[2]][0] - delta[right[2]][1]
        new = re.sub(r"Width: \d+", f"Width: {nw}", new, count=1)
        edits.append((s0, e0, new))
    lig = blocks.get("uniFB4F")                            # alef-lamed: outline of its own
    if lig and not re.search(r"Refer:", raw[lig[0]:lig[1]]) and "uni05DC" in delta and "uni05D0" in delta:
        dl, dr = delta["uni05DC"][0], delta["uni05D0"][1]
        w = int(re.search(r"Width: (\d+)", raw[lig[0]:lig[1]]).group(1))
        edits.append((lig[0], lig[1], shift_block(raw[lig[0]:lig[1]], -dl, w - dl - dr)))
    for s0, e0, new in sorted(edits, key=lambda e: -e[0]):
        raw = raw[:s0] + new + raw[e0:]
    open(a.sfd, "wb").write(raw.encode("latin-1"))
    print(f"\nWrote {a.sfd}: {len(edits)} glyphs. Rebuild, regenerate below-pairs.fea, rebuild.")


if __name__ == "__main__":
    main()
