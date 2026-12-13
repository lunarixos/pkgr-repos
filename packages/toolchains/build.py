#!/usr/bin/env python3
"""Package the optional Python, Meson, Clang and Rust toolchains."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'desktop-apps'))
from build import APPS, Package, RUNTIME, sha256, shared_libraries

VERSIONS = {
    'python': ('3.14.10-1', 'Python interpreter, standard library and virtual environments'),
    'meson': ('1.12.1-1', 'Meson build system'),
    'llvm-libs': ('23.1.7-1', 'Shared LLVM runtime and LLD linker for Clang and Rust'),
    'clang': ('23.1.7-1', 'Clang C and C++ compilers'),
    'rust': ('1.100.1-1', 'Rust compiler, standard library and Cargo'),
}
INPUTS = {'llvm-libs': {'lld'}, 'clang': {'clang-libs'}}
SDK = '/usr/lib/lunarix/base-devel'
LLVM = f'{APPS}/llvm-libs/lib'
PYTHON = '3.14'


def verified_inputs(archives, work, names):
    sources = {}
    for row in Path(__file__).with_name('arch.lock').read_text().splitlines():
        digest, name, filename = row.split()
        if name not in names:
            continue
        archive = archives / filename
        if sha256(archive) != digest:
            raise ValueError(f'checksum mismatch: {archive}')
        source = work / name
        source.mkdir()
        subprocess.run(['bsdtar', '-xf', archive, '-C', source], check=True)
        sources[name] = source
    return sources


def symlink(pkg, path, destination):
    link = pkg.stage / path
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(destination)


def wrapper(pkg, name, lines):
    script = pkg.stage / 'usr/bin' / name
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text('#!/bin/sh\n' + '\n'.join(lines) + '\n')
    script.chmod(0o755)


def elf(pkg, source, relative, *library_paths, executable=True):
    target = pkg.put(source, relative)
    rpath = ':'.join((f'{pkg.bundle}/lib', *library_paths, RUNTIME))
    args = ['patchelf', '--force-rpath', '--set-rpath', rpath]
    if executable:
        args += ['--set-interpreter', f'{RUNTIME}/ld-linux-x86-64.so.2']
    subprocess.run([*args, target], check=True)
    pkg.programs.append(target)
    return target


def python(pkg, source):
    lib = f'libpython{PYTHON}.so'
    pkg.loaded.update((lib, f'{lib}.1.0'))
    elf(pkg, source / f'usr/lib/{lib}.1.0', f'usr/lib/{lib}.1.0', '/usr/lib', executable=False)
    symlink(pkg, f'usr/lib/{lib}', f'{lib}.1.0')
    symlink(pkg, 'usr/lib/libpython3.so', lib)
    command = f'python{PYTHON}'
    elf(pkg, source / f'usr/bin/{command}', f'usr/bin/{command}', '/usr/lib')
    for alias in ('python', 'python3'):
        symlink(pkg, f'usr/bin/{alias}', command)
    stdlib = pkg.put(source / f'usr/lib/{command}', f'usr/lib/{command}')
    for file in stdlib.rglob('*.opt-*.pyc'):
        file.unlink()
    for extension in (stdlib / 'lib-dynload').glob('*.so'):
        if extension.name.startswith('_tkinter.'):
            extension.unlink()
            continue
        rpath = ':'.join((f'{pkg.bundle}/lib', '/usr/lib', RUNTIME))
        subprocess.run(['patchelf', '--force-rpath', '--set-rpath', rpath, extension], check=True)
        pkg.programs.append(extension)
    for path in (f'usr/include/{command}', f'usr/bin/{command}-config',
                 f'usr/lib/pkgconfig/python-{PYTHON}.pc', f'usr/lib/pkgconfig/python-{PYTHON}-embed.pc'):
        pkg.put(source / path, path)
    symlink(pkg, 'usr/bin/python3-config', f'{command}-config')
    symlink(pkg, 'usr/lib/pkgconfig/python3.pc', f'python-{PYTHON}.pc')
    symlink(pkg, 'usr/lib/pkgconfig/python3-embed.pc', f'python-{PYTHON}-embed.pc')
    symlink(pkg, 'etc/ssl/cert.pem', '/usr/share/lunarix/ca-certificates.crt')
    pkg.dependencies.add('lunarix-ca-certificates')


def meson(pkg, source):
    pkg.dependencies.update(('python>=3.14.10-1', 'base-devel>=0.1.0-2'))
    pkg.put(source / 'usr/bin/meson', 'usr/bin/meson')
    relative = f'usr/lib/python{PYTHON}/site-packages'
    for name in ('mesonbuild', 'meson-1.12.1.dist-info'):
        path = pkg.put(source / relative / name, f'{relative}/{name}')
        for file in path.rglob('*.pyc'):
            file.unlink()


def llvm(pkg, source, linker):
    soname = 'libLLVM.so.23.1'
    elf(pkg, (source / 'usr/lib' / soname).resolve(), f'{LLVM.lstrip("/")}/{soname}', executable=False)
    pkg.loaded.add(soname)
    elf(pkg, linker / 'usr/bin/lld', 'usr/bin/lld', LLVM)
    for name in ('ld.lld', 'ld64.lld', 'lld-link', 'wasm-ld'):
        symlink(pkg, f'usr/bin/{name}', 'lld')
    pkg.licenses('lld')


def clang(pkg, source):
    pkg.dependencies.update(('base-devel>=0.1.0-2', 'llvm-libs=23.1.7-1'))
    pkg.licenses('clang-libs')
    executable = f'{pkg.bundle}/bin/clang'
    elf(pkg, (source / 'usr/bin/clang').resolve(), executable.lstrip('/'), LLVM)
    resource = 'lib/clang/23'
    headers = pkg.imports['clang-libs'] / 'usr' / resource / 'include'
    pkg.put(headers, f'{pkg.bundle.lstrip("/")}/{resource}/include')
    for name, mode in (('clang', 'gcc'), ('clang++', 'g++')):
        lines = [f'sdk={SDK}', 'gcc_dir=$(dirname "$(gcc -print-libgcc-file-name)")',
                 'sysroot="$sdk/sysroot"']
        if mode == 'g++':
            lines += ['includes="$sysroot/usr/include/c++/${gcc_dir##*/}"',
                      'set -- -isystem "$includes" -isystem "$includes/$(gcc -dumpmachine)" '
                      '-isystem "$includes/backward" "$@"']
        lines.append(f'exec "{executable}" --driver-mode={mode} --sysroot="$sysroot" '
                     f'-resource-dir="{pkg.bundle}/{resource}" '
                     '--gcc-install-dir="$gcc_dir" -B"$sdk/bin/" '
                     f'-Wl,--dynamic-linker={SDK}/sysroot/usr/lib/ld-linux-x86-64.so.2 '
                     f'-Wl,-rpath,{SDK}/sysroot/usr/lib "$@"')
        wrapper(pkg, name, lines)


def rust(pkg, source):
    pkg.dependencies.update(('base-devel>=0.1.0-2', 'llvm-libs=23.1.7-1'))
    for command in ('rustc', 'cargo', 'rustdoc', 'rustfmt', 'cargo-fmt'):
        path = f'{pkg.bundle}/bin/{command}'
        elf(pkg, source / 'usr/bin' / command, path.lstrip('/'), LLVM)
        if command == 'cargo':
            wrapper(pkg, command, (
                'export CARGO_HTTP_SSL_CAINFO="${CARGO_HTTP_SSL_CAINFO:-/usr/share/lunarix/ca-certificates.crt}"',
                f'exec "{path}" "$@"',
            ))
        else:
            symlink(pkg, f'usr/bin/{command}', f'../lib/lunarix/apps/rust/bin/{command}')
    sysroot = pkg.put(source / 'usr/lib/rustlib', f'{pkg.bundle.lstrip("/")}/lib/rustlib')
    for folder in sysroot.glob('*/bin'):
        for name in ('rust-lld', 'gcc-ld/ld.lld', 'gcc-ld/ld64.lld', 'gcc-ld/lld-link', 'gcc-ld/wasm-ld'):
            link = folder / name
            if link.is_symlink():
                link.unlink()
                link.symlink_to(f'/usr/bin/{"lld" if name == "rust-lld" else link.name}')
        (folder / 'rust-objcopy').unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('pkgr', 'catalog', 'archives', 'output'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('packages', nargs='+', choices=VERSIONS)
    args = parser.parse_args()
    names = args.packages
    required_inputs = set(names)
    for name in names:
        required_inputs.update(INPUTS.get(name, ()))
    args.output.mkdir(parents=True, exist_ok=True)
    glibc = {lib: requirement for lib, requirement in shared_libraries(args.catalog).items()
             if requirement.startswith('glibc>=')}
    with tempfile.TemporaryDirectory(prefix='lunarix-toolchains-') as temp:
        work = Path(temp)
        imports = verified_inputs(args.archives, work, required_inputs)
        for name in names:
            providers = glibc
            if name in ('clang', 'rust'):
                providers = {**glibc, 'libLLVM.so.23.1': 'llvm-libs=23.1.7-1'}
            version, description = VERSIONS[name]
            pkg = Package(name, version, description, work / f'pkg-{name}' / 'root', providers, imports)
            source = imports[name]
            if name == 'llvm-libs':
                llvm(pkg, source, imports['lld'])
            else:
                {'python': python, 'meson': meson, 'clang': clang, 'rust': rust}[name](pkg, source)
            pkg.licenses(name)
            pkg.pack(args.pkgr.resolve(), args.output.resolve())


if __name__ == '__main__':
    main()
