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
16th century. Running it again changes nothing.
"""
import argparse
import re
from pathlib import Path

MASTERS = Path(__file__).resolve().parents[2]
LIGATURES = {            # width, outline: the first s, the lower edge of the stroke, the second s, the upper edge
    "Italic": (594, """134 -6 m 0
 224 -6 283 44 283 117 c 0
 283 162 252 209 221 240 c 0
 190 271 159 313 159 348 c 0
 159 372 176 394 204 394 c 0
 240 394 260 369 275 350 c 0
 282 340 291 335 300 335 c 0
 320 335 334 355 334 379 c 0
 334 385 332 392 329 400 c 1
 307 425 277 438 239 438 c 0
 160 438 100 371 100 315 c 0
 100 270 131 223 162 192 c 0
 193 161 224 119 224 84 c 0
 224 56 194 32 150 32 c 0
 102 32 60 44 60 62 c 0
 60 90 176 134 316 187 c 0
 496 255 654 312 654 384 c 0
 654 418 600 438 534 438 c 0
 440 438 380 371 380 315 c 0
 380 270 411 223 442 192 c 0
 473 161 504 119 504 84 c 0
 504 61 484 38 455 38 c 0
 419 38 399 63 384 83 c 0
 377 92 368 97 359 97 c 0
 339 97 325 75 325 51 c 0
 325 44 327 37 330 32 c 1
 352 7 382 -6 420 -6 c 0
 504 -6 563 44 563 117 c 0
 563 162 532 209 501 240 c 0
 470 271 439 313 439 348 c 0
 439 376 466 400 518 400 c 0
 570 400 602 390 602 372 c 0
 602 326 466 277 306 216 c 0
 136 151 8 106 8 46 c 0
 8 12 62 -6 134 -6 c 0"""),
    "BoldItalic": (700, """160 -8 m 0
 252 -8 328 46 328 118 c 0
 328 188 204 300 204 357 c 0
 204 388 214 400 239 400 c 0
 287 400 283 323 333 323 c 0
 357 323 373 346 373 383 c 0
 373 398 369 411 362 420 c 1
 339 439 307 449 264 449 c 0
 172 449 96 396 96 323 c 0
 96 253 220 141 220 84 c 0
 220 54 196 32 158 32 c 0
 116 32 84 44 84 62 c 0
 84 94 206 138 358 194 c 0
 546 263 744 314 744 386 c 0
 744 428 680 449 604 449 c 0
 502 449 426 396 426 323 c 0
 426 253 550 141 550 84 c 0
 550 53 540 41 515 41 c 0
 473 41 467 118 421 118 c 0
 397 118 381 95 381 58 c 0
 381 43 384 31 390 24 c 1
 415 3 449 -8 490 -8 c 0
 582 -8 658 46 658 118 c 0
 658 188 534 300 534 357 c 0
 534 388 554 406 598 406 c 0
 646 406 672 395 672 376 c 0
 672 332 516 299 344 236 c 0
 156 167 8 122 8 50 c 0
 8 12 76 -8 160 -8 c 0"""),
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
