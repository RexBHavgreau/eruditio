#!/usr/bin/env python3
"""Check that built letters still follow the letters they are built from.

An accented letter, a ligature or a Greek or Cyrillic look-alike should refer to
its base letter, not hold a copy of it: a copy stays behind when the base is
redrawn. A reference also does not carry the base's width. This check reads the
master SFDs and reports:

  COPY    the glyph should be built on another one, but holds its own drawing,
          or it holds a copy of a letter that has since been redrawn
  LOST    a glyph it used to refer to is no longer there
  WIDTH   its width no longer follows its base letter's width
  ACCENT  an accent its character needs is missing, or is another accent
  MOVED   (warning only) an accent sits differently over its base than before

COPY and ACCENT come from Unicode's own account of how a character is made up.
LOST, WIDTH and MOVED compare with the last state that was looked over, kept in
family/source/references.json.

    python3 reference_check.py MASTER.sfd [MASTER.sfd ...] [options]

Options:
    --update           record the masters' present state in references.json and
                       print what changed. Use it after looking at the reported
                       glyphs and deciding that they are right as they are.
    --exceptions FILE  JSON of glyphs drawn separately on purpose
                       (default family/source/reference-exceptions.json)
    --record FILE      the recorded state (default family/source/references.json)
    --moved N          report accents that moved more than N units (default 20)
    -h, --help         show this text

What to do about a report:
    you did not mean it     fix the glyph: refer to the base, match its width
    you meant the new state python3 .github/scripts/reference_check.py \\
                                family/source/masters/Eruditio*.sfd --update
    drawn apart on purpose  add the glyph to reference-exceptions.json:
        {"all":     {"glyphname": "why it is drawn separately"},
         "Regular": {"glyphname": "..."},    # only the Regular master
         "Italic":  {}, "Bold": {}}
        A reason that starts with "copy:" is for a glyph that holds an exact copy
        of its base. It is still followed: once the base is redrawn, it is reported.

Examples:
    python3 .github/scripts/reference_check.py family/source/masters/EruditioBold.sfd
    python3 .github/scripts/reference_check.py family/source/masters/Eruditio*.sfd

Exit status is 1 if anything but MOVED is reported, else 0. Needs only Python.
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "family" / "source"

# characters that look like another one, which Unicode does not record
LOOK = dict(zip("АВЕМНОРСТХЅІЈҮԚԜаеорсухѕіјһԁԛԝӀ", "ABEMHOPCTXSIJYQWaeopcyxsijhdqwI"))
LOOK.update(zip("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧϹϳοϲ", "ABEZHIKMNOPTYXCjoc"))
LOOK.update({"К": "K", "Ә": "Ə", "Ӕ": "Æ", "ӕ": "æ", "Đ": "Ð", "Ɖ": "Ð", "µ": "μ"})

# accent -> what its glyph may be called
ACCENTS = {
    0x300: "grave|varia", 0x301: "acute|oxia|tonos", 0x302: "circumflex", 0x303: "tilde",
    0x304: "macron", 0x306: "breve|vrachy|0306", 0x307: "dotaccent", 0x308: "dieresis|0385|1FED",
    0x309: "hookabove", 0x30A: "ring", 0x30B: "hungarum", 0x30C: "caron|commaabove", 0x30F: "030F",
    0x311: "0311", 0x313: "psili|comma(turned)?above|0313", 0x314: "dasia|commareversed",
    0x31B: "horn", 0x323: "dotbelow|dotaccent|period", 0x324: "dieresis", 0x325: "ring",
    0x326: "comma", 0x327: "cedilla|comma", 0x328: "ogonek", 0x32D: "circumflex", 0x32E: "breve",
    0x330: "tilde|0330", 0x331: "macron", 0x342: "perispomeni|tilde", 0x345: "ypogegrammeni|iota",
}


class Master:
    def __init__(self, path):
        self.style = re.sub(r"^Eruditio-?", "", Path(path).stem) or "Regular"
        text = Path(path).read_bytes().decode("latin-1").replace("\r\n", "\n")
        self.g, ids = {}, {}
        for m in re.finditer(r"^StartChar: (\S+)\nEncoding: -?\d+ (-?\d+) (\d+)\n(.*?)^EndChar", text, re.M | re.S):
            body = m[4]
            fore = body.split("Fore\n")[-1]
            refs = [r.split() for r in re.findall(r"^Refer: (.*)", fore, re.M)]
            line = re.search(r"^SplineSet\n(.*?)^EndSplineSet", fore, re.M | re.S)
            pts = []
            for l in (line[1].split("\n") if line else ()):
                v = l.split()
                k = next((i for i, x in enumerate(v) if x in ("m", "l", "c")), 0)
                pts += [(float(v[i]), float(v[i + 1])) for i in range(0, k, 2)]
            self.g[m[1]] = {"u": int(m[2]), "w": int(re.search(r"^Width: (-?\d+)", body, re.M)[1]),
                            "refs": [(r[0], [float(x) for x in r[3:9]]) for r in refs], "pts": pts}
            ids[m[3]] = m[1]
        for n, g in self.g.items():
            missing = [i for i, _ in g["refs"] if i not in ids]
            if missing:
                sys.exit(f"{path}: {n} refers to glyph {missing[0]}, which does not exist")
            g["refs"] = [(ids[i], t) for i, t in g["refs"]]
        self.by = {}
        for n, g in self.g.items():
            if g["u"] > 0:
                self.by.setdefault(g["u"], n)

    def reach(self, n):
        """every glyph that n is built from, at any depth"""
        out = {n}
        for r, _ in self.g[n]["refs"]:
            out |= self.reach(r)
        return out

    def points(self, n):
        out = list(self.g[n]["pts"])
        for r, t in self.g[n]["refs"]:
            out += [(t[0] * x + t[2] * y + t[4], t[1] * x + t[3] * y + t[5]) for x, y in self.points(r)]
        return out

    def middle(self, n, t=(1, 0, 0, 1, 0, 0)):
        xs = [t[0] * x + t[2] * y + t[4] for x, y in self.points(n)]
        return (min(xs) + max(xs)) / 2 if xs else 0

    def base(self, n):
        """the glyph that n's character is made from, or None"""
        u = self.g[n]["u"]
        if u <= 0:
            if n.endswith(".sc") and n[:-3] in self.g:      # small capitals follow the plain letter's build
                b = self.base(n[:-3])
                return b + ".sc" if b and b + ".sc" in self.g else None
            return None
        c = chr(u)
        d = unicodedata.decomposition(c).split()
        b = LOOK.get(c) or (chr(int(d[0], 16)) if d and not d[0].startswith("<") else None)
        n2 = self.by.get(ord(b)) if b else None
        return n2 if n2 != n else None

    def follows(self, n, b):
        """does n refer to b, or to everything b is made from?"""
        built = self.reach(n) - {n}
        while b:
            u = self.g[b]["u"]
            drawn = {x for x in self.reach(b) - {b} if not self.g[x]["refs"]}
            if b in built or (drawn and drawn <= built) or (u in (0x69, 0x6A, 0x456, 0x458)
                              and built & {self.by.get(0x131), self.by.get(0x237)}):
                return True
            b = self.base(b)
        return False

    def drawing(self, n):
        """a short mark that changes when the glyph's outline does"""
        pts = sorted((round(x), round(y)) for x, y in self.points(n))
        return hashlib.sha1(repr(pts).encode()).hexdigest()[:10]

    def state(self, n):
        g, b = self.g[n], self.base(n)
        if not g["refs"]:       # an exact copy of its base
            return {"copy": b, "drawing": self.drawing(b), "own": self.drawing(n), "width": g["w"] - self.g[b]["w"]}
        plain = next((r for r in g["refs"] if r[0] == b), g["refs"][0])
        mid = self.middle(*plain)
        parts = {}
        for r, t in g["refs"]:
            parts.setdefault(r, []).append(round(self.middle(r, t) - mid))
        s = {"parts": {r: v for r, v in sorted(parts.items())}}
        if b:
            s["width"] = g["w"] - self.g[b]["w"]
        return s


def copies(m, excepted):
    """the glyphs listed as exact copies"""
    return {n for n, why in excepted.items() if why.startswith("copy:") and n in m.g and m.base(n) and not m.g[n]["refs"]}


def check(m, record, excepted, moved):
    copied = copies(m, excepted)
    bad, warn = [], []
    for n, g in m.g.items():
        c = f"{chr(g['u'])} " if g["u"] > 0x20 else ""
        say = lambda kind, text, to=bad: to.append(f"  {kind:7}{c}{n}: {text}")
        b, old = m.base(n), record.get(n)
        if n in copied:
            now = m.state(n)
            if not old or "copy" not in old:
                say("COPY", "is listed as a copy, but is not recorded yet; run --update")
            elif old["drawing"] != now["drawing"] and old["own"] == now["own"]:
                say("COPY", f"holds an old copy of {b}, which has been redrawn")
            elif old["width"] != now["width"]:
                say("WIDTH", f"is {g['w']}; {b} is {m.g[b]['w']}, so it should be {m.g[b]['w'] + old['width']}")
            continue
        if old and "copy" in old:
            old = None
        now = m.state(n) if g["refs"] else {"parts": {}}
        if n not in excepted and b and (g["pts"] or g["refs"]) and not m.follows(n, b):
            say("COPY", f"should refer to {b}, but does not")
        elif n not in excepted and old:
            gone = [p for p in old["parts"] if p not in now["parts"]]
            if gone:
                say("LOST", f"no longer refers to {', '.join(gone)}")
        if n not in excepted and b and g["refs"] and (g["w"] or m.g[b]["w"]):
            want = (old or {}).get("width", 0)
            have = g["w"] - m.g[b]["w"]
            if have != want:
                say("WIDTH", f"is {g['w']}; {b} is {m.g[b]['w']}, so it should be {m.g[b]['w'] + want}")
        if n not in excepted and g["u"] > 0xBF and not g["pts"] and g["refs"]:
            names = " ".join(m.reach(n) - {n})
            for a in unicodedata.normalize("NFD", chr(g["u"]))[1:]:
                if ord(a) in ACCENTS and not re.search(ACCENTS[ord(a)], names):
                    say("ACCENT", f"has no {unicodedata.name(a).lower().replace('combining ', '')}"
                                  f" (built from {', '.join(r for r, _ in g['refs'])})")
        if old and set(old["parts"]) == set(now["parts"]):
            for p, v in old["parts"].items():
                x = now["parts"][p]
                if len(x) == len(v) and max(abs(i - j) for i, j in zip(x, v)) > moved:
                    say("MOVED", f"{p} was {v} from the middle of the base, now {x}", warn)
    for n in record:
        if n not in m.g:
            bad.append(f"  LOST   {n}: the glyph itself is gone")
    return bad, warn


def write(path, rec):
    styles = []
    for s in sorted(rec):
        rows = ",\n".join(f"  {json.dumps(n)}: {json.dumps(v)}" for n, v in sorted(rec[s].items()))
        styles.append(f"{json.dumps(s)}: {{\n{rows}\n}}")
    Path(path).write_text("{\n" + ",\n".join(styles) + "\n}\n", encoding="utf-8", newline="\n")


def main():
    if len(sys.argv) == 1 or {"-h", "--help"} & set(sys.argv):
        print(__doc__)
        return 0
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("masters", nargs="+")
    p.add_argument("--update", action="store_true")
    p.add_argument("--exceptions", default=SOURCE / "reference-exceptions.json")
    p.add_argument("--record", default=SOURCE / "references.json")
    p.add_argument("--moved", type=float, default=20)
    a = p.parse_args()
    ex = json.loads(Path(a.exceptions).read_text(encoding="utf-8"))
    rec = json.loads(Path(a.record).read_text(encoding="utf-8")) if Path(a.record).exists() else {}
    failed = False
    for path in a.masters:
        m = Master(path)
        excepted = {**ex.get("all", {}), **ex.get(m.style, {})}
        if a.update:
            old, new = rec.get(m.style, {}), {n: m.state(n) for n, g in m.g.items() if g["refs"] or n in copies(m, excepted)}
            for n in sorted(set(old) | set(new)):
                if old and old.get(n) != new.get(n):
                    print(f"  recorded {m.style} {n}: {old.get(n, 'not built from parts')} -> {new.get(n, 'not built from parts')}")
            rec[m.style] = new
        bad, warn = check(m, rec.get(m.style, {}), excepted, a.moved)
        print("\n".join([f"{m.style}: {len(bad)} problem(s), {len(warn)} warning(s)"] + bad + warn))
        failed |= bool(bad)
    if a.update:
        write(a.record, rec)
    elif failed:
        print("\nFix these glyphs, or, if they are right as they are, see: python3 .github/scripts/reference_check.py -h")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
