#!/usr/bin/env python3
"""collision-check: find where a font's marks and accents collide.

Adapted from naqdan_check.py, a tool written for the Frank Ittim Hebrew font
project and generalized here to work on Greek (monotonic and polytonic) as
well as Hebrew.  Use --script to choose; text is normalized per --normalize.

Original description:

Shapes every word of a corpus with HarfBuzz (the same engine browsers and
most apps use), draws each word, and flags every place where a mark
(vowel, accent, dagesh, meteg...) touches or nearly touches another mark
or a letter. Problems are grouped into "situations" and ranked by how
often they occur in the text, so you know what to fix first.

Run with no arguments to see the cheat sheet.
"""

import argparse
import collections
import csv
import glob
import html
import json
import os
import re
import sys
import time
import unicodedata

CHEAT_SHEET = r"""
collision-check — find colliding vowel points, accents and marks in a font
====================================================================

BASIC USE
  python collision_check.py FONT.ttf --corpus PATH

  FONT      a .ttf or .otf file (the font you want to test)
  --corpus  a folder or file of Hebrew text (.json or .txt).
            Every Hebrew word in it is tested. Give it more than once
            to combine sources, e.g. the Bible plus a test-case file.

COMMON OPTIONS
  --out DIR          where the report goes          (default: report-<fontname>)
  --clearance 0.02   how close counts as "too tight", as a fraction of the
                     type size (0.02 = 2% of the em). 0 = only real overlaps.
  --examples 6       example words shown per situation in the report
  --limit 5000       test only the first N distinct words (quick trial run)
  --word "עֲנֵ֣נִי"     test a single word and print what it finds

EXAMPLES
  # Full run over the MAM Bible text
  python collision_check.py Taamey_D-nokern.ttf --corpus MAM-simple/json-vtrad-mam

  # Quick trial on 5,000 words
  python collision_check.py MyFont.ttf --corpus bible/ --limit 5000

  # Only count real ink overlaps, ignore near-touches
  python collision_check.py MyFont.ttf --corpus bible/ --clearance 0

  # Check one word
  python collision_check.py MyFont.ttf --word "וַיָּ֣גֶל"

WHAT YOU GET (in the --out folder)
  report.html     open in a browser: summary + ranked situations with
                  example words, colliding marks drawn in red
  situations.csv  the same ranking as a spreadsheet
  words.csv       every flagged word with what collided

KINDS OF PROBLEM
  overlap   ink actually touches
  tight     ink is closer than --clearance (but not touching)
  (A mark is checked against its own letter only for real overlap,
   since points like dagesh are meant to sit close to their letter.)

Full option list:  python collision_check.py --help
"""

SCRIPTS = {
    # run = a stretch of the script (letters + marks); letter = a base letter
    "hebrew": (re.compile(r"[\u0591-\u05C7\u05D0-\u05EA\u05F0-\u05F4\u034F\u200C\u200D]+"),
               re.compile(r"[\u05D0-\u05EA]")),
    "greek": (re.compile(r"[\u0300-\u036F\u0370-\u03FF\u1F00-\u1FFF\u00B7\u0387]+"),
              re.compile(r"[\u0370-\u03FF\u1F00-\u1FFF]")),
}
HEB_RUN, HEB_LETTER = SCRIPTS["hebrew"]
NORMALIZE = "none"  # set from --normalize: none | nfc | nfd


def set_script(name, normalize="none"):
    global HEB_RUN, HEB_LETTER, NORMALIZE
    HEB_RUN, HEB_LETTER = SCRIPTS[name]
    NORMALIZE = normalize


# --------------------------------------------------------------------------
# Corpus
# --------------------------------------------------------------------------

def iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_strings(v)


def load_corpus(path):
    """path: a file, a folder, or a list of files/folders."""
    if isinstance(path, (list, tuple)):
        total, nfiles = collections.Counter(), 0
        for p in path:
            c, n = load_corpus(p)
            total.update(c); nfiles += n
        return total, nfiles
    files = []
    if os.path.isdir(path):
        for ext in ("*.json", "*.txt"):
            files += glob.glob(os.path.join(path, "**", ext), recursive=True)
    else:
        files = [path]
    if not files:
        sys.exit(f"No .json or .txt files found in {path}")
    counts = collections.Counter()
    for f in sorted(files):
        with open(f, encoding="utf-8") as fh:
            raw = fh.read()
        if f.endswith(".json"):
            try:
                texts = iter_strings(json.loads(raw))
            except json.JSONDecodeError:
                texts = [raw]
        else:
            texts = [raw]
        for t in texts:
            if NORMALIZE != "none":
                t = unicodedata.normalize(NORMALIZE.upper(), t)
            for w in HEB_RUN.findall(t):
                if HEB_LETTER.search(w):
                    counts[w] += 1
    return counts, len(files)


# --------------------------------------------------------------------------
# Font: glyph rasters
# --------------------------------------------------------------------------

class GlyphRaster:
    """Bitmap of one glyph at a fixed scale, plus a dilated copy for clearance."""

    __slots__ = ("mask", "fat", "x0", "y0", "fx0", "fy0", "empty")


class FontModel:
    def __init__(self, path, px_per_em=140, clearance_em=0.02):
        import numpy as np
        import uharfbuzz as hb
        from fontTools.ttLib import TTFont

        self.np = np
        self.path = path
        self.tt = TTFont(path)
        self.upm = self.tt["head"].unitsPerEm
        self.scale = px_per_em / self.upm
        self.order = self.tt.getGlyphOrder()
        self.glyphset = self.tt.getGlyphSet()
        self.hbfont = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
        self.hb = hb
        self.radius = max(0, round(clearance_em * px_per_em))
        self.cache = {}

        gdef = self.tt["GDEF"].table if "GDEF" in self.tt else None
        self.gclass = {}
        if gdef is not None and gdef.GlyphClassDef is not None:
            self.gclass = dict(gdef.GlyphClassDef.classDefs)

        # glyph name -> Unicode character (for readable labels)
        self.name_to_char = {}
        for cp, name in self.tt.getBestCmap().items():
            self.name_to_char.setdefault(name, chr(cp))

        if self.radius:
            from scipy.ndimage import binary_dilation
            r = self.radius
            yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
            self.disk = (xx * xx + yy * yy) <= r * r
            self.dilate = lambda m: binary_dilation(
                np.pad(m, r), structure=self.disk)
        else:
            self.dilate = None

    def is_mark(self, gid):
        return self.gclass.get(self.order[gid]) == 3

    def raster(self, gid):
        if gid in self.cache:
            return self.cache[gid]
        import pathops
        from PIL import Image, ImageDraw
        np = self.np
        name = self.order[gid]
        r = GlyphRaster()
        path = pathops.Path()
        pen = path.getPen(glyphSet=self.glyphset)
        self.glyphset[name].draw(pen)
        try:
            path.simplify()  # resolve overlapping contours (nonzero fill)
        except Exception:
            pass
        bounds = path.bounds if len(list(path.segments)) else None
        if not bounds or bounds[2] <= bounds[0]:
            r.empty = True
            self.cache[gid] = r
            return r
        r.empty = False
        s = self.scale
        x0 = int(np.floor(bounds[0] * s)) - 1
        y0 = int(np.floor(bounds[1] * s)) - 1
        x1 = int(np.ceil(bounds[2] * s)) + 1
        y1 = int(np.ceil(bounds[3] * s)) + 1
        w, h = x1 - x0, y1 - y0
        img = Image.new("1", (w, h), 0)
        draw = ImageDraw.Draw(img)
        # Flatten contours; after simplify, even-odd fill is correct.
        for contour in path.contours:
            pts = []
            for verb, seg in contour.segments:
                if verb == "moveTo":
                    pts.append(seg[0])
                elif verb == "lineTo":
                    pts.append(seg[0])
                elif verb == "qCurveTo":
                    start = pts[-1] if pts else seg[0]
                    pts += _flatten_qcurve(start, seg)
                elif verb == "curveTo":
                    start = pts[-1] if pts else seg[0]
                    pts += _flatten_cubic(start, seg)
            if len(pts) >= 3:
                poly = [((x * s) - x0, (y1 - (y * s))) for x, y in pts]
                mask_img = Image.new("1", (w, h), 0)
                ImageDraw.Draw(mask_img).polygon(poly, fill=1, outline=1)
                img = Image.fromarray(np.logical_xor(np.array(img), np.array(mask_img)))
        mask = np.array(img, dtype=bool)
        # Array rows run top-down; store with y0 meaning the TOP edge in
        # "y-down" pixel space: top = -y1.
        r.mask = mask
        r.x0 = x0
        r.y0 = -y1
        if self.dilate is not None:
            r.fat = self.dilate(mask)
            r.fx0 = x0 - self.radius
            r.fy0 = -y1 - self.radius
        else:
            r.fat, r.fx0, r.fy0 = mask, x0, -y1
        self.cache[gid] = r
        return r

    def shape(self, text):
        buf = self.hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        self.hb.shape(self.hbfont, buf, {})
        return buf.glyph_infos, buf.glyph_positions


def _flatten_qcurve(start, seg, steps=6):
    # TrueType quadratic spline with implied on-curve points.
    pts = []
    offs = list(seg[:-1])
    end = seg[-1]
    if end is None:
        return pts
    p0 = start
    for i, c in enumerate(offs):
        if i < len(offs) - 1:
            n = offs[i + 1]
            p2 = ((c[0] + n[0]) / 2, (c[1] + n[1]) / 2)
        else:
            p2 = end
        for k in range(1, steps + 1):
            t = k / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p2[1]
            pts.append((x, y))
        p0 = p2
    if not offs:
        pts.append(end)
    return pts


def _flatten_cubic(start, seg, steps=8):
    p0 = start
    c1, c2, p3 = seg
    pts = []
    for k in range(1, steps + 1):
        t = k / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


# --------------------------------------------------------------------------
# Collision detection
# --------------------------------------------------------------------------

def _overlap(np, a_mask, ax, ay, b_mask, bx, by):
    ah, aw = a_mask.shape
    bh, bw = b_mask.shape
    left, right = max(ax, bx), min(ax + aw, bx + bw)
    top, bottom = max(ay, by), min(ay + ah, by + bh)
    if left >= right or top >= bottom:
        return False
    sa = a_mask[top - ay:bottom - ay, left - ax:right - ax]
    sb = b_mask[top - by:bottom - by, left - bx:right - bx]
    return bool(np.any(sa & sb))


def mark_label(fm, gid, text, cluster):
    name = fm.order[gid]
    ch = fm.name_to_char.get(name)
    if ch is None:
        base = name.split(".")[0]
        ch = fm.name_to_char.get(base)
    if ch is not None and (unicodedata.combining(ch) or unicodedata.category(ch)[0] == "M"
                           or "\u0591" <= ch <= "\u05C7"):
        n = unicodedata.name(ch, name)
        for p in ("HEBREW POINT ", "HEBREW ACCENT ", "HEBREW MARK ", "HEBREW PUNCTUATION ",
                  "COMBINING GREEK ", "COMBINING "):
            n = n.replace(p, "")
        label = n.lower()
        if name != fm.name_to_char.get(ch, name) and "." in name:
            label += f" ({name.split('.', 1)[1]})"
        return label
    return name


def letter_of_cluster(text, cluster):
    # first letter of the active script at/after the cluster start
    for ch in text[cluster:]:
        if HEB_LETTER.fullmatch(ch):
            return ch
    return text[cluster:cluster + 1] or "?"


def check_word(fm, text):
    """Return list of problems: (kind, signature, gidA, gidB, idxA, idxB)."""
    np = fm.np
    infos, poss = fm.shape(text)
    s = fm.scale
    placed = []
    x = 0
    for i, (inf, pos) in enumerate(zip(infos, poss)):
        gid = inf.codepoint
        r = fm.raster(gid)
        gx = round((x + pos.x_offset) * s)
        gy = round(-(pos.y_offset) * s)  # y-down pixel space
        placed.append((gid, inf.cluster, r, gx, gy, fm.is_mark(gid)))
        x += pos.x_advance

    problems = []
    for i, (gA, cA, rA, xA, yA, mA) in enumerate(placed):
        if not mA or rA.empty:
            continue
        for j, (gB, cB, rB, xB, yB, mB) in enumerate(placed):
            if i == j or rB.empty:
                continue
            if mB and j < i:
                continue  # each mark pair once
            same_letter = (cA == cB)
            # quick bbox reject using fat box
            if not _bbox_close(rA, xA, yA, rB, xB, yB):
                continue
            hard = _overlap(np, rA.mask, xA + rA.x0, yA + rA.y0,
                            rB.mask, xB + rB.x0, yB + rB.y0)
            if same_letter and not mB:
                if not hard:
                    continue
                kind = "overlap"
            else:
                if hard:
                    kind = "overlap"
                elif fm.radius and _overlap(np, rA.fat, xA + rA.fx0, yA + rA.fy0,
                                            rB.mask, xB + rB.x0, yB + rB.y0):
                    kind = "tight"
                else:
                    continue
            a_lab = mark_label(fm, gA, text, cA)
            a_let = letter_of_cluster(text, cA)
            if mB:
                b_lab = mark_label(fm, gB, text, cB)
            else:
                b_lab = "letter"
            b_let = letter_of_cluster(text, cB)
            if same_letter:
                rel = "same letter"
            elif cB > cA:
                rel = "next letter"
            else:
                rel = "previous letter"
            if mB:
                sig = f"{a_lab} on {a_let}  ×  {b_lab} on {b_let}  ({rel})"
            else:
                sig = f"{a_lab} on {a_let}  ×  the letter {b_let}  ({rel})"
            problems.append((kind, sig, i, j))
    return problems, placed


def _bbox_close(rA, xA, yA, rB, xB, yB):
    ah, aw = rA.fat.shape
    bh, bw = rB.mask.shape
    ax, ay = xA + rA.fx0, yA + rA.fy0
    bx, by = xB + rB.x0, yB + rB.y0
    return not (ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay)


# --------------------------------------------------------------------------
# SVG for the report
# --------------------------------------------------------------------------

def word_svg(fm, text, red=frozenset(), size=46):
    from fontTools.pens.svgPathPen import SVGPathPen
    infos, poss = fm.shape(text)
    sc = size / fm.upm
    total = sum(p.x_advance for p in poss)
    pad = size * 0.4
    W = total * sc + 2 * pad
    H = size * 2.0
    base = size * 1.25
    parts = []
    x = 0
    for i, (inf, pos) in enumerate(zip(infos, poss)):
        name = fm.order[inf.codepoint]
        pen = SVGPathPen(fm.glyphset)
        fm.glyphset[name].draw(pen)
        d = pen.getCommands()
        if d:
            gx = pad + (x + pos.x_offset) * sc
            gy = base - pos.y_offset * sc
            col = "#d62728" if i in red else "currentColor"
            parts.append(f'<path fill="{col}" transform="translate({gx:.1f},{gy:.1f}) '
                         f'scale({sc:.5f},{-sc:.5f})" d="{d}"/>')
        x += pos.x_advance
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
            f'viewBox="0 0 {W:.0f} {H:.0f}">{"".join(parts)}</svg>')


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    if len(sys.argv) == 1:
        print(CHEAT_SHEET)
        return
    ap = argparse.ArgumentParser(
        description="Find colliding niqqud and te'amim in a Hebrew font. "
                    "Run with no arguments for a cheat sheet with examples.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example:\n  python collision_check.py MyFont.ttf --corpus MAM-simple/json-vtrad-mam")
    ap.add_argument("font", help="font file to test (.ttf / .otf)")
    ap.add_argument("--corpus", action="append", help="folder or file of Hebrew text (.json / .txt); repeat to combine several")
    ap.add_argument("--word", help="test one word and print the result")
    ap.add_argument("--script", choices=sorted(SCRIPTS), default="hebrew",
                    help="which script's words to test (default hebrew)")
    ap.add_argument("--normalize", choices=["none", "nfc", "nfd"], default="none",
                    help="Unicode-normalize corpus text before testing (default none)")
    ap.add_argument("--fail-over", type=int, default=None, metavar="N",
                    help="exit 1 if more than N distinct words have a real overlap (for CI)")
    ap.add_argument("--summary", help="write a JSON summary to this path")
    ap.add_argument("--out", help="output folder (default: report-<fontname>)")
    ap.add_argument("--clearance", type=float, default=0.02,
                    help="near-touch distance as a fraction of the em (default 0.02; 0 = overlaps only)")
    ap.add_argument("--examples", type=int, default=6, help="example words per situation (default 6)")
    ap.add_argument("--limit", type=int, default=0, help="test only the N most frequent words (default: all)")
    ap.add_argument("--resolution", type=int, default=140,
                    help="pixels per em used for testing (default 140; higher = slower, finer)")
    args = ap.parse_args()

    if not args.corpus and not args.word:
        ap.error("give --corpus PATH or --word WORD  (run with no arguments for the cheat sheet)")

    set_script(args.script, args.normalize)
    fm = FontModel(args.font, px_per_em=args.resolution, clearance_em=args.clearance)
    if not fm.gclass:
        print("Warning: font has no GDEF mark classes; marks can't be told from letters.",
              file=sys.stderr)

    if args.word:
        w = unicodedata.normalize(args.normalize.upper(), args.word) if args.normalize != "none" else args.word
        probs, _ = check_word(fm, w)
        if not probs:
            print("No collisions found.")
        for kind, sig, _, _ in probs:
            print(f"{kind:8s} {sig}")
        return

    counts, nfiles = load_corpus(args.corpus)
    words = [w for w, _ in counts.most_common()]
    if args.limit:
        words = words[:args.limit]
    total_tokens = sum(counts[w] for w in words)
    print(f"{len(words):,} distinct words ({total_tokens:,} occurrences) from {nfiles} file(s)")

    fontname = os.path.splitext(os.path.basename(args.font))[0]
    out = args.out or f"report-{fontname}"
    os.makedirs(out, exist_ok=True)

    sit = {}  # sig -> dict
    flagged_words = []
    words_with = {"overlap": 0, "tight": 0}
    tokens_with = {"overlap": 0, "tight": 0}
    t0 = time.time()
    for n, w in enumerate(words, 1):
        probs, _ = check_word(fm, w)
        if probs:
            kinds = {k for k, *_ in probs}
            worst = "overlap" if "overlap" in kinds else "tight"
            words_with[worst] += 1
            tokens_with[worst] += counts[w]
            flagged_words.append((w, counts[w], probs))
            seen = set()
            for kind, sig, i, j in probs:
                key = (sig, kind)
                if key in seen:
                    continue
                seen.add(key)
                d = sit.setdefault(sig, {"overlap_tok": 0, "tight_tok": 0, "words": 0,
                                         "tokens": 0, "examples": []})
                d[f"{kind}_tok"] += counts[w]
            for sig in {s for _, s, _, _ in probs}:
                d = sit[sig]
                d["words"] += 1
                d["tokens"] += counts[w]
                if len(d["examples"]) < args.examples:
                    red = set()
                    for _, s2, i, j in probs:
                        if s2 == sig:
                            red.update((i, j))
                    d["examples"].append((w, counts[w], red))
        if n % 5000 == 0:
            el = time.time() - t0
            print(f"  {n:,}/{len(words):,} words  ({el:.0f}s)", flush=True)

    ranked = sorted(sit.items(), key=lambda kv: -kv[1]["tokens"])

    with open(os.path.join(out, "situations.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["rank", "situation", "occurrences", "distinct_words",
                     "overlap_occurrences", "tight_occurrences", "example"])
        for k, (sig, d) in enumerate(ranked, 1):
            wr.writerow([k, sig, d["tokens"], d["words"], d["overlap_tok"], d["tight_tok"],
                         d["examples"][0][0] if d["examples"] else ""])

    with open(os.path.join(out, "words.csv"), "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["word", "occurrences", "kind", "situation"])
        for w, c, probs in sorted(flagged_words, key=lambda t: -t[1]):
            for kind, sig, _, _ in probs:
                wr.writerow([w, c, kind, sig])

    write_html(out, fm, args, words, total_tokens, words_with, tokens_with, ranked)
    tw = sum(words_with.values())
    tt = sum(tokens_with.values())
    print(f"\nFlagged {tw:,} of {len(words):,} distinct words "
          f"({100*tt/total_tokens:.1f}% of all occurrences); {len(ranked)} situations.")
    print(f"Report: {os.path.join(out, 'report.html')}")
    if args.summary:
        with open(args.summary, "w", encoding="utf-8") as fh:
            json.dump({"script": args.script, "distinct_words": len(words),
                       "occurrences": total_tokens,
                       "overlap_words": words_with["overlap"],
                       "tight_words": words_with["tight"],
                       "situations": len(ranked),
                       "top": [{"situation": s, "occurrences": d["tokens"],
                                "example": d["examples"][0][0] if d["examples"] else ""}
                               for s, d in ranked[:10]]}, fh, ensure_ascii=False, indent=1)
    if args.fail_over is not None and words_with["overlap"] > args.fail_over:
        print(f"FAIL: {words_with['overlap']} words with overlap > allowed {args.fail_over}")
        sys.exit(1)


def write_html(out, fm, args, words, total_tokens, words_with, tokens_with, ranked):
    esc = html.escape
    fontname = os.path.basename(args.font)
    tt = sum(tokens_with.values())
    cum = 0
    rows = []
    for k, (sig, d) in enumerate(ranked, 1):
        cum += d["tokens"]
        ex = "".join(
            f'<figure>{word_svg(fm, w, red)}<figcaption>{c}×</figcaption></figure>'
            for w, c, red in d["examples"])
        kind = ("overlap" if d["overlap_tok"] >= d["tight_tok"] else "tight")
        rows.append(
            f'<section class="sit"><div class="head"><span class="rank">{k}</span>'
            f'<span class="sig" dir="ltr">{esc(sig)}</span>'
            f'<span class="tag {kind}">{kind}</span></div>'
            f'<div class="nums">{d["tokens"]:,} occurrences · {d["words"]:,} distinct words · '
            f'{d["overlap_tok"]:,} overlap / {d["tight_tok"]:,} tight · '
            f'fixing the top {k} covers {100*cum/max(1,sum(x["tokens"] for _, x in ranked)):.0f}%</div>'
            f'<div class="ex">{ex}</div></section>')
        if k >= 150:
            rows.append(f'<p class="more">…{len(ranked)-150} more situations in situations.csv</p>')
            break
    pct = 100 * tt / max(1, total_tokens)
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>collision-check: {esc(fontname)}</title>
<style>
:root{{--fg:#1d1d1f;--mut:#6e6e73;--line:#e5e5ea;--bg:#fff;--red:#d62728}}
@media (prefers-color-scheme:dark){{:root{{--fg:#f2f2f7;--mut:#a1a1a6;--line:#38383a;--bg:#1c1c1e}}}}
body{{font:15px/1.45 -apple-system,system-ui,sans-serif;color:var(--fg);background:var(--bg);max-width:960px;margin:0 auto;padding:24px 16px}}
h1{{font-size:22px;margin:0 0 4px}} .sub{{color:var(--mut);margin-bottom:20px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:28px}}
.stat{{border:1px solid var(--line);border-radius:10px;padding:12px}}
.stat b{{display:block;font-size:22px}} .stat span{{color:var(--mut);font-size:13px}}
.sit{{border-top:1px solid var(--line);padding:14px 0}}
.head{{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}}
.rank{{color:var(--mut);font-variant-numeric:tabular-nums;min-width:2em}}
.sig{{font-weight:600}}
.tag{{font-size:12px;padding:1px 7px;border-radius:9px;border:1px solid var(--line)}}
.tag.overlap{{color:var(--red);border-color:var(--red)}}
.nums{{color:var(--mut);font-size:13px;margin:4px 0 6px 2.6em}}
.ex{{display:flex;flex-wrap:wrap;gap:4px 14px;margin-left:2.6em;direction:{"rtl" if args.script=="hebrew" else "ltr"}}}
figure{{margin:0;text-align:center}} figcaption{{color:var(--mut);font-size:12px}}
.more,.note{{color:var(--mut)}}
</style></head><body>
<h1>Collision report: {esc(fontname)}</h1>
<div class="sub">{len(words):,} distinct words, {total_tokens:,} occurrences ·
clearance {args.clearance:g} em · marks in <span style="color:var(--red)">red</span> are the ones colliding</div>
<div class="stats">
<div class="stat"><b>{pct:.1f}%</b><span>of all word occurrences have at least one problem</span></div>
<div class="stat"><b>{words_with['overlap']:,}</b><span>distinct words with real overlap</span></div>
<div class="stat"><b>{words_with['tight']:,}</b><span>more with near-touches only</span></div>
<div class="stat"><b>{len(ranked):,}</b><span>distinct situations</span></div>
</div>
<p class="note">Situations are ranked by how many word occurrences they affect. "on ו" means the mark belongs to that letter;
"next letter" is the following letter in reading order. A word can appear under more than one situation.</p>
{''.join(rows)}
</body></html>"""
    with open(os.path.join(out, "report.html"), "w", encoding="utf-8") as fh:
        fh.write(page)


if __name__ == "__main__":
    main()
