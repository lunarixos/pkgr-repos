#!/usr/bin/env python3
"""Package VLC with common media formats and its Qt Wayland interface."""

import argparse
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

RECIPE = Path(__file__).resolve().parent
sys.path.insert(0, str(RECIPE.parent / "desktop-apps"))
from build import Package, sha256, shared_libraries


SOURCE = "vlc-3.0.24.tar.xz"
SOURCE_SHA256 = "e7cab503d1d7d5849b89d2cf0e1ee60d0ef6d012407791b644b9cfc0cc225fdf"


def build_qt(archives, work, jobs):
    archive = archives / SOURCE
    if sha256(archive) != SOURCE_SHA256:
        raise ValueError(f"input checksum mismatch: {archive}")
    source = work / "source"
    build = work / "qt-build"
    source.mkdir()
    build.mkdir()
    subprocess.run(["bsdtar", "-xf", archive, "--strip-components", "1", "-C", source], check=True)
    subprocess.run([
        source / "configure", "--prefix=/usr", "--without-x", "--disable-xcb", "--enable-wayland",
        "--enable-qt", "--disable-skins2", "--disable-nls", "--disable-live555", "--disable-lua",
        "--disable-libplacebo", "--disable-avcodec", "--disable-avformat", "--disable-swscale",
        "--disable-postproc", "--disable-libva", "--disable-vdpau", "--disable-chromaprint",
        "--disable-opencv", "--disable-update-check",
    ], cwd=build, env={**os.environ, "PKG_CONFIG": str(RECIPE / "pkg-config-qt6")}, check=True)
    subprocess.run(["make", "-C", build / "compat", f"-j{jobs}", "libcompat.la"], check=True)
    subprocess.run(["make", "-C", build / "src", "../include/vlc_about.h"], check=True)
    modules = build / "modules"
    subprocess.run(["make", "-C", modules, "-f", "Makefile", "-f", RECIPE / "qt-inputs.mk",
                    f"-j{jobs}", "qt-inputs"], check=True)
    subprocess.run(["make", "-C", modules, f"-j{jobs}", "LTLIBVLCCORE=-lvlccore",
                    "libqt_plugin.la"], check=True)
    plugin = modules / ".libs/libqt_plugin.so"
    libraries = subprocess.check_output(["readelf", "-d", plugin], text=True)
    if "libQt6Core.so.6" not in libraries or "libQt5Core" in libraries:
        raise ValueError("the Wayland interface must use Qt 6")
    subprocess.run(["strip", "--strip-unneeded", plugin], check=True)
    return plugin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pkgr", "catalog", "archives", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--qt-plugin", type=Path, help="use an already built Wayland Qt plugin")
    args = parser.parse_args()
    for package in (RECIPE / "qt.version").read_text().splitlines():
        name, _ = package.split()
        if subprocess.check_output(["pacman", "-Q", name], text=True).strip() != package:
            raise ValueError(f"VLC packaging needs {package}")
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lunarix-vlc-") as temporary:
        work = Path(temporary)
        qt_plugin = args.qt_plugin or build_qt(args.archives.resolve(), work, args.jobs)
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
        package = Package("vlc", "3.0.24-8", "VLC media player", work / "stage" / "root",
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
                source = qt_plugin if library.name == "libqt_plugin.so" else library
                package.programs.append(package.put(source, path))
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
