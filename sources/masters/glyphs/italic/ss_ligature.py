#!/usr/bin/env python3
"""ss_ligature.py - the joined ss of Italic and Bold Italic.

USAGE
    python3 ss_ligature.py [--write]
    python3 ss_ligature.py -h

    --write    put the outlines in the Italic and Bold Italic masters (default: only say what changes)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/italic/ss_ligature.py            see whether ss changes
    python3 sources/masters/glyphs/italic/ss_ligature.py --write    write it, then run the draft build,
                                                                    gen_kern.py and the full build

Two s's of the font, as far apart as when they are typed without the ligature. One thin stroke comes
out of the foot of the first, crosses both and closes the top of the second, as in the italics of the
16th century. The points stand at the extremes and the curvature runs through
them without jumps, so the outlines differ from the s's by a few units. Running it again changes nothing.
"""
import argparse
import re
from pathlib import Path

MASTERS = Path(__file__).resolve().parents[2]
LIGATURES = {            # width, outline: the first s, the lower edge of the stroke, the second s, the upper edge
    "Italic": (568, """134 -6 m 0
 224 -6 283 45 283 117 c 0
 283 223 159 277 159 348 c 0
 159 374 177 395 204 395 c 0
 239 395 257 364 273 349 c 0
 282 340 291 336 300 336 c 0
 320 336 335 355 335 378 c 0
 335 414 298 438 239 438 c 0
 149 438 100 377 100 315 c 0
 100 217 224 159 224 84 c 0
 224 52 199 24 150 24 c 0
 105 24 85 47 85 70 c 0
 85 120 180 146 315 190 c 0
 482 245 627 308 627 380 c 0
 627 412 597 438 528 438 c 0
 428 438 380 376 380 315 c 0
 380 216 504 153 504 84 c 0
 504 57 484 37 455 37 c 0
 419 37 402 68 385 84 c 0
 377 92 368 96 359 96 c 0
 339 96 324 76 324 52 c 0
 324 17 359 -6 420 -6 c 0
 507 -6 563 45 563 117 c 0
 563 224 439 270 439 348 c 0
 439 381 462 410 512 410 c 0
 557 410 578 387 578 363 c 0
 578 307 462 271 306 218 c 0
 133 159 35 111 35 53 c 0
 35 19 70 -6 134 -6 c 0"""),
    "BoldItalic": (700, """160 -8 m 0
 267 -8 328 48 328 118 c 0
 328 215 203 286 203 357 c 0
 203 383 219 400 239 400 c 0
 282 400 290 324 332 324 c 0
 357 324 374 349 374 382 c 0
 374 429 334 449 264 449 c 0
 163 449 96 393 96 323 c 0
 96 230 220 158 220 84 c 0
 220 53 198 24 152 24 c 0
 109 24 89 46 89 69 c 0
 89 117 182 148 357 195 c 0
 560 250 743 301 743 383 c 0
 743 428 687 449 604 449 c 0
 494 449 426 393 426 323 c 0
 426 230 551 155 551 84 c 0
 551 58 535 41 515 41 c 0
 472 41 464 117 422 117 c 0
 397 117 380 92 380 59 c 0
 380 12 420 -8 490 -8 c 0
 591 -8 658 49 658 118 c 0
 658 211 534 285 534 357 c 0
 534 387 556 414 603 414 c 0
 649 414 668 391 668 369 c 0
 668 305 514 285 344 235 c 0
 155 179 9 127 9 54 c 0
 9 10 65 -8 160 -8 c 0"""),
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="change the masters")
    a = ap.parse_args()
    for style, (width, outline) in LIGATURES.items():
        path = MASTERS / f"Eruditio{style}.sfd"
        old = path.read_bytes().decode("latin-1")
        new, n = re.subn(r"(^StartChar: s_s\n(?:(?!^EndChar).*\n)*?Width: )\d+(\n(?:(?!^EndChar).*\n)*?SplineSet\n)(?:.*\n)*?(EndSplineSet)",
                         lambda m: m[1] + str(width) + m[2] + outline + "\n" + m[3], old, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"ss_ligature.py: no s_s with an outline in {path.name}.")
        print(style, "unchanged" if new == old else "ss changes")
        if a.write:
            path.write_bytes(new.encode("latin-1"))


if __name__ == "__main__":
    main()
