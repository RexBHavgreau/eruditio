# Eruditio

A classic, scholarly old-style typeface for Latin, Greek, Hebrew and Cyrillic, made for academic work and biblical studies. It comes in Regular, Italic, Bold and Bold Italic, and is free under the SIL Open Font License.

- **Latin:** Western and Central European languages, scholarly transliteration, small capitals, and lining and old-style figures.
- **Greek:** monotonic and polytonic.
- **Hebrew:** letters with niqqud and taamim, arranged for real biblical text.
- **Cyrillic:** with small capitals.

Eruditio is in development: shapes, spacing and line breaks can still change between releases.

## Install

Download the fonts from this repository's Releases page. Use the `.ttf` files for Word, which embeds them in documents; the `.otf` files suit page-layout programs. Install one kind or the other, not both.

## Build

You need FontForge, and Python 3 with fontTools. From the repository's top folder:

```bash
fontforge -lang=py -script family/source/build.py --config family/source/build-config-Regular.json
```

Use `build-config-Italic.json`, `build-config-bold.json` or `build-config-BoldItalic.json` for the other styles. The fonts are written to `family/build/`. See `family/source/README.md` for how the sources are organized.

Every pull request that changes the sources is built and tested, and gets a PDF specimen (`.github/workflows/font-preview.yml`).

## Releases and version numbers

Publishing a GitHub release builds all four styles at the release's tag and attaches the `.ttf` and `.otf` files and the license (`.github/workflows/release-font.yml`).

Tag each release with the font's version number, which has three decimals:

| Tag | Meaning |
|---|---|
| `v0.030`, `v0.031`, … | in development; mark the release as a pre-release |
| `v0.031-beta` | a label after a hyphen is shown in the version string, not the number |
| `v1.000` | first release ready for general use; then `v1.001`, `v1.002`, … |

Raise the number with every release: Word and Windows tell installed versions apart by it. For the details, or to make the files by hand, run `python3 .github/scripts/release_font.py -h`.

## Typing pointed Hebrew

Type a letter, then its marks, in any order: the font arranges them. That includes two vowels on one letter, as in Jerusalem (יְרוּשָׁלִַם) or MAM's qere vowels (פָּנַָי). Text copied from MAM or the Westminster Leningrad Codex (UXLC) displays as published.

A handful of words in the whole Bible (about 15 in MAM) need an invisible character when typed by hand. In these words the printed order of an accent or meteg and its neighbour is a choice of the manuscript and not a rule of the language. The font cannot see the typed order, because the text system sorts the marks under a letter before the font receives them. Type the combining grapheme joiner (CGJ, U+034F) between the two marks, in the order they are read (right to left):

| What | Example | Type |
|---|---|---|
| accent to the right of the meteg | עֲבָדִ֑͏ֽים | accent, CGJ, meteg |
| accent to the right of the vowel | יְשִׁישׁ֑͏ִים | accent, CGJ, vowel |

Without the CGJ these display in the usual order: meteg or vowel on the right, accent on the left.

Meteg to the right of its vowel (MAM: about 650 words, e.g. הֽ͏ָאָדָם): in Word, type the meteg before the vowel; Word keeps the typed order and the font follows it. Browsers and LibreOffice sort the marks, so for text meant for them type meteg, CGJ, vowel. Typed vowel first, the meteg sits to the left of the vowel, as in most words.

### Short ayin

The font has two ayins: one with a long tail and one with a shorter foot, as in the Bomberg and Plantin Bibles. In pointed text the short ayin is used before another letter, so the vowels and accents under the next letter keep their place; the long tail is kept at the end of a word (before a space, maqaf or sof pasuq). The font chooses by itself: if neither the ayin nor the letter after it carries a point or accent, as in unpointed text, the ayin keeps its long tail. Both are the same width, so the letters never move. To use the short ayin everywhere, select the text and turn on stylistic set 1. In Word: Font > Advanced > Stylistic sets > 1. Other programs may call it "stylistic alternates".

### Short and tall lamed

Regular and Bold also have a shorter lamed, for lines set close together, and a taller one, for lines with room to spare. A font cannot see how far apart the lines are, so it does not choose by itself: select the text, or change the paragraph style, and turn on stylistic set 3 for the short lamed or 4 for the tall one. In Word: Font > Advanced > Stylistic sets. Letters and marks keep their places. The lamed of the italics is already as low as the short one.

## The two-story g

The Italic and Bold Italic have a single-story g. For the two-story g, select the text and turn on stylistic set 2 (in Word: Font > Advanced > Stylistic sets > 2).

## License and credits

Eruditio is licensed under the [SIL Open Font License 1.1](OFL.txt). It is built on [Crimson](https://github.com/googlefonts/Crimson), and the Hebrew of its italics on [Noto Rashi Hebrew](https://github.com/notofonts/hebrew). The Hebrew of the upright styles follows the types of Guillaume Le Bé and the Venice Rabbinic Bible of 1548. See `meta/sources-and-licenses.md`.
