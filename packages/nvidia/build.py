#!/usr/bin/env python3
"""Package NVIDIA's userspace and build its matching open modules for Lunarix."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

RECIPE = Path(__file__).resolve().parent
sys.path.insert(0, str(RECIPE.parent / "desktop-apps"))
from build import DESKTOP_LIBS, Package, sha256, shared_libraries

VERSION = "620.85.02"
KERNEL = "7.3.5-lx9"
KERNEL_PACKAGE = "0.5.0-10"
SOURCE_URL = "https://codeload.github.com/NVIDIA/open-gpu-kernel-modules/tar.gz/refs/tags/620.85.02"
SOURCE_SHA256 = "afdbd06c129d83834caee49d9764ac8fe0afb2dd07e6030db776ef18befaad58"
MODULES = ("nvidia", "nvidia-modeset", "nvidia-uvm", "nvidia-drm")


def verified(archive, digest):
    if sha256(archive) != digest:
        raise ValueError(f"input checksum mismatch: {archive}")
    return archive


def extract_inputs(archives, work):
    inputs = {}
    for index, line in enumerate((RECIPE / "arch.lock").read_text().splitlines()):
        digest, filename = line.split()
        folder = work / f"input-{index}"
        folder.mkdir()
        subprocess.run(["bsdtar", "-xf", verified(archives / filename, digest), "-C", folder], check=True)
        inputs[filename.split("-x86_64", 1)[0]] = folder
    return inputs


def put_binary(pkg, source, relative):
    dest = pkg.stage / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink():
        dest.symlink_to(os.readlink(source))
    else:
        shutil.copy2(source, dest)
        pkg.programs.append(dest)
    pkg.loaded.add(dest.name)


def graphics_json(pkg, file, relative, key):
    dest = pkg.put(file, relative)
    config = json.loads(dest.read_text())
    value = config[key]
    value["library_path"] = f"{DESKTOP_LIBS}/{Path(value['library_path']).name}"
    dest.write_text(json.dumps(config, indent=2) + "\n")


def userspace(pkg, inputs):
    driver = inputs[f"nvidia-utils-{VERSION}-1"]
    for command in ("nvidia-smi", "nvidia-modprobe"):
        pkg.program(command, driver / "usr/bin" / command, extra_library_paths=(DESKTOP_LIBS,))
        (pkg.private / "bin" / command).chmod(0o755)
        pkg.put(driver / "usr/share/man/man1" / f"{command}.1.gz", f"usr/share/man/man1/{command}.1.gz")
    for imported in inputs.values():
        for library in sorted((imported / "usr/lib").glob("*.so*")):
            if library.name.startswith("libnvidia-pkcs11.so"):
                continue
            put_binary(pkg, library, f"{DESKTOP_LIBS.lstrip('/')}/{library.name}")
        directory = imported / "usr/share/egl/egl_external_platform.d"
        for file in sorted(directory.glob("*.json")):
            graphics_json(pkg, file, f"usr/share/egl/egl_external_platform.d/{file.name}", "ICD")

    gbm = pkg.stage / "usr/lib/lunarix/desktop/gbm/nvidia-drm_gbm.so"
    gbm.parent.mkdir(parents=True, exist_ok=True)
    gbm.symlink_to("../lib/libnvidia-allocator.so.1")
    vendors = "usr/share/glvnd/egl_vendor.d"
    graphics_json(pkg, driver / vendors / "10_nvidia.json", f"{vendors}/10_nvidia.json", "ICD")
    (pkg.stage / vendors / "50_mesa.json").symlink_to("/usr/lib/lunarix/desktop/50_mesa.json")
    icds = "usr/share/vulkan/icd.d"
    graphics_json(pkg, driver / icds / "nvidia_icd.json", f"{icds}/nvidia_icd.json", "ICD")
    pkg.put(driver / "usr/lib/firmware/nvidia" / VERSION, f"lib/firmware/nvidia/{VERSION}")
    pkg.put(driver / "usr/share/licenses/nvidia-utils/LICENSE", "usr/share/licenses/nvidia-utils/LICENSE")
    for imported in inputs.values():
        license_dir = imported / "usr/share/licenses"
        if imported != driver and license_dir.is_dir():
            pkg.put(license_dir, "usr/share/licenses")
    pkg.dependencies.add("mesa>=26.3.1-3")


def kernel_modules(pkg, source, built):
    relative = "usr/lib/lunarix/nvidia"
    for name in MODULES:
        module = built / f"{name}.ko"
        info = subprocess.check_output(["modinfo", "-F", "vermagic", module], text=True)
        if info.split()[0] != KERNEL:
            raise ValueError(f"{module} has the wrong kernel ABI: {info}")
        if subprocess.check_output(["modinfo", "-F", "version", module], text=True).strip() != VERSION:
            raise ValueError(f"{module} has the wrong NVIDIA driver version")
        pkg.put(module, f"{relative}/{KERNEL}/{name}.ko")
    readme = (source / "README.md").read_text().split("## Compatible GPUs", 1)[1]
    ids = {match.lower() for match in re.findall(r"^\|?\s*[^|\n]+\|\s*([0-9A-Fa-f]{4})\s*(?:\||$)", readme, re.M)}
    if "2489" not in ids:
        raise ValueError("missing the expected RTX 3060 Ti PCI ID")
    (pkg.stage / relative / "supported-pci-ids").write_text("\n".join(sorted(ids)) + "\n")
    pkg.put(source / "COPYING", "usr/share/licenses/nvidia/COPYING")
    pkg.put(RECIPE / "load", "usr/libexec/nvidia-load").chmod(0o755)
    pkg.dependencies.update((f"linux-lunarix={KERNEL_PACKAGE}", f"nvidia-utils={VERSION}-1",
                             "lunarix-base>=0.5.0-14"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=f"Module source: {SOURCE_URL}")
    for name in ("pkgr", "catalog", "archives", "kernel_source", "kernel_build", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--modules-from", type=Path, help="use already compiled, matching modules")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    providers = shared_libraries(args.catalog)
    with tempfile.TemporaryDirectory(prefix="lunarix-nvidia-") as temporary:
        work = Path(temporary)
        source_archive = verified(args.archives / f"nvidia-open-{VERSION}.tar.gz", SOURCE_SHA256)
        subprocess.run(["bsdtar", "-xf", source_archive, "-C", work], check=True)
        source = work / f"open-gpu-kernel-modules-{VERSION}"
        modules = args.modules_from
        if modules is None:
            subprocess.run(["make", "-C", source, f"-j{args.jobs}", "modules",
                            f"SYSSRC={args.kernel_source.resolve()}", f"SYSOUT={args.kernel_build.resolve()}"],
                           check=True)
            modules = source / "kernel-open"
        inputs = extract_inputs(args.archives, work)
        for name, revision, description, builder in (
            ("nvidia-utils", 1, "NVIDIA proprietary graphics userspace and nvidia-smi", lambda pkg: userspace(pkg, inputs)),
            ("nvidia", 2, "NVIDIA driver modules for the Lunarix kernel", lambda pkg: kernel_modules(pkg, source, modules)),
        ):
            package = Package(name, f"{VERSION}-{revision}", description, work / name / "root", providers, inputs)
            builder(package)
            package.pack(args.pkgr.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
