# Optional desktop and console packages

Each package is optional. Install a compositor, then run it from your
regular login on a graphical TTY.

- `nano` uses the shared glibc runtime and its own console dependencies.
- `wl-clipboard` provides `wl-copy` and `wl-paste`. A running Wayland session
  is required.
- `fuzzel` and `dwl` are separate packages. The default dwl configuration
  uses Fuzzel for its launcher and Foot for its terminal if you install them.
- `pipewire` supplies PipeWire, WirePlumber, and the PulseAudio-compatible
  server. With the package installed, launching `mango` or `dwl` starts audio
  for that session. The audio processes stop when the compositor exits.
  Matching PCI HDA and USB audio devices are loaded through udev. Use
  `wpctl status` to see the devices and `wpctl set-default ID` to pick an
  output. Bluetooth audio components are outside this package.
- `firefox` supplies Mozilla's unmodified Firefox build and a desktop launcher.
  The base and package manager prepare the standard glibc interpreter path
  during installation. Firefox uses its upstream sandbox settings.

## Screen sharing

Install `xdg-desktop-portal-wlr`, then start `mango` or `dwl` as usual.
Restart the compositor if it was open during installation. The first screen
sharing request activates the portal and opens a picker. Both compositors
can share a display. Mango can also offer windows when the app requests them. Install `xdg-desktop-portal-gtk` for the
GTK file chooser.

## Editors and communication

`neovim` runs as `nvim`. `zed` uses Vulkan and includes a software
fallback. `vesktop` is a Discord client with the upstream Electron sandbox.
It needs Lunarix kernel 7.3.5-lx9 or newer, so reboot after upgrading the kernel.

Optional utilities include Git, ripgrep (`rg`), fd, jq, rsync and btop.
`grim` and `slurp` are also available for Wayland screenshots.
`swaybg -i /path/to/wallpaper.png -m fill` sets a PNG or JPEG wallpaper on a
Wayland compositor with layer shell support. The optional `swaybg`
package includes PNG and JPEG decoders and also supports solid colors with `swaybg -c "#202020"`.
Run `waybar` to start the optional status bar. The default config
uses generic modules so it works across layer-shell compositors.
Put your custom config in `~/.config/waybar/config.jsonc`.
`cliamp` is a terminal music player that uses PipeWire when your session
has it running. [Cliamp release](https://github.com/bjarneo/cliamp/releases/tag/v2.5.0)

## Build

Use an x86-64 Arch build host with the pinned glibc version, the relevant
desktop libraries, GCC, `pkg-config`, Wayland protocol files and `bsdtar`.
Fetch the archive names in `arch.lock` from the official Arch package
repository or the Arch Linux Archive. Verify their signatures against the
Arch keyring. Download [Firefox 162.0 for Linux x86-64](https://archive.mozilla.org/pub/firefox/releases/162.0/linux-x86_64/en-US/firefox-162.0.tar.xz)
to the same directory and verify the [Mozilla checksums](https://archive.mozilla.org/pub/firefox/releases/162.0/SHA512SUMS).
The builder checks the input SHA-256 digests before extraction.
The dwl archive comes from
[the v0.9 upstream commit](https://codeberg.org/dwl/dwl/archive/98bea2c27f99c549023fb394bfd983a439d8ccb9.tar.gz).

~~~sh
python packages/desktop-apps/build.py /path/to/pkgr /path/to/signed-catalog \
  /path/to/arch-archives /path/to/dwl-0.9.tar.gz /path/to/output
~~~

The catalog supplies shared libraries. Additional shared-library payloads are
taken from the pinned imports and the Arch build host where needed. The
builder also collects the license files available from those packages.

Firefox source is available in [Mozilla’s 162.0 source directory](https://archive.mozilla.org/pub/firefox/releases/162.0/source/).
The [Arch package sources](https://gitlab.archlinux.org/archlinux/packaging/packages) contain the recipes and downstream patches for the Arch imports.

The PipeWire build copies the two ALSA udev rules from Arch's systemd
262.2-1 package and checks their digests before packaging.

Build the portal and workstation packages with `build-work.py`. Place the
Arch archives listed in `work.arch.lock` and the files in
`work.upstream.lock` in the same directory. Verify the Arch signatures before
building. Use the signed catalog as the source of shared libraries.

~~~sh
python packages/desktop-apps/build-work.py /path/to/pkgr /path/to/signed-catalog \
  /path/to/archives /path/to/output xdg-desktop-portal-wlr neovim zed vesktop
~~~

The upstream releases link to the sources for
[Neovim](https://github.com/neovim/neovim/releases/tag/v0.13.0),
[Zed](https://github.com/zed-industries/zed/releases/tag/v1.32.0), and
[Vesktop](https://github.com/Vencord/Vesktop/releases/tag/v1.7.2).
Git has its own [build recipe](../git).

`gtk3-data` provides the system MIME database and GSettings schemas at their
standard `/usr/share` paths. Firefox and the GTK portal both use its PNG and
JPEG loaders. The package uses the verified image decoder from the swaybg
build, plus schema and MIME sources listed in `work.arch.lock`. Firefox's own
files live under `/usr/lib/firefox`.
