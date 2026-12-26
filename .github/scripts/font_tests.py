#!/usr/bin/env python3
"""Structural sanity tests for the built font.  Exit 1 on any failure.

  font_tests.py FONT.otf

Checks:
  * the font carries its copyright and OFL notice and allows installable embedding,
    and OFL.txt gives the same copyright lines, notice and address;
  * precomposed letters (Unicode Lu/Ll/Lt) are never GDEF mark glyphs
    (a mark class makes HarfBuzz zero their advance and collapse the word);
  * combining marks (category Mn) are GDEF marks;
  * single line spacing is 1.35 and the same in the hhea and OS/2 typo values;
  * letters and signs with a width of their own (the accent ´, the letter ḏ) are not GDEF marks
    and do not attach to the letter before them;
  * no character is taller or deeper than the clipping limits for Windows;
  * every letter has a positive advance when shaped on its own;
  * Greek (basic + polytonic) and Latin coverage in the cmap;
  * a shaped Greek sample is as wide as the sum of its letters, +/- kerning;
  * a Hebrew vowel or accent with no letter (alone, after a space or punctuation) is shown on
    one dotted circle (U+25CC), the circle holds the mark, and pointed words get no circle;
  * two vowels on one letter are drawn alike in any typed order, as MAM orders them with a CGJ;
  * HarfBuzz accepts the GSUB and GPOS tables: a table whose 16-bit offsets wrap past 64 KB
    (as FontForge writes thousands of contextual rules) is dropped whole without a word; this is
    why the generated Hebrew files are compiled by fontTools (compile_features.py).
"""
import itertools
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

LICENSE = Path(__file__).resolve().parents[2] / "OFL.txt"
LINE_SPACING = 1.35      # times the type size, the same in every style and program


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
    for i, want in ((0, "Copyright"), (13, "SIL Open Font License"), (14, "OFL")):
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
            fails.append(f"{tag}: HarfBuzz rejects the table ({n} subtables); move large generated files to compiled_feature_files")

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

    for cp, name in sorted(cmap.items()):
        cat = unicodedata.category(chr(cp))
        if cat in ("Lu", "Ll", "Lt") and gclass.get(name) == 3:
            fails.append(f"U+{cp:04X} {name}: letter is classed as a GDEF mark")
        if cat == "Mn" and gclass and gclass.get(name) != 3 and 0x300 <= cp <= 0x36F:
            fails.append(f"U+{cp:04X} {name}: combining mark is not GDEF class 3")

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
                           ("\u05D1\u05B8\u034F\u05B7", 0), ("[\u05AF]", 0)):
            got = names(text).count(dc)
            if got != want:
                fails.append(f"dotted circle: {text!r} shows {got}, expected {want}")
        infos, pos = shape("\u05B8")
        marks = [p for i, p in zip(infos, pos) if font.glyph_to_string(i.codepoint) != dc]
        if not marks or marks[0].x_offset == 0 and marks[0].y_offset == 0:
            fails.append("dotted circle: a lone qamats is not attached to the circle")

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
    main(sys.argv[1])
