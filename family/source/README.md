# Working font sources

This directory is the editable source for the original family. The fonts it draws on are listed in `meta/sources-and-licenses.md`.

## Source-format decision

The working format is **FontForge SFD plus external Adobe Feature Files (FEA)**.

| Source | Authoritative content |
|---|---|
| SFD files in `masters/` | Glyph outlines, Unicode assignments, glyph names, components, advance widths, sidebearings, FontForge anchor points, and the mark-attachment lookups built from those anchors |
| FEA files in `features/` | OpenType layout features authored as text, including kerning (`kern`), ligatures (`liga`, `dlig`), and other non-mark GSUB/GPOS behavior |

This division is intentional. Hebrew mark placement depends on careful editing of base and mark anchors, and those anchors should remain directly visible and editable in FontForge. The initial workflow therefore keeps the `mark` and `mkmk` attachment data with the SFD source. Do not also define those same lookups in FEA.

Conversely, FEA is the source of truth for lookups assigned to it. Do not maintain a second copy of an FEA-managed lookup inside the SFD. The build script opens a clean SFD, imports the listed FEA files, and generates the output without saving the merged in-memory font back over the SFD.

This is a starting architecture, not a claim that every FontForge OpenType feature is already validated for the project's eventual Hebrew requirements. Complex Hebrew shaping and mark-to-mark behavior still require dedicated specimens and application-level tests.

## Directory layout

- `masters/` — editable SFD files.
- `features/` — external FEA sources, organized by shared and script-specific behavior.
- `build-config-bold.json` — the same for `masters/EruditioBold.sfd`, built to `family/build/EruditioBold.otf`.
- `build-config-Italic.json`, `build-config-BoldItalic.json` — the same for the Italic and the Bold Italic.
- `build-config.json` — source path, output path, and the ordered FEA files to import: `feature_files` (merged by FontForge) and `compiled_feature_files` (compiled by fontTools).
- `build.py` — FontForge Python build entry point.
- `compile_features.py` — run by `build.py`: compiles `compiled_feature_files` with fontTools and adds their lookups to the generated font.

`build-config.json` builds `masters/EruditioRegular.sfd`, whose glyphs, metrics and kerning are derived from Crimson Roman (see `meta/sources-and-licenses.md`).

## Build

Run from the repository root in a terminal where the FontForge executable is available, and where `python3` has fontTools (`python3 -m pip install fonttools`); FontForge's own Python has no fontTools. Set `FONTTOOLS_PYTHON` to use another interpreter, for example `py -3` on Windows if `python3` is not found.

```powershell
fontforge -lang=py -script family/source/build.py --config family/source/build-config.json
```

On Windows, use the full path to `fontforge.exe` in place of `fontforge` if it is not on `PATH`.

The build script:

1. Reads the JSON configuration.
2. Opens the configured SFD.
3. Deletes any previous output font at the configured path.
4. Imports each of the `feature_files` in the listed order, stopping at the first file with a problem (see below).
5. Generates the configured OpenType output.
6. Runs `compile_features.py`, which compiles each of the `compiled_feature_files` with fontTools, in the listed order, and adds its lookups after the font's own, to the same features where the font has them. If fontTools reports a problem, the output font is deleted and the build fails.

Why two compilers: FontForge writes every rule of a contextual lookup with its own copy of each glyph list. The generated Hebrew files hold thousands of such rules, and FontForge's GPOS table then passes the 64 KB that its 16-bit offsets reach; the offsets wrap, and HarfBuzz (and so Word and most browsers) ignores the whole table without a word. fontTools shares the glyph lists and uses 32-bit extension offsets where needed: the same rules take about a third of the space, and are shaped the same. The generators also write the rules that take the same moves as one rule over classes of letters and marks. The Latin and kerning files stay with FontForge, which also writes the SFD's own lookups.

FontForge does not raise an error for a bad FEA file. It only prints a message: "Reference to a non-existent glyph name …" for a missing glyph, or "There were errors when parsing the feature file and the features have not been applied" after a syntax error, in which case it skips the whole file. The build script captures everything FontForge prints while merging each file. If FontForge prints anything at all, warning or error, the script shows those messages, reports `Font build failed`, generates no font and exits with status 1. As a second check, every feature tag that the file defines in a `feature xxxx { … }` block must appear in the merged font's lookups; a feature that FontForge dropped, or an empty feature block, also fails the build. Fix the FEA file and run the build again.

Exit status: `0` the font was generated; `1` an FEA file failed to merge or compile; `2` the configuration, SFD or an FEA path is invalid or missing.

It does not edit or save the source SFD. Generated binaries go under `family/build/` and are excluded from Git by the repository's existing ignore rules.

FontForge reports FEA problems (unknown glyph names, syntax errors) as warnings and can still write a font; a file with a syntax error is skipped entirely. Read the build output and treat any FEA warning as a failed build.

## Editing rules

1. Edit glyph geometry, metrics, and Hebrew anchor placement in FontForge and save the SFD.
2. Edit FEA-managed lookups in their external `.fea` files.
3. Add FEA paths to `feature_files` in `build-config.json`, or to `compiled_feature_files` for a large generated file. Each listed file is merged or compiled separately, so `languagesystem` statements and glyph classes do not carry from one file to the next: each feature file must `include(../common/languagesystems.fea);` and define the classes it uses.
4. Never save a build result over the source SFD. The merged font is a generated state.
5. Keep generated OTF/TTF binaries out of version control.
