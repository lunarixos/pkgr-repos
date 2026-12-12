# Build dwl on Lunarix

Install the optional headers and compiler tools. Use a dwl checkout compatible
with wlroots 0.20, such as dwl v0.9.

```sh
sudo pkgr install dwl-devel
git clone --branch v0.9 https://codeberg.org/dwl/dwl.git
cd dwl
pkgr build .
```

Edit `config.h` before rebuilding if you want a custom dwl configuration.
The output archive is compatible with Lunarix's packaged wlroots libraries.
A source build uses upstream dwl's launch behavior.

## Build the development package

Use an x86-64 Arch build host with Wayland, Wayland protocols, libdrm, libinput,
libxkbcommon, and pixman headers and pkg-config files. The recipe verifies the
pinned wlroots 0.20.2 package from the Arch Linux Archive. Set
`PKGR_SOURCE_CACHE` to use a local copy.
