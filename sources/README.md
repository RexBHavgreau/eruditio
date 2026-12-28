# Working font sources

This directory is the editable source for the original family. The fonts it draws on are listed in `documentation/sources-and-licenses.md`.

## Source-format decision

The working format is **FontForge SFD plus external Adobe Feature Files (FEA)**.

| Source | Authoritative content |
|---|---|
| SFD files in `masters/` | Glyph outlines, Unicode assignments, glyph names, components, advance widths, sidebearings, FontForge anchor points, and the mark-attachment lookups built from those anchors |
| FEA files in `features/` | OpenType layout features authored as text, including kerning (`kern`), ligatures (`liga`, `dlig`), and other non-mark GSUB/GPOS behavior |

This division is intentional. Hebrew mark placement depends on careful editing of base and mark anchors, and those anchors should remain directly visible and editable in FontForge. The initial workflow therefore keeps the `mark` and `mkmk` attachment data with the SFD source. Do not also define those same lookups in FEA.

Conversely, FEA is the source of truth for lookups assigned to it. Do not maintain a second copy of an FEA-managed lookup inside the SFD.

Google Fonts builds from UFO, so `make_ufos.py` converts the two into one UFO for each style. The UFOs in `ufo/` are kept in the repository, but they are results: edit the SFD and FEA files, then run `make_ufos.py` (`build.sh` does) and commit both. The pull request check fails if they do not match.

## Directory layout

- `masters/` — the SFD files.
- `features/` — the FEA files, organized by shared and script-specific behavior.
- `family.json` — the family's name, designer and version, and each style's master and feature files, in order.
- `make_ufos.py` — writes `ufo/` from the three above.
- `pack_kerning.py`: stores the kerning of the finished fonts compactly; `build.sh` runs it last
- `ufo/` — generated; one UFO for each style, complete with its features.
- `config.yaml` — tells gftools builder what to build.
- `build.sh` — the whole build in one command.
- `*-exceptions.json`, `references.json` — read by the checks in `.github/scripts`.

## Build

```bash
sources/build.sh
```

`sources/build.sh -h` explains the first-time setup, the quick draft build and where the fonts go.

`make_ufos.py` does more than convert. It:

1. joins the mark positions stored in the SFD and all the feature files into one `features.fea`, numbering names that two files share;
2. extends kerning and Hebrew rules to alternates (short and tall lamed, dotless i and j);
3. makes the dotless forms of į, ị, ḭ, ɨ and the like from the letters themselves, with the rule that uses them under an accent;
4. sets the names, version, license and glyph classes, and gives glyphs like `A-cy` the final names (`uni0410`) that fonts require. Draft builds keep the master's names, which the scripts in `features/` read;
5. drops outline segments shorter than half a unit, which rounding would leave empty;
6. gives 0–9 the default figures, `"default_figures"` in `family.json` (`oldstyle` or `lining`), and adds the rule that makes figures beside capitals lining.

It stops with a message if something does not fit; fontTools then reports any mistake in a feature file with its line in `features.fea`, where a comment names the file it came from.

## Editing rules

1. Edit glyph geometry, metrics and mark anchors in FontForge and save the SFD.
2. Edit FEA-managed lookups in their `.fea` files. A new file goes in the lists in `family.json`.
3. Never edit the UFOs, and never save a built font over a master.
4. Keep OTF, TTF and WOFF2 files out of version control; releases carry them.
