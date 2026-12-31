#!/usr/bin/env python3
"""lower_flat_tops.py - the height of v, w, x and y in Regular and Bold, and of the arm of Bold's k.

USAGE
    python3 lower_flat_tops.py [--write]
    python3 lower_flat_tops.py -h

    --write    change the Regular and Bold masters (default: only say what would change)

CHEAT SHEET (from the repository root)
    python3 sources/masters/glyphs/latin/lower_flat_tops.py            see what would change
    python3 sources/masters/glyphs/latin/lower_flat_tops.py --write    write it, then run the draft build,
                                                                       gen_kern.py and the full build

A flat top looks taller than a round one of the same height.  The raised ends of the serifs of v, w, x
and y therefore stand 12 thousandths of an em below the top of o, and the arm of Bold's k as far below
o as Regular's does (23 thousandths).  The serifs keep their shape; only the strokes below them are
shortened.  Letters that refer to these follow; accents stay at the height they have over every
lowercase letter.  Running it again changes nothing.
"""
import argparse
import re
from pathlib import Path

MASTERS = Path(__file__).resolve().parents[2]
# glyph: (height of the raised ends, where the serif begins, where the shortening begins, points right of)
FLAT = {
    "Regular": {n: (425, 399, 0, None) for n in ("v", "w", "x", "y", "uni024F")},
    "Bold": {**{n: (435, 399, 0, None) for n in ("v", "w", "x", "y", "uni024F")},
             **{n: (423, 374, 236, 232) for n in ("k", "kgreenlandic")},
             "f_k": (423, 374, 259, 560), "f_f_k": (423, 374, 259, 870)},
}


def number(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def lower(body, top, serif, base, right):
    """The glyph's text with its flat top at the height top, and that height before."""
    line = re.compile(r"^( ?)(-?[\d.]+(?: -?[\d.]+)+)( [mlc] \S+.*)$", re.M)
    move = lambda x, y: y > base and (right is None or x > right)
    pairs = lambda m: list(zip(*[iter([float(v) for v in m[2].split()])] * 2))
    old = max(y for m in line.finditer(body) for x, y in pairs(m) if move(x, y))
    if old == top:
        return body, old
    shift = lambda x, y: y + (top - old) * min(1, (y - base) / (serif - base)) if move(x, y) else y
    return line.sub(lambda m: m[1] + " ".join(f"{number(x)} {number(shift(x, y))}" for x, y in pairs(m)) + m[3], body), old


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="change the masters")
    a = ap.parse_args()
    for style, glyphs in FLAT.items():
        path = MASTERS / f"Eruditio{style}.sfd"
        text = path.read_bytes().decode("latin-1")
        for name, how in glyphs.items():
            m = re.search(rf"^StartChar: {re.escape(name)}\r?\n.*?^EndChar", text, re.M | re.S)
            if not m:
                raise SystemExit(f"lower_flat_tops.py: no {name} in {path.name}.")
            new, old = lower(m[0], *how)
            print(f"{style:8} {name:13}", "unchanged" if new == m[0] else f"{number(old)} -> {how[0]}")
            text = text[:m.start()] + new + text[m.end():]
        if a.write:
            path.write_bytes(text.encode("latin-1"))


if __name__ == "__main__":
    main()
