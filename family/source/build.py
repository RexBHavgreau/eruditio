#!/usr/bin/env python
"""Build an OpenType font from an SFD source and ordered FEA files.

Run this script with FontForge's embedded Python interpreter:
    fontforge -lang=py -script family/source/build.py \
        --config family/source/build-config.json

The script imports FEA lookups into an in-memory copy of the opened SFD.
It deliberately does not save that merged font back to the SFD source.

The config's "feature_files" are merged by FontForge before the font is
generated. Its "compiled_feature_files" (optional) are then compiled by
fontTools and added to the generated font by compile_features.py, which runs
under ordinary Python 3 (FontForge's own interpreter has no fontTools); set
FONTTOOLS_PYTHON to choose that interpreter (default: python3). Large
generated rule sets go there: FontForge writes contextual rules so loosely that
a table of thousands of them passes the 64 KB its offsets reach, and HarfBuzz
then ignores the whole table.
"""

from __future__ import print_function

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class FeatureMergeError(RuntimeError):
    """FontForge reported a problem while merging an FEA file."""


def capture_stderr(function, *args):
    """Call function(*args) and return everything written to fd 2 meanwhile.

    FontForge reports FEA problems (unknown glyph names, syntax errors, and
    "the features have not been applied") from C code on the process's
    standard-error descriptor instead of raising a Python exception, so the
    descriptor itself is redirected to a temporary file for the call.
    """
    sys.stdout.flush()
    sys.stderr.flush()
    saved_fd = os.dup(2)
    with tempfile.TemporaryFile(mode="w+b") as capture:
        os.dup2(capture.fileno(), 2)
        try:
            function(*args)
        finally:
            sys.stderr.flush()
            os.dup2(saved_fd, 2)
            os.close(saved_fd)
        capture.seek(0)
        return capture.read().decode("utf-8", errors="replace")


FEATURE_BLOCK = re.compile(r"\bfeature\s+([A-Za-z0-9_]{1,4})\s*\{")


def declared_feature_tags(feature_path):
    """Return the feature tags that an FEA file defines in feature blocks."""
    text = feature_path.read_text(encoding="utf-8")
    text = re.sub(r"#[^\n]*", "", text)
    return {tag.ljust(4) for tag in FEATURE_BLOCK.findall(text)}


def font_feature_tags(font):
    """Return every feature tag used by the font's GSUB and GPOS lookups."""
    tags = set()
    for lookup in tuple(font.gsub_lookups) + tuple(font.gpos_lookups):
        for feature in font.getLookupInfo(lookup)[2]:
            tags.add(feature[0])
    return tags


def merge_feature_file(font, feature_path):
    """Merge one FEA file and fail on any FontForge diagnostic."""
    diagnostics = capture_stderr(font.mergeFeature, str(feature_path))
    diagnostics = diagnostics.strip()
    if diagnostics:
        # Show FontForge's own messages, then stop: a warning such as
        # "Reference to a non-existent glyph name" is not acceptable either.
        print(diagnostics, file=sys.stderr)
        raise FeatureMergeError(
            "FontForge reported problems while merging {}".format(feature_path)
        )

    missing_tags = declared_feature_tags(feature_path) - font_feature_tags(font)
    if missing_tags:
        raise FeatureMergeError(
            "Features defined in {} are missing from the merged font: {}".format(
                feature_path, ", ".join(sorted(t.strip() for t in missing_tags))
            )
        )


def load_config(config_path):
    with config_path.open("r", encoding="utf-8") as stream:
        config = json.load(stream)

    if config.get("schema_version") != 1:
        raise ValueError(
            "Unsupported build-config schema_version: {!r}".format(
                config.get("schema_version")
            )
        )

    for key in ("source_sfd", "output_font", "feature_files"):
        if key not in config:
            raise ValueError("Missing required config key: {}".format(key))

    if not isinstance(config["source_sfd"], str):
        raise ValueError("'source_sfd' must be a path string.")
    if not isinstance(config["output_font"], str):
        raise ValueError("'output_font' must be a path string.")
    if not isinstance(config["feature_files"], list):
        raise ValueError("'feature_files' must be a list of path strings.")
    if not all(isinstance(item, str) for item in config["feature_files"]):
        raise ValueError("Every entry in 'feature_files' must be a path string.")
    compiled = config.setdefault("compiled_feature_files", [])
    if not isinstance(compiled, list) or not all(isinstance(i, str) for i in compiled):
        raise ValueError("'compiled_feature_files' must be a list of path strings.")

    return config


def main():
    parser = argparse.ArgumentParser(
        description="Build an OpenType font from FontForge SFD and FEA sources."
    )
    parser.add_argument(
        "--config",
        default=str(Path(__file__).resolve().with_name("build-config.json")),
        help="Path to build-config.json (default: next to this script).",
    )
    args = parser.parse_args()

    config_path = Path(args.config).expanduser().resolve()
    if not config_path.is_file():
        parser.error("Build configuration not found: {}".format(config_path))

    try:
        config = load_config(config_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("Invalid build configuration: {}".format(exc), file=sys.stderr)
        return 2

    source_root = config_path.parent
    source_path = (source_root / config["source_sfd"]).resolve()
    output_path = (source_root / config["output_font"]).resolve()
    feature_paths = [
        (source_root / item).resolve() for item in config["feature_files"]
    ]
    compiled_paths = [
        (source_root / item).resolve()
        for item in config["compiled_feature_files"]
    ]

    if not source_path.is_file():
        print(
            "SFD source not found: {}\n"
            "Create the initial font in FontForge and save it at this path, "
            "or update 'source_sfd' in the configuration.".format(source_path),
            file=sys.stderr,
        )
        return 2

    missing_features = [
        path for path in feature_paths + compiled_paths if not path.is_file()
    ]
    if missing_features:
        for path in missing_features:
            print("FEA source not found: {}".format(path), file=sys.stderr)
        return 2

    try:
        import fontforge
    except ImportError:
        print(
            "The FontForge Python module is unavailable. Run this script with "
            "FontForge's own -lang=py interpreter, not ordinary Python.",
            file=sys.stderr,
        )
        return 2

    output_path.parent.mkdir(parents=True, exist_ok=True)
    # Remove the previous build first, so that a failed build cannot leave an
    # older font in place that looks like the result of this run.
    if output_path.exists():
        output_path.unlink()

    try:
        font = fontforge.open(str(source_path))
        if font is None:
            raise RuntimeError("FontForge could not open the SFD source.")

        print("Opened SFD: {}".format(source_path))
        for feature_path in feature_paths:
            print("Merging FEA: {}".format(feature_path))
            # FontForge only warns about a misspelled or absent glyph name and
            # skips a file with syntax errors without raising. Any message it
            # prints while merging stops the build here.
            merge_feature_file(font, feature_path)

        font.generate(str(output_path))
        if compiled_paths:
            python = os.environ.get("FONTTOOLS_PYTHON", "python3")
            # a program ("C:\\Program Files\\Python\\python.exe") or a program with options ("py -3")
            python = [python] if shutil.which(python) else [part.strip('"') for part in shlex.split(python, posix=False)]
            script = Path(__file__).resolve().with_name("compile_features.py")
            command = [*python, str(script), str(output_path)]
            command += [str(path) for path in compiled_paths]
            if subprocess.call(command) != 0:
                output_path.unlink()
                raise FeatureMergeError(
                    "fontTools could not compile the compiled_feature_files."
                )
        print("Generated font: {}".format(output_path))
        print("The SFD source was not modified.")
    except FeatureMergeError as exc:
        print("Font build failed: {}".format(exc), file=sys.stderr)
        print("No font was generated.", file=sys.stderr)
        return 1
    except Exception as exc:
        print("Font build failed: {}".format(exc), file=sys.stderr)
        raise

    return 0


if __name__ == "__main__":
    sys.exit(main())
