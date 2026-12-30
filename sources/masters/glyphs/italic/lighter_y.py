#!/usr/bin/env python3
"""lighter_y.py - the italic y, made as light as the n, u and v beside it.

USAGE
    python3 lighter_y.py [--write]
    python3 lighter_y.py -h

    --write    put the outlines in the Italic and Bold Italic masters (default: only say what changes)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/italic/lighter_y.py            see whether y changes
    python3 sources/masters/glyphs/italic/lighter_y.py --write    write it, then run the draft build,
                                                                  gen_kern.py and the full build

The y drawn by Crimson had a main stroke 6 to 9 units thicker than v's, and a heavy tail. The points
below are the same points, moved 2 to 5 units inward. The accented y and the Cyrillic у refer to y and
follow it. Running it again changes nothing.
"""
import argparse
import re
from pathlib import Path

MASTERS = Path(__file__).resolve().parents[2]
OUTLINES = {
    "Italic": """33 -231 m 256
 120 -231 284 -84 402 106 c 256
 457 200 485 285 485 356 c 256
 485 409 472 435 445 435 c 256
 420 435 405 421 397 392 c 257
 413 360 421 324 421 285 c 256
 421 205 353 90 300 25 c 257
 300 91 298 141 289 251 c 256
 279 373 253 435 216 435 c 256
 183 435 110 369 102 349 c 257
 102 344 112 326 115 326 c 257
 128 343 158 373 170 373 c 256
 217 373 233 206 233 62 c 256
 233 -5 225 -50 210 -73 c 256
 169 -132 118 -163 63 -163 c 256
 33 -163 11 -159 -4 -150 c 257
 -19 -158 -27 -172 -27 -192 c 256
 -27 -215 -2 -231 33 -231 c 256""",
    "BoldItalic": """79 -216 m 1
 141 -216 228 -167 339 -54 c 0
 408 17 531 228 531 362 c 0
 531 425 508 449 479 449 c 0
 447 449 416 420 416 389 c 1
 432 362 452 309 452 273 c 0
 452 212 385 90 363 62 c 1
 358 140 346 231 325 316 c 0
 314 359 296 449 242 449 c 0
 191 449 95 367 80 331 c 1
 80 326 95 307 99 307 c 1
 110 322 153 360 172 360 c 0
 183 360 191 351 196 332 c 0
 229 213 252 84 252 8 c 0
 252 -33 245 -64 231 -82 c 0
 207 -112 174 -134 113 -134 c 0
 92 -134 66 -130 37 -122 c 1
 25 -135 19 -149 19 -165 c 0
 19 -201 44 -216 79 -216 c 0""",
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="change the masters")
    a = ap.parse_args()
    for style, outline in OUTLINES.items():
        path = MASTERS / f"Eruditio{style}.sfd"
        old = path.read_bytes().decode("latin-1")
        new, n = re.subn(r"(^StartChar: y\n(?:(?!^EndChar).*\n)*?SplineSet\n)(?:.*\n)*?(EndSplineSet)",
                         lambda m: m[1] + outline + "\n" + m[2], old, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"lighter_y.py: no y with an outline in {path.name}.")
        print(style, "unchanged" if new == old else "y changes")
        if a.write:
            path.write_bytes(new.encode("latin-1"))


if __name__ == "__main__":
    main()
