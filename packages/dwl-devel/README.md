# Build dwl on Lunarix

Run the [dwl recipe](../dwl) with pkgr 0.6.11 or newer. pkgr installs this
development package automatically when building dwl.

```sh
pkgr build ./packages/dwl
```

## Build the development package

Use an x86-64 Arch build host with Wayland, Wayland protocols, libdrm, libinput,
libxkbcommon, and pixman headers and pkg-config files. The recipe verifies the
pinned wlroots 0.20.2 package from the Arch Linux Archive. Set
`PKGR_SOURCE_CACHE` to use a local copy.
