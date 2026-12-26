# Hebrew features

Use this directory only for Hebrew OpenType behavior deliberately assigned to external FEA sources.

The initial architecture keeps Hebrew base/mark anchors and the `mark`/`mkmk` attachment lookups in the SFD so that they can be edited in FontForge. Do not duplicate those lookups here. Any FEA-based Hebrew shaping must be validated against real right-to-left text, multiple niqqud/ta'amim combinations, and the target applications before it is treated as production-ready.

## below-pairs.fea

Contextual positioning that arranges a letter's below marks (vowel, meteg, below accents): side by side and centred under most letters, stacked under narrow ones, clear of qof's descender, and in final kaf the vowel inside the letter with the accent under it. Yetiv is placed apart from the group, under the letter's right edge and clear of the vowel.

Every below mark attaches to its letter (the SFD's `HebrewMark` lookup), and these lookups give each mark its own final move. No below mark is attached to another mark: the SFD's `HebrewMkmkBelow` lookup is kept but in no feature. This matters for Word. When a mark attached to another mark is then moved, HarfBuzz moves the marks attached to it along with it, but Word does not, so Word left the second mark behind (a munah under qof landed on the leg). With every mark placed on its own, Word and HarfBuzz draw the same thing.

It is generated; do not edit it by hand. To regenerate it, and for what each rule does, run:

```bash
python3 family/source/features/hebrew/gen_below_pairs.py -h
```

Checked with `.github/scripts/collision_check.py` against Taamey D's problem words, MAM's QA cases and every word of the MAM Bible (no overlaps or near-touches).

## ayin-clear.fea

The consonants are spaced first and the vowels make room for them, as in the Bomberg Bibles. Ayin's tail reaches below the line toward the next letter, so with ayin spaced close, a vowel or below accent under a narrow next letter would touch it. After an ayin, these lookups move the next letter's below marks left just far enough to clear the tail (by 5–95 units: most under gimel, vav, zayin, yod, nun, a little under the wide letters whose vowel sits toward their left, such as resh, qof, tsadi and pe). Where a vowel and an accent cannot stand side by side between the tail and qof's descender, the vowel keeps its place and the accent goes centred below it. A holam on the ayin moves right where it would touch a shin dot, zinor or other accent on top of the next letter.

The short ayin (`uni05E2.short`, unencoded: the designer's alternate with a shorter foot) is the ayin before another letter in pointed text. In `ccmp`, the ayin becomes the short one when a letter follows (marks between are skipped), and the regular one again when neither the ayin nor that letter carries a mark, so unpointed text and word-final ayins keep the long tail. The moves are generated for the short ayin only: the regular one is never followed by a pointed letter. `ss01` and `salt` put the short ayin in everywhere, by hand, in a lookup of their own after the `ccmp` ones. This file comes last in `build-config.json`: HarfBuzz runs lookups in the order they are defined, so the swap must come after the lone-mark and double-vowel lookups, which do not know the short ayin.

It is generated from the positions below-pairs.fea gives, so regenerate it after below-pairs.fea, and after any change to the ayin or the spacing:

```bash
python3 family/source/features/hebrew/gen_ayin_clear.py -h
```

## lone-marks.fea

Shows a dotted circle (U+25CC) under a Hebrew vowel point or accent that has no letter to sit on: alone, at the start of a line, after a space or after punctuation, as Word does. HarfBuzz adds the circle only at the very start of a paragraph; this `ccmp` lookup makes the font do it everywhere. Several marks in a row share one circle, text that already has the circle is left alone, and the masora circle (U+05AF) is exempt because MAM writes it alone in brackets for a missing word. It is generated; to regenerate it after adding a Hebrew mark, run:

```bash
python3 family/source/features/hebrew/gen_lone_marks.py -h
```

`.github/scripts/font_tests.py` checks the behaviour, and no word of the MAM Bible gets a circle.

## double-vowels.fea

Puts two vowels on one letter (the hiriq of Jerusalem, יְרוּשָׁלִַם; MAM's qere vowels, as in פָּנַָי and מִתַָּחַת) in a fixed order, whatever order they were typed in: the vowel read first on the right, then a meteg or below accent that belongs to it, then the other vowel. MAM marks that order with a CGJ (U+034F); the font no longer needs it, and a CGJ that is present still sets the order. In every such word in MAM and UXLC, the right-hand vowel is the earlier of qamats, patah, hiriq, sheva. It is a `ccmp` lookup that swaps glyphs, not text. It is generated; for the details, run:

```bash
python3 family/source/features/hebrew/gen_double_vowels.py -h
```

It also draws a meteg in the middle of a hataf vowel when the text asks for it with a ZWJ (hataf, ZWJ, meteg, the one use of ZWJ in Hebrew that the Unicode Standard gives; about 20 words in UXLC and MAM, as in עֲ‍ֽלֵי): the hataf is drawn as its sheva, the meteg and its vowel, side by side.

`.github/scripts/font_tests.py` checks every typing order. With it, every two-vowel word in MAM and UXLC displays the same with or without its CGJ, except one with dehi (U+05AD), which the font does not have yet.

## kaf-dagesh.fea

Regular only (the Bold config leaves it out). With a dagesh in a final kaf, the vowel inside the letter
collides with the dagesh and there is no room to lift the dagesh, so the vowel drops 140 units
(qubuts 40) below it. Generated by gen_below_pairs.py together with below-pairs.fea.

## vav-holam.fea

A holam on vav (holam male, and holam haser for vav) sits over the middle of the vav's head, set by the vav's `hb_holam` anchor, and keeps that place: it is a vowel, and the accents make room for it. Some accents sit on top of the vav too (segolta, zaqef qatan, pashta, gershayim, the upper dot, rafe ...). Where one of them would come within 25 units of the holam, these lookups (in `mkmk`) move the accent, only on a vav that also carries a holam: up, or right beside the holam (as a shin dot sits beside it), whichever is the shorter move. A second mark between the holam and the accent is allowed for. `--side` gives the old behaviour (the holam moves left).

It is generated from both built weights, with each move made big enough for both:

```bash
python3 family/source/features/hebrew/gen_vav_holam.py -h
```

## The Italic

The Italic has its own copies of these files (`*-italic.fea`), generated from its own letters. Its marks come from Regular and its letters' anchors are set by `family/source/masters/glyphs/italic/italic_marks.py` (`-h` explains it). Letters and marks are slanted: the marks 11 degrees, like the Latin, and each letter by what its strokes lack of that (`family/source/masters/glyphs/italic/italic_slant.py`, which has the angles; run it before `italic_marks.py`). A mark set under another goes down along the slant. The Italic also differs from Regular in these ways:

- Qof and lamed are narrow in the Italic, so a second mark goes under the first, as under gimel, vav, zayin, yod and nun. Two vowels on a lamed (Jerusalem) still stand side by side.
- The accent makes room for the holam on gimel, zayin, yod and nun as well as vav.
- The Italic's ayin has no tail below the line and no short form: `ayin-clear-italic.fea` only moves a holam on ayin.
- `holam-clear-italic.fea` is written by hand: a holam before a final tsadi or before a zaqef or zinor on the next letter, two shins in a row, zarqa or zinor on a lamed, wide vowels under a zayin and the next letter, and the lamed's marks in יְרוּשָׁלַ֛͏ְמָה.
- `punctuation-italic.fea` is written by hand: room between a letter and a following !, ?, comma or sof pasuq.

To regenerate, after changing an Italic letter, its anchors or a mark (from the repository root, building the Italic between the steps):

```bash
H=family/source/features/hebrew; B=family/build/EruditioItalic.otf
build() { fontforge -lang=py -script family/source/build.py --config family/source/build-config-Italic.json; }
build
python3 $H/gen_below_pairs.py $B $H/below-pairs-italic.fea --qof-left 119 --stack 05DC,05E7 --slant 11 --kaf-out $H/kaf-dagesh-italic.fea
build
python3 $H/gen_vav_holam.py $H/vav-holam-italic.fea $B --gap 36 --letters 05D5,05D2,05D6,05D9,05E0
python3 $H/gen_ayin_clear.py $B $H/ayin-clear-italic.fea
build
```

The Bold Italic has the Italic's letters and widths with heavier strokes: `below-pairs-`, `kaf-dagesh-`, `vav-holam-` and `ayin-clear-bolditalic.fea` are its own, made by the same commands with `family/build/EruditioBoldItalic.otf`, `build-config-BoldItalic.json` and those names; it shares the Italic's other files.

After adding a mark, also run `gen_lone_marks.py` and `gen_double_vowels.py` with the Italic font and the `-italic.fea` names.
