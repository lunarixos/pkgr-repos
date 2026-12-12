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

On an x86-64 glibc build host, install Meson, Ninja, a C compiler, `patchelf`,
and the Arch `libcap` 2.78 build used by the recipe. `LUNARIX_LIBCAP` can point
to the matching `libcap.so.2` from a local package.

```sh
pkgr build ./packages/openrc
```
