#!/usr/bin/env python3
"""c_like_e.py - Regular and Bold c, drawn on the bowl of e.

USAGE
    python3 c_like_e.py [--write]
    python3 c_like_e.py -h

    --write    put the outlines in the Regular and Bold masters (default: only say what changes)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/latin/c_like_e.py            see what would change
    python3 sources/masters/glyphs/latin/c_like_e.py --write    write it, then run the draft build,
                                                                gen_kern.py and the full build

The left side, the shoulder and the foot of c are e's own curves, at e's distance from the letter
before; the top bends down into its terminal instead of running out flat. (The italic c already
follows e.) Glyphs that refer to c get its new width, and what stands beside or above it moves along.
The cent sign and the c with stroke are c, by reference, and a stroke; the c with curl has c's curves
up to its tail.
Running it again changes nothing.
"""
import argparse
import re
from pathlib import Path

MASTERS = Path(__file__).resolve().parents[2]
# width, how far the accents and the bottom marks move with the bowl, outline
C = {
    "Regular": (412, 9, """239 -7 m 256
 315.5 -7 356 30 383 67 c 257
 387 74 389 80 389 85 c 256
 389 94 387 98 383 98 c 257
 376 93 l 258
 358 80 320 58 264 58 c 256
 188 58 104 129 104 263 c 256
 104 349 152 399 212 399 c 256
 246 399 268 383 288 353 c 256
 305 327 314 318 334 318 c 256
 356 318 369 335 369 358 c 256
 369 372 365 383 355 392 c 256
 325 420 280 436 220 436 c 256
 127 436 37 349 37 209 c 256
 37 89 110.5 -7 239 -7 c 256"""),
    "Bold": (450, 9, """242 -9 m 0
 337 -9 405 60 423 88 c 0
 425 91 426 100 426 107 c 0
 426 113 421 123 414 125 c 1
 393 102 360 75 302 75 c 0
 248 75 162 122 162 262 c 0
 162 355 201 406 248 406 c 0
 267 406 279 388 292 365 c 0
 305 342 325 319 352 319 c 0
 385 319 406 344 406 375 c 0
 406 392 400 405 387 415 c 0
 358 437 310 447 254 447 c 0
 139 447 32 326 32 200 c 0
 32 69 130 -9 242 -9 c 0"""),
}
# signs made from c: width, how far their anchors move, where c is placed (None: not referred to), outline
SIGNS = {
    "Regular": {
        "cent": (464, 0, 23, """231 -45 m 257
 314 466 l 257
 314 471 302 474 279 474 c 257
 196 -36 l 257
 196 -42 208 -45 231 -45 c 257"""),
        "uni023C": (412, 0, 0, """7 -32 m 1
 9 -36 12 -36 16 -36 c 0
 26 -36 48 -31 54 -21 c 1
 419 462 l 1
 415 464 411 466 407 466 c 0
 391 466 379 461 371 452 c 2
 7 -32 l 1"""),
        "uni0255": (450, 10, None, """239 -7 m 0
 283 -7 325 16 357 40 c 1
 331 74 l 1
 313 64 290 58 264 58 c 0
 188 58 104 129 104 263 c 0
 104 349 152 399 212 399 c 0
 246 399 268 383 288 353 c 0
 305 327 314 318 334 318 c 0
 356 318 369 335 369 358 c 0
 369 372 365 383 355 392 c 0
 325 420 280 436 220 436 c 0
 127 436 37 349 37 209 c 0
 37 89 110.5 -7 239 -7 c 0
317.7 64.5 m 1
 342.3 30.5 l 1
 401.9 73.7 442.6 124.3 413.4 158.4 c 1
 372.9 201.3 298.9 141.3 272.7 50.7 c 1
 259.3 6.9 249.2 -52.7 213 -85.1 c 1
 229 -102.9 l 1
 268.8 -67.3 290.7 -7 305.3 41.3 c 1
 323.3 103.5 356.7 163.1 384.6 133.6 c 1
 403.8 111.2 356.9 92.9 317.7 64.5 c 1"""),
    },
    "Bold": {
        "cent": (482, 0, 11, """281 481 m 1
 198 -29 l 1
 201 -35 224 -38 233 -38 c 1
 316 473 l 1
 316 480 289 481 281 481 c 1"""),
        "uni023C": (450, 0, 0, """-6 -29 m 0
 -10 -35 -2 -40 7 -40 c 0
 30 -40 47 -32 53 -23 c 0
 462 459 l 0
 464 463 456 470 445 470 c 0
 426 470 412 465 402 455 c 0
 -6 -29 l 0"""),
        "uni0255": (472, 9, None, """242 -9 m 0
 296 -9 345 16 381 41 c 1
 352 80 l 1
 338 77 320 75 302 75 c 0
 248 75 162 122 162 262 c 0
 162 355 201 406 248 406 c 0
 267 406 279 388 292 365 c 0
 305 342 325 319 352 319 c 0
 385 319 406 344 406 375 c 0
 406 392 400 405 387 415 c 0
 358 437 310 447 254 447 c 0
 139 447 32 326 32 200 c 0
 32 69 130 -9 242 -9 c 0
337.6 66.5 m 1
 363.9 29.1 l 1
 426.1 75.4 468.7 129.4 438.7 165.3 c 1
 394.2 213.6 320.1 147.6 293.2 52.4 c 1
 279.8 7.3 269.2 -53.8 232.9 -87.1 c 1
 250.8 -107.6 l 1
 291.2 -70.6 313.9 -8.2 328.7 41.9 c 1
 345.5 101.3 369 164 399.6 130.8 c 1
 416.5 110.5 371.8 91.9 337.6 66.5 c 1"""),
    },
}
NAME = re.compile(r"^StartChar: (\S+)\n.*?^EndChar$", re.M | re.S)
REFER = re.compile(r"^(Refer: (\d+) -?\d+ \w) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+)( .*)$", re.M)


def redraw(text, width, dx, outline):
    blocks = {m[1]: m[0] for m in NAME.finditer(text)}
    c = blocks["c"]
    if outline in c:
        return text, []
    grow = width - int(re.search(r"^Width: (\d+)", c, re.M)[1])
    number = re.search(r"^Encoding: \S+ \S+ (\d+)", c, re.M)[1]
    new = {}
    b = re.sub(r"^Width: \d+", f"Width: {width}", c, flags=re.M)
    b = re.sub(r"^(AnchorPoint: \"\w+\") (\S+)", lambda m: f"{m[1]} {float(m[2]) + dx:g}", b, flags=re.M)
    new["c"] = re.sub(r"^SplineSet\n.*?^EndSplineSet", lambda m: "SplineSet\n" + outline + "\nEndSplineSet", b, count=1, flags=re.M | re.S)
    for name, b in blocks.items():
        refs = REFER.findall(b)
        mine = next((r for r in refs if r[1] == number), None)
        if not mine:
            continue
        scale, x = float(mine[2]), float(mine[6])
        one = len(refs) == 1
        if "\nSplineSet" in b:                                  # in a circle: stays in the middle
            old = f"{mine[0]} {' '.join(mine[2:8])}"
            b = b.replace(old, f"{mine[0]} {' '.join(mine[2:6])} {x - scale * dx:g} {mine[7]}")
        else:
            wide = int(re.search(r"^Width: (\d+)", b, re.M)[1])
            b = re.sub(r"^Width: \d+", f"Width: {wide + round(scale * grow)}", b, flags=re.M)
            b = re.sub(r"^(AnchorPoint: \"\w+\") (\S+)", lambda m: f"{m[1]} {float(m[2]) + scale * dx:g}", b, flags=re.M)
            if not one and x == 0:                              # accents, and what follows c in a sign like c/o
                b = REFER.sub(lambda m: m[0] if m[2] == number else
                              f"{m[1]} {m[3]} {m[4]} {m[5]} {m[6]} {float(m[7]) + (dx if wide < 600 else grow):g} {m[8]}{m[9]}", b)
        new[name] = b
    return NAME.sub(lambda m: new.get(m[1], m[0]), text), list(new)


def signs(text, style):
    """the text with the signs made from c redrawn, and their names if anything changed"""
    blocks = {m[1]: m[0] for m in NAME.finditer(text)}
    number = lambda n: re.search(r"^Encoding: \S+ \S+ (\d+)", blocks[n], re.M)[1]
    new = {}
    for name, (width, dx, at, outline) in SIGNS[style].items():
        b = blocks[name]
        fore = "SplineSet\n" + outline + "\nEndSplineSet\n"
        if at is not None:
            fore += f"Refer: {number('c')} 99 N 1 0 0 1 {at} 0 2\n"
        if fore in b:
            continue
        b = re.sub(r"^Width: \d+", f"Width: {width}", b, flags=re.M)
        b = re.sub(r"^(AnchorPoint: \"\w+\") (\S+)", lambda m: f"{m[1]} {float(m[2]) + dx:g}", b, flags=re.M)
        new[name] = re.sub(r"^SplineSet\n.*?^EndSplineSet\n", lambda m: fore, b, count=1, flags=re.M | re.S)
        if name == "uni0255":                                   # tɕ in one: the curl stays where it stood beside t
            user = blocks["uni02A8"]
            new["uni02A8"] = re.sub(rf"^(Refer: {number(name)} -?\d+ \w 1 0 0 1) (\S+)", lambda m: f"{m[1]} {float(m[2]) - dx:g}", user, flags=re.M)
    return NAME.sub(lambda m: new.get(m[1], m[0]), text), list(new)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="change the masters")
    a = ap.parse_args()
    for style, (width, dx, outline) in C.items():
        path = MASTERS / f"Eruditio{style}.sfd"
        raw = path.read_bytes().decode("latin-1")
        lone = [m.start() for m in re.finditer(r"(?<!\r)\n", raw)] if "\r\n" in raw else []
        if lone:                                                # keep the few bare line ends the file has
            raw = re.sub(r"(?<!\r)\n", "\0", raw)
        text, changed = redraw(raw.replace("\r\n", "\n"), width, dx, outline)
        text, more = signs(text, style)
        changed += more
        if "\r\n" in raw:
            text = text.replace("\n", "\r\n").replace("\0", "\n")
        print(style + ":", " ".join(changed) or "unchanged")
        if a.write and changed:
            path.write_bytes(text.encode("latin-1"))


if __name__ == "__main__":
    main()
