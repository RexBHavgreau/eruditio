#!/usr/bin/env python3
"""release_font.py - stamp a version on the built font and write release copies: TrueType (.ttf) and OpenType (.otf).

USAGE
    python3 release_font.py BUILT.otf VERSION OUTDIR [STYLE]
    python3 release_font.py -h

    BUILT.otf   the font build.py made (OpenType with CFF outlines)
    VERSION     the release tag: v0.001, v0.002 ... v1.000, optionally with a label: v0.004-beta
    OUTDIR      folder for the release files (made if missing)
    STYLE       optional explicit style: Regular, Italic, Bold, or BoldItalic

EXAMPLES (from the repository root)
    fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
    python3 .github/scripts/release_font.py family/build/EruditioRegular.otf v0.001 release
        -> release/Eruditio-Regular-0.001.ttf   (TrueType: for Word, which embeds it)
           release/Eruditio-Regular-0.001.otf   (OpenType CFF)

    python3 .github/scripts/release_font.py family/build/EruditioRegular.otf v0.004-beta release

VERSION NUMBERS
    A font's version is one number with three decimals, written in the font as "Version 0.001".
    The tag must be that number: v0.001, v0.002 ... Below 1.000 the font is in development;
    release 1.000 when it is ready for general use, then 1.001, 1.002 ... A label after a hyphen
    (v0.004-beta, v0.004-rc1) is added to the version string, not to the number.
    The SFD is not changed: the version is set on the built files only.

WHAT IT DOES
    * Sets the version: head.fontRevision, name 5 ("Version 0.001"; with the label if any, and
      "development" below 1.000), name 3 (unique ID) and the CFF version.
    * Converts the outlines to TrueType quadratic curves (fontTools cu2qu, within 1 unit) and adds a
      gasp table for smooth unhinted rendering on Windows. Glyphs, cmap, GDEF, GSUB and GPOS are kept
      as they are, so the .ttf shapes text exactly as the .otf does.
"""
import os
import re
import sys

if len(sys.argv) not in (4, 5) or sys.argv[1] in ("-h", "--help"):
    print(__doc__)
    sys.exit(0 if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help") else 2)

from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable

src, tag, outdir = sys.argv[1:4]
style_override = sys.argv[4] if len(sys.argv) == 5 else None
if style_override is not None and style_override not in ("Regular", "Italic", "Bold", "BoldItalic"):
    sys.exit("release_font.py: STYLE must be Regular, Italic, Bold, or BoldItalic.")
m = re.fullmatch(r"v?(\d+)\.(\d{3})(?:-([0-9A-Za-z.]+))?", tag)
if not m:
    sys.exit(f"release_font.py: the tag {tag!r} is not a font version. Use v0.001, v0.002 ... v1.000, "
             "optionally with a label such as v0.004-beta (run with -h for details).")
number = f"{int(m.group(1))}.{m.group(2)}"
label = m.group(3) or ""
stage = "; development" if int(m.group(1)) == 0 else ""
version_string = f"Version {number}" + (f" {label}" if label else "") + stage


def set_version(font, style_override=None):
    font["head"].fontRevision = float(number)
    name = font["name"]
    family = name.getDebugName(1) or "Eruditio"
    style = style_override or name.getDebugName(2) or "Regular"
    if style == "BoldItalic":
        style = "Bold Italic"        # the name font menus show; the PostScript name has no space
    if style_override:
        full_name = family if style == "Regular" else f"{family} {style}"
        ps = f"{family.replace(' ', '')}-{style.replace(' ', '')}"
        # Preserve the shared Eruditio family while exposing each face as a
        # distinct selectable style in Word and other font menus.
        for platform, encoding, language in ((3, 1, 0x409), (1, 0, 0)):
            name.setName(family, 1, platform, encoding, language)
            name.setName(style, 2, platform, encoding, language)
            name.setName(full_name, 4, platform, encoding, language)
            name.setName(ps, 6, platform, encoding, language)
            name.setName(family, 16, platform, encoding, language)
            name.setName(style, 17, platform, encoding, language)

        os2 = font["OS/2"]
        if not 1 <= os2.usWidthClass <= 9:
            os2.usWidthClass = 5  # normal; 0 is invalid and WPF apps skip such a font
        os2.fsSelection &= ~0x61  # clear REGULAR, ITALIC, and BOLD
        if style == "Regular":
            os2.fsSelection |= 0x40
            os2.usWeightClass = 400
            font["head"].macStyle &= ~0x03
        elif style == "Italic":
            os2.fsSelection |= 0x01
            os2.usWeightClass = 400
            font["head"].macStyle = (font["head"].macStyle & ~0x03) | 0x02
        elif style == "Bold Italic":
            os2.fsSelection |= 0x21
            os2.usWeightClass = 700
            font["head"].macStyle |= 0x03
        else:
            os2.fsSelection |= 0x20
            os2.usWeightClass = 700
            font["head"].macStyle = (font["head"].macStyle & ~0x03) | 0x01
    else:
        ps = name.getDebugName(6) or family

    name.setName(version_string, 5, 3, 1, 0x409)
    name.setName(version_string, 5, 1, 0, 0)
    uid = f"{number};{ps}"
    name.setName(uid, 3, 3, 1, 0x409)
    name.setName(uid, 3, 1, 0, 0)
    if "CFF " in font:
        font["CFF "].cff.topDictIndex[0].version = number
        if style_override:
            font["CFF "].cff.fontNames = [ps]
            font["CFF "].cff.topDictIndex[0].FontName = ps


def to_truetype(font):
    order = font.getGlyphOrder()
    gs = font.getGlyphSet()
    glyphs = {}
    for g in order:
        pen = TTGlyphPen(gs)
        gs[g].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
        glyphs[g] = pen.glyph()
    font["loca"] = newTable("loca")
    font["glyf"] = glyf = newTable("glyf")
    glyf.glyphOrder = order
    glyf.glyphs = glyphs
    del font["CFF "]
    if "VORG" in font:
        del font["VORG"]
    glyf.compile(font)
    hmtx = font["hmtx"]
    for g, glyph in glyf.glyphs.items():
        if hasattr(glyph, "xMin"):
            hmtx[g] = (hmtx[g][0], glyph.xMin)
    maxp = font["maxp"] = newTable("maxp")
    maxp.tableVersion = 0x00010000
    for k in ("maxZones",):
        setattr(maxp, k, 1)
    for k in ("maxTwilightPoints", "maxStorage", "maxFunctionDefs", "maxInstructionDefs",
              "maxStackElements", "maxSizeOfInstructions", "maxComponentElements"):
        setattr(maxp, k, 0)
    maxp.compile(font)
    post = font["post"]
    post.formatType = 2.0
    post.extraNames = []
    post.mapping = {}
    post.glyphOrder = order
    gasp = font["gasp"] = newTable("gasp")
    gasp.gaspRange = {0xFFFF: 0x000F}
    font.sfntVersion = "\x00\x01\x00\x00"


os.makedirs(outdir, exist_ok=True)
font = TTFont(src)
family = (font["name"].getDebugName(1) or "Eruditio").replace(" ", "")
style = (font["name"].getDebugName(2) or "Regular").replace(" ", "")
base = os.path.join(outdir, f"{family}-{style}-{number}" + (f"-{label}" if label else ""))
set_version(font, style_override)
family = (font["name"].getDebugName(1) or "Eruditio").replace(" ", "")
style = (font["name"].getDebugName(2) or "Regular").replace(" ", "")
base = os.path.join(outdir, f"{family}-{style}-{number}" + (f"-{label}" if label else ""))
font.save(base + ".otf")
print("wrote", base + ".otf", "-", version_string)
font = TTFont(base + ".otf")
to_truetype(font)
font.save(base + ".ttf")
print("wrote", base + ".ttf", "-", version_string)
