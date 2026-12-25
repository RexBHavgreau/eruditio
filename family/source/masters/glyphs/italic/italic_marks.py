#!/usr/bin/env python3
"""italic_marks.py - bring the Hebrew vowel points and accents from Regular into the Italic master.

CHEAT SHEET
    python3 italic_marks.py -h                     this help
    python3 italic_marks.py --check                show what would change; write nothing
    python3 italic_marks.py --apply                copy the marks, build the letters with points
    python3 italic_marks.py --apply --reset-anchors
                                                   also put every letter's anchors back to the table below

EXAMPLES (from the repository root)
    # a vowel or accent was redrawn in Regular: bring the new drawing into the Italic
    python3 family/source/masters/glyphs/italic/italic_marks.py --apply

    # an Italic letter was redrawn: move its anchors (in FontForge, or in ANCHORS below with
    # --reset-anchors), then run --apply so the letters with built-in points follow
    python3 family/source/masters/glyphs/italic/italic_marks.py --apply

    Then regenerate the Italic positioning rules: see "The Italic" in
    family/source/features/hebrew/README.md.

WHAT IT DOES
    1. Copies every Hebrew mark (U+0591-U+05C7: vowels, dagesh, shin and sin dots, accents) and the
       maqaf, paseq and sof pasuq from EruditioRegular.sfd, with the same outline and anchors. Marks
       built from other marks stay references. Only the drawing is copied, not the scan behind it.
       Each mark is slanted 11 degrees, like the Latin, about its own middle (MARK_SLANT in
       italic_slant.py), so it stays where its anchor puts it.
       Nun hafukha is a reversed reference to the Italic's own nun.
    2. Adds the Hebrew anchors and lookups to the Italic, and an anchor set to each letter and to the
       dotted circle. Anchors that are already in the file are kept, so moving one in FontForge is
       safe; --reset-anchors goes back to the table. The table is for the upright letters: each
       position is moved by its letter's slant (italic_slant.py).
    3. Builds the letters with built-in points (U+FB1D-U+FB4E) as references, placed by the anchors.
    The SFD is edited as text; nothing else in it changes. Running it twice gives the same file.
"""
import argparse
import os
import re
import sys

from italic_slant import MARK_SLANT, PIVOT, now, shear_outline, tan

HERE = os.path.dirname(os.path.abspath(__file__)); MASTERS = os.path.dirname(os.path.dirname(HERE))
SPACING = (0x05BE, 0x05C0, 0x05C3)                       # maqaf, paseq, sof pasuq
NUN_HAFUKHA = 0x05C6
MARKS = [u for u in range(0x0591, 0x05C8) if u not in SPACING + (NUN_HAFUKHA,)]
BELOW_Y, ABOVE_Y, HOLAM_Y = -17, 584, 653                # the same heights as Regular
#          below x  above x  holam x  dagesh x, y
ANCHORS = {
    0x05D0: (290, 295, 30, 175, 210), 0x05D1: (263, 263, 18, 225, 265), 0x05D2: (165, 194, 71, 146, 260),
    0x05D3: (225, 215, 24, 170, 280), 0x05D4: (244, 244, 29, 250, 270), 0x05D5: (130, 133, 115, 100, 270),
    0x05D6: (110, 125, 32, 38, 260), 0x05D7: (255, 255, 30, 230, 270), 0x05D8: (290, 284, 25, 320, 260),
    0x05D9: (129, 126, 26, 99, 335), 0x05DA: ((145, 428), 190, 18, 150, 300), 0x05DB: (230, 230, 18, 215, 265),
    0x05DC: (168, 255, 25, 165, 265), 0x05DD: (262, 262, 45, 268, 265), 0x05DE: (265, 265, 20, 315, 270),
    0x05DF: ((165, -176), 131, 33, 70, 290), 0x05E0: (140, 160, 45, 120, 265), 0x05E1: (265, 265, 45, 270, 265),
    0x05E2: (241, 265, 50, 305, 280), 0x05E3: (190, 237, 35, 240, 340), 0x05E4: (228, 228, 15, 300, 260),
    0x05E5: ((120, -140), 195, 25, 150, 250), 0x05E6: (234, 245, 40, 180, 230), 0x05E7: (290, 245, 33, 250, 290),
    0x05E8: (252, 246, 34, 237, 290), 0x05E9: (289, 295, -24, 420, 260), 0x05EA: (230, 244, 32, 255, 290),
}
SHIN_DOTS = {"hb_sindot": (83, HOLAM_Y), "hb_shindot": (488, HOLAM_Y)}
CIRCLE = {"hb_sindot": (160, 640), "hb_shindot": (520, 640), "hb_holam": (110, 640),
          "hb_dagesh": (340, 290), "hb_above": (340, 571), "hb_below": (340, 8)}
# letters with built-in points: code point -> (letter, marks)
D, SH, SI, RAFE = 0x05BC, 0x05C1, 0x05C2, 0x05BF
COMPOSED = {0xFB1D: (0x05D9, [0x05B4]), 0xFB1F: (0x05F2, [0x05B7]), 0xFB2A: (0x05E9, [SH]), 0xFB2B: (0x05E9, [SI]),
            0xFB2C: (0x05E9, [SH, D]), 0xFB2D: (0x05E9, [SI, D]), 0xFB2E: (0x05D0, [0x05B7]),
            0xFB2F: (0x05D0, [0x05B8]), 0xFB4B: (0x05D5, [0x05B9]), 0xFB4C: (0x05D1, [RAFE]),
            0xFB4D: (0x05DB, [RAFE]), 0xFB4E: (0x05E4, [RAFE])}
COMPOSED.update({0xFB30 + i: (0x05D0 + i, [D]) for i in range(27) if i not in (7, 13, 15, 18, 21)})
LOOKUPS = ("HebrewMark", "HebrewMkmkBelow", "HebrewMkmkAbove")
CLASSES = ("hb_above_mk", "hb_below_mk", "hb_sindot", "hb_shindot", "hb_holam", "hb_dagesh", "hb_above", "hb_below")
NOTE = 'Comment: "italic_marks"'


def blocks(t):
    """code point -> (start, end) of each encoded glyph's block"""
    out = {}
    for m in re.finditer(r"^StartChar: .*?^EndChar\n", t, re.S | re.M):
        e = re.search(r"^Encoding: -?\d+ (-?\d+) (\d+)", m[0], re.M)
        if int(e[1]) >= 0: out[int(e[1])] = m
    return out


def gid(block): return int(re.search(r"^Encoding: -?\d+ -?\d+ (\d+)", block, re.M)[1])


def anchors(block, kind=None):
    return {m[1]: (float(m[2]), float(m[3])) for m in re.finditer(r'^AnchorPoint: "(\w+)" (\S+) (\S+) (\w+)', block, re.M)
            if kind is None or m[4] == kind}


def extent(u, R, rg):
    """lowest and highest y of glyph u in Regular (curves by their points, which is near enough for a middle)"""
    b = R[u]; b = b[b.index("LayerCount:"):]; b = b[b.index("\nFore\n"):] if "\nFore\n" in b else ""; ys = []
    for q in re.finditer(r"^ ?((?:-?[\d.]+(?:e-?\d+)? )+)[mlc] ", b, re.M): ys += list(map(float, q[1].split()))[1::2]
    for q in re.finditer(r"^Refer: (\d+) -?\d+ \w (\S+) (\S+) (\S+) (\S+) (\S+) (\S+)", b, re.M):
        lo, hi = extent(rg[int(q[1])], R, rg); ys += [float(q[5]) * y + float(q[7]) for y in (lo, hi)]
    return min(ys or [0]), max(ys or [0])


def num(v): return ("%.3f" % v).rstrip("0").rstrip(".")


def main():
    if len(sys.argv) == 1 or "-h" in sys.argv or "--help" in sys.argv:
        print(__doc__); return 0 if len(sys.argv) > 1 else 2
    ap = argparse.ArgumentParser(add_help=False)
    for o in ("--check", "--apply", "--reset-anchors"): ap.add_argument(o, action="store_true")
    a = ap.parse_args()
    rd = lambda p: open(p, encoding="utf-8", newline="").read()
    reg = rd(os.path.join(MASTERS, "EruditioRegular.sfd")).replace("\r\n", "\n")
    path = os.path.join(MASTERS, "EruditioItalic.sfd"); t = old = rd(path)
    R = {u: m[0] for u, m in blocks(reg).items()}

    # ---- header: lookups, mark classes, anchor classes, all as in Regular
    if '"HebrewMark"' not in t:
        look = "".join(l + "\n" for l in reg.split("\n") if l.startswith("Lookup:") and any('"%s"' % n in l for n in LOOKUPS))
        i = t.index("Lookup: 260"); t = t[:i] + look + t[i:]
        mc = re.search(r"^MarkAttachClasses: 3\n.*?(?=^DEI:)", reg, re.S | re.M)[0]
        t = re.sub(r"^MarkAttachClasses: 1\n", lambda m: mc, t, count=1, flags=re.M)
        line = re.search(r"^AnchorClass2: .*$", reg, re.M)[0]
        cls = " ".join(re.search(r'"%s" "[^"]+"' % c, line)[0] for c in CLASSES)
        t = t.replace('"top_3" "CrimsonTextMark-1"', cls + ' "top_3" "CrimsonTextMark-1"', 1)

    I = {u: m[0] for u, m in blocks(t).items()}
    nxt = t.count("\nStartChar: ")
    wanted = MARKS + list(SPACING) + [NUN_HAFUKHA] + sorted(COMPOSED)
    ids = {u: gid(b) for u, b in I.items()}
    for u in wanted:
        if u not in ids: ids[u] = nxt; nxt += 1

    # ---- letters: anchors
    new = {}
    for u in list(ANCHORS) + [0x25CC]:
        if u == 0x25CC: pts = dict(CIRCLE)
        else:
            b, ab, h, dx, dy = ANCHORS[u]
            pts = dict(SHIN_DOTS) if u == 0x05E9 else {}
            pts.update(hb_holam=(h, HOLAM_Y), hb_dagesh=(dx, dy), hb_above=(ab, ABOVE_Y),
                       hb_below=b if isinstance(b, tuple) else (b, BELOW_Y))
        b = I[u]
        k = tan(now(I[u]))           # move each with the slant; inside final kaf, at the vowel's own height
        pts = {n: (round(x + k * ((y - 190 if n == "hb_below" and y > 0 else y) - PIVOT)), y) for n, (x, y) in pts.items()}
        if not a.reset_anchors: pts.update({k: v for k, v in anchors(b).items() if k in pts})
        b = re.sub(r'^AnchorPoint: "hb_.*\n', "", b, flags=re.M)
        if "\nGlyphClass:" not in b: b = re.sub(r"^(Width: .*\n)", r"\1GlyphClass: 2\n", b, count=1, flags=re.M)
        new[u] = b.replace("LayerCount:", "".join('AnchorPoint: "%s" %s %s basechar 0\n' % (k, num(x), num(y))
                                                  for k, (x, y) in pts.items()) + "LayerCount:", 1)

    # ---- marks and spacing signs: from Regular
    rg = {gid(b): u for u, b in R.items()}
    K = tan(MARK_SLANT); mid = {}
    def middle(u):
        if u not in mid: mid[u] = sum(extent(u, R, rg)) / 2
        return mid[u]
    def refer(u, m):
        """the reference, changed so that glyph u is slanted as a whole though its part already is"""
        v = rg[int(m[1])]; kind, p, q, r_, s, x, y, end = m[3].split(" ", 7)
        p, q, r_, s, x, y = map(float, (p, q, r_, s, x, y))       # X = p*x + r*y + dx, Y = q*x + s*y + dy
        k0, y0 = (tan(now(I[v])), PIVOT) if v == 0x05E0 else (K, middle(v))
        r_, s, x, y = r_ - p * k0, s - q * k0, x + p * k0 * y0, y + q * k0 * y0      # undo the part's slant
        p, r_, x = p + K * q, r_ + K * s, x + K * (y - middle(u))                    # slant the whole
        return "Refer: %d %d %s %s %s" % (ids[v], v, kind, " ".join(("%.5f" % (z + 0)).rstrip("0").rstrip(".").replace("-0.00001", "0") if abs(z) > 1e-5 else "0" for z in (p, q, r_, s, x, y)), end)
    for u in MARKS + list(SPACING) + [NUN_HAFUKHA]:
        b = R[u]; head = b[:b.index("LayerCount:")]
        fore = b[b.index("\nFore\n") + 1:] if "\nFore\n" in b else "EndChar\n"
        fore = re.sub(r'^Comment: .*\n', "", fore, flags=re.M)
        head = re.sub(r"^(Encoding: -?\d+ -?\d+) \d+", r"\1 %d" % ids[u], head, flags=re.M)
        if u == NUN_HAFUKHA: head = re.sub(r"^Width: .*", re.search(r"^Width: .*", I[0x05E0], re.M)[0], head, flags=re.M)
        fore = re.sub(r"^Refer: (\d+) (-?\d+) (.*)", lambda m: refer(u, m), fore, flags=re.M)
        fore = shear_outline(fore, K, middle(u))
        new[u] = head + "LayerCount: 2\n" + fore.replace("EndChar\n", NOTE + "\nEndChar\n")

    # ---- letters with built-in points
    for u, (base, marks) in COMPOSED.items():
        at = anchors(new.get(base, I[base])); w = re.search(r"^Width: (\S+)", I[base], re.M)[1]; refs = []
        if base == 0x05F2: at = {"hb_below": (float(w) / 2, BELOW_Y)}
        for m in marks:
            k = [c for c in anchors(new[m], "mark") if c in at and not c.endswith("_mk")][0]
            (bx, by), (mx, my) = at[k], anchors(new[m], "mark")[k]
            refs.append("Refer: %d %d N 1 0 0 1 %s %s 2\n" % (ids[m], m, num(bx - mx), num(by - my)))
        refs.append("Refer: %d %d N 1 0 0 1 0 0 2\n" % (ids[base], base))
        new[u] = ("StartChar: uni%04X\nEncoding: %d %d %d\nWidth: %s\nGlyphClass: 2\nFlags: HW\nLayerCount: 2\nFore\n"
                  % (u, u, u, ids[u], w)) + "".join(refs) + NOTE + "\nEndChar\n"

    # ---- write
    where = blocks(t); add = ""; changed = [u for u in new if u not in I or new[u] != I[u]]
    for u in sorted((u for u in new if u in where), key=lambda u: -where[u].start()):
        t = t[:where[u].start()] + new[u] + t[where[u].end():]
    for u in sorted((u for u in new if u not in where), key=lambda u: ids[u]): add += "\n" + new[u]
    i = t.rindex("EndChars"); t = t[:i].rstrip("\n") + "\n" + add + t[i:]
    t = re.sub(r"^(BeginChars: \d+) \d+", lambda m: "%s %d" % (m[1], nxt), t, count=1, flags=re.M)
    print("%d glyphs change (%d new)" % (len(changed), sum(u not in I for u in changed)))
    if a.apply and t != old:
        open(path, "w", encoding="utf-8", newline="").write(t); print("wrote", path)
    return 0


if __name__ == "__main__": sys.exit(main())
