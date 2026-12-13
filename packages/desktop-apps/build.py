#!/usr/bin/env python3
"""Build optional x86-64 Lunarix application archives on an Arch build host."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile


RUNTIME = "/usr/lib/lunarix/runtime"
DESKTOP_LIBS = "/usr/lib/lunarix/desktop/lib"
APPS = "/usr/lib/lunarix/apps"
GTK_DATA_LIB = f"{APPS}/gtk3-data/lib"
GLIBC = "2.44+r78+gfcfb867c58ab-1"
DWL_SOURCE = "635c1c352c32f2e69d7acf95053ed6178e8614b51485f221bae78255b0bf3e3d"
FIREFOX_ARCHIVE = "firefox-162.0.tar.xz"
FIREFOX_SHA256 = "3cd015b2a42a2ae679680bfc711c3fcc1e18efc76c0c1a91e3a020b5a1747c03"
APP_NAMES = ("fuzzel", "nano", "wl-clipboard", "dwl", "pipewire", "firefox")
SHARED_FOR = {
    "nano": {"glibc"},
    "pipewire": {"glibc", "desktop-libs", "udev"},
}


def capture(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def need(path):
    output = capture("readelf", "-d", path)
    return re.findall(r"\(NEEDED\).*?\[(.*?)\]", output)


def install(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, destination, dirs_exist_ok=True, symlinks=True)
    else:
        shutil.copy2(source, destination)


def sources(archives, work):
    packages = {}
    for line in Path(__file__).with_name("arch.lock").read_text().splitlines():
        checksum, name, filename = line.split()
        archive = archives / filename
        if sha256(archive) != checksum:
            raise ValueError(f"Arch input checksum mismatch: {archive}")
        package = work / name
        package.mkdir()
        subprocess.run(["bsdtar", "-xf", archive, "-C", package], check=True)
        packages[name] = package
    return packages


def shared_libraries(catalog):
    providers = {}
    for row in (catalog / "index.tsv").read_text().splitlines()[1:]:
        package, version, _, _, filename, _ = row.split("\t", 5)
        if package not in ("glibc", "desktop-libs", "wayland", "libxkbcommon",
                           "libinput", "wlroots", "mesa", "udev", "seatd"):
            continue
        if package == "glibc" and version != GLIBC and not version.startswith(GLIBC + "."):
            raise ValueError(f"expected glibc {GLIBC}, got {version}")
        with tarfile.open(catalog / filename) as archive:
            for item in archive:
                path = Path("/" + item.name)
                if (path.parent == Path(RUNTIME) or path.parent == Path(DESKTOP_LIBS)) and ".so" in path.name:
                    if path.name in providers:
                        raise ValueError(f"ambiguous shared library: {path.name}")
                    providers[path.name] = f"{package}>={version}"
    return providers


class Package:
    def __init__(self, name, version, description, stage, providers, imports):
        self.name = name
        self.version = version
        self.description = description
        self.stage = stage
        self.bundle = "/usr/lib/firefox" if name == "firefox" else f"{APPS}/{name}"
        self.private = stage / self.bundle.lstrip("/")
        allowed = SHARED_FOR.get(name)
        self.providers = {library: package for library, package in providers.items()
                          if allowed is None or package.split(">=", 1)[0] in allowed}
        self.imports = imports
        self.dependencies = {providers.get("libc.so.6", f"glibc>={GLIBC}")}
        self.configs = set()
        self.programs = []
        self.loaded = set()

    def put(self, src, relative):
        install(src, self.stage / relative)
        return self.stage / relative

    def program(self, name, source, env=(), target=None, argv0=None, extra_library_paths=()):
        executable = target or f"{self.bundle}/bin/{name}"
        if source is not None:
            self.programs.append(self.put(source, executable.lstrip("/")))
        wrapper = self.stage / "usr/bin" / name
        wrapper.parent.mkdir(parents=True, exist_ok=True)
        library_path = ":".join((f"{self.bundle}/lib", *extra_library_paths, DESKTOP_LIBS, RUNTIME))
        command = (f'{RUNTIME}/ld-linux-x86-64.so.2 --argv0 "{argv0 or executable}" '
                   f'--library-path "{library_path}" "{executable}" "$@"')
        script = "#!/bin/sh\n" + "".join(f"{line}\n" for line in env)
        if self.name == "dwl":
            script += (
                'case "${1:-}" in\n'
                '    -h|-v|--help|--version) ;;\n'
                '    *)\n'
                '        if [ -x /usr/libexec/pipewire-session ]; then\n'
                f'            exec /usr/libexec/pipewire-session {command}\n'
                '        fi\n'
                '        ;;\n'
                'esac\n'
            )
        wrapper.write_text(script + f'exec {command}\n')
        wrapper.chmod(0o755)

    def library(self, soname):
        if soname in self.loaded:
            return
        self.loaded.add(soname)
        if self.name == "firefox" and (self.private / soname).is_file():
            return
        local = self.private / "lib" / soname
        if local.is_file():
            for dep in need(local):
                self.library(dep)
            return
        if soname in self.providers:
            self.dependencies.add(self.providers[soname])
            return
        candidates = [directory / "usr/lib" / soname for directory in self.imports.values()]
        candidates += [Path("/usr/lib") / soname, Path("/usr/lib/pulseaudio") / soname]
        source = next((path for path in candidates if path.is_file()), None)
        if source is None:
            raise FileNotFoundError(f"{self.name} needs {soname}")
        install(source.resolve(), local)
        if source.is_relative_to("/usr/lib"):
            owner = capture("pacman", "-Qqo", source.resolve()).strip()
            license_dir = Path("/usr/share/licenses") / owner
            if license_dir.is_dir():
                self.put(license_dir, f"usr/share/licenses/{self.name}/{owner}")
        else:
            for package, directory in self.imports.items():
                if source.is_relative_to(directory):
                    self.licenses(package)
                    break
        for dep in need(local):
            self.library(dep)

    def licenses(self, package):
        licenses = self.imports[package] / "usr/share/licenses" / package
        if licenses.is_dir():
            self.put(licenses, f"usr/share/licenses/{self.name}/{package}")

    def pack(self, pkgr, output):
        for binary in self.programs:
            for library in need(binary):
                self.library(library)
        manifest = self.stage.parent / "package.info"
        fields = [f"name={self.name}", f"version={self.version}", "arch=x86_64",
                  f"description={self.description}"]
        fields.extend("depend=" + dep for dep in sorted(self.dependencies))
        fields.extend("config=" + path for path in sorted(self.configs))
        manifest.write_text("\n".join(fields) + "\n")
        subprocess.run([pkgr, "pack", manifest, self.stage], cwd=output, check=True)


def build_dwl(archive, packages, work, catalog):
    if sha256(archive) != DWL_SOURCE:
        raise ValueError(f"dwl source checksum mismatch: {archive}")
    subprocess.run(["tar", "-xzf", archive, "-C", work], check=True)
    tree = work / "dwl"
    wlroots = packages["wlroots0.20"] / "usr"
    link_libraries = work / "dwl-link"
    link_libraries.mkdir()
    with tarfile.open(catalog / "wlroots-0.20.2-1.x86_64.pkgr.tar.gz") as release:
        with release.extractfile("usr/lib/lunarix/desktop/lib/libliftoff.so.0") as stream:
            with (link_libraries / "libliftoff.so.0").open("wb") as library:
                shutil.copyfileobj(stream, library)
    compositor = tree / "dwl.c"
    source = compositor.read_text()
    anchor = "\t/* Now that the socket exists and the backend is started, run the startup command */"
    if source.count(anchor) != 1:
        raise ValueError("expected the dwl startup location for D-Bus activation")
    activation = """	if (getenv("DBUS_SESSION_BUS_ADDRESS") &&
            access("/usr/bin/dbus-update-activation-environment", X_OK) == 0 &&
            fork() == 0) {
        execl("/usr/bin/dbus-update-activation-environment", "dbus-update-activation-environment",
            "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", (char *)NULL);
        _exit(EXIT_FAILURE);
    }

"""
    compositor.write_text(source.replace(anchor, activation + anchor))
    config = (tree / "config.def.h").read_text()
    config = re.sub(r'(menucmd\[\]\s*=\s*\{\s*)"[^"]+"', r'\1"fuzzel"', config)
    (tree / "config.h").write_text(config)
    includes = capture("pkg-config", "--cflags", "pixman-1", "libdrm").strip()
    subprocess.run(["make", "VERSION=0.9", "CFLAGS=-O2 -pipe",
                    f"WLR_INCS=-I{wlroots}/include/wlroots-0.20 {includes}",
                    f"WLR_LIBS=-L{wlroots}/lib -Wl,-rpath-link,{link_libraries} -lwlroots-0.20"],
                   cwd=tree, check=True)
    subprocess.run(["strip", "--strip-unneeded", tree / "dwl"], check=True)
    return tree


def build(name, pkg, packages, dwl_source, work, catalog):
    font_env = ['export FONTCONFIG_FILE=${FONTCONFIG_FILE:-/usr/share/lunarix-desktop/fonts.conf}']
    if name in ("nano", "fuzzel", "wl-clipboard"):
        primary = packages[name] / "usr/bin"
        commands = ("wl-copy", "wl-paste") if name == "wl-clipboard" else (name,)
        for command in commands:
            env = font_env if name == "fuzzel" else []
            if name == "nano":
                env = [f'export TERMINFO_DIRS=${{TERMINFO_DIRS:-{pkg.bundle}/terminfo:/usr/share/terminfo}}']
            pkg.program(command, primary / command, env)
            manual = packages[name] / f"usr/share/man/man1/{command}.1.gz"
            if manual.is_file():
                pkg.put(manual, f"usr/share/man/man1/{command}.1.gz")
        if name == "nano":
            for terminal in ("linux", "vt100", "xterm", "xterm-256color"):
                pkg.put(Path("/usr/share/terminfo") / terminal[0] / terminal,
                        f"{pkg.bundle.lstrip('/')}/terminfo/{terminal[0]}/{terminal}")
            pkg.put(packages[name] / "usr/share/nano", "usr/share/nano")
        if name == "fuzzel":
            pkg.dependencies.add("fonts")
        pkg.licenses(name)
        return

    if name == "dwl":
        tree = build_dwl(dwl_source, packages, work, catalog)
        pkg.program("dwl", tree / "dwl", [
            'export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}',
            'export XDG_CURRENT_DESKTOP=dwl XDG_SESSION_TYPE=wayland',
            'export LIBSEAT_BACKEND=${LIBSEAT_BACKEND:-seatd}',
            'export LIBGL_DRIVERS_PATH=${LIBGL_DRIVERS_PATH:-/usr/lib/lunarix/desktop/dri}',
            'export GBM_BACKENDS_PATH=${GBM_BACKENDS_PATH:-/usr/lib/lunarix/desktop/gbm}',
            'egl_vendors=/usr/lib/lunarix/desktop/50_mesa.json',
            'nvidia_vendor=/usr/share/glvnd/egl_vendor.d/10_nvidia.json',
            'if [ -d /sys/module/nvidia_drm ] && [ -r "$nvidia_vendor" ]; then',
            '    egl_vendors="$nvidia_vendor:$egl_vendors"',
            'fi',
            'export __EGL_VENDOR_LIBRARY_FILENAMES="${__EGL_VENDOR_LIBRARY_FILENAMES:-$egl_vendors}"',
            'export XKB_CONFIG_ROOT=${XKB_CONFIG_ROOT:-/usr/share/xkeyboard-config-2}',
        ])
        pkg.dependencies.update(("seatd", "udev", "mesa", "lunarix-base>=0.5.0-12", "pkgr>=0.6.5"))
        pkg.put(tree / "LICENSE", "usr/share/licenses/dwl/LICENSE")
        pkg.put(tree / "dwl.1", "usr/share/man/man1/dwl.1")
        return

    if name == "dbus-session":
        bus = packages["dbus"] / "usr"
        for command in ("dbus-run-session", "dbus-daemon", "dbus-uuidgen"):
            pkg.program(command, bus / "bin" / command)
        pkg.put(bus / "share/dbus-1/session.conf", "usr/share/dbus-1/session.conf")
        pkg.licenses("dbus")
        return

    if name == "pipewire":
        pkg.dependencies.update(("dbus-session>=1.16.6-1", "lunarix-base>=0.5.0-13"))
        recipe = Path(__file__).parent
        session = pkg.put(recipe / "pipewire-session", "usr/libexec/pipewire-session")
        session.chmod(0o755)
        pkg.put(recipe / "81-audio-drivers.rules", "usr/lib/udev/rules.d/81-audio-drivers.rules")
        env = [f'export LD_LIBRARY_PATH="{pkg.bundle}/lib:{DESKTOP_LIBS}:{RUNTIME}"']
        for component in ("pipewire", "pipewire-audio", "pipewire-pulse", "wireplumber"):
            directory = packages[component] / "usr/bin"
            for binary in directory.iterdir():
                if binary.is_symlink():
                    continue
                pkg.program(binary.name, binary, env)
            share = packages[component] / "usr/share" / ("wireplumber" if component == "wireplumber" else "pipewire")
            if share.is_dir():
                pkg.put(share, f"usr/share/{share.name}")
        for alias, binary in (("pipewire-pulse", "pipewire"), ("pw-play", "pw-cat"), ("pw-record", "pw-cat")):
            pkg.program(alias, None, env, target=f"{pkg.bundle}/bin/{binary}", argv0=f"/usr/bin/{alias}")
        for component in ("libpipewire", "pipewire-audio", "pipewire-pulse", "libwireplumber", "wireplumber"):
            usr_lib = packages[component] / "usr/lib"
            for pattern in ("libpipewire-0.3.so*", "libwireplumber-0.5.so*"):
                for library in usr_lib.glob(pattern):
                    install(library.resolve(), pkg.private / "lib" / library.name)
            for folder in ("pipewire-0.3", "wireplumber-0.5", "spa-0.2"):
                for module in (usr_lib / folder).rglob("*.so"):
                    relative = module.relative_to(usr_lib)
                    if "bluez5" in relative.parts or "jack" in relative.parts:
                        continue
                    pkg.programs.append(pkg.put(module, str(Path("usr/lib") / relative)))
            pkg.licenses(component)
        for directory in ("alsa", "alsa-card-profile"):
            pkg.put(Path("/usr/share") / directory, f"usr/share/{directory}")
        # The minimal udev package leaves sound rules to the optional audio package.
        for name, checksum in (
            ("60-persistent-alsa.rules", "09b1687035afc5c5a5f839d637b72ed9ae901000915b8b5e93586ecfc35e0d00"),
            ("78-sound-card.rules", "ec291608292fe2de555e8a1e5ce574acf315fe65268c469872614073d5e36cae"),
        ):
            relative = f"usr/lib/udev/rules.d/{name}"
            source = Path("/") / relative
            if sha256(source) != checksum:
                raise ValueError(f"Arch systemd 262.2-1 sound rule checksum mismatch: {source}")
            pkg.put(source, relative)
        rule = pkg.stage / "usr/lib/udev/rules.d/91-lunarix-audio.rules"
        rule.parent.mkdir(parents=True, exist_ok=True)
        rule.write_text('SUBSYSTEM=="sound", GROUP="audio", MODE="0660"\n')
        return

    if name == "firefox":
        browser = pkg.private
        browser.parent.mkdir(parents=True, exist_ok=True)
        (packages[name] / "firefox").rename(browser)
        libs = f"{GTK_DATA_LIB}:{pkg.bundle}/lib:{pkg.bundle}:{DESKTOP_LIBS}:{RUNTIME}"
        for binary in browser.rglob("*"):
            if not binary.is_symlink() and binary.is_file():
                with binary.open("rb") as stream:
                    if stream.read(4) == b"\x7fELF":
                        pkg.programs.append(binary)
        wrapper = pkg.stage / "usr/bin/firefox"
        wrapper.parent.mkdir(parents=True, exist_ok=True)
        wrapper.write_text(
            "#!/bin/sh\n" + "\n".join(font_env) + "\n"
            f'export LD_LIBRARY_PATH="{libs}"\n'
            f'exec "{pkg.bundle}/firefox" "$@"\n'
        )
        wrapper.chmod(0o755)
        pkg.dependencies.update(("fonts", "gtk3-data", "lunarix-base>=0.5.0-13", "pkgr>=0.6.6"))
        desktop = pkg.stage / "usr/share/applications/firefox.desktop"
        desktop.parent.mkdir(parents=True, exist_ok=True)
        desktop.write_text(
            "[Desktop Entry]\nType=Application\nName=Firefox\nGenericName=Web Browser\n"
            "Exec=firefox %u\nIcon=firefox\nTerminal=false\nCategories=Network;WebBrowser;\n"
            "MimeType=text/html;application/xhtml+xml;x-scheme-handler/http;x-scheme-handler/https;\n"
        )
        for size in (16, 32, 48, 64, 128):
            image = browser / f"browser/chrome/icons/default/default{size}.png"
            pkg.put(image, f"usr/share/icons/hicolor/{size}x{size}/apps/firefox.png")
        for plugin in ("libgtk-3.so.0", "libdbus-1.so.3", "libasound.so.2", "libpulse.so.0"):
            pkg.library(plugin)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pkgr", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("archives", type=Path)
    parser.add_argument("dwl_source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("apps", nargs="*", metavar="APP")
    args = parser.parse_args()
    if set(args.apps) - set(APP_NAMES):
        parser.error("unknown application")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if capture("pacman", "-Q", "glibc").strip() != f"glibc {GLIBC}":
        raise ValueError(f"build host must use glibc {GLIBC}")
    providers = shared_libraries(args.catalog)
    specs = {
        "fuzzel": ("1.15.0-3", "Wayland application launcher"),
        "nano": ("9.3-1", "GNU Nano terminal editor"),
        "wl-clipboard": ("2.3.0-1", "Wayland clipboard tools"),
        "dwl": ("0.9-5", "Dynamic tiling Wayland compositor"),
        "pipewire": ("1.6.12-4", "PipeWire audio and video services with WirePlumber"),
        "dbus-session": ("1.16.4-1", "D-Bus tools for on-demand user sessions"),
        "firefox": ("162.0-3", "Firefox web browser"),
    }
    with tempfile.TemporaryDirectory(prefix="lunarix-app-build-") as scratch:
        work = Path(scratch)
        packages = sources(args.archives.resolve(), work)
        selected = tuple(args.apps) or APP_NAMES
        if "firefox" in selected:
            archive = args.archives.resolve() / FIREFOX_ARCHIVE
            if sha256(archive) != FIREFOX_SHA256:
                raise ValueError(f"Mozilla input checksum mismatch: {archive}")
            browser = work / "mozilla"
            browser.mkdir()
            subprocess.run(["bsdtar", "-xf", archive, "-C", browser], check=True)
            packages["firefox"] = browser
        for name in selected:
            folder = work / ("pkg-" + name)
            folder.mkdir()
            shared = providers
            if name == "firefox":
                shared = {**providers, "libgdk_pixbuf-2.0.so.0": "gtk3-data>=1-1"}
            pkg = Package(name, *specs[name], folder / "root", shared, packages)
            build(name, pkg, packages, args.dwl_source.resolve(), work, args.catalog.resolve())
            pkg.pack(args.pkgr.resolve(), output)


if __name__ == "__main__":
    main()
