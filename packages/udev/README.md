# udev

Lunarix builds this optional device manager from upstream eudev 3.3.2. Install
it with `sudo pkgr install udev` or let the package manager install it for
software that needs device discovery. It works with any compositor and can
run without a compositor or seatd.

When upgrading from the earlier udev package, reboot to switch the running
daemon. The package keeps the same `udevadm` command and `libudev.so.1` library.
Audio device rules are supplied by the optional audio package.

## Build

On an x86-64 glibc host with a C compiler, GNU Make, gperf and standard build
tools, run `pkgr build packages/udev` from the catalog checkout. The build
checks the pinned upstream source archive. Set `PKGR_SOURCE_CACHE` to use a
local copy. [Upstream source](https://github.com/eudev-project/eudev/releases/tag/v3.3.2)
