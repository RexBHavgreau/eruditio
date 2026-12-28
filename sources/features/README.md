# OpenType feature sources

Store external Adobe Feature Files (`.fea`) here. `../family.json` lists the files each style uses, in order. `../make_ufos.py` joins them into the `features.fea` of that style's UFO.

Suggested organization:

- `common/` — shared definitions and language-system declarations.
- `latin/` — Latin kerning, ligatures, small caps, localized forms, and other Latin features. `smallcaps-more*.fea` (Greek and phonetic letters too) is written by `masters/glyphs/smallcaps/more_smallcaps.py`.
- `cyrillic/` — Cyrillic small capitals.
- `greek/` — Greek-specific substitutions or positioning features.
- `hebrew/` — Hebrew features that are deliberately assigned to external FEA sources.

Each file is complete in itself: it starts with `include(../common/languagesystems.fea);` or its own `languagesystem` lines, and defines the classes it uses. Two files may use the same class or lookup name; the converter numbers the second. Small capitals come before the ligatures. Keep each lookup in one source location.

Current files:

- `common/languagesystems.fea` — shared `languagesystem` declarations (included, not listed in `family.json`).
- `common/kern.fea`, `common/kern-stored.fea` — the two sources of pair kerning for Regular and Bold (Latin, Greek, Cyrillic); `common/kern-stored-italic.fea` and `common/kern-italic-added.fea` — the Italic's, with `common/kern-italic-fitted.fea`, which `common/fit_italic.py` writes for the pairs only Regular kerned; `common/gen_kern.py` turns them into the generated `kern-regular.fea`, `kern-bold.fea` and `kern-italic.fea` that the builds use.
- `common/kern-bolditalic-fitted.fea`, `common/kern-bolditalic.fea` — the Bold Italic's kerning: the pairs Bold kerns, fitted to the Bold Italic by `common/fit_italic.py`, and the generated file the build reads. It also takes the Italic's two source files.
- `latin/substitutions.fea` — `liga`, `dlig`, `c2sc`, `smcp`, `pnum`, `zero`, `onum`, `ordn`.
- `latin/positions.fea` — `sups`, `subs`, `sinf`, `frac` and `case` (figures and dashes for text in capitals), for all four styles.
- `latin/two-story-g.fea` — `ss02` of the Italic and Bold Italic: the two-story g and its accented letters instead of the single-story ones.
- `cyrillic/smallcaps.fea`, `cyrillic/smallcaps-italic.fea` — `smcp` and `c2sc` for Cyrillic. The glyphs come from `../masters/glyphs/smallcaps/cyrillic_smallcaps.py`.

## Ownership boundary

External FEA files are authoritative for the lookups they define. The current source plan assigns kerning (`kern`), ligatures (`liga` and optional `dlig`), and other non-mark GSUB/GPOS behavior to FEA.

Hebrew mark-to-base and mark-to-mark attachment is initially assigned to the FontForge SFD source, where a designer can edit and inspect the underlying anchors. Do not define the same `mark` or `mkmk` lookup in both SFD and FEA. Revisit this division only after the exact FontForge workflow has been tested against realistic Hebrew sequences.

Lookups from the FEA files are never written back into the SFD.
