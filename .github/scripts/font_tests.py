#!/usr/bin/env python3
"""Structural sanity tests for the built font.  Exit 1 on any failure.

  font_tests.py FONT.otf
  font_tests.py --write-coverage FONT.otf   after adding characters: rewrite .github/qa/coverage.txt

Checks:
  * the font carries its copyright and OFL notice and allows installable embedding,
    and OFL.txt gives the same copyright lines, notice and address;
  * precomposed letters (Unicode Lu/Ll/Lt) are never GDEF mark glyphs
    (a mark class makes HarfBuzz zero their advance and collapse the word);
  * combining marks (category Mn, Hebrew included) are GDEF marks with no width, and attach to letters,
    apart from the few in LOOSE;
  * the font has exactly the characters listed in .github/qa/coverage.txt, all of them assigned in Unicode;
  * single line spacing is 1.35 and the same in the hhea and OS/2 typo values;
  * letters and signs with a width of their own (the accent ´, the letter ḏ) are not GDEF marks
    and do not attach to the letter before them;
  * no character is taller or deeper than the clipping limits for Windows;
  * every letter of every script has a width, and Latin and Greek letters keep it when shaped;
  * every Hebrew letter has a place for every vowel and accent (shin and sin dots: shin only),
    and letters with a point built in are taken apart so that more points can attach;
  * Greek (basic + polytonic) and Latin coverage in the cmap;
  * a shaped Greek sample is as wide as the sum of its letters, +/- kerning;
  * a Hebrew vowel or accent with no letter (alone, after a space or punctuation) is shown on
    one dotted circle (U+25CC), the circle holds the mark, and pointed words get no circle;
  * two vowels on one letter are drawn alike in any typed order, as MAM orders them with a CGJ;
  * no letter's kerning is hidden: programs stop at the first class table that lists a letter, so
    a second table for the same letter in the same lookup would never be read;
  * the default figures are those sources/family.json names, and figures beside capitals are lining;
  * superior and inferior figures, fractions and all-capital setting give the right glyphs, whatever kind
    of figures is on;
  * HarfBuzz accepts the GSUB and GPOS tables: a table whose 16-bit offsets wrap past 64 KB
    (as FontForge writes thousands of contextual rules) is dropped whole without a word; this is
    why the feature files are compiled by fontTools.
"""
import itertools
import json
import re
import sys
import unicodedata
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

BLOCKS = {
    "Basic Latin letters": range(0x41, 0x7B),
    "Greek and Coptic": [c for c in range(0x370, 0x400)
                         if unicodedata.category(chr(c)).startswith("L")
                         and c in (0x386, 0x388, 0x389, 0x38A, 0x38C, 0x38E, 0x38F, 0x390)
                         or 0x391 <= c <= 0x3C9 and c != 0x3A2],
    "Greek Extended (polytonic)": [c for c in range(0x1F00, 0x2000)
                                   if unicodedata.category(chr(c)) in ("Lu", "Ll", "Lt")],
}

COVERAGE = Path(__file__).resolve().parents[1] / "qa/coverage.txt"
# marks that stand beside or between letters, or that programs replace by others
LOOSE = {0x315, 0x31A, 0x31B, 0x340, 0x341, 0x344, 0x34F, 0x35C, 0x361}
LICENSE = Path(__file__).resolve().parents[2] / "OFL.txt"
FAMILY = Path(__file__).resolve().parents[2] / "sources/family.json"
# which figures old-style text gets: o old-style, L lining
FIGURES = {"in 1611 the": "oooo", "Gen 12:3, 15": "ooooo", "See I 12": "oo", "1995. In 2010": "oooooooo",
           "2 Corinthians 5": "oo", "THE BIBLE OF 1611": "LLLL", "1–2 SAMUEL 13:4–7": "LLLLLL", "WORLD, 1995": "LLLL",
           "P46 4QSam 11Q5": "LLLLLL",
           "1011/1010 BC": "L" * 8, "1,234,567 BC": "L" * 7, "12345 BC": "LLLLL", "970/969–931/930 BC": "L" * 12,
           "586 – 539 BC": "L" * 6, "KJV 1611 / 1769": "L" * 8, "Gen 1:1–3 NASB": "LLL", "1011/1010 bc": "oooooooo",
           "in 1995–1996, NASB": "oooooooo", "3:16. NASB": "ooo", "ΚΕΦ 12": "LL", "ГЛАВА 12": "LL"}
LINE_SPACING = 1.35      # times the type size, the same in every style and program


def label(c):
    return unicodedata.name(chr(c), {"Cc": "control character", "Co": "private use"}.get(unicodedata.category(chr(c)), "no name"))


def write_coverage(path):
    """every character of the font as ranges, one a line, with the name of the first"""
    runs = []
    for c in sorted(TTFont(path).getBestCmap()):
        if runs and runs[-1][1] == c - 1:
            runs[-1][1] = c
        else:
            runs.append([c, c])
    lines = ["# The characters every style must have; font_tests.py compares each font with this list."]
    lines += [f"U+{a:04X}" + (f"-{b:04X}" if b > a else "") + f"  {label(a)}" + (" ..." if b > a else "") for a, b in runs]
    COVERAGE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{COVERAGE.name}: {sum(b - a + 1 for a, b in runs)} characters")


def main(path):
    tt = TTFont(path)
    cmap = tt.getBestCmap()
    gclass = tt["GDEF"].table.GlyphClassDef.classDefs if "GDEF" in tt else {}
    face = hb.Face(hb.Blob.from_file_path(path))
    font = hb.Font(face)
    fails = []
    # Windows apps (WPF, DirectWrite) skip a font whose OS/2 weight or width class is out of range
    os2 = tt["OS/2"]
    if not 1 <= os2.usWidthClass <= 9:
        fails.append(f"OS/2 usWidthClass is {os2.usWidthClass}; it must be 1-9 (5 = normal)")
    if not 1 <= os2.usWeightClass <= 1000:
        fails.append(f"OS/2 usWeightClass is {os2.usWeightClass}; it must be 1-1000 (400 = regular)")
    if os2.fsType != 0:
        fails.append(f"OS/2 fsType is {os2.fsType}; it must be 0 (installable embedding), as the OFL allows")
    for i, want in ((0, "Copyright"), (13, "SIL Open Font License"), (14, "openfontlicense.org")):
        if want not in (tt["name"].getDebugName(i) or ""):
            fails.append(f"name {i} does not hold {want!r}; the OFL asks for its notice in the font")
    said = [(tt["name"].getDebugName(i) or "") for i in (0, 13, 14)]
    file = LICENSE.read_text(encoding="utf-8").splitlines()
    for line in [*said[0].split("; "), said[1].split(". This license")[0] + ".", said[2]]:
        if line not in file:
            fails.append(f"OFL.txt lacks a line that is in the font: {line!r}")
    wide = [f"U+{c:04X}" for c, g in cmap.items() if gclass.get(g) == 3 and tt["hmtx"][g][0] > 0
            and not unicodedata.category(chr(c)).startswith("M")]
    if wide:
        fails.append("spacing characters classed as marks, so they are drawn with no width: " + " ".join(wide))
    glyphs = tt.getGlyphSet()
    hhea = (tt["hhea"].ascent, tt["hhea"].descent, tt["hhea"].lineGap)
    typo = (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap)
    if hhea != typo or not os2.fsSelection & 1 << 7:
        fails.append(f"line spacing differs between programs: hhea {hhea}, OS/2 typo {typo}, USE_TYPO_METRICS {bool(os2.fsSelection & 1 << 7)}")
    spacing = (typo[0] - typo[1] + typo[2]) / tt["head"].unitsPerEm
    if abs(spacing - LINE_SPACING) > .002:
        fails.append(f"single line spacing is {spacing:.3f}, not {LINE_SPACING}")
    clipped = []
    for c, g in cmap.items():
        pen = BoundsPen(glyphs)
        glyphs[g].draw(pen)
        if pen.bounds and (pen.bounds[3] > os2.usWinAscent or -pen.bounds[1] > os2.usWinDescent):
            clipped.append(f"U+{c:04X}")
    if clipped:
        fails.append("taller or deeper than OS/2 usWinAscent/usWinDescent, so Windows may clip: " + " ".join(clipped))
    for tag in ("GSUB", "GPOS"):
        if tag in tt and not face.get_table_script_tags(tag):
            n = sum(lk.SubTableCount for lk in tt[tag].table.LookupList.Lookup)
            fails.append(f"{tag}: HarfBuzz rejects the table ({n} subtables)")

    gpos = tt["GPOS"].table
    kern = {i for r in gpos.FeatureList.FeatureRecord if r.FeatureTag == "kern" for i in r.Feature.LookupListIndex}
    hidden = set()
    for i in kern:
        seen = set()
        for st in gpos.LookupList.Lookup[i].SubTable:
            st = getattr(st, "ExtSubTable", st)
            if st.LookupType == 2 and st.Format == 2:
                hidden |= seen & set(st.Coverage.glyphs)
                seen |= set(st.Coverage.glyphs)
    if hidden:
        fails.append(f"{len(hidden)} letters whose kerning is partly hidden by an earlier table: " + " ".join(sorted(hidden)[:12]))

    def shape(s):
        buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties()
        hb.shape(font, buf, {})
        return buf.glyph_infos, buf.glyph_positions

    moved = []
    for c, g in cmap.items():
        if tt["hmtx"][g][0] > 0 and unicodedata.category(chr(c))[0] in "LSNP" \
                and unicodedata.bidirectional(chr(c)) != "R":
            pos = shape("x" + chr(c) + "x")[1]
            if len(pos) == 3 and (pos[1].x_offset or pos[1].y_offset):
                moved.append(f"U+{c:04X}")
    if moved:
        fails.append("letters or signs that jump onto the letter before them (a leftover mark anchor in the SFD): " + " ".join(moved))

    split = set()
    for lookup in tt["GSUB"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if sub.LookupType == 2:
                split.update(sub.mapping)
    attached = {}                    # each mark: the letters with a place for it
    for lookup in tt["GPOS"].table.LookupList.Lookup:
        for sub in lookup.SubTable:
            sub = getattr(sub, "ExtSubTable", sub)
            if sub.LookupType == 4:
                for mark, rec in zip(sub.MarkCoverage.glyphs, sub.MarkArray.MarkRecord):
                    attached.setdefault(mark, set()).update(
                        g for g, b in zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord) if b.BaseAnchor[rec.Class])
    for cp, name in sorted(cmap.items()):
        cat = unicodedata.category(chr(cp))
        if cat in ("Lu", "Ll", "Lt") and gclass.get(name) == 3:
            fails.append(f"U+{cp:04X} {name}: letter is classed as a GDEF mark")
        if cat == "Mn" and gclass.get(name) != 3:
            fails.append(f"U+{cp:04X} {name}: combining mark is not GDEF class 3")
        if cat == "Mn" and tt["hmtx"][name][0]:
            fails.append(f"U+{cp:04X} {name}: combining mark has a width")
        if cat == "Mn" and name not in attached and cp not in LOOSE:
            fails.append(f"U+{cp:04X} {name}: combining mark attaches to no letter")
        if cat in ("Lu", "Ll", "Lt", "Lo") and tt["hmtx"][name][0] <= 0:
            fails.append(f"U+{cp:04X} {name}: letter has no width")
        if cat == "Mn" and 0x590 < cp < 0x5C8:
            homes = [0x5E9] if cp in (0x5C1, 0x5C2) else [*range(0x5D0, 0x5EB), *range(0x5F0, 0x5F3)]
            lost = [chr(c) for c in homes if c in cmap and cmap[c] not in attached.get(name, ())]
            if lost:
                fails.append(f"U+{cp:04X} {name}: has no place on {' '.join(lost)}")
        if 0xFB1D <= cp < 0xFB4F and unicodedata.decomposition(chr(cp)) and name not in split:
            fails.append(f"U+{cp:04X} {name}: is not taken apart into letter and point")
        if cat == "Cn":
            fails.append(f"U+{cp:04X} {name}: not a character in Unicode")
    listed = {c for a, b in re.findall(r"^U\+(\w+)(?:-(\w+))?", COVERAGE.read_text(encoding="utf-8"), re.M)
              for c in range(int(a, 16), int(b or a, 16) + 1)}
    for what, cps in (("listed in coverage.txt but not in the font", listed - set(cmap)),
                      ("in the font but not in coverage.txt (add them with --write-coverage)", set(cmap) - listed)):
        if cps:
            fails.append(f"{len(cps)} characters {what}: " + " ".join(f"U+{c:04X}" for c in sorted(cps)[:12]))

    for label, cps in BLOCKS.items():
        missing = [f"U+{c:04X}" for c in cps if c not in cmap]
        if missing:
            fails.append(f"{label}: {len(missing)} missing, e.g. {', '.join(missing[:8])}")
        zero = []
        for c in cps:
            if c in cmap:
                _, pos = shape(chr(c))
                if not pos or pos[0].x_advance <= 0:
                    zero.append(f"U+{c:04X}")
        if zero:
            fails.append(f"{label}: zero advance for {len(zero)} letters, e.g. {', '.join(zero[:8])}")

    sample = "άέήίόύώ"
    _, pos = shape(sample)
    singles = sum(shape(ch)[1][0].x_advance for ch in sample)
    total = sum(p.x_advance for p in pos)
    if abs(total - singles) > 0.1 * singles:
        fails.append(f"Greek tonos sample: shaped width {total} vs sum of letters {singles}")

    if 0x25CC in cmap and 0x05D0 in cmap and 0x05B8 in cmap:   # Hebrew marks with no letter are shown on a dotted circle
        dc = cmap[0x25CC]
        names = lambda s: [font.glyph_to_string(i.codepoint) for i in shape(s)[0]]
        for text, want in (("\u05B8", 1), ("\u05B8\u0591", 1), ("\u05D1 \u05B8 \u05D1", 1),
                           ("\u05D1\u05C3\u05B4", 1), ("\u25CC\u05B8", 1),
                           ("\u05D1\u05B8\u0591\u05D3", 0), ("\u05E9\u05C1\u05B8", 0),
                           ("\u05D1\u05B8\u034F\u05B7", 0), ("[\u05AF]", 0), ("\u05D0\u05AF\u0592\u05D1", 0)):
            got = names(text).count(dc)
            if got != want:
                fails.append(f"dotted circle: {text!r} shows {got}, expected {want}")
        infos, pos = shape("\u05B8")
        marks = [p for i, p in zip(infos, pos) if font.glyph_to_string(i.codepoint) != dc]
        if not marks or marks[0].x_offset == 0 and marks[0].y_offset == 0:
            fails.append("dotted circle: a lone qamats is not attached to the circle")

    default = json.loads(FAMILY.read_text(encoding="utf-8"))["default_figures"]
    for text, want in FIGURES.items():
        for feature in ({}, {"onum": True}, {"tnum": True, "onum": True}):
            buf = hb.Buffer()
            buf.add_str(text)
            buf.guess_segment_properties()
            hb.shape(font, buf, feature)
            names = [font.glyph_to_string(i.codepoint) for i in buf.glyph_infos if text[i.cluster].isdigit()]
            got = "".join("o" if n.endswith((".osf", ".tosf")) else "L" for n in names)
            if got != ("L" * len(want) if default == "lining" and not feature else want):
                fails.append(f"figures: {text!r} with {feature or 'no feature'} gives {got}, not {want} (o: old-style, L: lining)")

    cmap_ = tt.getBestCmap()
    named = lambda s: [cmap_[ord(c)] for c in s]
    for text, tag, want in (("0123456789", "sups", named("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079")),
                            ("0123456789", "subs", named("\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089")),
                            ("13/16", "frac", ["one.numr", "three.numr", "fraction", "one.dnom", "six.dnom"]),
                            ("1\u20132", "case", ["one", "endash.case", "two"]), ("\u00bfA?", "case", ["questiondown.case", "A", "question"])):
        for other in ({}, {"lnum": True}, {"tnum": True}, {"onum": True, "tnum": True}):
            buf = hb.Buffer()
            buf.add_str(text)
            buf.guess_segment_properties()
            hb.shape(font, buf, {**other, tag: True})
            got = [font.glyph_to_string(i.codepoint).removesuffix(".tab") for i in buf.glyph_infos]
            if got != want:
                fails.append(f"{tag}: {text!r} with {other or 'nothing else'} gives {got}, not {want}")

    def drawn(s):   # glyphs and their positions, without the invisible CGJ
        infos, pos = shape(s); out, x = [], 0
        for i, p in zip(infos, pos):
            n = font.glyph_to_string(i.codepoint)
            if not (n == "space" and p.x_advance == 0):
                out.append((n, x + p.x_offset, p.y_offset))
            x += p.x_advance
        return sorted(out)
    # two vowels on one letter: the same in any typed order as MAM's order with a CGJ
    for enc in ("\u05DC\u05B7\u0596\u034F\u05B4", "\u05E0\u05B8\u05BD\u034F\u05B7",
                "\u05EA\u05BC\u05B8\u0591\u034F\u05B7", "\u05EA\u05B4\u034F\u05B0"):
        want = drawn(enc)
        marks = enc[1:].replace("\u034F", "").replace("\u05BC", "")
        for p in set(itertools.permutations(marks)):
            text = enc[0] + ("\u05BC" if "\u05BC" in enc else "") + "".join(p)
            if drawn(text) != want:
                fails.append(f"two vowels: {text!r} is not drawn as {enc!r}")

    if fails:
        print(f"{len(fails)} FAILURE(S):")
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("font_tests: all checks passed")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(print(__doc__))
    if sys.argv[1] == "--write-coverage":
        write_coverage(sys.argv[2])
    else:
        main(sys.argv[1])
