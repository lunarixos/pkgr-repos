# VLC

`pkgr install vlc` installs the VLC media player and its Wayland Qt
interface. Use `cvlc` for playback without a graphical interface.
The package includes common media formats and the PulseAudio and ALSA outputs.

Build on x86-64 Arch with the Qt versions in `qt.version`. Fetch the archives
listed in `arch.lock` and verify their signatures with the Arch keyring.

```sh
python packages/vlc/build.py /path/to/pkgr /path/to/signed-catalog \
  /path/to/arch-archives /path/to/output
```

The [Arch VLC recipe](https://gitlab.archlinux.org/archlinux/packaging/packages/vlc)
links to the sources used for these binaries.
