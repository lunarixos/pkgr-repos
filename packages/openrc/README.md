# OpenRC desktop sessions

OpenRC supervises optional user services. BusyBox handles system boot. The
package installs its user services in `/etc/user/init.d`.

Install OpenRC from the signed catalog. Launch your compositor directly. To
add optional OpenRC-managed audio to its session, run `lunarix-session` from
your regular login and pass the compositor and any arguments.

```sh
sudo pkgr install openrc
lunarix-session dwl
```

The launcher uses an existing session bus or starts one for the compositor.
When the optional `pipewire` package is installed, OpenRC starts PipeWire,
WirePlumber, and the PulseAudio-compatible server. The launcher leaves a
preexisting PipeWire server alone. Services it starts stop when the compositor
exits. Use `rc-status --user` or `rc-service --user lunarix-pipewire status` to
inspect them, and follow the [kernel audio setup](https://github.com/lunarixos/linux-lunarix#optional-audio)
for access to sound devices.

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
