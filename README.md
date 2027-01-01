# Eruditio

A classic, scholarly old-style typeface for Latin, Greek, Hebrew and Cyrillic, made for academic work and biblical studies. It comes in Regular, Italic, Bold and Bold Italic, and is free under the SIL Open Font License.

- **Latin:** Western and Central European languages, scholarly transliteration, small capitals, and lining and old-style figures, each proportional or tabular.
- **Greek:** monotonic and polytonic.
- **Hebrew:** letters with niqqud and taamim, arranged for real biblical text.
- **Cyrillic:** with small capitals.

![Eruditio in four scripts and four styles](documentation/specimen.png)

Eruditio is in development: shapes, spacing and line breaks can still change between releases.

## Install

Download the fonts from this repository's Releases page. Use the `.ttf` files for Word, which embeds them in documents; the `.otf` files suit page-layout programs. Install one kind or the other, not both.

## Build

You need Python 3.10 or later, on Linux, macOS or Windows with WSL. From the repository's top folder:

```bash
make build
```

This installs the build tools in a `venv` folder the first time, then writes the fonts to `fonts/ttf`, `fonts/otf` and `fonts/webfonts`. Without `make`, or to build one style quickly while drawing, see `sources/build.sh -h`.

The masters are the FontForge files in `sources/masters`, and the OpenType rules are in `sources/features`. The build turns them into UFO (`sources/ufo`) and gives those to [gftools](https://github.com/googlefonts/gftools), Google Fonts' build tool. See `sources/README.md` for how the sources are organized.

`make test` checks the fonts with [Fontspector](https://github.com/fonttools/fontspector), as Google Fonts does. Every pull request that changes the sources is built and tested, and gets a PDF specimen (`.github/workflows/font-preview.yml`).

## Releases and version numbers

Publishing a GitHub release builds all four styles at the release's tag and attaches the fonts and the license (`.github/workflows/release-font.yml`).

First set `"version"` in `sources/family.json` and run `python3 sources/make_ufos.py`, so that the sources carry the number too. Then tag the release with the same number, which has three decimals:

| Tag | Meaning |
|---|---|
| `v0.030`, `v0.031`, … | in development; mark the release as a pre-release |
| `v1.000` | first release ready for general use; then `v1.001`, `v1.002`, … |

Raise the number with every release: Word and Windows tell installed versions apart by it.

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

## Changelog

**0.038** (not yet released)

- Regular: *a* stands a little further from the letter before it and closer to the letter after it, so that it sits evenly between them (*leader*). Its shape and width are unchanged.
- White gaps closed where parts of a letter overlap: the tail of *ą* in Regular, and the phonetic *ʢ* (Regular and Bold) and *ɝ* (Italic, Bold and Bold Italic). Every build now checks the finished fonts for such gaps.
- The tails of *ą ę į ų* and their capitals moved left where a stray point stuck out at the join.
- Letters sit closer after a slash (*n/A*, *and/or*), most of all an *A*; in the italics everything does.

**0.037**

- Figures beside capitals are no longer made lining: 1011/1010 BC, KJV 1611 and P46 have old-style figures like the rest of the text. Lining figures come only when they are turned on.
- Regular and Bold: c has the bowl and foot of e, its top bends down instead of running out flat, and it stands as far from the letter before it as e does (*ec* was tight). The signs ¢, ȼ and ɕ follow it.
- Italic and Bold Italic: the middle dot (·) is centered in the width of a space, so the marks Word shows for spaces stand between the words.
- Regular and Bold: *v w x y* are slightly lower, because flat tops look taller than round ones of the same height. The arm of Bold's *k* comes down to where Regular's is.
- Italic and Bold Italic: the *ss* ligature is redrawn as a true ligature, one stroke joining the foot of the first s to the top of the second. It now comes only when discretionary ligatures are turned on (`dlig`; in Word: Font > Advanced > Ligatures > Standard and Discretionary).

**0.036**

- Italic and Bold Italic: y is as light as the letters around it, and stands closer to the capital before it (*My*, *Sylvia*).

**0.035**

- New curly quotation marks (‘ ’ “ ” ‚ „ ‛ ‟) and a new comma, all from one drawing, in all four styles. The semicolon and the Greek question mark follow the comma.
- Quotation marks and apostrophes are spaced anew beside every letter, figure and sign; the apostrophe stands a little closer to its letters than the other marks do.

**0.034**

- A single quotation mark next to a double one (‘“ ’” “‘ ”’, also „‚ and straight quotes) stands apart by about a hair space, so none needs to be typed.
- Italic and Bold Italic: a quotation mark after a period, comma or ellipsis stands close to it (*said.”*), as in Regular.
- After W, V, P and other capitals with a wide top, the quotation mark stands clear of the capital (W.” P,”), and the period and comma stand a little farther from W and V.

**0.033**

- Text-critical signs: ⸀ ⸁ ⸂ ⸃ ⸄ ⸅ ⸆ ⸇ ⸈ ⸉ ⸊ ⸋ ⸌ ⸍, half brackets ⸢ ⸣ ⸤ ⸥, double brackets ⟦ ⟧, angle brackets ⟨ ⟩, ⌈ ⌉ ⌊ ⌋, and the sigla 𝔊 𝔐 𝔓 𝔖.
- New OpenType features: superior and inferior figures (`sups`, `subs`, `sinf`), fractions (`frac`), and all-capital setting (`case`), which raises dashes and « » and takes lining figures.
- Superior and inferior figures: even spacing in all styles; 5–9 now match the weight of 0–4 in Regular and Bold Italic.
- Lowercase spacing: pairs that stood out are corrected, among them au, co, ed, ro, ba and ew in Regular, everything after a in Bold, and ly in the italics. y and t no longer touch, nor do v, w and y beside each other (savvy, www).
- Capitals before lowercase: T, V, W, Y and others stood too close to the next letter in Regular and Bold (You, To, We) and unevenly in the italics. Capitals that touched the next letter are separated (Khan, VV).
- Italic and Bold Italic: the period and ellipsis no longer touch the letter before them.
- The ff ligature no longer leaves a gap after it, and the apostrophe stands clear of tall letters and capitals (he’ll, L’Heureux).
- The TrueType fonts are no longer hinted: hinting changed how the letters look on screen. The files are about a sixth smaller.

**0.032**

- About 10,000 letter pairs, most in the bold and italic styles, had lost their kerning and have it again: W before a period, VÆ, f before a quotation mark.
- Figures are old-style by default, for running text; lining figures (`lnum`) suit tables. In text set entirely in capitals, programs that use `case` (InDesign's *All Caps*) switch to lining figures; elsewhere turn them on (in Word: Font > Advanced > Number forms > Lining).
- Figures no longer touch signs such as ( * † in the italics.
- The TrueType fonts (`.ttf`) are hinted, for sharper text on ordinary Windows screens.
- Smaller files; Bold Italic most of all.

**0.030**

- Built with Google Fonts' tools from UFO sources; the repository follows their layout.
- i, j and their relatives lose the dot under an accent that has no ready-made letter (i̋, ɨ́, ị̀).
- Latin accents also sit on the dotted circle.
- Figures are proportional by default. For columns that line up, turn on tabular figures (`tnum`).
- Every letter has a small capital, including Greek, Vietnamese and phonetic letters. Greek small capitals drop accents and breathings, as capitals do.
- Bold П and Π no longer touch the next letter.
- Small capitals no longer stop at fi, fl and the like.
- The stylistic sets have names.

Earlier versions are described on the [Releases](https://github.com/RexBHavgreau/eruditio/releases) page.

## License and credits

Eruditio is licensed under the [SIL Open Font License 1.1](OFL.txt). It is built on [Crimson](https://github.com/googlefonts/Crimson), and the Hebrew of its italics on [Noto Rashi Hebrew](https://github.com/notofonts/hebrew). The Hebrew of the upright styles follows the types of Guillaume Le Bé and the Venice Rabbinic Bible of 1548. See `documentation/sources-and-licenses.md`.
