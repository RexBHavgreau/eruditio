# Shared features

Place shared OpenType declarations here. `languagesystems.fea` holds the authoritative `languagesystem` declarations; the converter writes them once at the top of each UFO's features.

Kerning lives here because it covers Latin, Greek and Cyrillic.

- `kern.fea` — pair kerning from Crimson's feature file. Source; not built directly.
- `kern-stored.fea` — the class kerning that used to be stored in the Regular and Bold masters (FontForge applied it only to text with no script set). Source; not built directly.
- `kern-spacing.fea` — stem-to-round lowercase pairs (no, he, on, bo), which Eruditio's long foot serifs leave loose, and o before v and w. Uses `kern-stored.fea`'s classes. Source; not built directly.
- `kern-stored-italic.fea` — the class kerning that used to be stored in the Italic master (likewise applied only to text with no script set, so Latin text got none). One of the Italic's two sources; not built directly.
- `kern-italic-added.fea` — Italic pairs for L, F and P followed by letters and punctuation, which the Italic's own kerning lacks: the Regular's values times 0.72 (the median ratio of Italic to Regular over the pairs both have). The Italic's other source; not built directly.
- `kern-optical-regular.fea`, `-bold`, `-italic`, `-bolditalic` — corrections of lowercase pairs that stood out as loose or tight (au, ly, co, yt) when measured against the same pairs in six book faces, and other pairs set by hand, such as nested quotation marks. Sources; not built directly.
- `quotes-after-capitals.fea`, `-bolditalic` — moves a quotation mark clear of a capital with a wide top before a period or comma (W.”). Built directly.
- `gen_kern.py` — adds the sources together (which style uses which is listed under `STYLES` in the script), gives unkerned accented letters their base letter's kerning, gives Greek and Cyrillic letters drawn exactly like a Latin letter the Latin pairs' kerning, tucks periods and commas under T V W Y P F, kerns any pair less whose outlines would come closer than the clearance (45 units), and kerns apart any letter that would come closer than 30 units to a bracket, quote, ? ! or * (separation), and any proportional figure from a sign or lowercase letter closer than 20 units. For the Bold Italic, `--letters-like` also kerns apart letters that would touch there but not in the Italic. Run `python3 gen_kern.py -h` for the cheat sheet.
- `kern-regular.fea`, `kern-bold.fea`, `kern-italic.fea` — GENERATED, one per style (the clearance is measured on that weight's outlines). Do not edit; change a source and run `gen_kern.py` again:

```
sources/build.sh --draft
for s in Regular Italic Bold BoldItalic; do
    python3 sources/features/common/gen_kern.py --style $s
done
```

