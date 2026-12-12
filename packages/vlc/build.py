#!/usr/bin/env python3
"""Package VLC with common media formats and its Qt Wayland interface."""

import argparse
import re
from pathlib import Path
import subprocess
import sys
import tempfile

RECIPE = Path(__file__).resolve().parent
sys.path.insert(0, str(RECIPE.parent / "desktop-apps"))
from build import Package, sha256, shared_libraries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pkgr", "catalog", "archives", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    for package in (RECIPE / "qt.version").read_text().splitlines():
        name, _ = package.split()
        if subprocess.check_output(["pacman", "-Q", name], text=True).strip() != package:
            raise ValueError(f"VLC packaging needs {package}")
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lunarix-vlc-") as temporary:
        work = Path(temporary)
        imports = {}
        for row in (RECIPE / "arch.lock").read_text().splitlines():
            checksum, name, filename = row.split()
            archive = args.archives / filename
            if sha256(archive) != checksum:
                raise ValueError(f"input checksum mismatch: {archive}")
            destination = work / name
            destination.mkdir()
            subprocess.run(["bsdtar", "-xf", archive, "-C", destination], check=True)
            imports[name] = destination
        package = Package("vlc", "3.0.24-6", "VLC media player", work / "stage" / "root",
                          shared_libraries(args.catalog), imports)
        private = package.bundle.lstrip("/")
        env = (
            f'export VLC_PLUGIN_PATH="{package.bundle}/plugins"',
            f'export VLC_DATA_PATH="{package.bundle}/share"',
            f'export QT_PLUGIN_PATH="{package.bundle}/qt"',
            'export FONTCONFIG_FILE="${FONTCONFIG_FILE:-/usr/share/lunarix-desktop/fonts.conf}"',
            'if [ -n "${WAYLAND_DISPLAY:-}" ]; then export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-wayland}"; fi',
        )
        package.program("vlc", imports["vlc-cli"] / "usr/bin/vlc", env)
        for command in ("cvlc", "qvlc"):
            helper = package.stage / "usr/bin" / command
            interface = "dummy" if command == "cvlc" else "qt"
            helper.write_text(f'#!/bin/sh\nexec vlc -I {interface} "$@"\n')
            helper.chmod(0o755)
        for folder in imports.values():
            plugins = folder / "usr/lib/vlc/plugins"
            for library in plugins.rglob("*.so"):
                path = f"{private}/plugins/{library.relative_to(plugins)}"
                package.programs.append(package.put(library, path))
            for library in plugins.parent.glob("lib*.so.*"):
                if re.search(r"\.so\.\d+$", library.name):
                    path = f"{private}/lib/{library.name}"
                    package.programs.append(package.put(library.resolve(), path))
        qt = Path("/usr/lib/qt6/plugins")
        for folder in ("platforms", "wayland-graphics-integration-client", "wayland-shell-integration",
                       "imageformats", "iconengines"):
            for library in sorted((qt / folder).glob("*.so")):
                if folder == "platforms" and library.name not in ("libqwayland.so", "libqxcb.so", "libqoffscreen.so"):
                    continue
                if folder == "imageformats" and library.name not in ("libqsvg.so", "libqjpeg.so"):
                    continue
                package.programs.append(package.put(library, f"{private}/qt/{folder}/{library.name}"))
        for name in ("libQt6WaylandClient.so.6", "libQt6DBus.so.6", "libvulkan.so.1"):
            package.library(name)
        data = imports["vlc"] / "usr/share"
        package.put(data / "vlc", f"{private}/share")
        for folder in ("applications", "icons", "metainfo", "locale"):
            path = data / folder
            if path.is_dir():
                package.put(path, f"usr/share/{folder}")
        for name in imports:
            package.licenses(name)
        package.dependencies.update(("fonts", "mesa>=26.3.1-3"))
        package.pack(args.pkgr.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
