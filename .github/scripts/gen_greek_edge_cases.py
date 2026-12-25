#!/usr/bin/env python3
"""Generate an exhaustive Greek edge-case corpus for collision_check.py.

Deterministic: same output every run.  Covers
  * every precomposed letter in U+0370-03FF and U+1F00-1FFF,
  * every letter x every combination of breathing / accent / diaeresis /
    iota subscript / macron / breve, in decomposed (NFD) and composed (NFC)
    form, with the combining marks in canonical and in non-canonical order,
  * each accented letter between common neighbours (ascenders, descenders,
    round letters, narrow letters, wide capitals),
  * capitals with marks at word start and in all-caps words,
  * final sigma, stand-alone accents, ano teleia, coronis, long stacked words.
Usage: gen_greek_edge_cases.py OUT.txt
"""
import itertools
import sys
import unicodedata

LOWER = "αεηιουω"
UPPER = "ΑΕΗΙΟΥΩ"
OTHER = "βγδζθκλμνξπρσςτφχψ"
OTHER_UP = "ΒΓΔΖΘΚΛΜΝΞΠΡΣΤΦΧΨ"
BREATH = ["", "̓", "̔"]
ACCENT = ["", "́", "̀", "͂"]
EXTRA = ["", "̈", "ͅ", "̄", "̆"]
NEIGHBOURS = ["τ", "λ", "γ", "ι", "ο", "ρ", "ψ", "Ω", "Ξ", "Λ", "Τ", "Ι", "ς", "φ"]


def main(out):
    lines = []
    # 1. every assigned precomposed letter, plain and between neighbours
    for lo, hi in ((0x370, 0x400), (0x1F00, 0x2000)):
        row = [chr(c) for c in range(lo, hi)
               if unicodedata.category(chr(c)).startswith(("L", "S", "P"))
               and unicodedata.name(chr(c), "")]
        lines.append(" ".join(row))
        for chunk in range(0, len(row), 12):
            lines.append("".join(x + "ο" for x in row[chunk:chunk + 12]))
            lines.append("".join("Τ" + x + "Λ" for x in row[chunk:chunk + 12]))
    # 2. letter x mark combinations, NFD and NFC, canonical and swapped order
    for base in LOWER + UPPER:
        nfd, nfc, swapped = [], [], []
        for b, a, e in itertools.product(BREATH, ACCENT, EXTRA):
            seq = base + b + a + e
            nfd.append(unicodedata.normalize("NFD", seq))
            nfc.append(unicodedata.normalize("NFC", seq))
            if b and a:
                swapped.append(base + a + b + e)
        lines.append(" ".join(nfd))
        lines.append(" ".join(nfc))
        lines.append(" ".join(swapped))
    # 3. accented letters between neighbours, left and right
    for base in LOWER + UPPER:
        for b, a in itertools.product(BREATH, ACCENT):
            ch = unicodedata.normalize("NFC", base + b + a)
            lines.append(" ".join(n1 + ch + n2 for n1, n2 in zip(NEIGHBOURS, NEIGHBOURS[1:] + NEIGHBOURS[:1])))
    # 4. every consonant after and before an accented vowel
    for c in OTHER + OTHER_UP:
        lines.append(" ".join(c + unicodedata.normalize("NFC", v + b + a)
                              for v in LOWER for b in BREATH[1:] for a in ACCENT[1:]))
        lines.append(" ".join(unicodedata.normalize("NFC", v + b + a) + c
                              for v in LOWER for b in BREATH[1:] for a in ACCENT[1:]))
    # 5. all-caps words (marks beside tall capitals), final sigma, long words
    lines += [
        "ΆΈΉΊΌΎΏ ΪΫ ΐΰ ΑΊΤΙΟΣ ΤΟΎΤΟΥ ΟΎΤΩΣ ΏΡΑ ΩΡΑΊΑ ΘΈΛΩ ΞΈΝΟΣ ΨΥΧΉ ΦΙΛΟΣΟΦΊΑ",
        "ἀπόστολος ἀπέστειλεν ἔσχατος ἐσχάτῳ ἐσχάτων ᾠδαί ᾄδουσιν ᾅδης οὗτος αὕτη ταῦτα",
        "ἐπαναπαύσεται ἀναστήσονται ὑπερεκπερισσοῦ προσκυνήσουσιν ἀποκατάστασις",
        "ἐξεπλήσσοντο ὁμολογήσουσιν ἐπιγινώσκοντες ἀνθρωπάρεσκοι",
        "ὦ ὧ ᾧ ᾦ ᾥ ὥ ὤ ὢ ὣ ᾡ ᾠ ᾤ ᾢ ᾣ ᾧ ᾖ ᾗ ᾔ ᾕ ᾒ ᾓ ᾐ ᾑ ᾳ ᾴ ᾲ ᾷ ῃ ῄ ῂ ῇ ῳ ῴ ῲ ῷ",
        "ϊ ΐ ῒ ῗ ϋ ΰ ῢ ῧ ῥ ῤ ῬὝ ἷ ἶ ἵ ἴ ἳ ἲ ἱ ἰ",
        "᾽ ᾿ ῾ ΄ ΅ ` ´ ῀ ῍ ῎ ῏ ῝ ῞ ῟ ῭ ῾ · ; ; ʹ ͵ ΅",
        "ᾄ ᾄ ΐ ῧ ὃ ἔ",
        # stacked or unusual: accents on consonants and two marks on one letter
        "τ́ σ̓ ῥ ῤ λ̀ ό́ ά̀ ε̄́ ῐ̓",
    ]
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"wrote {len(lines)} lines to {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "greek_edge_cases.txt")
