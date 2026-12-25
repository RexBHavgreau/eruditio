# FontForge sources

Store the editable `.sfd` files in this directory.

Current files:

- `EruditioRegular.sfd` — glyphs, advance widths and vertical metrics derived from Crimson Roman (SIL OFL 1.1; see `meta/sources-and-licenses.md`). Built by `../build-config.json`.
- `EruditioBold.sfd` — started as a copy of `EruditioRegular.sfd` set up as a Bold; outlines and widths for 824 glyphs and the lowercase Greek and tonos come from Crimson Bold. The Greek capitals and the other Greek accents were thickened by hand from the Regular outlines. The Hebrew letters and everything else not listed still carry Regular outlines as placeholders. Built by `../build-config-bold.json`.
- `EruditioItalic.sfd` — Latin (from the Crimson Text Italic .glyphs source) plus all remaining glyphs imported from `Crimson-Italic.sfd` (Latin, Cyrillic, Greek). Built by `../build-config-Italic.json`.
- `EruditioBoldItalic.sfd` — made by `glyphs/bold/bold_italic.py` (`-h` explains how): the outlines of Crimson Text Bold Italic where Crimson has the character in the design Eruditio's Italic uses; Eruditio's Italic made heavier for the rest (most Greek and Cyrillic, small capitals, Hebrew letters); Eruditio Bold's Hebrew points and signs, slanted. Built by `../build-config-BoldItalic.json`. Running the script with `--write` makes the whole master again: name glyphs redrawn by hand in `--keep` or `KEEP`.

SFD files are authoritative for outlines, glyph names and Unicode assignments, components, metrics, and the Hebrew base/mark anchors and mark-attachment lookups edited in FontForge. FEA-managed lookups such as kerning and ligatures belong in `../features/`, not duplicated inside the SFD.
