#!/usr/bin/env python3
"""pack_kerning.py - store the kerning of finished fonts compactly, and write their web fonts again.

USAGE
    python3 sources/pack_kerning.py FONT [FONT ...] [--web DIR]
    python3 sources/pack_kerning.py -h

    FONT       a finished .ttf or .otf; it is changed in place
    --web DIR  also write each FONT as DIR/<name>.woff2

EXAMPLES (from the repository root)
    python3 sources/pack_kerning.py fonts/otf/*.otf
    python3 sources/pack_kerning.py fonts/ttf/*.ttf --web fonts/webfonts

    sources/build.sh runs both of these itself, after it builds the fonts.

WHAT IT DOES
    The kerning is a large table that is mostly zeros. fontTools splits it into small tables
    without them, which cuts Bold Italic nearly in half. The spacing stays the same. (fontmake can
    do this while it compiles, but then takes minutes for each font instead of seconds.)
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fontTools.otlLib.optimize import compact
from fontTools.ttLib import TTFont

LEVEL = 9        # the most compact


def pack(path, web):
    before = path.stat().st_size
    font = TTFont(path, recalcTimestamp=False)
    compact(font, LEVEL)
    font.save(path)
    if web:
        font = TTFont(path, recalcTimestamp=False)
        font.flavor = "woff2"
        font.save(web / (path.stem + ".woff2"))
    return f"{path.name}: {before // 1000} KB -> {path.stat().st_size // 1000} KB"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 usage=argparse.SUPPRESS)
    ap.add_argument("fonts", nargs="+", type=Path, metavar="FONT")
    ap.add_argument("--web", type=Path, metavar="DIR")
    a = ap.parse_args()
    if a.web:
        a.web.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        for line in pool.map(pack, a.fonts, [a.web] * len(a.fonts)):
            print(line)


if __name__ == "__main__":
    main()
