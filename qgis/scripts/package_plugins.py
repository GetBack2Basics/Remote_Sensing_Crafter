#!/usr/bin/env python3
"""Build installable QGIS plugin ZIPs for every plugin in the Craft suite.

Each ZIP contains the *contents* of the plugin folder, so ``metadata.txt`` sits
at the root of the archive, which is what QGIS expects for
"Install from ZIP".

Usage:
    python qgis/scripts/package_plugins.py
    python qgis/scripts/package_plugins.py --out dist
"""

from __future__ import annotations

import argparse
import configparser
import zipfile
from pathlib import Path

PLUGINS = ("PixelCraft", "GridCraft", "FlickerCraft", "MarkerCraft", "ProjectCraft")
EXCLUDED_DIRS = {"__pycache__", ".git", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def read_metadata(plugin_dir: Path) -> dict[str, str]:
    parser = configparser.ConfigParser()
    parser.read(plugin_dir / "metadata.txt", encoding="utf-8")
    return dict(parser["general"]) if parser.has_section("general") else {}


def iter_files(plugin_dir: Path):
    for path in sorted(plugin_dir.rglob("*")):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_DIRS for part in path.relative_to(plugin_dir).parts):
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        yield path


def build_plugin(plugin_dir: Path, out_dir: Path) -> Path:
    metadata = read_metadata(plugin_dir)
    # Use the plugin folder name for the archive filename; the `name=` value in
    # metadata.txt is the display name shown in QGIS's Plugin Manager, which now
    # carries the suite prefix and may contain characters (colon) that break
    # archive filenames on Windows.
    archive_name = plugin_dir.name
    version = metadata.get("version", "0.0.0").strip()
    archive = out_dir / f"{archive_name}-{version}.zip"

    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in iter_files(plugin_dir):
            zf.write(path, path.relative_to(plugin_dir).as_posix())

    return archive


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="dist", help="Output directory (default: dist)")
    args = parser.parse_args()

    qgis_dir = Path(__file__).resolve().parent.parent
    repo = qgis_dir.parent
    out_dir = (qgis_dir / args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    for name in PLUGINS:
        plugin_dir = qgis_dir / name
        if not (plugin_dir / "metadata.txt").is_file():
            print(f"skip {name}: metadata.txt not found")
            continue
        archive = build_plugin(plugin_dir, out_dir)
        size_kb = archive.stat().st_size / 1024
        print(f"built {archive.relative_to(repo)} ({size_kb:.0f} KB)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
