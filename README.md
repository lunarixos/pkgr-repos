# Lunarix packages

The latest GitHub Release hosts the signed x86-64 repository. On a fresh Lunarix installation with networking enabled, run `pkgr install mango-desktop` for MangoWC and Foot together. Alternatively, install `mangowm`, `foot`, or `seatd` individually. The package manager resolves their dependencies.

To enable the session, run `sudo /usr/sbin/lunarix-desktop-start "$USER"`, log in again, then run `mango -s foot`. GPU support depends on the installed kernel and Mesa drivers.

## Migrate the November desktop bundle once

Run `pkgr list`. If you have mango-desktop 0.18.6-2 or lunarix-runtime, switch from a TTY before upgrading. Back up any edited system configuration. Run only the removal lines for packages you have installed, in this order.

```sh
sudo pkgr remove mangowm
sudo pkgr remove foot
sudo pkgr remove mango-desktop
sudo pkgr remove lunarix-runtime
```

Move aside any preserved /etc/mango/config.conf and /etc/xdg/foot/foot.ini files before reinstalling. Merge your edits afterwards. User configuration in your home directory stays in place. Run `pkgr install mango-desktop` or install the individual components you want. Reboot to restart any old desktop services.

The new mango-desktop metapackage depends on both applications. Remove the metapackage first if you want to uninstall either application. Removing it alone keeps both applications installed.

## Building packages

The desktop recipe is packages/desktop/pack.py. It accepts the pkgr executable, a staged desktop tree and an output directory. The December split uses the combined payloads of the signed November mango-desktop and lunarix-runtime archives as its input. The Lunarix scripts/build-mango-repo builder can also stage the files from source with this catalog alongside the OS checkout. Bump versions when changing the payloads.

The glibc package provides the private runtime used by the desktop launchers. Its loader lives under /usr/lib/lunarix/runtime. The package set targets glibc on x86-64.

For a release, stage current packages, generate index.tsv with pkgr index, sign it using the private repository key and verify against keys/repo.pem. Retain previous archive filenames for in-progress downloads. Upload the archives, index and signature together as a draft, check the assets, then publish.

## Nouveau on the RTX 3060 Ti (GA104)

With the Lunarix Mango desktop installed and networking connected, run:

```sh
pkgr install nouveau
sudo /usr/sbin/lunarix-boot-update
sudo reboot
```

The package pulls in the kernel, boot-time module loading and BusyBox dependency resolver. The boot update installs the kernel on the configured EFI partition and keeps the previous kernel entry. After reboot, check `uname -r`, `lsmod`, and `dmesg | grep -i nouveau`. Start `mango -s foot` from your ordinary login on a local TTY. If you have never enabled desktop access, run `sudo /usr/sbin/lunarix-desktop-start "$USER"` and log in again first.

This add-on targets GA104 and the Lunarix Mesa 26.3.1 desktop layout. It includes NVIDIA GSP 570.144 firmware, Mesa NVK and the Nouveau and Zink DRI entry points. The kernel module loads from /etc/modules-load.d/nouveau.conf. The package works with the original combined Mango bundle and the separate desktop packages. It assumes an existing desktop installation. Physical GPU initialization still needs hardware testing.
