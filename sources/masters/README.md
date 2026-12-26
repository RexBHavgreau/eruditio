# FontForge sources

Store the editable `.sfd` files in this directory.

`../make_ufos.py` turns each of them into a UFO in `../ufo/`, which the fonts are built from. Edit the `.sfd`, never the UFO.

Current files:

- `EruditioRegular.sfd` — glyphs, advance widths and vertical metrics derived from Crimson Roman (SIL OFL 1.1; see `documentation/sources-and-licenses.md`).
- `EruditioBold.sfd` — started as a copy of `EruditioRegular.sfd` set up as a Bold; outlines and widths for 824 glyphs and the lowercase Greek and tonos come from Crimson Bold. The Greek capitals and the other Greek accents were thickened by hand from the Regular outlines. The Hebrew letters and everything else not listed still carry Regular outlines as placeholders.
- `EruditioItalic.sfd` — Latin (from the Crimson Text Italic .glyphs source) plus all remaining glyphs imported from `Crimson-Italic.sfd` (Latin, Cyrillic, Greek).
- `EruditioBoldItalic.sfd` — made by `glyphs/bold/bold_italic.py` (`-h` explains how): the outlines of Crimson Text Bold Italic where Crimson has the character in the design Eruditio's Italic uses; Eruditio's Italic made heavier for the rest (most Greek and Cyrillic, small capitals, Hebrew letters); Eruditio Bold's Hebrew points and signs, slanted. Running the script with `--write` makes the whole master again: name glyphs redrawn by hand in `--keep` or `KEEP`.

SFD files are authoritative for outlines, glyph names and Unicode assignments, components, metrics, and the Hebrew base/mark anchors and mark-attachment lookups edited in FontForge. FEA-managed lookups such as kerning and ligatures belong in `../features/`, not duplicated inside the SFD.
