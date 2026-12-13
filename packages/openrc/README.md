# OpenRC desktop sessions

OpenRC supervises optional user services. BusyBox handles system boot. The
package installs its user services in `/etc/user/init.d`.

Install OpenRC when you want to manage your own user services.

```sh
sudo pkgr install openrc
rc-service --user SERVICE start
```

Put service scripts for your login in `~/.config/rc/init.d` (or
`$XDG_CONFIG_HOME/rc/init.d` if you set it). Shared user service definitions
live in `/etc/user/init.d`.

With PipeWire installed, `mango` and `dwl` start their audio services
automatically. The optional `lunarix-session` launcher is available for
other compositors.

Wayland screen sharing also requires `xdg-desktop-portal` and a backend that
supports your compositor. Configure those with the compositor's startup hook
once the portal packages are available.

## Build from source

The recipe declares Meson as a build dependency. It also requires `patchelf`
and the pinned Arch `libcap` 2.78 binary. Set `LUNARIX_LIBCAP` to the path to
that binary if it is outside `/usr/lib`. Build on an x86-64 Arch host with a C
compiler, Meson and Ninja.

```sh
recipe="$PWD/packages/openrc"
work=$(mktemp -d)
mkdir "$work/stage"
sh "$recipe/build.sh" "$work/stage" "$work"
pkgr pack "$recipe/package.info" "$work/stage"
```
