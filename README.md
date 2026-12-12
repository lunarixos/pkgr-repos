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

## Publishing

Bump the version when a package's files or dependencies change. Keep the
latest version of each package in `index.tsv` and retain older archive
filenames so clients with a previous index can still complete their downloads.
Unchanged packages keep their existing versions and checksums.

Sign the index with the repository signing key and verify it against
[the published key](keys/repo.pem). Upload the archives, index and signature
to a draft release. Verify the uploaded assets and signature before publishing
the release as latest.
