#!/usr/bin/env python3
"""make_ufos.py - write the UFO sources (sources/ufo/) from the FontForge masters and the feature files.

USAGE
    python3 sources/make_ufos.py [STYLE ...] [--version N.NNN] [--out DIR]
    python3 sources/make_ufos.py -h

    STYLE            Regular, Italic, Bold or BoldItalic (default: all four)
    --version N.NNN  the version to write, such as 1.000 (default: "version" in sources/family.json)
    --out DIR        where to write the UFOs (default: sources/ufo)

EXAMPLES (from the repository root)
    python3 sources/make_ufos.py                    all four styles
    python3 sources/make_ufos.py Italic             one style, after editing EruditioItalic.sfd

    sources/build.sh runs this itself before it builds the fonts.

WHAT IT DOES
    The .sfd files in sources/masters and the .fea files in sources/features are the sources that
    are edited. Google Fonts builds from UFO, so this script converts them (with sfdLib, the sfd2ufo
    converter). Do not edit the UFOs by hand: the next run replaces them.

    Each UFO is complete. Its features.fea holds the accent and mark positions stored in the .sfd,
    then every feature file that sources/family.json lists for the style, in that order, so that
    fontmake or any other UFO tool makes the finished font from the UFO alone. Names that two
    feature files both define get a number, since one file may define a name only once; rules about
    a letter are extended to its alternates (TWINS).

    "default_figures" in sources/family.json is "oldstyle" or "lining": the figures one gets without
    turning on a feature. Either way, figures beside capitals are lining (feature calt).
"""
import argparse
import json
import re
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=SyntaxWarning)

HERE = Path(__file__).resolve().parent
URL = "https://github.com/RexBHavgreau/eruditio"
YEAR = 2026
# alternates that every rule about the plain letter must also cover: {alternate: letter}
TWINS = {"uni05DC.short": "uni05DC", "uni05DC.tall": "uni05DC"}
# letters whose dot goes when an accent stands above, and the letter without it; None: made here from the letter
DOTLESS = {"i": "idotless", "i-cy": "idotless", "j": "jdotless", "je-cy": "jdotless", "yot": "jdotless",
           "iogonek": None, "idotbelow": None, "itildebelow": None, "uni0268": None, "uni0249": None, "uni029D": None}


FIGURES = "zero one two three four five six seven eight nine".split()
PAIR = re.compile(r"\s*pos\s+[\w.-]+\s+[\w.-]+\s+-?\d+\s*;")          # kerning of one letter against one letter


def with_twins(text, glyphs, twins=TWINS):
    """The feature text, with each alternate the font has named beside its letter."""
    source = text
    for twin, letter in twins.items():
        if twin in glyphs and twin not in source:          # the file that makes the swap names it itself
            name = re.compile(r"(?<![\w.])" + re.escape(letter) + r"(?![\w.])")
            lines = []
            for line in text.split("\n"):
                code, mark, note = line.partition("#")
                code, by = re.match(r"(.*?)((?: by (?!\[).*)?)$", code, re.S).groups()     # what a letter turns into is one glyph
                parts = re.split(r"(\[[^\]]*\])", code)
                parts = [name.sub(letter + " " + twin if p.startswith("[") else "[" + letter + " " + twin + "]", p) for p in parts]
                code = "".join(parts)
                if PAIR.match(line):       # still single pairs: as a class rule it would hide the letter's other kerning
                    code = re.sub(r"^(\s*)pos\b", r"\1enum pos", code) if "[" in code else code
                lines.append(code + by + mark + note)
            text = "\n".join(lines)
    return text


CLASS = re.compile(r"^\s*(@[\w.]+)\s*=", re.M)
LOOKUP = re.compile(r"^\s*lookup\s+([\w.]+)\s*\{", re.M)
SYSTEM = re.compile(r"^\s*languagesystem\s[^;]*;[^\n]*\n?", re.M)


def joined_features(base, paths, glyphs, made):
    """One feature text: the language systems, base (from the .sfd), then each file in paths.

    made: {dotless letter: letter}; the kerning of a letter also holds for its dotless form."""
    systems = (HERE / "features/common/languagesystems.fea").read_text(encoding="utf-8")
    out = ["# Written by sources/make_ufos.py: do not edit; edit sources/features and sources/masters.\n",
           "\n".join(m.group(0).strip() for m in SYSTEM.finditer(systems)) + "\n", SYSTEM.sub("", base)]
    taken = set(CLASS.findall(base)) | set(LOOKUP.findall(base))
    for path in paths:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"^\s*include\([^)]*languagesystems\.fea\);[^\n]*\n?", "", text, flags=re.M)
        if re.search(r"^\s*include\(", text, re.M):
            sys.exit(f"make_ufos.py: {path}: only languagesystems.fea may be included.")
        text = with_twins(SYSTEM.sub("", text), glyphs)
        if "kern" in path.name or "smallcaps-more" in path.name:
            text = with_twins(text, glyphs, made)
        own = set(CLASS.findall(text)) | set(LOOKUP.findall(text))
        for name in sorted(own & taken):
            n = 2
            while f"{name}_{n}" in taken | own:
                n += 1
            text = re.sub(r"(?<![\w.@])" + re.escape(name) + r"(?![\w.])", f"{name}_{n}", text)
        taken |= set(CLASS.findall(text)) | set(LOOKUP.findall(text))
        out.append(f"\n# ---- {path.relative_to(HERE).as_posix()} ----\n{text}")
    return "\n".join(out).replace("\r\n", "\n")


def renumbered(sfd):
    """The .sfd with its glyphs numbered 0, 1, 2 ... without gaps, as sfdLib takes them to be."""
    code = re.compile(rb"^(Encoding: -?\d+ -?\d+ )(\d+)", re.M)
    number = {old: b"%d" % new for new, old in enumerate(sorted((m.group(2) for m in code.finditer(sfd)), key=int))}
    sfd = code.sub(lambda m: m.group(1) + number[m.group(2)], sfd)
    return re.sub(rb"^(Refer: )(\d+)", lambda m: m.group(1) + number[m.group(2)], sfd, flags=re.M)


def complete(font, sfd):
    """Put back two things sfdLib 2.0 leaves out: codes FontForge takes from a glyph's place, and mark classes."""
    text = sfd.decode("latin-1").replace("\r\n", "\n")
    for name, place in re.findall(r"^StartChar: (\S+)\nEncoding: (\d+) -1 ", text, re.M):
        if int(place) < 0x110000:
            font[name].unicode = int(place)
    classes = re.search(r"^MarkAttachClasses: \d+\n((?:\".*\n)+)", text, re.M)
    names = re.findall(r'^"([^"]+)"', classes.group(1), re.M) if classes else []
    for flags, lookup in re.findall(r'^Lookup: \d+ (\d+) \d+ "([^"]+)"', text, re.M):
        if int(flags) >> 8:
            start, flag = f"lookup {lookup} {{\n", f"  lookupflag MarkAttachmentType @{names[(int(flags) >> 8) - 1]};\n"
            if int(flags) & 0xFF:
                sys.exit(f"make_ufos.py: lookup {lookup}: a mark class with another flag is not supported.")
            fea = font.features.text
            if start not in fea:
                sys.exit(f"make_ufos.py: lookup {lookup} is missing from the converted features.")
            if start + "  lookupflag" not in fea:
                font.features.text = fea.replace(start, start + flag)


def glyph_classes(font, sfd, fea):
    """fea with each glyph in the class FontForge gives it: the one set in the .sfd or, where that is left
    on automatic, mark for a glyph with a mark anchor, ligature for what a ligature rule makes, else base."""
    text = sfd.decode("latin-1").replace("\r\n", "\n")
    made = {m.group(1) for m in re.finditer(r"^\s*sub [\w.-]+(?: [\w.-]+)+ by ([\w.-]+);", fea, re.M)}
    classes = {"base": [], "ligature": [], "mark": [], "component": []}
    fixed = {"2": "base", "3": "ligature", "4": "mark", "5": "component"}
    for block in re.findall(r"^StartChar: .*?^EndChar", text, re.M | re.S):
        name = re.match(r"StartChar: (\S+)", block).group(1)
        given = re.search(r"^GlyphClass: (\d)", block, re.M)
        if given and given.group(1) in fixed:
            kind = fixed[given.group(1)]
        elif re.search(r'^AnchorPoint: "[^"]*" \S+ \S+ mark ', block, re.M):
            kind = "mark"
        else:
            kind = "ligature" if name in made else "base"
        classes[kind].append(name)
    font.lib["public.openTypeCategories"] = {name: kind for kind, names in classes.items() for name in sorted(names)}
    fea = re.sub(r"^\s*table GDEF \{.*?\} GDEF;", "", fea, flags=re.M | re.S)
    fea = re.sub(r"@GDEF_\w+ = \[[^\]]*\];\n?", "", fea, flags=re.M)
    lists = ",\n    ".join("[" + " ".join(sorted(classes[k])) + "]" if classes[k] else "" for k in ("base", "ligature", "mark", "component"))
    return fea + f"\ntable GDEF {{\n  GlyphClassDef\n    {lists};\n}} GDEF;\n"


def add_dotless(font, fea):
    """Make the dotless letters DOTLESS asks for, with their marks, and the rule (ccmp) that puts them in."""
    swaps = {}
    for letter, plain in DOTLESS.items():
        if letter not in font:
            continue
        if plain is None:
            plain = letter + ".dotless"
            if plain not in font:                      # a master may hold its own
                glyph = font[letter].copy(plain)
                glyph.unicodes = []
                for part in [c for c in glyph.components if DOTLESS.get(c.baseGlyph)]:      # built on i or j itself
                    inner = [c for c in font[part.baseGlyph].components if c.baseGlyph == DOTLESS[part.baseGlyph]]
                    dx, dy = inner[0].transformation[4:] if inner else (0, 0)
                    part.baseGlyph = DOTLESS[part.baseGlyph]
                    part.move((dx, dy))
                    dotted = False
                    break
                else:
                    dotted = True
                parts = [(font[c.baseGlyph].getBounds(font).yMin + c.transformation[5], glyph.components, c) for c in glyph.components]
                parts += [(c.getBounds(font).yMin, glyph.contours, c) for c in glyph.contours]
                top, holder, dot = max(parts, key=lambda p: p[0])
                if dotted and top < 450:
                    sys.exit(f"make_ufos.py: no dot found on {letter}.")
                if dotted:
                    holder.remove(dot)
                font.addGlyph(glyph)
            height = int(re.search(r"pos base idotless <anchor \S+ (\S+)> mark @top;", fea).group(1))

            def twin(m):
                x, y = m.group(2).split()
                return m.group(0) + f"\n  pos base {plain} <anchor {x} {height if m.group(3) == 'top' else y}> mark @{m.group(3)};"
            if not re.search(rf"pos base {re.escape(plain)} <anchor [^>]*> mark @top;", fea):
                fea = re.sub(rf"^(\s*)pos base {re.escape(letter)} <anchor ([^>]*)> mark @(\w+);", twin, fea, flags=re.M)
        swaps[letter] = plain
    rule = ["", "# ---- the dots of i and j go under an accent (made by make_ufos.py) ----",
            "lookup SoftDotted {"] + [f"  sub {a} by {b};" for a, b in swaps.items()] + ["} SoftDotted;"]
    other = sorted({n for names in re.findall(r"markClass \[?([^<\]]+?)\]? <[^>]*> @(?:bottom|ogonek|center);", fea) for n in names.split()})
    letters = " ".join(swaps)
    rule += ["feature ccmp {", "  lookup SoftDottedBeforeAccent {",
             f"    sub [{letters}]' lookup SoftDotted @top;",
             f"    sub [{letters}]' lookup SoftDotted [{' '.join(other)}] @top;",
             f"    sub [{letters}]' lookup SoftDotted [{' '.join(other)}] [{' '.join(other)}] @top;",
             "  } SoftDottedBeforeAccent;", "} ccmp;", ""]
    return fea + "\n".join(rule), {plain: letter for letter, plain in swaps.items() if plain.endswith(".dotless")}


def add_figures(font, fea, default):
    """Give 0-9 the default figures, old-style or lining, and add the rule (calt) that puts lining figures
    beside capitals: P46, 4QSam, CHAPTER 12, KJV 1611. Figures joined by a sign go together, so that all of
    1011/1010 BC is lining. It comes last, so it also acts on what onum and tnum give."""
    import unicodedata
    if default == "oldstyle":
        for d in FIGURES:
            font[d + ".osf"].unicodes, font[d].unicodes = font[d].unicodes, []
    elif default != "lining":
        sys.exit('make_ufos.py: "default_figures" in family.json is "oldstyle" or "lining".')
    capitals = sorted(g.name for g in font if g.unicode and unicodedata.category(chr(g.unicode)) == "Lu")
    out = ["", "# ---- lining figures beside capitals (made by make_ufos.py) ----",
           "@figCapital = [" + " ".join(capitals) + "];"]
    for kind, old, lining in (("Figures", ".osf", ""), ("TabularFigures", ".tosf", ".tab")):
        o, n, swap = f"@old{kind}", f"@lining{kind}", f"' lookup To{kind}"
        before = ["@figCapital", "@figCapital [hyphen endash]", "@figCapital @figCapital space",
                  "@figCapital @figCapital [comma colon] space", n, f"{n} [period comma colon hyphen endash slash]"]
        ends = ["@figCapital", "space @figCapital @figCapital", "hyphen @figCapital @figCapital"]
        after = [f"{o} " * k + e for k in range(4) for e in ends]                              # 1611 KJV
        after += [f"{o} " * j + "[hyphen endash colon] " + f"{o} " * k + ends[1] for j in range(4) for k in range(1, 5)]   # 1-2 SAMUEL
        out += [f"{o} = [{' '.join(d + old for d in FIGURES)}];", f"{n} = [{' '.join(d + lining for d in FIGURES)}];",
                f"lookup To{kind} {{", f"  sub {o} by {n};", f"}} To{kind};", f"lookup {kind}ByCapitals {{"]
        out += [f"  sub {b} {o}{swap};" for b in before] + [f"  sub {o}{swap} {a};" for a in after]
        out += [f"}} {kind}ByCapitals;"]
        # What stands before lining figures joins them. A pass carries this back over one sign, and forward
        # over spaced ones; three passes reach the start of 1,234,567 BC or 970/969-931/930 BC.
        joined = ["", "[period comma colon hyphen endash slash] ", "space [slash endash] space "]
        for i in range(1, 4):
            out += [f"lookup {kind}Joined{i} {{"]
            out += [f"  sub {b} {o}{swap};" for b in (n, f"{n} [period comma colon hyphen endash slash]", f"{n} space [slash endash] space")]
            out += [f"  sub {o}{swap} " + f"{o} " * k + f"{sign}{n};" for sign in joined for k in range(4)]
            out += [f"}} {kind}Joined{i};"]
    out += ["feature calt {"]
    out += [f"  lookup {kind}{part};" for kind in ("Figures", "TabularFigures") for part in ("ByCapitals", "Joined1", "Joined2", "Joined3")]
    out += ["} calt;", ""]
    return fea + "\n".join(out)


def drop_points(font):
    """Take out segments that come to nothing when coordinates are rounded to whole units."""
    from fontTools.misc.roundTools import otRound
    for glyph in font:
        for contour in glyph.contours:
            points = contour.points
            keep, run, last = [], [], None
            on = [p for p in points if p.type]
            if len(on) < 3:
                continue
            start = next(i for i, p in enumerate(points) if p.type)
            points = points[start:] + points[:start]
            spot = lambda p: (otRound(p.x), otRound(p.y))
            last = spot(points[0])
            for p in points[1:] + points[:1]:
                run.append(p)
                if p.type:
                    if {spot(q) for q in run} != {last}:
                        keep += run
                    last, run = spot(p), []
            if len(keep) != len(points):
                contour.points = keep


def make(style, family, version, outdir):
    import ufoLib2
    from sfdLib.parser import SFDParser
    conf = family["styles"][style]
    name = family["family"]
    font = ufoLib2.Font()
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "master.sfd"
        sfd = (HERE / conf["master"]).read_bytes()
        copy.write_bytes(renumbered(sfd))
        SFDParser(str(copy), font, ufo_anchors=False, ufo_kerning=False, minimal=True).parse()
    complete(font, sfd)

    info = font.info
    major, minor = version.split(".")
    info.versionMajor, info.versionMinor = int(major), int(minor)
    menu = {"BoldItalic": "Bold Italic"}.get(style, style)
    info.familyName, info.styleName = name, menu
    info.styleMapFamilyName, info.styleMapStyleName = name, menu.lower()
    info.postscriptFontName, info.postscriptFullName = f"{name}-{style}", f"{name} {menu}"
    info.openTypeOS2WeightClass = 700 if "Bold" in style else 400
    info.postscriptWeightName = "Bold" if "Bold" in style else "Regular"
    info.openTypeOS2WidthClass = 5
    info.openTypeOS2Selection = [7, 8]         # Use Typo Metrics, WWS names; ufo2ft sets the bold and italic bits
    info.openTypeOS2Type = []                  # embedding allowed
    info.openTypeOS2VendorID = "NONE"
    info.copyright = f"Copyright {YEAR} The {name} Project Authors ({URL})"
    info.openTypeNameDesigner = family["designer"]
    info.openTypeNameLicense = ("This Font Software is licensed under the SIL Open Font License, Version 1.1. "
                                "This license is available with a FAQ at: https://openfontlicense.org")
    info.openTypeNameLicenseURL = "https://openfontlicense.org"
    info.note = None

    info.openTypeOS2Panose = [2, 0, 8 if "Bold" in style else 5, 3, 0, 0, 0, 0, 0, 0]
    drop_points(font)
    base, made = add_dotless(font, font.features.text)
    for glyph in font:                         # private codes on accents help nobody, and Google Fonts refuses them
        if glyph.width == 0:
            glyph.unicodes = [u for u in glyph.unicodes if not 0xE000 <= u <= 0xF8FF]
    glyphs = set(font.keys())
    font.features.text = joined_features(base, [HERE / p for p in conf["features"]], glyphs, made)
    font.features.text = add_figures(font, font.features.text, family["default_figures"])
    font.features.text = glyph_classes(font, sfd, font.features.text)
    # Final glyph names may not hold a hyphen or pass 31 letters: A-cy becomes uni0410 (fontmake renames them last).
    final = {"nbspace": "uni00A0"} if "nbspace" in font else {}
    for glyph in font:
        if len(glyph.name) > 31 or not re.fullmatch(r"[A-Za-z_.][A-Za-z0-9_.]*", glyph.name):
            stem, dot, suffix = glyph.name.partition(".")
            code = font[stem].unicode if stem in glyphs else None
            final[glyph.name] = ("uni%04X" % code if code else stem.replace("-", "_")) + dot + suffix
    if len(set(final.values())) < len(final) or set(final.values()) & glyphs:
        sys.exit("make_ufos.py: two glyphs would get the same final name.")
    font.lib["public.postscriptNames"] = final
    path = Path(outdir) / f"{name}-{style}.ufo"
    if path.exists():
        shutil.rmtree(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    font.save(path)
    print("wrote", path)


def main():
    if sys.argv[1:] and sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    family = json.loads((HERE / "family.json").read_text(encoding="utf-8"))
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("styles", nargs="*")
    ap.add_argument("--version", default=family["version"])
    ap.add_argument("--out", default=str(HERE / "ufo"))
    args = ap.parse_args()
    for style in args.styles:
        if style not in family["styles"]:
            sys.exit(f"make_ufos.py: no style {style!r}; use {', '.join(family['styles'])} (run with -h for help).")
    if not re.fullmatch(r"\d+\.\d{3}", args.version):
        sys.exit("make_ufos.py: the version is a number with three decimals, such as 1.000.")
    for style in args.styles or family["styles"]:
        make(style, family, args.version, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
