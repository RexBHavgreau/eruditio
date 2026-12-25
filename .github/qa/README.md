# QA corpora and checks

The `font-preview.yml` workflow builds the font on every pull request and runs:

| Step | Script | Gate |
|---|---|---|
| Structural tests | `.github/scripts/font_tests.py` | letters must not be GDEF marks, combining marks must be, Greek/Latin coverage, non-zero advances |
| Greek collisions, natural text | `collision_check.py` on `greek/natural.txt` (NFC and NFD) | 0 words with ink overlap |
| Greek collisions, edge cases | `gen_greek_edge_cases.py` output (every precomposed letter, every letter × breathing/accent/diaeresis/iota-subscript combination, odd mark orders, neighbours, all-caps) | at most 220 words (unusual stackings are expected; ratchet down as they are fixed) |
| Hebrew collisions | `extract_hebrew_corpus.py` on a CI-time checkout of `bdenckla/MAM-basics` | skipped until the font has Hebrew letters and at least 40 niqqud/ta'amim marks; then 0 overlap in Ben Denckla's Taamey D problem words (page "Challenging cases") and MAM documentation cases; whole MAM word list reported but not gating |

Reports (`report.html`, `situations.csv`, `words.csv`) are uploaded in the `font-specimen` artifact.
Run locally: `python3 .github/scripts/collision_check.py FONT --script greek --corpus FILE` (no arguments prints a cheat sheet).

`collision_check.py` and `outline_check.py` are adapted from tools written for the Frank Ittim Hebrew font.
MAM text (CC-BY-SA 4.0) is downloaded at run time and not stored in this repository.
