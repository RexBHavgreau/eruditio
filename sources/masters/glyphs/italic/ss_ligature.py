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
16th century. The upper loop is smaller than the lower one. The points stand at the extremes and the
curvature runs through them without jumps, so the outlines differ from the s's by a few units.
Running it again changes nothing.
"""
import argparse
import re
from pathlib import Path

MASTERS = Path(__file__).resolve().parents[2]
LIGATURES = {            # width, outline: the first s, the lower edge of the stroke, the second s, the upper edge
    "Italic": (545, """134 -6 m 0
 226 -6 283 46 283 117 c 0
 283 222 159 278 159 348 c 0
 159 375 178 395 204 395 c 0
 236 395 254 364 272 349 c 0
 282 340 291 337 300 337 c 0
 320 337 336 355 336 377 c 0
 336 411 301 438 239 438 c 0
 148 438 100 377 100 315 c 0
 100 215 224 157 224 84 c 0
 224 51 198 23 150 23 c 0
 105 23 85 47 85 71 c 0
 85 127 190 156 315 196 c 0
 473 246 588 315 588 381 c 0
 588 412 561 438 506 438 c 0
 423 438 380 376 380 315 c 0
 380 212 504 152 504 84 c 0
 504 56 482 37 455 37 c 0
 421 37 405 68 386 84 c 0
 377 92 368 95 359 95 c 0
 339 95 323 76 323 53 c 0
 323 20 356 -6 420 -6 c 0
 508 -6 563 46 563 117 c 0
 563 223 439 271 439 348 c 0
 439 383 465 409 496 409 c 0
 522 409 540 391 540 369 c 0
 540 321 459 276 306 224 c 0
 132 164 35 113 35 53 c 0
 35 20 66 -6 134 -6 c 0"""),
    "BoldItalic": (664, """160 -8 m 0
 276 -8 328 48 328 118 c 0
 328 225 202 286 202 357 c 0
 202 383 219 400 239 400 c 0
 281 400 289 325 332 325 c 0
 357 325 375 350 375 381 c 0
 375 427 334 449 264 449 c 0
 159 449 96 393 96 323 c 0
 96 225 220 159 220 84 c 0
 220 52 197 23 152 23 c 0
 111 23 90 46 90 70 c 0
 90 123 185 159 357 201 c 0
 551 249 700 310 700 386 c 0
 700 426 657 449 582 449 c 0
 482 449 426 393 426 323 c 0
 426 219 552 156 552 84 c 0
 552 58 535 41 515 41 c 0
 473 41 465 116 422 116 c 0
 397 116 379 91 379 60 c 0
 379 14 420 -8 490 -8 c 0
 596 -8 658 48 658 118 c 0
 658 216 534 282 534 357 c 0
 534 389 557 414 587 414 c 0
 613 414 631 396 631 374 c 0
 631 316 503 285 344 241 c 0
 152 188 9 128 9 54 c 0
 9 9 65 -8 160 -8 c 0"""),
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
