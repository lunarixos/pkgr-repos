# Optional language and build tools

`python` provides Python 3, its standard library, and `python -m venv` with pip.
`meson` provides the Meson build system and installs Python and `base-devel`.
`rust` provides `rustc`, `cargo`, `rustdoc`, and `rustfmt`. `clang` provides the
Clang C and C++ drivers. Clang and Rust share the same LLVM libraries and LLD
linker.

Build on an x86-64 Arch host. Save the package archives from `arch.lock` and
verify their detached signatures with the Arch keyring. The recipe checks their
SHA-256 digests and stages the selected tools against Lunarix's glibc runtime.
The build host needs Python, `bsdtar`, `readelf`, and `patchelf` 0.19.3 or newer.

```sh
python packages/toolchains/build.py /path/to/pkgr /path/to/signed-catalog \
    /path/to/arch-archives /path/to/output python meson llvm-libs clang rust
```
