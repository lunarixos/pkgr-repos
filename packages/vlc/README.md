# VLC

`pkgr install vlc` installs the VLC media player and its Wayland Qt
interface. Use `cvlc` for playback without a graphical interface.
The package includes common media formats and the PulseAudio and ALSA outputs.
The recipe builds the Qt 6 interface from VideoLAN's source for Wayland.

Build on x86-64 Arch with the Qt versions in `qt.version`. Fetch the archives
listed in `arch.lock` and verify their signatures with the Arch keyring.
Put [vlc-3.0.24.tar.xz](https://download.videolan.org/pub/videolan/vlc/3.0.24/vlc-3.0.24.tar.xz)
in the same directory and install the Arch compiler, make, pkg-config, Qt
development tools, libwayland and Wayland protocol headers. The recipe checks
the source archive's checksum before building.

```sh
python packages/vlc/build.py /path/to/pkgr /path/to/signed-catalog \
  /path/to/arch-archives /path/to/output
```

The [Arch VLC recipe](https://gitlab.archlinux.org/archlinux/packaging/packages/vlc)
links to the sources used for these binaries.
