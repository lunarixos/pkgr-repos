# Lunarix package catalog

The [latest release](https://github.com/lunarixos/pkgr-repos/releases/latest)
contains the signed x86-64 catalog used by pkgr.

```sh
pkgr search
sudo pkgr install PACKAGE
sudo pkgr upgrade --all
```

Package recipes live in [packages/](packages/). Each recipe documents where
its inputs come from and how to build it. The [Lunarix installation and
recovery documentation](https://github.com/lunarixos/lunarix) covers the base
system.

## Build from source

Use the signed catalog for the system, bootstrap tools, and commonly used
utilities. Build other software from its upstream source with `pkgr build`.
The resulting archive can be installed, upgraded, or removed through pkgr.

```sh
pkgr build github.com/owner/repo . v1.2.3
sudo pkgr install ./repo-v1.2.3.x86_64.pkgr.tar.gz
```

The `base-devel` package provides GCC, G++, Bash, Make, Binutils, CMake, Ninja,
and pkg-config. Install `python`, `meson`, `rust`, or `clang` as needed. Rust
includes Cargo, and Meson installs Python as a dependency. Projects with
additional dependencies or custom build steps can supply `package.info` and
`build.sh`. On Lunarix, pkgr installs `base-devel` and any missing packages
listed as `build-depend=` before running the build as your regular user.
Use `depend=` for packages the installed program needs. [pkgr source-build guide](https://github.com/lunarixos/pkgr#build-from-source)

## Publishing

Bump the version when a package's files or dependencies change. Keep the
latest version of each package in `index.tsv` and retain older archive
filenames so clients with a previous index can still complete their downloads.
Unchanged packages keep their existing versions and checksums.

Sign the index with the repository signing key and verify it against
[the published key](keys/repo.pem). Upload the archives, index and signature
to a draft release. Verify the uploaded assets and signature before publishing
the release as latest.

## Package paths

Use `/usr/bin` for user commands, `/usr/share` for standard data such as MIME
and GSettings, and `/etc` for system configuration. Use a private library path
when an application needs a glibc dependency that could collide with a library
on the base system. Keep standard discovery paths available to the application
and preserve old paths when installed packages still depend on them.

Fontconfig uses `/etc/fonts/fonts.conf`, and the old Lunarix config path
links to it. Install terminal descriptions under `/usr/share/terminfo` and
keep compiler resource files under the compiler's standard resource directory.
Complete application bundles can live in `/usr/lib/<application>`, with
private libraries next to their application and desktop entries and icons
under `/usr/share`.
