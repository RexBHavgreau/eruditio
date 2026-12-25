#!/usr/bin/env python3
"""Build Hebrew test corpora from a checkout of bdenckla/MAM-basics.

  extract_hebrew_corpus.py MAM_BASICS_DIR OUT_DIR

Writes into OUT_DIR:
  taamey_d_problem_words.txt  Hebrew words from the "Challenging cases" and
                              "Floating holam haser" sections of Ben Denckla's
                              Taamey D page (gh-pages/taamey-d/Taamey_D.html):
                              the words known to defeat Hebrew fonts.
  taamey_d_qa_cases.txt       inputs of Taamey-D/qa-in/{mam_doc_notes,
                              near_aleppo_ketiv}.testcases.json (hard MAM cases).
  mam_bible_words.txt         every distinct word of the bible_words_*.testcases
                              files (the MAM + UXLC words Taamey D must support).
  uxlc_words.txt              every distinct word of the Unicode/XML Leningrad
                              Codex (uxlc/out/uxlc-words.json), as published by
                              tanach.us and copied by most students. Written
                              only when that file is in the checkout.

The texts are CC-BY-SA 4.0 (MAM) or tanach.us terms (UXLC); this script is run
in CI against a fresh checkout and the output is never committed.
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

RUN = re.compile(r"[֑-ׇא-תװ-״͏‌‍־]+")
LETTER = re.compile(r"[א-ת]")


def words(text):
    return [w for w in RUN.findall(text) if LETTER.search(w)]


def section(page, start_id, end_id):
    i = page.index(f'id="{start_id}"')
    j = page.index(f'id="{end_id}"', i) if end_id else len(page)
    return page[i:j]


def main(repo, out):
    repo, out = Path(repo), Path(out)
    out.mkdir(parents=True, exist_ok=True)

    page = (repo / "gh-pages/taamey-d/Taamey_D.html").read_text(encoding="utf-8")
    seen, ordered = set(), []
    for start, end in (("h2_challenging_cases", "h2_floating_xolam_xaser"),
                       ("h2_floating_xolam_xaser", "h2_notes_on_the_limited_corpus")):
        sec = section(page, start, end)
        sec = re.sub(r"<(script|style)\b.*?</\1>", "", sec, flags=re.S)
        # inline tags (highlighted letters) must not split a word; block tags do
        sec = re.sub(r"</?(p|td|th|tr|li|ul|table|div|br|h\d|figure|figcaption)\b[^>]*>", " ", sec)
        text = html.unescape(re.sub(r"<[^>]+>", "", sec))
        text = re.sub(r"\[\s*\d+\s*\]", " ", text)
        for w in words(text):
            if w not in seen:
                seen.add(w)
                ordered.append(w)
    (out / "taamey_d_problem_words.txt").write_text("\n".join(ordered) + "\n", encoding="utf-8")

    qa = repo / "Taamey-D/qa-in"
    cases = []
    for name in ("mam_doc_notes", "near_aleppo_ketiv"):
        f = qa / f"{name}.testcases.json"
        if f.exists():
            for c in json.loads(f.read_text(encoding="utf-8"))["testcases"]:
                cases += c["input"] if isinstance(c["input"], list) else [c["input"]]
    (out / "taamey_d_qa_cases.txt").write_text("\n".join(cases) + "\n", encoding="utf-8")

    bible = set()
    for f in sorted(qa.glob("bible_words_*.testcases.json")):
        for c in json.loads(f.read_text(encoding="utf-8"))["testcases"]:
            for inp in (c["input"] if isinstance(c["input"], list) else [c["input"]]):
                bible.update(words(inp))
    (out / "mam_bible_words.txt").write_text("\n".join(sorted(bible)) + "\n", encoding="utf-8")
    report = f"problem words: {len(ordered)}; qa cases: {len(cases)}; bible words: {len(bible)}"

    f = repo / "uxlc/out/uxlc-words.json"
    if f.exists():
        uxlc = set()
        for w in json.loads(f.read_text(encoding="utf-8")):
            uxlc.update(words(w))
        (out / "uxlc_words.txt").write_text("\n".join(sorted(uxlc)) + "\n", encoding="utf-8")
        report += f"; UXLC words: {len(uxlc)}"
    print(report)


if __name__ == "__main__":
    main(*sys.argv[1:3])
