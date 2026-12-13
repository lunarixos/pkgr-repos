#!/usr/bin/env python3
"""Build optional portals, editors, and utilities from verified archives."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from build import APPS, DESKTOP_LIBS, GTK_DATA_LIB, RUNTIME, Package, build as build_desktop, sha256, shared_libraries

RECIPE = Path(__file__).resolve().parent
PIPEWIRE_LIB = f"{APPS}/pipewire/lib"
TOOLS = {
    "btop": ("1.4.8-1", "btop", "Terminal resource monitor"),
    "fd": ("10.5.2-1", "fd", "Find files by name"),
    "grim": ("1.5.0-2", "grim", "Wayland screenshots"),
    "jq": ("1.8.2-1", "jq", "Command-line JSON processor"),
    "ripgrep": ("16.0.0-1", "rg", "Search text quickly"),
    "rsync": ("3.5.2-3", "rsync", "Incremental file transfer"),
    "slurp": ("1.5.0-2", "slurp", "Wayland display and region picker"),
}
PACKAGES = {
    "dwl": ("0.9-5", "Dynamic tiling Wayland compositor"),
    "dbus-session": ("1.16.6-1", "D-Bus tools for user sessions and desktop activation"),
    "xdg-desktop-portal": ("1.22.1-2", "Desktop portal D-Bus service"),
    "xdg-desktop-portal-wlr": ("0.8.4-3", "Wayland screen sharing for Mango and dwl"),
    "gtk3-data": ("1-1", "GTK schemas, MIME database and built-in PNG and JPEG loaders"),
    "xdg-desktop-portal-gtk": ("1.15.3-3", "GTK file chooser and desktop portals"),
    "vulkan-swrast": ("26.3.1-3", "Mesa software Vulkan with Lavapipe"),
    "cliamp": ("2.5.0-1", "Cliamp terminal music player"),
    "neovim": ("0.13.0-1", "Neovim terminal editor"),
    "zed": ("1.32.0-2", "Zed code editor"),
    "vesktop": ("1.7.2-3", "Vesktop desktop client for Discord"),
    "swaybg": ("1.2.2-2", "Set a PNG or JPEG wallpaper or solid color on layer-shell Wayland compositors"),
    "waybar": ("0.16.0-3", "Configurable status bar for layer-shell Wayland compositors"),
}
INPUTS = {
    "dwl": ("wlroots0.20",),
    "dbus-session": ("dbus",),
    "xdg-desktop-portal": ("glib2",),
    "gtk3-data": ("gtk3", "gsettings-desktop-schemas", "gsettings-system-schemas", "shared-mime-info", "hicolor-icon-theme"),
    "neovim": ("neovim-license",),
    "cliamp": ("cliamp-license", "pipewire-audio"),
    "vesktop": ("vesktop-license", "vesktop-icon"),
    "swaybg": ("gdk-pixbuf",),
    "waybar": ("fmt", "gtk-layer-shell", "libmpdclient", "spdlog"),
}


def sources(archives, work, names):
    inputs = {}
    for lock in ("work.arch.lock", "work.upstream.lock"):
        for line in (RECIPE / lock).read_text().splitlines():
            digest, name, filename, *_ = line.split()
            if name not in names:
                continue
            file = archives / filename
            if sha256(file) != digest:
                raise ValueError(f"input checksum mismatch: {file}")
            if filename.endswith((".txt", ".svg")) or name == "cliamp":
                inputs[name] = file
            else:
                target = work / name
                target.mkdir()
                subprocess.run(["bsdtar", "-xf", file, "-C", target], check=True)
                inputs[name] = target
    return inputs


def copy_data(pkg, source, *paths):
    for relative in paths:
        file = source / relative
        if file.exists():
            pkg.put(file, relative)


def portal(pkg, source, env=()):
    paths = (GTK_DATA_LIB,) if pkg.name == "xdg-desktop-portal-gtk" else (PIPEWIRE_LIB,)
    for command in sorted((source / "usr/lib").glob("xdg-*")):
        pkg.program(command.name, command, env, extra_library_paths=paths)
        (pkg.stage / "usr/bin" / command.name).rename(pkg.stage / "usr/lib" / command.name)
    copy_data(pkg, source, "usr/share/dbus-1", "usr/share/xdg-desktop-portal",
              "usr/share/locale", "usr/share/man")
    pkg.licenses(pkg.name)


def desktop_entry(pkg, name, category):
    file = pkg.stage / "usr/share/applications" / f"{pkg.name}.desktop"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(
        f"[Desktop Entry]\nType=Application\nName={name}\nExec={pkg.name} %U\n"
        f"Icon={pkg.name}\nTerminal=false\nCategories={category};\n"
    )


def shipped_application(pkg, source, executable, extra_paths, extra_libraries, env=()):
    app = pkg.private
    app.parent.mkdir(parents=True, exist_ok=True)
    source.rename(app)
    app_path = pkg.bundle
    libraries = ":".join((f"{app_path}/lib", app_path,
                          *extra_paths, DESKTOP_LIBS, RUNTIME))
    for directory in (app, app / "lib"):
        for library in directory.glob("*.so*"):
            pkg.loaded.add(library.name)
    for file in app.rglob("*"):
        if file.is_file() and not file.is_symlink():
            with file.open("rb") as stream:
                if stream.read(4) == b"\x7fELF":
                    pkg.programs.append(file)
    wrapper = pkg.stage / "usr/bin" / pkg.name
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    wrapper.write_text(
        "#!/bin/sh\n"
        'export FONTCONFIG_FILE="${FONTCONFIG_FILE:-/etc/fonts/fonts.conf}"\n'
        f'export LD_LIBRARY_PATH="{libraries}"\n'
        + "".join(f"{line}\n" for line in env)
        + f'exec "{app_path}/{executable}" "$@"\n'
    )
    wrapper.chmod(0o755)
    for library in extra_libraries:
        pkg.library(library)
    pkg.dependencies.add("lunarix-base>=0.5.0-13")
    return app


def build_swaybg(pkg, source, pixbuf, work):
    pixbuf_build = work / "pixbuf-build"
    pixbuf_install = work / "pixbuf-install"
    subprocess.run(["meson", "setup", pixbuf_build, pixbuf, "--prefix=/usr", "--libdir=lib",
                    "--buildtype=release", "--strip", "-Dgtk_doc=false", "-Dman=false",
                    "-Dintrospection=disabled", "-Dtests=false", "-Dinstalled_tests=false",
                    "-Dthumbnailer=disabled", "-Dglycin=disabled", "-Dtiff=disabled",
                    "-Dgif=disabled", "-Dgio_sniffing=false", "-Dpng=enabled", "-Djpeg=enabled",
                    "-Dbuiltin_loaders=png,jpeg"], check=True)
    subprocess.run(["meson", "install", "-C", pixbuf_build, "--destdir", pixbuf_install], check=True)
    libdir = pixbuf_install / "usr/lib"
    staged = libdir / "pkgconfig/gdk-pixbuf-2.0.pc"
    staged.write_text(staged.read_text().replace("prefix=/usr\n", f"prefix={pixbuf_install}/usr\n"))
    compiled = work / "swaybg-build"
    installed = work / "swaybg-install"
    subprocess.run(["meson", "setup", compiled, source, "--prefix=/usr",
                    "--buildtype=release", "--strip", "-Dgdk-pixbuf=enabled",
                    f"--pkg-config-path={staged.parent}"], check=True)
    subprocess.run(["meson", "install", "-C", compiled, "--destdir", installed], check=True)
    pkg.program("swaybg", installed / "usr/bin/swaybg")
    pkg.put((libdir / "libgdk_pixbuf-2.0.so.0").resolve(),
            f"{pkg.bundle.lstrip('/')}/lib/libgdk_pixbuf-2.0.so.0")
    pkg.put(pixbuf / "COPYING", "usr/share/licenses/swaybg/gdk-pixbuf/COPYING")
    copy_data(pkg, installed, "usr/share/man")
    pkg.put(source / "LICENSE", "usr/share/licenses/swaybg/LICENSE")


def build(pkg, inputs):
    name = pkg.name
    if name in TOOLS:
        command = TOOLS[name][1]
        source = inputs[name]
        pkg.program(command, source / "usr/bin" / command)
        copy_data(pkg, source, "usr/share/man", f"usr/share/{name}")
        pkg.licenses(name)
    elif name == "waybar":
        source = inputs[name]
        pkg.program(name, source / "usr/bin" / name, (
            'export FONTCONFIG_FILE="${FONTCONFIG_FILE:-/usr/share/lunarix-desktop/fonts.conf}"',
        ))
        copy_data(pkg, source, "etc/xdg/waybar/style.css", "usr/share/man")
        pkg.put(RECIPE / "waybar-config.json", "etc/xdg/waybar/config.jsonc")
        pkg.configs.update(("etc/xdg/waybar/config.jsonc", "etc/xdg/waybar/style.css"))
        pkg.licenses(name)
        pkg.dependencies.add("fonts")
    elif name == "dbus-session":
        source = inputs["dbus"]
        for command in ("dbus-run-session", "dbus-daemon", "dbus-uuidgen", "dbus-update-activation-environment"):
            pkg.program(command, source / "usr/bin" / command)
        pkg.put(source / "usr/share/dbus-1/session.conf", "usr/share/dbus-1/session.conf")
        pkg.licenses("dbus")
    elif name == "xdg-desktop-portal":
        portal(pkg, inputs[name])
        pkg.program("gdbus", inputs["glib2"] / "usr/bin/gdbus")
        pkg.dependencies.update(("dbus-session>=1.16.6-1", "pipewire>=1.6.12-4"))
    elif name == "xdg-desktop-portal-wlr":
        portal(pkg, inputs[name], (
            'export GBM_BACKENDS_PATH="${GBM_BACKENDS_PATH:-/usr/lib/lunarix/desktop/gbm}"',
            'export LIBGL_DRIVERS_PATH="${LIBGL_DRIVERS_PATH:-/usr/lib/lunarix/desktop/dri}"',
        ))
        pkg.dependencies.update(("xdg-desktop-portal", "pipewire>=1.6.12-4", "slurp", "grim", "fuzzel"))
        for desktop in ("mango", "dwl"):
            conf = pkg.stage / f"usr/share/xdg-desktop-portal/{desktop}-portals.conf"
            conf.write_text(
                "[preferred]\ndefault=gtk\norg.freedesktop.impl.portal.ScreenCast=wlr\n"
                "org.freedesktop.impl.portal.Screenshot=wlr\n"
            )
    elif name == "xdg-desktop-portal-gtk":
        portal(pkg, inputs[name], (
            'export FONTCONFIG_FILE="${FONTCONFIG_FILE:-/usr/share/lunarix-desktop/fonts.conf}"',
        ))
        pkg.dependencies.update(("fonts", "gtk3-data>=1-1", "xdg-desktop-portal"))
        default = pkg.stage / "usr/share/xdg-desktop-portal/portals.conf"
        default.parent.mkdir(parents=True, exist_ok=True)
        default.write_text("[preferred]\ndefault=gtk\n")
    elif name == "vulkan-swrast":
        source = inputs[name]
        path = f"{pkg.bundle}/lib/libvulkan_lvp.so"
        pkg.programs.append(pkg.put(source / "usr/lib/libvulkan_lvp.so", path.lstrip("/")))
        pkg.library("libvulkan.so.1")
        for icd in (source / "usr/share/vulkan/icd.d").glob("*.json"):
            destination = pkg.put(icd, f"usr/share/vulkan/icd.d/{icd.name}")
            data = json.loads(destination.read_text())
            data["ICD"]["library_path"] = path
            destination.write_text(json.dumps(data, indent=2) + "\n")
        pkg.licenses(name)
        pkg.dependencies.add("mesa>=26.3.1-3")
    elif name == "cliamp":
        alsa = pkg.private / "alsa.conf"
        alsa.parent.mkdir(parents=True, exist_ok=True)
        alsa.write_text(
            "</usr/share/alsa/alsa.conf>\n"
            "pcm.!default { type pipewire }\nctl.!default { type pipewire }\n"
        )
        pkg.program("cliamp", inputs[name], (
            'if [ -S "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/pipewire-0" ]; then',
            f'    export ALSA_CONFIG_PATH="${{ALSA_CONFIG_PATH:-{pkg.bundle}/alsa.conf}}"',
            f'    export ALSA_PLUGIN_DIR="${{ALSA_PLUGIN_DIR:-{pkg.bundle}/alsa}}"',
            'fi',
            'export SSL_CERT_FILE="${SSL_CERT_FILE:-/usr/share/lunarix/ca-certificates.crt}"',
        ), extra_library_paths=(PIPEWIRE_LIB,))
        (pkg.private / "bin/cliamp").chmod(0o755)
        for library in ("libasound_module_pcm_pipewire.so", "libasound_module_ctl_pipewire.so"):
            source = inputs["pipewire-audio"] / "usr/lib/alsa-lib" / library
            # Arch uses a relative symlink for one entry point.
            destination = pkg.put(source.resolve(), f"{pkg.bundle.lstrip('/')}/alsa/{library}")
            pkg.programs.append(destination)
        pkg.put(inputs["cliamp-license"], "usr/share/licenses/cliamp/LICENSE")
        pkg.licenses("pipewire-audio")
        pkg.dependencies.update(("pipewire>=1.6.12-4", "lunarix-ca-certificates"))
    elif name == "neovim":
        source = inputs[name] / "nvim-linux-x86_64"
        pkg.program("nvim", source / "bin/nvim", ('export VIMRUNTIME="${VIMRUNTIME:-/usr/share/nvim/runtime}"',))
        pkg.put(source / "share", "usr/share")
        pkg.put(inputs["neovim-license"], "usr/share/licenses/neovim/LICENSE.txt")
    elif name == "zed":
        app = shipped_application(
            pkg, inputs[name] / "zed.app", "bin/zed", (f"{APPS}/vulkan-swrast/lib",),
            ("libvulkan.so.1", "libasound.so.2", "libxkbcommon-x11.so.0"),
        )
        pkg.put(app / "share/icons", "usr/share/icons")
        shutil.rmtree(app / "share")
        desktop_entry(pkg, "Zed", "Development;TextEditor")
        pkg.dependencies.update(("fonts>=51.0-3", "vulkan-swrast", "git"))
    elif name == "vesktop":
        shipped_application(
            pkg, inputs[name] / "vesktop-1.7.2", "vesktop", (PIPEWIRE_LIB,),
            ("libgtk-3.so.0", "libpulse.so.0", "libsoftokn3.so", "libnssckbi.so"),
            env=(
                'if [ -n "${WAYLAND_DISPLAY:-} ]; then',
                '    set -- --ozone-platform=wayland "$@"',
                'fi',
            ),
        )
        pkg.put(inputs["vesktop-license"], "usr/share/licenses/vesktop/LICENSE")
        pkg.put(inputs["vesktop-icon"], "usr/share/icons/hicolor/scalable/apps/vesktop.svg")
        desktop_entry(pkg, "Vesktop", "Network;InstantMessaging")
        pkg.dependencies.update(("fonts>=51.0-3", "linux-lunarix>=0.5.0-10"))


def build_gtk_data(pkg, inputs, catalog):
    schemas = "usr/share/glib-2.0/schemas"
    for name in ("gtk3", "gsettings-desktop-schemas", "gsettings-system-schemas"):
        directory = pkg.put(inputs[name] / schemas, schemas)
        pkg.licenses(name)
    subprocess.run(["glib-compile-schemas", "--strict", directory], check=True)
    mime = pkg.put(inputs["shared-mime-info"] / "usr/share/mime/packages", "usr/share/mime/packages")
    subprocess.run(["update-mime-database", mime.parent], check=True)
    pkg.licenses("shared-mime-info")
    icon_index = "usr/share/icons/hicolor/index.theme"
    pkg.put(inputs["hicolor-icon-theme"] / icon_index, icon_index)
    pkg.licenses("hicolor-icon-theme")

    archive = catalog / "swaybg-1.2.2-2.x86_64.pkgr.tar.gz"
    if sha256(archive) != "2c96ee2bd15ad9bc1c33066c7cc7eb256421b5a7aa09812ce39b4bc37d508d23":
        raise ValueError("unexpected swaybg archive for the built-in image loaders")
    with tarfile.open(archive) as source:
        for library in ("libgdk_pixbuf-2.0.so.0", "libjpeg.so.8"):
            target = pkg.private / "lib" / library
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.extractfile(f"usr/lib/lunarix/apps/swaybg/lib/{library}").read())
            pkg.programs.append(target)
        for license in source.getmembers():
            if license.isfile() and license.name.startswith(("usr/share/licenses/swaybg/gdk-pixbuf/",
                                                               "usr/share/licenses/swaybg/libjpeg-turbo/")):
                target = pkg.stage / license.name.replace("/swaybg/", "/gtk3-data/", 1)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.extractfile(license).read())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("pkgr", "catalog", "archives", "output"):
        parser.add_argument(path, type=Path)
    parser.add_argument("packages", nargs="+", choices=(*TOOLS, *PACKAGES))
    parser.add_argument("--dwl-source", type=Path)
    args = parser.parse_args()
    if "dwl" in args.packages and args.dwl_source is None:
        parser.error("building dwl requires --dwl-source")
    args.output.mkdir(parents=True, exist_ok=True)
    shared = shared_libraries(args.catalog)
    names = set(args.packages)
    for name in args.packages:
        names.update(INPUTS.get(name, (name,)))
    with tempfile.TemporaryDirectory(prefix="lunarix-work-build-") as temporary:
        work = Path(temporary)
        inputs = sources(args.archives, work, names)
        for name in args.packages:
            folder = work / f"pkg-{name}"
            folder.mkdir()
            version, description = PACKAGES[name] if name in PACKAGES else (TOOLS[name][0], TOOLS[name][2])
            providers = shared
            if name in ("xdg-desktop-portal", "xdg-desktop-portal-wlr", "cliamp"):
                providers = {**shared, "libpipewire-0.3.so.0": "pipewire>=1.6.12-4"}
            if name == "xdg-desktop-portal-gtk":
                providers = {**shared, "libgdk_pixbuf-2.0.so.0": "gtk3-data>=1-1"}
            pkg = Package(name, version, description, folder / "root", providers, inputs)
            if name == "dwl":
                build_desktop(name, pkg, inputs, args.dwl_source, work, args.catalog)
            elif name == "gtk3-data":
                build_gtk_data(pkg, inputs, args.catalog)
            elif name == "swaybg":
                build_swaybg(pkg, inputs[name] / "swaybg-1.2.2",
                             inputs["gdk-pixbuf"] / "gdk-pixbuf-2.44.8", work)
            else:
                build(pkg, inputs)
            pkg.pack(args.pkgr.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
