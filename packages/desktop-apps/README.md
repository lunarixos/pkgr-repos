# Optional desktop and console packages

The packages here are opt-in. The installer does not select a compositor or
start audio services. Use the desktop session option if you want init to
prepare seatd and the runtime directory for your login.

- `nano` uses the shared glibc runtime and its own console dependencies.
- `wl-clipboard` provides `wl-copy` and `wl-paste`. A running Wayland session
  is required.
- `fuzzel` and `dwl` are separate packages. The default dwl configuration
  uses Fuzzel for its launcher and Foot for its terminal if you install them.
- `pipewire` supplies PipeWire, its PulseAudio server, WirePlumber and their
  user-facing tools. The `dbus-session` dependency supplies
  `dbus-run-session`. Start the audio services in your user session when
  you want audio. To grant a regular user access to ALSA hardware, create
  the `audio` group if necessary, add the user to it, then log in again and
  let udev reapply the sound device rules. If the drivers are still unloaded,
  follow [the kernel audio setup](https://github.com/lunarixos/linux-lunarix#optional-audio).
  With the desktop runtime directory in place, run `dbus-run-session -- sh`
  if you need a session bus. Start `pipewire`, `wireplumber` and
  `pipewire-pulse` in that session, then use `wpctl status` to check the devices.
  Bluetooth audio components are outside this package.
- `firefox` supplies Mozilla’s unmodified Firefox build and a desktop launcher.
  The Vulkan and graphics libraries are delivered through the normal
  package dependencies. Firefox uses its upstream sandbox settings. Reboot after upgrading
  to lunarix-base 0.5.0-10 so boot creates the glibc interpreter link.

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
