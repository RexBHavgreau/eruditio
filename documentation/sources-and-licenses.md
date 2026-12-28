# Sources and licenses

## Crimson

- **Source:** https://github.com/googlefonts/Crimson at commit `4f1458ae64c6c0d9c5fdfbf5095c7fabe0fa063f`: Crimson Roman, Italic and Bold, and Crimson Text Italic and Bold Italic.
- **License:** SIL Open Font License 1.1.
- **Copyright:** `Copyright 2010 The Crimson Text Project Authors (https://github.com/googlefonts/Crimson)`. An older notice reserves the font name "Crimson", which Eruditio does not use.
- **Used for:** the Latin, Greek and Cyrillic of all four styles, their widths, and the first version of the kerning and Latin features. Many glyphs have since been redrawn, respaced or added.

## Noto Rashi Hebrew

- **Source:** https://github.com/notofonts/hebrew, version 1.007, commit `b61ad874a1c14b3a4a057a3a12e9963097650496`.
- **License:** SIL Open Font License 1.1.
- **Copyright:** `Copyright 2022 The Noto Project Authors (https://github.com/notofonts/hebrew)`
- **Used for:** the Hebrew consonants of the Italic and Bold Italic, scaled, slanted and in part redrawn; several letters are drawn by hand.

## Gentium Plus

- **Source:** Gentium Plus 6.200, SIL International (package `fonts-sil-gentiumplus` of Debian and Ubuntu).
- **License:** SIL Open Font License 1.1.
- **Copyright:** `Copyright (c) 2003-2023 SIL International (http://www.sil.org/) with Reserved Font Names "Gentium" and "SIL"`. Eruditio uses neither name.
- **Used for:** the New Testament editorial signs (U+2E00–2E0D), the half brackets (U+2E22–2E25) and the sigla 𝔊 𝔐 𝔓 𝔖, scaled to Eruditio's capitals.

## Historic Hebrew types

The Hebrew of Regular and Bold was drawn from prints of the 16th century:

- **Letters and niqqud:** Guillaume Le Bé's proof of 1565, Paris.
- **Most taamim:** two pages in Le Bé's type, among them 1 Chronicles 1 from Robert Estienne's quarto Hebrew Bible.
- **Other taamim:** the Rabbinic Bible printed by Daniel Bomberg, Venice 1548.

The first two are reproduced in Henri Omont, *Spécimens de caractères hébreux gravés à Venise et à Paris par Guillaume Le Bé*, https://gallica.bnf.fr/ark:/12148/bpt6k841173q (Source gallica.bnf.fr / BnF). No scan is included in this repository or in the fonts.

## Text used for testing

The Hebrew checks download word lists based on Miqra according to the Masorah (MAM, CC BY-SA 4.0) and the Unicode/XML Leningrad Codex from https://github.com/bdenckla/MAM-basics when they run. No part of them is stored here or in the fonts.

## Scripts that need the original fonts

The fonts build without them, but three drawing scripts read a source font that is not included. Put the file at the path shown to run them:

| Script (in `sources/masters/glyphs/`) | File |
|---|---|
| `bold/bold_italic.py` | `donor-fonts/crimson/sources/CrimsonText-Italic.glyphs` |
| `italic/rashi_hebrew.py` | `donor-fonts/noto-rashi-hebrew/fonts/variable/NotoRashiHebrew[wght].ttf` (or name it with `--donor`) |
| `signs/critical_signs.py` | the four Gentium Plus fonts, in the folder named with `--donor` |

## How the license travels with the fonts

Every font carries the project's copyright line (name record 0), the license notice (13) and the license's address (14), in the wording Google Fonts asks for, and allows installable embedding. `OFL.txt` opens with the same line, keeps the notices of Crimson, Noto and Gentium below it, as the license requires, and gives the full text. It is part of each release. `font_tests.py` checks in every build that the two agree.
