#!/usr/bin/env python3
"""a_position.py - where Regular's a stands between its neighbors.

USAGE
    python3 a_position.py [--write]
    python3 a_position.py -h

    --write    change the Regular master (default: only say what would change)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/latin/a_position.py            see what would change
    python3 sources/masters/glyphs/latin/a_position.py --write    write it, then run the draft build,
                                                                  gen_kern.py and the full build

The a stood nearer to the letter before it than to the letter after it (leader).  Its bowl now begins
41 units from the left edge instead of 35; its shape and its width are unchanged.  Accents, tails,
strokes and anchors move along, and the a in a circle stays in the middle.
Running it again changes nothing.
"""
import argparse
import re
from pathlib import Path

MASTER = Path(__file__).resolve().parents[2] / "EruditioRegular.sfd"
LEFT = 41                       # the left edge of the bowl
GLYPH = re.compile(r"^StartChar: (\S+)\r?\n.*?^EndChar", re.M | re.S)
POINTS = re.compile(r"^( ?)(-?[\d.]+(?: -?[\d.]+)+)( [mlc] \S+.*)$", re.M)
REFER = re.compile(r"^(Refer: (\d+) -?\d+ \w (\S+) \S+ \S+ \S+) (\S+)", re.M)


def num(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="change the master")
    a = ap.parse_args()
    text = MASTER.read_bytes().decode("latin-1")
    glyphs = {m[1]: m[0] for m in GLYPH.finditer(text)}
    number = {n: re.search(r"^Encoding: \S+ \S+ (\d+)", g, re.M)[1] for n, g in glyphs.items()}
    dx = LEFT - min(float(x) for m in POINTS.finditer(glyphs["a"]) for x in m[2].split()[::2])
    if not dx:
        print("Regular: unchanged")
        return
    width = lambda g: re.search(r"^Width: (\d+)", g, re.M)[1]
    moved, todo = {"a"}, ["a"]                                  # a and what is a with something added
    while todo:
        n = number[todo.pop()]
        for name, g in glyphs.items():
            if name not in moved and width(g) == width(glyphs["a"]) and any(r[1] == n for r in REFER.findall(g)):
                moved.add(name); todo.append(name)
    numbers = {number[n] for n in moved}
    new = {}
    for name, g in glyphs.items():
        if name in moved:
            g = POINTS.sub(lambda m: m[1] + " ".join(num(float(v) + dx * (i % 2 == 0)) for i, v in enumerate(m[2].split())) + m[3], g)
            g = re.sub(r'^(AnchorPoint: "\w+") (\S+)', lambda m: f"{m[1]} {num(float(m[2]) + dx)}", g, flags=re.M)
            g = REFER.sub(lambda m: m[0] if m[2] in numbers else f"{m[1]} {num(float(m[4]) + dx)}", g)
        elif "SplineSet" in g:                                  # in a circle
            g = REFER.sub(lambda m: f"{m[1]} {num(float(m[4]) - dx * float(m[3]))}" if m[2] in numbers else m[0], g)
        if g != glyphs[name]:
            new[name] = g
    print(f"Regular: {num(dx)} units to the right:", " ".join(new))
    if a.write:
        MASTER.write_bytes(GLYPH.sub(lambda m: new.get(m[1], m[0]), text).encode("latin-1"))


if __name__ == "__main__":
    main()
