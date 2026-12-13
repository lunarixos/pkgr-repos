# Build dwl on Lunarix

With pkgr 0.6.11 or newer, run this command from the catalog checkout as a
regular user.

```sh
pkgr build ./packages/dwl
sudo pkgr install ./dwl-0.9-5.x86_64.pkgr.tar.gz
```

The recipe builds dwl v0.9 against the catalog's wlroots 0.20.2. pkgr
installs `dwl-devel` and its dependencies before compiling.
To customize dwl, put your `config.h` next to `build.sh` before running the
build. You can also use the recipe directly from Git.

```sh
pkgr build github.com/lunarixos/pkgr-repos packages/dwl
```

To build without fetching the upstream archive, put the pinned source archive
in a local directory as `dwl-0.9.tar.gz` and set `PKGR_SOURCE_CACHE` to that
directory.
