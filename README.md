# Lunarix packages

The Releases tab hosts signed x86-64 binary package snapshots. The installed OS uses the latest release. With networking enabled, run `pkgr install fastfetch`, `pkgr install mangowm`, or `pkgr install foot`. Mango and Foot currently share one optional desktop bundle. Source recipes live in packages/. Availability as a binary is listed in index.tsv.

## Publish an update

Build and test the Lunarix ISO with the matching pkgr checkout. Build the desktop packages using Lunarix's scripts/build-mango-repo. In an empty staging directory, copy those archives and build the catalog's mangowm and foot recipes with pkgr build. Pass that staging directory as PKGR_SEED_DIR to Lunarix's scripts/build-repository SNAPSHOT PRIVATE_KEY. Publish index.tsv, index.tsv.sig, and all indexed archives together as a GitHub Release after testing. Carry previously indexed archive filenames into the next snapshot during transitions. Keep the private key on the signing machine. The public key shipped in Lunarix is also available in keys/repo.pem.
