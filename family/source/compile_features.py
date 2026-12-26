#!/usr/bin/env python3
"""compile_features.py - compile FEA files with fontTools and add their lookups to a built font.

USAGE
    python3 compile_features.py FONT.otf FEATURES.fea [FEATURES.fea ...]
    python3 compile_features.py -h

    FONT.otf       a font FontForge has generated (build.py); it is rewritten in place
    FEATURES.fea   feature files, compiled one by one, in the order given

EXAMPLE (from the repository root; build.py runs this itself for the config's
"compiled_feature_files", so it is seldom run by hand)
    python3 family/source/compile_features.py family/build/EruditioRegular.otf \\
        family/source/features/hebrew/below-pairs.fea \\
        family/source/features/hebrew/ayin-clear.fea

WHAT IT DOES
    Each file is compiled by fontTools' feaLib against the font's glyph order, and its GSUB and
    GPOS lookups are appended after the font's own, so they run after them, as when FontForge
    merges a file. Its features are added to the same scripts and languages, and its mark
    filtering sets to GDEF. Pair-kerning tables are then packed (fontTools' GPOS compaction,
    level 9), which leaves every value as it was. The font's own lookups, glyph classes and
    everything else stay as FontForge wrote them.

    Why not FontForge: it writes every rule of a contextual lookup as a subtable with its own copy
    of each glyph list. For the generated Hebrew files (thousands of rules) the GPOS table passes
    the 16-bit offsets' 64 KB reach; FontForge does not split it, the offsets wrap, and HarfBuzz
    drops the whole table without a word. fontTools shares the glyph lists and moves lookups to
    32-bit extension offsets where needed: the same rules take about a third of the space.
"""
import io
import os
import re
import sys

# alternates that every rule about the plain letter must also cover: {alternate: letter}
TWINS = {"uni05DC.short": "uni05DC", "uni05DC.tall": "uni05DC"}


def with_twins(path, glyphs):
    """The feature file, with each alternate the font has named beside its letter; as an open file for feaLib."""
    with open(path, encoding="utf-8") as f:
        text = source = f.read()
    for twin, letter in TWINS.items():
        if twin in glyphs and twin not in source:          # the file that makes the swap names it itself
            name = re.compile(r"(?<![\w.])" + re.escape(letter) + r"(?![\w.])")
            lines = []
            for line in text.split("\n"):
                code, mark, note = line.partition("#")
                code, by = re.match(r"(.*?)((?: by (?!\[).*)?)$", code, re.S).groups()     # what a letter turns into is one glyph
                parts = re.split(r"(\[[^\]]*\])", code)
                parts = [name.sub(letter + " " + twin if p.startswith("[") else "[" + letter + " " + twin + "]", p) for p in parts]
                lines.append("".join(parts) + by + mark + note)
            text = "\n".join(lines)
    out = io.StringIO(text)
    out.name = os.path.abspath(path)
    return out


def walk_records(obj, loff, seen=None):
    """Shift every SubstLookupRecord/PosLookupRecord inside obj by loff lookups."""
    seen = seen if seen is not None else set()
    if id(obj) in seen:
        return
    seen.add(id(obj))
    if type(obj).__name__ in ("SubstLookupRecord", "PosLookupRecord"):
        obj.LookupListIndex += loff
        return
    if isinstance(obj, list):
        for x in obj:
            walk_records(x, loff, seen)
        return
    if hasattr(obj, "__dict__"):
        for v in vars(obj).values():
            if isinstance(v, list) or hasattr(v, "__dict__"):
                walk_records(v, loff, seen)


def empty_table(tag):
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import otTables as ot
    t = newTable(tag)
    tbl = getattr(ot, tag)()
    tbl.Version = 0x00010000
    tbl.ScriptList = ot.ScriptList(); tbl.ScriptList.ScriptRecord = []
    tbl.FeatureList = ot.FeatureList(); tbl.FeatureList.FeatureRecord = []
    tbl.LookupList = ot.LookupList(); tbl.LookupList.Lookup = []
    t.table = tbl
    return t


def merge_layout(base, add, tag, setoff):
    """Append add's lookups and features (tag GSUB or GPOS) to base's."""
    import copy
    from fontTools.ttLib.tables import otTables as ot
    if tag not in add:
        return
    if tag not in base:
        base[tag] = empty_table(tag)
    B, A = base[tag].table, add[tag].table
    loff, foff = len(B.LookupList.Lookup), len(B.FeatureList.FeatureRecord)
    for lk in A.LookupList.Lookup:
        if lk.LookupFlag & 0x0010:
            lk.MarkFilteringSet += setoff
        walk_records(lk.SubTable, loff)
        B.LookupList.Lookup.append(lk)
    for fr in A.FeatureList.FeatureRecord:
        fr.Feature.LookupListIndex = [i + loff for i in fr.Feature.LookupListIndex]
        fr.Feature.LookupCount = len(fr.Feature.LookupListIndex)
        B.FeatureList.FeatureRecord.append(fr)
    scripts = {sr.ScriptTag: sr for sr in B.ScriptList.ScriptRecord}
    for sr in A.ScriptList.ScriptRecord:
        if sr.ScriptTag not in scripts:
            new = ot.ScriptRecord(); new.ScriptTag = sr.ScriptTag
            new.Script = ot.Script(); new.Script.DefaultLangSys = None; new.Script.LangSysRecord = []
            B.ScriptList.ScriptRecord.append(new); scripts[sr.ScriptTag] = new
        bs = scripts[sr.ScriptTag].Script
        pairs = [(bs, "DefaultLangSys", sr.Script.DefaultLangSys)]
        blangs = {r.LangSysTag: r for r in bs.LangSysRecord}
        for r in sr.Script.LangSysRecord:
            if r.LangSysTag not in blangs:
                nr = ot.LangSysRecord(); nr.LangSysTag = r.LangSysTag
                nr.LangSys = copy.deepcopy(bs.DefaultLangSys) if bs.DefaultLangSys else None
                bs.LangSysRecord.append(nr); blangs[r.LangSysTag] = nr
            pairs.append((blangs[r.LangSysTag], "LangSys", r.LangSys))
        for holder, attr, als in pairs:
            if als is None:
                continue
            bls = getattr(holder, attr)
            if bls is None:
                bls = ot.LangSys(); bls.LookupOrder = None; bls.ReqFeatureIndex = 0xFFFF; bls.FeatureIndex = []
                setattr(holder, attr, bls)
            bls.FeatureIndex += [i + foff for i in als.FeatureIndex]
    # A shaper uses one feature of each tag in a language system (HarfBuzz the
    # first), so each language system's features of one tag become one feature
    # holding all their lookups, as FontForge does when it merges a file.
    recs = B.FeatureList.FeatureRecord
    made = {}
    def combined(tag, lookups):
        key = (tag, tuple(sorted(set(lookups))))
        if key not in made:
            fr = ot.FeatureRecord(); fr.FeatureTag = tag
            fr.Feature = ot.Feature(); fr.Feature.FeatureParams = None
            fr.Feature.LookupListIndex = list(key[1]); fr.Feature.LookupCount = len(key[1])
            made[key] = fr
        return made[key]
    systems = []
    for sr in B.ScriptList.ScriptRecord:
        systems += [ls for ls in [sr.Script.DefaultLangSys] + [r.LangSys for r in sr.Script.LangSysRecord] if ls]
        sr.Script.LangSysCount = len(sr.Script.LangSysRecord)
    for ls in systems:
        req = recs[ls.ReqFeatureIndex] if ls.ReqFeatureIndex != 0xFFFF else None
        by_tag = {}
        for i in ls.FeatureIndex:
            by_tag.setdefault(recs[i].FeatureTag, []).extend(recs[i].Feature.LookupListIndex)
        ls.features = [combined(t, lk) for t, lk in by_tag.items()]
        ls.required = combined(req.FeatureTag, req.Feature.LookupListIndex) if req else None
    # the specification lists features by tag and scripts by tag
    used = sorted(made.values(), key=lambda fr: (fr.FeatureTag, fr.Feature.LookupListIndex))
    index = {id(fr): i for i, fr in enumerate(used)}
    B.FeatureList.FeatureRecord = used
    for ls in systems:
        ls.FeatureIndex = sorted(index[id(fr)] for fr in ls.features)
        ls.FeatureCount = len(ls.FeatureIndex)
        ls.ReqFeatureIndex = index[id(ls.required)] if ls.required else 0xFFFF
        del ls.features, ls.required
    B.ScriptList.ScriptRecord.sort(key=lambda sr: sr.ScriptTag)
    B.ScriptList.ScriptCount = len(B.ScriptList.ScriptRecord)
    B.FeatureList.FeatureCount = len(B.FeatureList.FeatureRecord)
    B.LookupList.LookupCount = len(B.LookupList.Lookup)


def add_mark_sets(base, add):
    """Append add's GDEF mark filtering sets to base's; return the index offset for add's sets."""
    from fontTools.ttLib.tables import otTables as ot
    sets = []
    if "GDEF" in add and getattr(add["GDEF"].table, "MarkGlyphSetsDef", None):
        sets = add["GDEF"].table.MarkGlyphSetsDef.Coverage
    g = base["GDEF"].table
    if getattr(g, "MarkGlyphSetsDef", None) is None:
        g.MarkGlyphSetsDef = ot.MarkGlyphSetsDef(); g.MarkGlyphSetsDef.MarkSetTableFormat = 1
        g.MarkGlyphSetsDef.Coverage = []
    g.Version = max(g.Version, 0x00010002)
    off = len(g.MarkGlyphSetsDef.Coverage)
    g.MarkGlyphSetsDef.Coverage += sets
    g.MarkGlyphSetsDef.MarkSetCount = len(g.MarkGlyphSetsDef.Coverage)
    return off


def main(argv):
    if len(argv) < 3 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) > 1 and argv[1] in ("-h", "--help") else 2
    from fontTools.ttLib import TTFont
    from fontTools.feaLib.builder import addOpenTypeFeatures
    font_path, fea_paths = argv[1], argv[2:]
    base = TTFont(font_path)
    for fea in fea_paths:
        add = TTFont(font_path)          # the same glyph order, its own empty layout tables
        for tag in ("GSUB", "GPOS", "GDEF"):
            if tag in add:
                del add[tag]
        addOpenTypeFeatures(add, with_twins(fea, set(add.getGlyphOrder())), tables=["GSUB", "GPOS", "GDEF"])
        setoff = add_mark_sets(base, add)
        for tag in ("GSUB", "GPOS"):
            merge_layout(base, add, tag, setoff)
        print("Compiled FEA: {}".format(fea))
    if "GPOS" in base:
        # Pack pair-kerning tables: split each class table into smaller subtables and leave out
        # their empty cells. Lossless (every pair keeps its value); about halves the kerning.
        from fontTools.otlLib.optimize.gpos import compact
        compact(base, 9)
    base.save(font_path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
