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
        if "\r\n" in raw:
            text = text.replace("\n", "\r\n").replace("\0", "\n")
        print(style + ":", " ".join(changed) or "unchanged")
        if a.write and changed:
            path.write_bytes(text.encode("latin-1"))


if __name__ == "__main__":
    main()
