#!/usr/bin/env bash
# Builds the fonts from the masters. Run "sources/build.sh -h" for help.
set -euo pipefail
cd "$(dirname "$0")"

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  cat <<'HELP'
build.sh - build Eruditio

USAGE
    sources/build.sh [--version N.NNN]
    sources/build.sh --draft [STYLE ...]
    sources/build.sh -h

BEFORE THE FIRST BUILD (once; needs Python 3.10 or later)
    python3 -m venv venv && . venv/bin/activate
    pip install -r requirements.txt

WHAT YOU GET
    sources/build.sh                  the finished fonts, all four styles, about a minute:
                                        fonts/ttf/       TrueType, for Word and most programs
                                        fonts/otf/       OpenType CFF, for page layout
                                        fonts/webfonts/  WOFF2, for web pages
    sources/build.sh --version 1.000  the same, with this version number in place of
                                      the "version" in sources/family.json
    sources/build.sh --draft Bold     a quick test font, fonts/draft/Eruditio-Bold.otf, that keeps
                                      the glyph names of the masters. The scripts that write
                                      kerning and Hebrew rules (sources/features) read this one.
                                      Styles: Regular Italic Bold BoldItalic (default: all).

HOW IT WORKS
    1. make_ufos.py writes sources/ufo/ from the FontForge masters and the feature files.
    2. gftools builder, Google Fonts' build tool, makes the fonts from sources/config.yaml.
    3. pack_kerning.py stores their kerning compactly, for smaller files.
HELP
  exit 0
fi

export PYTHONWARNINGS=ignore
if [[ "${1:-}" == "--draft" ]]; then
  shift
  [[ $# -gt 0 ]] || set -- Regular Italic Bold BoldItalic
  python3 make_ufos.py "$@"
  mkdir -p ../fonts/draft
  for style in "$@"; do
    fontmake -u "ufo/Eruditio-$style.ufo" -o otf --output-path "../fonts/draft/Eruditio-$style.otf" \
      --no-production-names --keep-overlaps --verbose WARNING &
  done
  for job in $(jobs -p); do wait "$job"; done
  ls -l ../fonts/draft
  exit 0
fi

python3 make_ufos.py "$@"
gftools builder config.yaml
python3 pack_kerning.py ../fonts/otf/*.otf
python3 pack_kerning.py ../fonts/ttf/*.ttf --web ../fonts/webfonts
rm -f build.ninja .ninja_log
